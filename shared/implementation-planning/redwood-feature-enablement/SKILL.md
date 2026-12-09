---
skill_id: "shared.implementation-planning.redwood-feature-enablement"
name: "Redwood Feature Enablement"
description: "Plans cross-pillar Oracle Fusion Redwood capability enablement (Redwood pages, forecasting, Express Reports, activity feeds and Activity Centers, smart actions, Visual Builder Studio extensions, AI agents and generative AI) from a source-tracked catalog, and hands each opt-in, profile, security, scheduled-process or extension step to the owning FSCR skill."
layer: "shared"
pillar: "Common"
type: "planning"
execution_mode: "assisted"
owner_team: "Shared implementation enablement team"
version: "0.2.0"
inputs:
  - "implementation_objective"
  - "project_context"
  - "pillar_scope"
  - "capability_categories"
  - "target_fusion_release"
  - "current_environment_state_if_available"
outputs:
  - "redwood_enablement_plan"
  - "capability_gap_list"
  - "verification_worklist"
  - "routed_execution_steps"
  - "token_usage_record"
depends_on:
  - "shared.implementation-planning.fsm-set-optin.fsm-set-optin-features"
  - "shared.implementation-planning.fsm-set-optin.fsm-set-optin-offerings"
  - "core.fusion-api.apps-common.profile-options"
  - "common.security-console"
  - "core.fusion-api.ess-job-submitter"
  - "shared.extensibility.vblens-express-mode"
  - "shared.extensibility.sandbox-and-migration-guidance"
  - "shared.common.manual-tasks"
uses_core:
  - "core.project-mgmt.project-state-manager"
  - "core.project-mgmt.artifact-registry-manager"
  - "core.project-mgmt.artifact-version-manager"
token_usage_tracking:
  enabled: true
  granularity: "per_skill_run"
  artifact_type: "token_usage_record"
  default_location: "project/{project_id}/artifacts/shared/token-usage/current/token-usage-log.md"
  estimation_method: "chars/4 estimate unless exact tokenizer or API accounting is available"
  required_fields:
    - "activity_start_time"
    - "skill_id"
    - "task"
    - "trigger"
    - "artifacts_written"
    - "files_read"
    - "estimated_input_tokens"
    - "estimated_output_tokens"
    - "estimated_total_tokens"
    - "estimation_method"
    - "notes"
persists_project_state: true
state_updates:
  - "setup_task_sequence"
  - "design_decisions"
  - "reports"
  - "token_usage_records"
workspace_outputs:
  - artifact_type: "setup_task_sequence"
    default_location: "project/{project_id}/artifacts/shared/implementation-planning/redwood-feature-enablement/current/"
    versioning_policy: "major-new-version-minor-confirm-update"
  - artifact_type: "design_decision"
    default_location: "project/{project_id}/decisions/"
    versioning_policy: "append-only"
  - artifact_type: "skill_run"
    default_location: "project/{project_id}/state/runs/"
    versioning_policy: "append-only"
applicability:
  industries:
    - "All"
  countries:
    - "All"
  fusion_releases:
    - "Current Oracle Fusion Cloud release"
side_effects:
  - "Writes local plan artifacts, decisions and run records in the selected project workspace."
  - "Performs no Fusion call; live steps run only through the routed skills listed in depends_on."
required_privileges: []
---

# Redwood Feature Enablement

## Purpose

Turn a request such as "enable Redwood forecasting, Express Reports, activity
feeds, smart actions and VB Studio for our pillars" into a reviewed,
dependency-ordered enablement plan. The plan says, for each capability, which
mechanism enables it (opt-in feature, profile option, security, scheduled
process, configuration page, Application Composer, AI Agent Studio or VB Studio
extension), which FSCR skill executes that mechanism, what must be verified
first, and which requested capabilities have no documented enablement path.

This skill plans and routes. It does not opt in features, set profile values,
change roles, submit jobs or deploy extensions itself.

## When to use

