# Kitchen Inventory Management (KIM)

Multi-tenant SaaS inventory intelligence platform for food businesses—from single pushcarts and food stalls to multi-branch restaurant chains and cloud kitchens.

## Architecture Overview

- **API Gateway** (`gateway/`): FastAPI reverse-proxy entry point (`:8000`) with CORS, IP rate limiting, and `X-Request-ID` propagation.
- **Microservices** (`services/`):
  1. `identity-service` (`:8001`): Authentication (Argon2id, RS256 JWKS, rotating refresh tokens), multi-tenancy, locations, dynamic scope-aware RBAC, and audit logging.
  2. `inventory-service` (`:8002`) — *Phase 2*
  3. `recipe-service` (`:8003`) — *Phase 2*
  4. `billing-integration-service` (`:8004`) — *Phase 3*
  5. `forecasting-service` (`:8005`) — *Phase 3*
  6. `expiry-promotion-service` (`:8006`) — *Phase 4*
  7. `vendor-service` (`:8007`) — *Phase 5*
  8. `procurement-service` (`:8008`) — *Phase 5*
- **Shared Packages** (`shared/`):
  - `kim-contracts`: Shared Pydantic v2 API contracts and enums.
  - `kim-common`: Shared DB utilities, JWKS verification, RBAC authz client, structured logging, error handling, and dimension-safe unit conversions.
- **Frontend** (`frontend/`) — *Phase 6*: React + Vite + Bootstrap 5 + Recharts.

## Local Setup (No Docker)

1. Ensure PostgreSQL is running locally (`localhost:5432`) and copy `.env.example` to `.env`.
2. Install Python workspace dependencies with `uv`:
   ```powershell
   uv sync --all-packages --extra dev
   ```
3. Bootstrap databases & run Alembic migrations:
   ```powershell
   uv run python scripts/bootstrap_dbs.py
   uv run python scripts/migrate_all.py
   ```
4. Bootstrap the initial platform administrator:
   ```powershell
   uv run python scripts/bootstrap_admin.py --email admin@kim.local --name "Platform Admin"
   ```
5. Start backend services:
   ```powershell
   uv run python scripts/dev_start.py
   ```
6. Run tests:
   ```powershell
   uv run python scripts/test_all.py
   ```
