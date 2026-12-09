#!/usr/bin/env python3
"""Build a local Redwood feature enablement plan from the FSCR Redwood catalog.

This script is plan-only. It never connects to Fusion, never reads credentials,
and never mutates an environment. It selects catalog entries by pillar,
category or entry ID, adds their declared dependencies, orders the work by
dependency and mechanism phase, and writes JSON and Markdown plan artifacts to
the selected project workspace.

With --emit-task-mapping it instead writes the identified-task-mapping JSON
that core.project-mgmt.project-workspace-initializer requires, so a local
project can be initialized for the same scope before the plan is generated.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_ID = "shared.implementation-planning.redwood-feature-enablement"
REPO_ROOT = Path(__file__).resolve().parents[4]
SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CATALOG = SKILL_DIR / "assets" / "catalog" / "redwood-feature-catalog.json"
ARTIFACT_SUBPATH = Path("artifacts/shared/implementation-planning/redwood-feature-enablement/current")

PILLARS = ("Common", "CX", "HCM", "ERP", "SCM")

# Lower numbers run first. Licensing/support and security precede opt-ins,
# opt-ins precede profile values, configuration precedes the scheduled
# processes that build metrics or indexes from it, and extensions come last.
# A catalog mechanism may set "phase" to override its default, for example a
# scheduled process that must run before a profile value is switched.
PHASE_NAMES = {
    1: "Entitlement and Oracle Support prerequisites",
    2: "Security roles, privileges and permission groups",
    3: "Functional Setup Manager opt-in features",
    4: "Prerequisite definitions and scheduled processes",
    5: "Profile option values",
    6: "Configuration pages, Application Composer and AI Agent Studio",
    7: "Post-configuration scheduled processes",
    8: "Visual Builder Studio extensions",
}
MECHANISM_DEFAULT_PHASE = {
    "oracle_support": 1,
    "security": 2,
    "fsm_opt_in": 3,
    "fsm_opt_in_offering": 3,
    "profile_option": 5,
    "manual_ui": 6,
    "sandbox": 6,
    "scheduled_process": 7,
    "vbs_extension": 8,
}

# Mechanisms whose declared route can change a Fusion environment.
MUTATING_MECHANISMS = {"security", "fsm_opt_in", "fsm_opt_in_offering", "profile_option",
                       "scheduled_process", "manual_ui", "sandbox", "vbs_extension"}

PROJECT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")

MAPPING_PHASE = "1 - Redwood enablement planning"


class PlanError(Exception):
    """Input validation or catalog mismatch that must stop plan generation."""

    def __init__(self, failure_class: str, message: str, action: str) -> None:
        super().__init__(message)
        self.failure_class = failure_class
        self.message = message
        self.action = action


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id",
                        help="Existing project workspace under project/. Required unless --emit-task-mapping is used.")
    parser.add_argument("--pillar", action="append", default=[], choices=PILLARS,
                        help="Pillar to include. Repeat for several. Common platform entries are added only as declared dependencies unless Common is passed.")
    parser.add_argument("--category", action="append", default=[],
                        help="Capability category to include (for example forecasting). Repeat for several.")
    parser.add_argument("--entry", action="append", default=[],
                        help="Catalog entry ID to include explicitly. Repeat for several.")
    parser.add_argument("--target-release", default="pending",
                        help="Target Fusion release for the plan, for example 26D.")
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Catalog JSON path.")
    parser.add_argument("--force", action="store_true",
                        help="Overwrite an existing current plan (only after user confirmation).")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print the plan summary without writing files.")
    parser.add_argument("--emit-task-mapping", metavar="PATH",
                        help="Write the identified-task-mapping JSON for the selected scope to PATH (a new .json "
                             "file outside the repository's tracked folders) instead of a plan. Use it as the "
                             "initializer's --identified-task-mapping input.")
    args = parser.parse_args(argv)
    if not args.emit_task_mapping and not args.project_id:
        parser.error("--project-id is required unless --emit-task-mapping is used.")
    return args


def load_catalog(path: Path) -> dict[str, Any]:
    try:
        catalog = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PlanError("input_validation", f"Catalog not found: {path}", "Restore the skill catalog.") from exc
    except json.JSONDecodeError as exc:
        raise PlanError("catalog_or_metadata_mismatch", f"Catalog is not valid JSON: {exc}",
                        "Fix the catalog JSON.") from exc
    entries = catalog.get("entries")
    if not isinstance(entries, list) or not entries:
        raise PlanError("catalog_or_metadata_mismatch", "Catalog has no entries.", "Fix the catalog.")
    ids = [entry.get("id") for entry in entries]
    if len(ids) != len(set(ids)):
        raise PlanError("catalog_or_metadata_mismatch", "Catalog has duplicate entry IDs.", "Fix the catalog.")
    known = set(ids)
    for entry in entries:
        for dep in entry.get("depends_on", []):
            if dep not in known:
                raise PlanError("catalog_or_metadata_mismatch",
                                f"{entry['id']} depends on unknown entry {dep}.", "Fix the catalog.")
        for mech in entry.get("mechanisms", []):
            if mech.get("type") not in MECHANISM_DEFAULT_PHASE:
                raise PlanError("catalog_or_metadata_mismatch",
                                f"{entry['id']} uses unknown mechanism {mech.get('type')}.", "Fix the catalog.")
            if "phase" in mech and mech["phase"] not in PHASE_NAMES:
                raise PlanError("catalog_or_metadata_mismatch",
                                f"{entry['id']} uses unknown phase {mech['phase']}.", "Fix the catalog.")
            if mech.get("type") == "scheduled_process" and "job_definition_id" not in mech:
                raise PlanError("catalog_or_metadata_mismatch",
                                f"{entry['id']} scheduled process has no job_definition_id key.",
                                "Add job_definition_id (null when not yet confirmed).")
    return catalog


def resolve_project_dir(project_id: str) -> Path:
    if not PROJECT_ID_RE.match(project_id) or project_id == "_template":
        raise PlanError("input_validation", f"Unsafe or reserved project ID: {project_id!r}",
                        "Use an initialized lowercase kebab-case project workspace ID.")
    project_root = (REPO_ROOT / "project").resolve()
    project_dir = (project_root / project_id).resolve()
    if project_dir.parent != project_root:
        raise PlanError("input_validation", "Project path escapes project/.", "Use a plain project ID.")
    if not (project_dir / "state" / "project-state.json").is_file():
        raise PlanError("input_validation", f"Project {project_id} is not initialized.",
                        "Initialize it with core.project-mgmt.project-workspace-initializer first.")
    return project_dir


def select_entries(catalog: dict[str, Any], pillars: list[str], categories: list[str],
                   entry_ids: list[str]) -> list[dict[str, Any]]:
    by_id = {entry["id"]: entry for entry in catalog["entries"]}
    valid_categories = set(catalog.get("categories", []))
    unknown_categories = sorted(set(categories) - valid_categories)
    if unknown_categories:
        raise PlanError("input_validation", f"Unknown categories: {', '.join(unknown_categories)}",
                        f"Use one of: {', '.join(sorted(valid_categories))}.")
    unknown_ids = sorted(set(entry_ids) - set(by_id))
    if unknown_ids:
        raise PlanError("catalog_or_metadata_mismatch", f"Unknown entry IDs: {', '.join(unknown_ids)}",
                        "Check the catalog entry IDs.")
    if not pillars and not categories and not entry_ids:
        raise PlanError("input_validation", "No scope selected.",
                        "Pass at least one --pillar, --category or --entry.")

    selected: set[str] = set(entry_ids)
    if pillars or categories:
        for entry in catalog["entries"]:
            pillar_ok = not pillars or entry["pillar"] in pillars
            category_ok = not categories or entry["category"] in categories
            if pillar_ok and category_ok:
                selected.add(entry["id"])

    # Add declared dependencies transitively.
    pending = list(selected)
    while pending:
        current = pending.pop()
        for dep in by_id[current].get("depends_on", []):
            if dep not in selected:
                selected.add(dep)
                pending.append(dep)

    # Topological order by dependency, stable on catalog order.
    order: list[str] = []
    visiting: set[str] = set()

    def visit(entry_id: str) -> None:
        if entry_id in order:
            return
        if entry_id in visiting:
            raise PlanError("catalog_or_metadata_mismatch", f"Dependency cycle at {entry_id}.", "Fix the catalog.")
        visiting.add(entry_id)
        for dep in by_id[entry_id].get("depends_on", []):
            visit(dep)
        visiting.discard(entry_id)
        order.append(entry_id)

    for entry in catalog["entries"]:
        if entry["id"] in selected:
            visit(entry["id"])
    return [by_id[entry_id] for entry_id in order]


def step_blockers(mech: dict[str, Any]) -> list[str]:
    """Return reasons a step cannot be handed to its execution route yet."""
    blockers: list[str] = []
    if mech["type"] == "scheduled_process" and not mech.get("job_definition_id"):
        blockers.append("ESS job definition ID not confirmed; resolve the job package and name from the latest "
                        "Oracle documentation or the Scheduled Processes job list before submission.")
    code = mech.get("code") or ""
    if "<" in code or ">" in code:
        blockers.append("Setting name is a pattern; resolve each exact code (for example from the Redwood "
                        "profile option list for the release) before execution.")
    return blockers


def build_plan(catalog: dict[str, Any], entries: list[dict[str, Any]], args: argparse.Namespace,
               generated_at: str) -> dict[str, Any]:
    actionable = [entry for entry in entries if entry.get("mechanisms")]
    gaps = [entry for entry in entries if not entry.get("mechanisms")]
    position = {entry["id"]: index for index, entry in enumerate(actionable)}

    steps: list[dict[str, Any]] = []
    for entry in actionable:
        for mech_index, mech in enumerate(entry["mechanisms"]):
            phase_number = mech.get("phase", MECHANISM_DEFAULT_PHASE[mech["type"]])
            phase_name = PHASE_NAMES[phase_number]
            blockers = step_blockers(mech)
            steps.append({
                "entry_id": entry["id"],
                "pillar": entry["pillar"],
                "offering": entry["offering"],
                "capability": entry["capability"],
                "phase": phase_number,
                "phase_name": phase_name,
                "mechanism": mech["type"],
                "detail": mech["detail"],
                "code": mech.get("code"),
                "level": mech.get("level"),
                "value": mech.get("value"),
                "execution_route": mech["execution_route"],
                "job_definition_id": mech.get("job_definition_id"),
                "verification_status": entry["verification_status"],
                "status": "blocked" if blockers else "planned",
                "blockers": blockers,
                "requires_live_verification": entry["verification_status"] != "verified",
                "requires_approval_before_execution": mech["type"] in MUTATING_MECHANISMS,
                "_sort": (phase_number, position[entry["id"]], mech_index),
            })
    steps.sort(key=lambda step: step["_sort"])
    for number, step in enumerate(steps, start=1):
        step.pop("_sort")
        step["step"] = number

    status_counts: dict[str, int] = {}
    for entry in entries:
        status_counts[entry["verification_status"]] = status_counts.get(entry["verification_status"], 0) + 1

    return {
        "artifact_type": "setup_task_sequence",
        "skill_id": SKILL_ID,
        "project_id": args.project_id,
        "generated_at": generated_at,
        "target_release": args.target_release,
        "catalog_version": catalog.get("version"),
        "catalog_verification_note": catalog.get("verification_note"),
        "scope": {
            "pillars": sorted(set(args.pillar)),
            "categories": sorted(set(args.category)),
            "explicit_entries": sorted(set(args.entry)),
        },
        "execution_boundary": (
            "Plan only. No Fusion call was made. Each step executes only through its execution_route "
            "skill, after live verification of the code against the latest release documentation and the "
            "target pod, and after that skill's own preflight and approval gates."
        ),
        "verification_summary": status_counts,
        "blocked_steps": sum(1 for step in steps if step["status"] == "blocked"),
        "capabilities": [
            {
                "entry_id": entry["id"],
                "pillar": entry["pillar"],
                "offering": entry["offering"],
                "category": entry["category"],
                "capability": entry["capability"],
                "verification_status": entry["verification_status"],
                "release_observed": entry["release_observed"],
                "depends_on": entry.get("depends_on", []),
                "prerequisites": entry.get("prerequisites", []),
                "catalog_tasks": entry.get("catalog_tasks", []),
                "cautions": entry.get("cautions", []),
                "open_gaps": entry.get("open_gaps", []),
                "sources": entry.get("sources", []),
            }
            for entry in actionable
        ],
        "steps": steps,
        "gaps": [
            {
                "entry_id": entry["id"],
                "pillar": entry["pillar"],
                "capability": entry["capability"],
                "verification_status": entry["verification_status"],
                "open_gaps": entry.get("open_gaps", []),
            }
            for entry in gaps
        ],
    }


def render_markdown(plan: dict[str, Any]) -> str:
    lines = [
        "# Redwood Feature Enablement Plan",
        "",
        f"- Project: `{plan['project_id']}`",
        f"- Generated: {plan['generated_at']}",
        f"- Target release: {plan['target_release']}",
        f"- Catalog version: {plan['catalog_version']}",
        f"- Pillars: {', '.join(plan['scope']['pillars']) or 'n/a'}",
        f"- Categories: {', '.join(plan['scope']['categories']) or 'all'}",
        "",
        "> " + plan["execution_boundary"],
        "",
        "> " + (plan.get("catalog_verification_note") or ""),
        "",
        "## Verification summary",
        "",
        "| Status | Entries |",
        "| --- | ---: |",
    ]
    for status, count in sorted(plan["verification_summary"].items()):
        lines.append(f"| {status} | {count} |")

    lines += ["", f"Blocked steps (cannot be handed to their route yet): {plan['blocked_steps']}", "",
              "## Capabilities in scope", "",
              "| Entry | Pillar | Category | Capability | Status | Depends on |",
              "| --- | --- | --- | --- | --- | --- |"]
    for cap in plan["capabilities"]:
        lines.append(f"| {cap['entry_id']} | {cap['pillar']} | {cap['category']} | {cap['capability']} | "
                     f"{cap['verification_status']} | {', '.join(cap['depends_on']) or '-'} |")

    lines += ["", "## Ordered steps", ""]
    current_phase = None
    for step in plan["steps"]:
        if step["phase"] != current_phase:
            current_phase = step["phase"]
            lines += ["", f"### Phase {step['phase']}: {step['phase_name']}", "",
                      "| # | Entry | Detail | Code / level / value | Route | Approval | Status |",
                      "| ---: | --- | --- | --- | --- | --- | --- |"]
        setting = " / ".join(str(part) for part in (step["code"], step["level"], step["value"]) if part) or "-"
        approval = "required" if step["requires_approval_before_execution"] else "n/a"
        detail = step["detail"].replace("|", "\\|").replace("<", "&lt;")
        lines.append(f"| {step['step']} | {step['entry_id']} | {detail} | `{setting}` | "
                     f"`{step['execution_route']}` | {approval} | {step['status']} |")

    blocked = [step for step in plan["steps"] if step["blockers"]]
    if blocked:
        lines += ["", "## Blocked steps", "",
                  "Resolve these before handing the step to its execution route.", ""]
        for step in blocked:
            for blocker in step["blockers"]:
                lines.append(f"- Step {step['step']} ({step['entry_id']}, `{step['mechanism']}`): {blocker}")

    lines += ["", "## Cautions and open gaps", ""]
    for cap in plan["capabilities"]:
        notes = cap["cautions"] + [f"Gap: {gap}" for gap in cap["open_gaps"]]
        if notes:
            lines.append(f"**{cap['entry_id']}**")
            lines += [f"- {note}" for note in notes]
            lines.append("")

    if plan["gaps"]:
        lines += ["## Requested capabilities with no enablement mechanism found", ""]
        for gap in plan["gaps"]:
            lines.append(f"- **{gap['entry_id']}** ({gap['pillar']}) {gap['capability']}: "
                         + " ".join(gap["open_gaps"]))
        lines.append("")

    lines += ["## Catalog setup tasks referenced", "",
              "| Entry | Offering | Functional area | Task | Task short name |",
              "| --- | --- | --- | --- | --- |"]
    for cap in plan["capabilities"]:
        for task in cap["catalog_tasks"]:
            lines.append(f"| {cap['entry_id']} | {task['offering']} | {task['functional_area']} | "
                         f"{task['task_name']} | `{task['task_short_name']}` |")

    lines += ["", "## Sources", ""]
    for cap in plan["capabilities"]:
        for source in cap["sources"]:
            lines.append(f"- {cap['entry_id']}: {source}")
    lines.append("")
    return "\n".join(lines)


def build_task_mapping(entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Build identified-task-mapping rows from the catalog tasks of the selected entries."""
    tasks: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for entry in entries:
        for task in entry.get("catalog_tasks", []):
            key = (task["offering"], task["functional_area"], task["task_short_name"])
            if key in seen:
                continue
            seen.add(key)
            tasks.append({
                "ID": f"RW-{len(tasks) + 1:03d}",
                "Phase": MAPPING_PHASE,
                "Oracle Setup Task / Activity": task["task_name"],
                "Evidence": (f"Redwood feature catalog entry {entry['id']} ({entry['capability']}); "
                             f"verification status {entry['verification_status']}."),
                "Source Task Name": task["task_name"],
                "Match Status": "matched",
                "Match Method": "exact",
                "Confidence": 1.0,
                "Matched Task Code": task["task_short_name"],
                "Matched Task Name": task["task_name"],
                "Match Rationale": ("Task named by the Redwood feature catalog with offering, functional area "
                                    "and task short name from knowledge/setup-task-catalog."),
                "Data Paths": [],
                "Notes": ("Planning mapping; Resolver Sequence is pending the offering task-map builder "
                          "before any Run Book creation."),
                "Offering": task["offering"],
                "Functional Area": task["functional_area"],
                "Source Reference": (f"shared/implementation-planning/redwood-feature-enablement/assets/catalog/"
                                     f"redwood-feature-catalog.json#{entry['id']}"),
            })
    if not tasks:
        raise PlanError("catalog_or_metadata_mismatch", "The selected scope references no catalog setup tasks.",
                        "Widen the scope or add the setup tasks to the catalog entries.")
    return {"tasks": tasks}


