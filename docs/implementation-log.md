# KIM Implementation Log

## Phase Status

- [x] **Phase 0**: Repository inspection, architecture, data model, RBAC, and workflow plan approved.
- [ ] **Phase 1**: Foundation, Identity & Dynamic RBAC (code written; verifying PostgreSQL setup & running test suite).
- [ ] **Phase 2**: Inventory & Dish/Recipe Services.
- [ ] **Phase 3**: Billing/POS Integration & Demand Forecasting.
- [ ] **Phase 4**: Expiry & Promotion Intelligence.
- [ ] **Phase 5**: Vendor & Procurement Workflows.
- [ ] **Phase 6**: React + Vite Frontend Application.
- [ ] **Phase 7**: End-to-End Validation & Security Audit.
- [ ] **Phase 8**: CI/CD & Deployment Readiness.

## Architectural Decisions

1. **Python Package & Environment Management**: Using `uv` workspace pinned to Python 3.12+ with per-service `pyproject.toml` files so every service remains independently deployable while sharing `kim-contracts` and `kim-common` cleanly.
2. **Database Ownership & Cloud Compatibility**: Defaulting to 8 independent PostgreSQL databases (`kim_identity`, `kim_inventory`, `kim_recipe`, `kim_billing`, `kim_forecasting`, `kim_expiry_promo`, `kim_vendor`, `kim_procurement`), with optional `DB_SCHEMA` isolation built into `kim_common.db` for single-database managed PostgreSQL tiers (e.g. Render starter plans).
3. **Asymmetric Auth & Prompt RBAC**: Only `identity-service` holds RS256 private signing keys and exposes `/.well-known/jwks.json`. Downstream services validate JWT signatures via JWKS and enforce live scope/permission checks via `/internal/authorize` (keyed by `authz_version` incremented on role/membership/status mutations).
4. **Service-to-Service Auth**: Internal services authenticate via `POST /internal/service-tokens` to obtain short-lived RS256 service JWTs verified via the same JWKS public key mechanism.

## Migrations Applied

- `identity-service`: `0001_initial_identity` (users, tenants, locations, tenant_memberships, location_memberships, permissions, roles, role_permissions, user_roles, refresh_tokens, invitations, password_reset_tokens, audit_logs).
