# KIM Implementation Log

## Phase Status

- [x] **Phase 0**: Repository inspection, architecture, data model, RBAC, and workflow plan approved.
- [x] **Phase 1**: Foundation, Identity & Dynamic RBAC (`identity-service`, `api-gateway`, `kim-contracts`, `kim-common`).
- [x] **Phase 2**: Inventory & Dish/Recipe Services (`inventory-service`, `recipe-service`).
- [x] **Phase 3**: Billing/POS Integration & Demand Forecasting (`billing-integration-service`, `forecasting-service`).
- [x] **Phase 4**: Expiry & Promotion Intelligence (`expiry-promotion-service`).
- [x] **Phase 5**: Vendor & Procurement Workflows (`vendor-service`, `procurement-service`).
- [x] **Phase 6**: React + Vite Frontend Application (`frontend/`).
- [x] **Phase 7**: End-to-End Validation, Security & Tenant Isolation Testing (`scripts/test_all.py`, `scripts/e2e_verify.py`).
- [x] **Phase 8**: CI/CD & Deployment Readiness (`.github/workflows/ci.yml`, `render.yaml`, `docs/deployment.md`).

## Architectural Decisions

1. **Python Package & Environment Management**: `uv` workspace pinned to Python 3.12 with per-service `pyproject.toml` files so every service remains independently deployable while sharing `kim-contracts` and `kim-common`.
2. **Database Ownership & Cloud Compatibility**: 8 independent PostgreSQL databases (`kim_identity`, `kim_inventory`, `kim_recipe`, `kim_billing`, `kim_forecasting`, `kim_expiry_promo`, `kim_vendor`, `kim_procurement`), plus optional `DB_SCHEMA` isolation in `kim_common.db` for single-database managed PostgreSQL tiers.
3. **Asymmetric Auth & Prompt RBAC**: Only `identity-service` holds RS256 private signing keys and exposes `/.well-known/jwks.json`. Downstream services validate JWT signatures via JWKS and enforce live scope/permission checks via `/internal/authorize`.
4. **No Fake Integrations or Fabricated Predictions**: Unconfigured external POS REST polling raises `EXTERNAL_POS_NOT_CONFIGURED`; purchase order submission defaults to `MANUAL_EXPORT`; forecasting gates ML behind data-sufficiency thresholds (`min_days_for_ml=21`) and omits MAPE on zero-demand holdouts; promotion recommendations flag incomplete economics when pricing or batch cost is absent.

## Migrations Applied (Alembic)

- `identity-service`: `0001_initial_identity`
- `inventory-service`: `0001_initial_inventory`
- `recipe-service`: `0001_initial_recipe`
- `billing-integration-service`: `0001_initial_billing`
- `forecasting-service`: `0001_initial_forecasting`
- `expiry-promotion-service`: `0001_initial_expiry_promo`
- `vendor-service`: `0001_initial_vendor`
- `procurement-service`: `0001_initial_procurement`

## Observed Test Results

- **Backend & Shared Pytest Suites (`uv run --no-sync python scripts/test_all.py`)**: **20 passed, 0 failed**
  - `shared/common-utilities`: 2 passed (`test_unit_conversions_and_dimensions`, `test_jwks_verifier_valid_expired_and_bad_sig`)
  - `gateway`: 2 passed (`test_resolve_upstream_routes`, `test_gateway_health_and_unknown_route`)
  - `services/identity-service`: 8 passed (auth, rate limiting, refresh rotation/reuse detection, JWKS/JWT, password reset, platform admin bootstrap, multi-tenant isolation, scope-aware RBAC & privilege escalation prevention)
  - `services/inventory-service`: 2 passed (FEFO consumption, expired exclusion, unit conversions, adjustments, thresholds, inter-location transfers, tenant isolation)
  - `services/recipe-service`: 1 passed (starter catalogue, recipe versioning, requirement calculation, tenant isolation)
  - `services/billing-integration-service`: 1 passed (CSV deduplication, manual entry, webhook verification, unconfigured REST error, tenant isolation)
  - `services/forecasting-service`: 1 passed (insufficient/limited/sufficient data gating, Scikit-learn model selection, zero-holdout MAPE omission, shortage replenishment, tenant isolation)
  - `services/expiry-promotion-service`: 1 passed (expired batch exclusion, bundle promo matching, economics presence/absence handling, manager approval workflow)
  - `services/vendor-service`: 1 passed (vendor CRUD, price history, comparison scoring, reliability tracking, tenant isolation)
  - `services/procurement-service`: 1 passed (requisitions, PO approval lifecycle, manual export, idempotent goods receipt)
- **Live Multi-Service E2E Verification (`uv run --no-sync python scripts/e2e_verify.py`)**: **Passed** across all 8 microservices + API Gateway running simultaneously against PostgreSQL.
- **Frontend Tests & Build (`npm --prefix frontend test` & `npm --prefix frontend run build`)**: **3 passed** (Vitest + React Testing Library) and production Vite bundle built cleanly (`dist/`).