- Planning Redwood adoption or Redwood feature uptake for CX, HCM, ERP or SCM.
- Answering "how do we turn on <Redwood capability>" inside an implementation
  project and recording the answer as a plan.
- Preparing the opt-in and profile-option worklist that the existing opt-in and
  profile-option skills will execute after a Fusion connection is available.

Do not use it for a single, already-identified opt-in feature with a known
name; route that directly to
`shared.implementation-planning.fsm-set-optin.fsm-set-optin-features`.

## Required references

Read before planning:

1. [Enablement mechanisms and routes](references/enablement-mechanisms.md):
   how each mechanism type maps to an FSCR execution skill and approval gate.
2. [Redwood feature catalog guide](references/redwood-feature-catalog.md):
   human-readable catalog by pillar and category, with verification status and
   sources.
3. [Source verification](references/source-verification.md): verification
   statuses, the release-currency rule and the worklist for unverified codes.

The machine-readable catalog is
[`assets/catalog/redwood-feature-catalog.json`](assets/catalog/redwood-feature-catalog.json).

## Workflow

1. **Resolve the project.** Use the active `project/{project_id}`. If none
   exists, first write the identified-task mapping for the intended scope, then
   initialize the project through
   `core.project-mgmt.project-workspace-initializer` with `--no-create-runbook`
   and offer to rename it:

   ```bash
   python3 shared/implementation-planning/redwood-feature-enablement/scripts/build_redwood_enablement_plan.py \
     --pillar Common --pillar CX --pillar HCM --pillar ERP --pillar SCM \
     --emit-task-mapping /path/outside/repo/redwood-task-mapping.json

   python3 core/project-mgmt/project-workspace-initializer/scripts/initialize_project_workspace.py \
     --project-name "Redwood Feature Enablement" --customer "<customer>" \
     --implementation-objective "Plan Oracle Fusion Redwood feature enablement" \
     --pillar CX --pillar HCM --pillar ERP --pillar SCM \
     --identified-task-mapping /path/outside/repo/redwood-task-mapping.json \
     --no-create-runbook
   ```

   The mapping lists the FSCR catalog setup tasks named by the selected
   entries. `--emit-task-mapping` refuses tracked repository folders and
   existing files (unless `--force`). Read existing project state and
   decisions before asking the user to restate scope.
2. **Confirm scope.** Pillars and offerings in scope, capability categories
   (`redwood_pages`, `forecasting`, `express_reports`, `activity_feed`,
   `smart_actions`, `vbs_extension`, `ai_agents`, `generative_ai`,
   `navigation_theme`), target release, and licensing assumptions such as VB
   Studio or EPM entitlement.
3. **Check release currency.** Determine the latest available Oracle Fusion
   release documentation for each pillar. If the catalog's `release_observed`
   is older, or the entry is not `verified`, add it to the verification
   worklist (see [source verification](references/source-verification.md)).
4. **Generate the plan.**

   ```bash
   python3 shared/implementation-planning/redwood-feature-enablement/scripts/build_redwood_enablement_plan.py \
     --project-id <project_id> \
     --pillar CX --pillar HCM --pillar ERP --pillar SCM \
     --category forecasting --category express_reports --category activity_feed \
     --category smart_actions --category vbs_extension \
     --target-release 26D
   ```

   Omit `--category` to plan every category for the selected pillars. Use
   `--entry <ID>` to add a specific catalog entry. Use `--dry-run` to preview
   counts. Declared dependencies (for example `CX-SALES-REDWOOD` before
   `CX-SALES-FORECASTING`, or `COM-AI-AGENT-STUDIO` before agent features) are
   added automatically.
5. **Review with the user.** Present the ordered phases, the capabilities with
   no mechanism found, the cautions (licensing, destructive reconfiguration,
   default-on releases, deprecations) and the verification worklist. Record
   accepted scope decisions under `project/{project_id}/decisions/`.
