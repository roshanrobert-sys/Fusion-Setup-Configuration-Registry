# Redwood enablement mechanisms and execution routes

Oracle Fusion switches Redwood capabilities on through a small set of
mechanisms. A single capability often needs several of them in order (for
example: opt in, grant privileges, set a profile value, then run a scheduled
process). This reference maps each mechanism to the FSCR skill that executes
it and to the approval gate that applies.

The plan builder assigns every step a phase from this table, so prerequisites
run before the switches that depend on them.

| Phase | Mechanism (`type`) | What it is | FSCR execution route | Automation in FSCR | Approval |
| ---: | --- | --- | --- | --- | --- |
| 1 | `oracle_support` | Entitlement, promo code, microservice install or other request that only Oracle can fulfil | `shared.common.manual-tasks` | None; user files a service request | User action |
| 2 | `security` | Job roles, duty roles, privileges, data security policies, permission groups | `common.security-console` | Routed Security Console workflows | Routed skill's gate |
| 3 | `fsm_opt_in` | Functional Setup Manager opt-in feature or child feature (Change Feature Opt In / Edit Features) | `shared.implementation-planning.fsm-set-optin.fsm-set-optin-features` (or `...-offerings`, `...-functional-areas`) | Yes, with `--dry-run` | Explicit, before PATCH |
| 4 | `scheduled_process` with `phase: 4` | ESS job that must run before a profile value is switched (for example Create Summaries Using Generative AI before Next Generation skill suggestions) | `core.fusion-api.ess-job-submitter` | Yes, once `job_definition_id` is confirmed | Explicit, before submit; no automatic retry |
| 4 | `manual_ui` with `phase: 4` | Create a customer-defined profile option **definition** before its value is set (for example `MSC_REDWOOD_ENABLE_FORECASTING_PROFILES`, `HCM_GENAI_IRC_ODA_ENABLED`) | `shared.common.manual-tasks` | None: the profile-options skill sets values only; it cannot create definitions | User performs; record evidence |
| 5 | `profile_option` | Profile option value, usually at Site level (Manage Administrator Profile Values) | `core.fusion-api.apps-common.profile-options` | Yes; read, approve, write, read back | Explicit, before write |
| 6 | `manual_ui` / `sandbox` | Configuration pages (Configure Activities Display, Configure Forecasting, Configure Activity Centers), Application Composer smart actions, AI Agent Studio templates, Appearance themes | `shared.common.manual-tasks`; sandbox work follows `shared.extensibility.sandbox-and-migration-guidance` | None; documented manual steps | User performs; record evidence |
| 7 | `scheduled_process` (default) | ESS job that builds indexes, metrics or models from the configuration (Publish Feed Elements, Generate Sales Forecast Metrics, Prepare Smart Supplier Suggestions) | `core.fusion-api.ess-job-submitter` | Yes, once `job_definition_id` is confirmed | Explicit, before submit; no automatic retry |
| 8 | `vbs_extension` | Visual Builder Studio Express Mode page extensions and business rules | `shared.extensibility.vblens-express-mode` | Assess, build, validate; deploy only on explicit request | That skill's deploy gate |

A catalog mechanism can set an integer `phase` (1-8) to override its type's
default phase when Oracle documents a different order.

Every `scheduled_process` mechanism carries `job_definition_id` (the ESS job
package and name that `core.fusion-api.ess-job-submitter` needs). It is `null`
until confirmed from Oracle sources; the plan marks such steps
`status: blocked`. Steps whose `code` is a pattern (contains `<` or `>`) are
blocked the same way until the exact code is recorded.

## Rules that apply to every mechanism

1. **Read before write.** The routed skill reads the current value or state in
   the target pod first. Several Redwood options are delivered on by default in
   recent releases, so the planned change may already be in place.
2. **One approval per mutating step.** Approval for the plan is not approval
   to execute. Each routed skill asks for approval at its own declared
   execution step, showing environment, operation and payload.
3. **Verify the code first.** Catalog codes are not authoritative until
   verified against the latest release documentation (see
   [source verification](source-verification.md)). Do not "try" a code in the
   pod to find out whether it exists.
4. **Profile option changes appear at next sign-in.** Users must sign out and
   back in to see Redwood pages after a profile change.
5. **Opt-in safety.** Disabling a feature can be blocked by locked child
   features or shared auto-enabled parent offerings; the fsm-set-optin engine
   enforces these checks. Do not work around them.
6. **No substitution.** If a route is missing or disabled, record the gap and
   stop. Do not replace it with a browser session or a direct REST call.

## Mechanism notes by capability category

| Category | Typical mechanisms | Notes |
| --- | --- | --- |
| `redwood_pages` | `fsm_opt_in` (CX), `profile_option` (HCM, ERP, SCM) | HCM needs the master `ORA_HCM_VBCS_PWA_ENABLED` before page-level options work. CX Sales needs a parent and child opt-in feature. |
| `forecasting` | `security`, `profile_option`, `manual_ui`, `scheduled_process`, sometimes `oracle_support` | Sales forecasting uses a guided Configure Forecasting process; SCM needs a customer-created profile option; ERP Predictive Cash Forecasting needs EPM. |
| `express_reports` | `security` | Found for Redwood Sales only. Other pillars use OTBI / BI Publisher. |
| `activity_feed` | `manual_ui`, `profile_option`, `scheduled_process` | Sales activity stream needs Configure Activities Display and Publish Feed Elements; HCM Activity Centers are profile-driven. |
| `smart_actions` | `manual_ui` in a sandbox | Application Composer Smart Actions (CX). HCM's nearest equivalent is the Redwood Configure Actions page. |
| `vbs_extension` | `manual_ui`, `security`, `vbs_extension` | One-time VB Studio setup, `FND_ADMINISTER_SANDBOX_PRIV`, Express Mode only for HCM/SCM/Procurement. |
| `ai_agents` | `security`, `manual_ui` | Permission groups, pillar-specific admin duties, per-agent access grants; consumption may be metered. |
| `generative_ai` | `fsm_opt_in`, `profile_option`, `scheduled_process` | Several features moved from prompts to AI Agent Studio workflow agents in 26C. |
| `navigation_theme` | `manual_ui` in a sandbox | Home with Ask Oracle through an Appearance theme. |
