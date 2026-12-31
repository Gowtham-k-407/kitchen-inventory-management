# Kitchen Inventory Management (KIM)

Multi-tenant SaaS inventory intelligence platform for food businesses—from single pushcarts and food stalls to independent restaurants and multi-branch restaurant chains.

## Repository Structure

```
kims/
├── .env.example                      # Single centralized environment template (copy to .env)
├── .github/workflows/ci.yml          # GitHub Actions CI
├── pyproject.toml                    # uv Python 3.12 workspace
├── render.yaml                       # Render native deployment blueprint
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
│   └── common-utilities/             # Root .env loader, JWKS verify, Authz, DB, Errors, Units
├── frontend/                         # React + Vite + Bootstrap 5 + Lucide + Recharts SPA (:5173)
├── scripts/                          # DB bootstrap, migrations, dev runner, E2E & unit tests
└── docs/                             # Architecture, API, Database, Security, Deployment
```

## Local Development Setup (Single Root `.env`, No Docker)

All 8 backend microservices, the API Gateway, and the Vite frontend read from **one root `.env` file** (`c:\Users\mmall\OneDrive\Desktop\kims\.env`).

1. **Create your root `.env`**:
   ```powershell
   Copy-Item .env.example .env
   ```
   Review database credentials (`POSTGRES_*` and `*_DATABASE_URL`) and `INTERNAL_SERVICE_SECRET`. Frontend only reads `VITE_*` variables from the root `.env`—backend secrets are never exposed to the browser.

2. **Install dependencies**:
   ```powershell
   uv sync --python 3.12 --all-packages
   npm --prefix frontend install
   ```

3. **Initialize PostgreSQL databases & run Alembic migrations**:
   ```powershell
   uv run --no-sync python scripts/bootstrap_dbs.py
   uv run --no-sync python scripts/migrate_all.py
   ```

4. **Bootstrap the initial `PLATFORM_ADMIN`** (optional for platform oversight):
   ```powershell
   uv run --no-sync python scripts/bootstrap_admin.py --email admin@kim-demo.com --name "Platform Admin"
   ```

5. **Start all backend services + API Gateway (one command)**:
   ```powershell
   uv run --no-sync python scripts/dev_start.py
   ```

6. **Start the Vite frontend** (in a second terminal):
   ```powershell
   npm --prefix frontend run dev
   ```

7. **(Optional) Seed clearly labelled demo data** (never runs automatically on startup):
   ```powershell
   uv run --no-sync python scripts/seed_demo.py
   ```

## Testing & Build Commands

```powershell
# Backend unit, RBAC, and tenant-isolation tests (PostgreSQL)
uv run --no-sync python scripts/test_all.py

# Live 9-process cross-service E2E verification
uv run --no-sync python scripts/e2e_verify.py

# Frontend component & integration tests
npm --prefix frontend test

# Frontend production build
npm --prefix frontend run build
```

## Documentation

- [System Architecture & Service Communication](docs/architecture/system-architecture.md)
- [Database Ownership & ER Diagrams](docs/database/ownership-and-schema.md)
- [RBAC & Authentication](docs/security/rbac-and-auth.md) and [Permission Matrix](docs/security/rbac-matrix.md)
- [API Contracts](docs/api/contracts.md)
- [Business Workflows](docs/workflows/business-workflows.md)
- [Deployment Guide (Render & AWS)](docs/deployment.md)
- [Implementation Log](docs/implementation-log.md)
