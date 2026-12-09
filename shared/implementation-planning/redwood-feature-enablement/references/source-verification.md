# Source verification and release currency

## Why this matters

Redwood enablement changes every quarter: pages move from opt-in to
default-on, classic pages are deprecated, prompts become AI agents and profile
options are renamed. A code that was correct two releases ago can be wrong or
redundant today. This skill therefore tracks, for every catalog entry, how its
facts were sourced and which release they came from.

## Verification statuses

| Status | Meaning | Allowed use |
| --- | --- | --- |
| `verified` | Read on a docs.oracle.com page for the latest available release of that product | Plan and execute (after the routed skill's own checks) |
| `search_reported` | Stated in a search excerpt of an official Oracle page, not read in full | Plan; verify before execution |
| `inferred` | Extrapolated from another pillar or release | Plan as a hypothesis; verify before execution |
| `community_unverified` | Customer Connect, blog or third-party source only | Mention as a risk; never execute from it |
| `not_found` | No enablement mechanism found | Report as a gap with a research action |

Catalog version 0.2.0 contains no `verified` entries. It was authored on
2026-12-09 from search results quoting Oracle pages because docs.oracle.com
could not be reached from the authoring environment.

## Release-currency rule

The repository instructions require using the latest available Fusion release
documentation for every Oracle lookup. When verifying an entry:

1. Identify the latest published release for that product family (for example
   the readiness index for Sales, HCM, ERP or SCM). At authoring time, 26D was
   the latest generally available release and 27A readiness content had
   started to appear for ERP.
2. Read the enablement topic in that release. If it only exists in an older
   release, record the older release and the gap explicitly.
3. Update the entry: `verification_status: verified`, `release_observed`, the
   exact source URL, and any changed default, code or deprecation.
4. Re-run the plan builder for affected projects. Treat a changed code or
   mechanism as a major plan change (new version).

## Verification worklist (catalog 0.2.0)

Prioritise the items that would change a live setting:

| Priority | Entries | What to confirm |
| --- | --- | --- |
| 1 | `CX-SALES-REDWOOD`, `CX-SERVICE-REDWOOD` | Opt-in feature names; whether Classic Sales/Service deprecation (26D) and removal (27B) is confirmed by Oracle |
| 1 | `HCM-REDWOOD-PAGES` | Current page-level codes and default-on list (MOS Doc ID 2922407.1, 26D/27A notes) |
| 1 | `SCM-REDWOOD-PAGES`, `ERP-REDWOOD-PAGES` | Current page-level codes (MOS Doc ID 3037517.1 for SCM; ERP Redwood adoption table) |
| 2 | `CX-SALES-FORECASTING` | Exact privilege codes; whether the guided process changed in 26D |
| 2 | `SCM-DEMAND-FORECASTING` | Whether `MSC_REDWOOD_ENABLE_FORECASTING_PROFILES` still has to be created by the customer |
| 2 | `ERP-PREDICTIVE-CASH-FORECASTING` | Opt-in name and EPM prerequisites in 26D/27A |
| 2 | `CX-SALES-ACTIVITY-STREAM` | Natural-language filtering after Digital Assistant deprecation |
| 3 | `COM-AI-AGENT-STUDIO`, pillar `*-AI-AGENTS` | Admin and runtime duty codes; `ORA_FAI_MANAGE_ALL_AI_AGENTS` |
| 3 | `COM-VBS-EXTENSION` | Named VB Studio job roles; current one-time setup task name |
| 3 | `*-EXPRESS-REPORTS`, `*-ACTIVITY-FEED`, `*-FORECASTING` with `not_found` | Whether 26D/27A introduced the capability for that pillar |

## Execution blockers to resolve (catalog 0.2.0)

These steps are `status: blocked` in every plan until the catalog is updated.

| Entry | Blocker | How to resolve |
| --- | --- | --- |
| `CX-SALES-FORECASTING` | ESS job ID for Generate Sales Forecast Metrics | Confirm the job package and name, set `job_definition_id` |
| `CX-SALES-ACTIVITY-STREAM` | ESS job ID for Publish Feed Elements | Same |
| `HCM-GENAI` | ESS job ID for Create Summaries Using Generative AI | Same |
| `SCM-GENAI-SUPPLIER-SUGGESTIONS` | ESS job ID for Prepare Smart Supplier Suggestions | Same |
| `ERP-PROJECTS-REDWOOD` | Job names and IDs for the Redwood project page processes | Identify the jobs, then set `job_definition_id` |
| `HCM-REDWOOD-PAGES` | `ORA_PER_<PAGE>_REDWOOD_ENABLED` is a pattern | Replace with one mechanism per page from MOS Doc ID 2922407.1 |
| `COM-REDWOOD-PAGE-PROFILES` | `ORA_<PRODUCT>_<PAGE>_REDWOOD_ENABLED` is a pattern | Use the pillar entries' exact codes; keep this entry as guidance |

An administrator can also confirm a job's package and name from the Scheduled
Processes work area in the target pod. Record the confirmed value in the
catalog rather than in a project plan.

## Sources that should be checked first

- Oracle readiness indexes per product family (What's New and feature
  summaries, which show Opt In / Setup Required / Enabled by default).
- Redwood adoption tables: `readiness/redwood-adoption/raoac/rw-common.html`,
  `rw-erp.html` and the equivalents for other families.
- Opt-in expiration: `readiness/common/opt-in-features/optinfuture.html`.
- HCM Redwood profile list: MOS Doc ID 2922407.1.
- SCM Redwood profile list: MOS Doc ID 3037517.1.
- The target pod's effective profile values and opt-in state, read through the
  routed skills once a connection is approved.
