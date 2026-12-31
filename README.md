# Kitchen Inventory Management (KIM)

Multi-tenant SaaS inventory intelligence platform for food businesses—from single pushcarts and food stalls to independent restaurants and multi-branch restaurant chains.

## Repository Structure

```
kims/
├── .github/workflows/ci.yml
├── .env.example
├── pyproject.toml
├── render.yaml
├── gateway/                          # FastAPI API Gateway (:8000)
├── services/
│   ├── identity-service/             # Auth, Tenants, Locations, Dynamic RBAC (:8001)
│   ├── inventory-service/            # Ingredients, Batches, FEFO, Movements, Transfers (:8002)
│   ├── recipe-service/               # Dish Catalogue, Versioned Recipes, Math (:8003)
│   ├── billing-integration-service/  # POS Adapters, CSV/Manual/Webhook Sales (:8004)
│   ├── forecasting-service/          # Baselines + Scikit-learn Forecasting (:8005)
│   ├── expiry-promotion-service/     # Expiry Alerts & Manager-Approved Promos (:8006)
│   ├── vendor-service/               # Vendors, Pricing History, Comparison (:8007)
│   └── procurement-service/          # Requisitions, POs, Goods Receipt (:8008)
├── shared/
│   ├── api-contracts/                # Shared Pydantic v2 DTOs & Enums
│   └── common-utilities/             # JWKS verify, Authz client, DB, Errors, Units, HTTP
├── frontend/                         # React + Vite + Bootstrap 5 + Recharts SPA (:5173)
├── scripts/                          # DB bootstrap, migrations, dev runner, E2E & unit tests
└── docs/                             # Architecture, API, Database, Security, Deployment
```

## Quick Start (Local, No Docker)

1. Ensure PostgreSQL 16+ is running on `localhost:5432` and copy `.env.example` to `.env`.
2. Install dependencies:
   ```powershell
   uv sync --python 3.12 --all-packages
   npm --prefix frontend install
   ```
3. Bootstrap databases & run all Alembic migrations:
   ```powershell
   uv run --no-sync python scripts/bootstrap_dbs.py
   uv run --no-sync python scripts/migrate_all.py
   ```
4. Bootstrap the first `PLATFORM_ADMIN`:
   ```powershell
   uv run --no-sync python scripts/bootstrap_admin.py --email admin@kim-demo.com --name "Platform Admin"
   ```
5. Start all 8 services + Gateway, and start the frontend:
   ```powershell
   uv run --no-sync python scripts/dev_start.py
   npm --prefix frontend run dev
   ```
6. Run tests:
   ```powershell
   uv run --no-sync python scripts/test_all.py
   uv run --no-sync python scripts/e2e_verify.py
   npm --prefix frontend test
   ```

## Documentation

- [System Architecture & Service Communication](docs/architecture/system-architecture.md)
- [Database Ownership & ER Diagrams](docs/database/ownership-and-schema.md)
- [RBAC & Authentication](docs/security/rbac-and-auth.md) and [Permission Matrix](docs/security/rbac-matrix.md)
- [API Contracts](docs/api/contracts.md)
- [Business Workflows](docs/workflows/business-workflows.md)
- [Deployment Guide (Render & AWS)](docs/deployment.md)
- [Implementation Log](docs/implementation-log.md)

## Known Limitations

- **External POS & Vendor APIs**: Third-party POS REST polling and direct vendor EDI/API ordering are intentionally left as explicit manual/CSV/webhook workflows (`MANUAL_EXPORT` / `EXTERNAL_POS_NOT_CONFIGURED`) until real vendor/POS credentials and contracts are configured.
- **Email & Notification Delivery**: Password-reset tokens and team invitations are persisted securely as SHA-256 hashes; in `development` mode tokens are returned for local testing, while production requires wiring an SMTP/email provider.
- **Single-Host Rate Limiting**: Login and gateway rate limiters use in-memory sliding windows (sufficient for single-instance deployment without Redis; multi-replica production deployments should move rate-limit counters to PostgreSQL or a shared store).
- **Local Currency & Tax**: Dish prices and vendor quotes are currency-agnostic decimals; multi-currency conversion and tax rules are not modeled in v1.

## Future Enhancement Roadmap

- Live SMTP/SMS notification adapters for invitations, password resets, low-stock alerts, and expiry alerts.
- Provider-specific POS adapters (Square, Toast, Petpooja, Clover) implementing `BasePOSAdapter`.
- Recipe cost roll-up from weighted-average batch costs across all recipe ingredients.
- Automated scheduled background forecast & expiry scans (cron/worker) with configurable alert thresholds.
- Multi-currency & tax-line support on purchase orders and invoices.
