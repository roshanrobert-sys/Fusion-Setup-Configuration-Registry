# Golden scenario: plan Redwood Sales forecasting

Synthetic example. No customer, tenant or environment values.

## Request

"We are moving to Redwood Sales on 26D and want Redwood forecasting. Plan what
has to be switched on before we connect to the environment."

## Inputs

| Input | Value |
| --- | --- |
| `project_id` | `example-redwood-project` (initialized, `--no-create-runbook`) |
| `pillar_scope` | CX |
| `capability_categories` | `forecasting` |
| `target_fusion_release` | 26D |
| `current_environment_state_if_available` | Not available (no connection yet) |

## Command

```bash
python3 shared/implementation-planning/redwood-feature-enablement/scripts/build_redwood_enablement_plan.py \
  --project-id example-redwood-project \
  --pillar CX \
  --category forecasting \
  --target-release 26D
```

## Expected selection

`CX-SALES-FORECASTING` is selected by pillar and category. Its declared
dependency `CX-SALES-REDWOOD` is added automatically. No Common entries are
added because neither entry depends on one.

## Expected ordered steps

| # | Phase | Entry | Mechanism | Setting | Route | Approval |
| ---: | ---: | --- | --- | --- | --- | --- |
| 1 | 1 | CX-SALES-REDWOOD | `oracle_support` | Latest Sales microservices installed | `shared.common.manual-tasks` | n/a |
| 2 | 2 | CX-SALES-FORECASTING | `security` | `ZSF_SETUP_DIGITAL_SALES_FORECAST_PRIV` | `common.security-console` | required |
| 3 | 2 | CX-SALES-FORECASTING | `security` | `ZSF_MANAGE_DIGITAL_SALES_FORECAST_QUOTAS` | `common.security-console` | required |
| 4 | 3 | CX-SALES-REDWOOD | `fsm_opt_in` | Digital Sales Next Gen UI + Sales in the Redwood UX | `shared.implementation-planning.fsm-set-optin.fsm-set-optin-features` | required |
| 5 | 5 | CX-SALES-REDWOOD | `profile_option` | `ORA_ZCA_CX_REDWOOD_NAVIGATION` / Site / Y | `core.fusion-api.apps-common.profile-options` | required |
| 6 | 5 | CX-SALES-FORECASTING | `profile_option` | `ZCA_COMMON_CORPORATE_CURRENCY` / Site | `core.fusion-api.apps-common.profile-options` | required |
| 7 | 6 | CX-SALES-FORECASTING | `manual_ui` | Configure Forecasting guided process | `shared.common.manual-tasks` | required |
| 8 | 7 | CX-SALES-FORECASTING | `scheduled_process` | Generate Sales Forecast Metrics | `core.fusion-api.ess-job-submitter` | required |

Every step has `requires_live_verification: true` because both entries are
`search_reported`. Step 8 has `status: blocked` because the catalog has no
confirmed ESS `job_definition_id` for Generate Sales Forecast Metrics; the plan
lists it under **Blocked steps**.

## Expected review points

- Reconfiguring forecasting later recalculates all metrics and deletes manual
  adjustments: record the forecast type decision under `decisions/` before
  step 7.
- The opt-in may already be enabled for new customers: the opt-in skill reads
  current state and reports no change if so.
- Classic Sales deprecation timing is community-reported; do not commit dates
  to the customer until verified.

## Expected outputs

- `project/example-redwood-project/artifacts/shared/implementation-planning/redwood-feature-enablement/current/redwood-enablement-plan.json`
- `.../current/redwood-enablement-plan.md`
- Exit status 0 and a JSON status object with `"steps": 8`, `"blocked_steps": 1`, `"capabilities": 2`, `"gaps": 0`.

## Initializing the example project

```bash
python3 shared/implementation-planning/redwood-feature-enablement/scripts/build_redwood_enablement_plan.py \
  --pillar CX --category forecasting \
  --emit-task-mapping /tmp/example-redwood-task-mapping.json
```

Expected: exit 0, `"task_mapping_rows": 4` (Sales Foundation Manage
Administrator Profile Values and the three Sales Forecasting tasks). Pass the
file to the workspace initializer's `--identified-task-mapping`.

## Negative checks

| Input | Expected result |
| --- | --- |
| No `--pillar`, `--category` or `--entry` | Exit 2, `input_validation`, "No scope selected." |
| `--category bogus` | Exit 2, `input_validation`, lists valid categories |
| `--project-id ../x` or `_template` | Exit 2, `input_validation`, unsafe or reserved ID |
| Rerun with an existing current plan and no `--force` | Exit 2, `approval_blocker`, asks for confirmation or versioning |
| No `--project-id` and no `--emit-task-mapping` | Exit 2 (argument error) |
| `--emit-task-mapping shared/x.json` or `project/_template/x.json` | Exit 2, `input_validation`, tracked folder refused |
| `--emit-task-mapping` to an existing file without `--force` | Exit 2, `approval_blocker` |