def write_task_mapping(path_text: str, mapping: dict[str, Any], force: bool) -> Path:
    path = Path(path_text).expanduser().resolve()
    if path.suffix != ".json":
        raise PlanError("input_validation", f"Task mapping path must end in .json: {path_text}",
                        "Pass a .json file path.")
    repo_root = REPO_ROOT.resolve()
    if path.is_relative_to(repo_root):
        relative = path.relative_to(repo_root)
        local_project = (len(relative.parts) > 2 and relative.parts[0] == "project"
                         and relative.parts[1] != "_template")
        if not local_project:
            raise PlanError("input_validation",
                            "Task mapping must not be written into tracked repository folders.",
                            "Write it outside the repository or inside an untracked project/<project_id>/ folder.")
    if path.exists() and not force:
        raise PlanError("approval_blocker", f"Task mapping already exists: {path}",
                        "Confirm with the user, then rerun with --force or choose a new path.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")
    return path


def write_outputs(project_dir: Path, plan: dict[str, Any], force: bool) -> list[Path]:
    out_dir = project_dir / ARTIFACT_SUBPATH
    json_path = out_dir / "redwood-enablement-plan.json"
    md_path = out_dir / "redwood-enablement-plan.md"
    existing = [path for path in (json_path, md_path) if path.exists()]
    if existing and not force:
        raise PlanError("approval_blocker",
                        "A current plan already exists: " + ", ".join(str(p.relative_to(REPO_ROOT)) for p in existing),
                        "Confirm with the user, then rerun with --force for a minor update or version the "
                        "existing plan through core.project-mgmt.artifact-version-manager for a major change.")
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(plan), encoding="utf-8")
    return [json_path, md_path]


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    try:
        catalog = load_catalog(Path(args.catalog))
        entries = select_entries(catalog, args.pillar, args.category, args.entry)
        if args.emit_task_mapping:
            mapping = build_task_mapping(entries)
            if args.dry_run:
                print(json.dumps({"status": "dry_run", "task_mapping_rows": len(mapping["tasks"])}, indent=2))
                return 0
            mapping_path = write_task_mapping(args.emit_task_mapping, mapping, args.force)
            print(json.dumps({"status": "succeeded", "task_mapping_rows": len(mapping["tasks"]),
                              "task_mapping": str(mapping_path)}, indent=2))
            return 0
        project_dir = resolve_project_dir(args.project_id)
        plan = build_plan(catalog, entries, args, generated_at)
        if args.dry_run:
            print(json.dumps({"status": "dry_run", "steps": len(plan["steps"]),
                              "blocked_steps": plan["blocked_steps"],
                              "capabilities": len(plan["capabilities"]), "gaps": len(plan["gaps"]),
                              "verification_summary": plan["verification_summary"]}, indent=2))
            return 0
        paths = write_outputs(project_dir, plan, args.force)
    except PlanError as error:
        print(json.dumps({"status": "failed", "failure_class": error.failure_class,
                          "message": error.message, "recommended_action": error.action}, indent=2),
              file=sys.stderr)
        return 2
    print(json.dumps({"status": "succeeded", "steps": len(plan["steps"]),
                      "blocked_steps": plan["blocked_steps"],
                      "capabilities": len(plan["capabilities"]), "gaps": len(plan["gaps"]),
                      "artifacts": [str(path.relative_to(REPO_ROOT)) for path in paths]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