6. **Hand off execution.** When a Fusion connection exists and the user asks
   to execute, route each step to its `execution_route` skill. That skill owns
   authentication, current-value reads, dry-run or preview, explicit approval,
   execution and read-back. Do not batch several mutating steps under a single
   approval.
7. **Persist.** Register the plan through
   `core.project-mgmt.artifact-registry-manager`, record the run under
   `project/{project_id}/state/runs/`, and append the token-usage log.

## Execution boundary and approval gates

- This skill has no live external-operation step. It never authenticates,
  browses, calls REST or substitutes for a missing route.
- Every step whose mechanism can change Fusion is marked
  `requires_approval_before_execution: true`; approval belongs to the routed
  skill at its declared execution step, after it shows the exact environment,
  operation and payload.
- Every step is marked `requires_live_verification: true` unless its entry is
  `verified`. Before execution, confirm the code and value against the latest
  release documentation and read the effective value in the target pod.
- Mechanisms with no FSCR automation (Application Composer smart actions, AI
  Agent Studio templates, Appearance themes, Configure Activities Display,
  Configure Forecasting, Oracle Support requests) route to
  `shared.common.manual-tasks` as documented manual steps.
- Creating a profile option **definition** (for example
  `MSC_REDWOOD_ENABLE_FORECASTING_PROFILES` or `HCM_GENAI_IRC_ODA_ENABLED`) is a
  manual phase-4 step. `core.fusion-api.apps-common.profile-options` can only
  set values on definitions that already exist.
- A step is `status: blocked`, with `blockers`, when it cannot be handed to its
  route yet: a scheduled process whose `job_definition_id` is not confirmed, or
  a setting whose code is still a pattern such as `ORA_PER_<PAGE>_REDWOOD_ENABLED`.
  Resolve the blocker and update the catalog before execution; never guess a
  job path or code.
- Reconfiguring Sales forecasting recalculates metrics and deletes manual
  adjustments; treat it as destructive and require explicit approval.

## Failure handling

Classify failures with `governance/error-handling-guidelines.md`:

| Failure | Class | Behavior |
| --- | --- | --- |
| No scope, unknown category or entry ID, unsafe or uninitialized project | `input_validation` | Stop; report the missing input and valid values. |
| Catalog duplicate IDs, unknown dependency or mechanism, cycle | `catalog_or_metadata_mismatch` | Stop; fix the catalog before planning. |
| Existing current plan without `--force` | `approval_blocker` | Stop; confirm a minor update or version the plan. |
| Code not verified for the target release | `approval_blocker` for execution | Plan may proceed; execution waits for verification. |
| Step `blocked` (ESS job ID unconfirmed or pattern code) | `catalog_or_metadata_mismatch` for execution | Plan may proceed; resolve and update the catalog before execution. |
| `--emit-task-mapping` path not `.json`, inside tracked folders, or existing without `--force` | `input_validation` / `approval_blocker` | Stop; choose a safe new path or confirm overwrite. |
| Requested capability has no mechanism (`not_found`) | Gap, not a failure | List under gaps with the next research action. |

The script prints a JSON status object and exits non-zero on failure.
Diagnostics contain no credentials, tokens or environment-specific values.

## Outputs

- `project/{project_id}/artifacts/shared/implementation-planning/redwood-feature-enablement/current/redwood-enablement-plan.json`
  (`artifact_type: setup_task_sequence`)
- `.../current/redwood-enablement-plan.md` (reviewable rendering)
- Scope decisions under `project/{project_id}/decisions/`
- A run record and token-usage entry

See [the golden scenario](examples/golden-scenario-cx-sales-forecasting.md)
for a synthetic end-to-end example.

## Maintenance

Regenerate or edit `assets/catalog/redwood-feature-catalog.json` when Oracle
publishes a new release. Promote an entry to `verified` only after reading the
code on the latest release's docs.oracle.com page, and record that release in
`release_observed`. Keep pillar-specific setup logic in the pillar skills; this
catalog only records how a Redwood capability is switched on and who executes
the switch.
