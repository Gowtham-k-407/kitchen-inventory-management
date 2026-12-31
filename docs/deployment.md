# Deployment & Operations Guide (Render & AWS, No Docker)

## 1. Local Development Setup (Windows / Linux / macOS)

1. **PostgreSQL 16**: Ensure PostgreSQL is running on `localhost:5432`.
2. **Environment**: Copy `.env.example` to `.env` and customize secrets (`INTERNAL_SERVICE_SECRET`, database credentials).
3. **Install Dependencies**:
   ```powershell
   uv sync --python 3.12 --all-packages
   npm --prefix frontend install
   ```
4. **Database Bootstrap & Migrations**:
   ```powershell
   uv run --no-sync python scripts/bootstrap_dbs.py
   uv run --no-sync python scripts/migrate_all.py
   ```
5. **Bootstrap First Platform Admin (Protected CLI)**:
   ```powershell
   uv run --no-sync python scripts/bootstrap_admin.py --email admin@yourcompany.com --name "Platform Admin"
   ```
6. **Optional Clearly-Labelled Demo Data**:
   ```powershell
   uv run --no-sync python scripts/seed_demo.py
   ```
7. **Run Services & Frontend**:
   ```powershell
   uv run --no-sync python scripts/dev_start.py
   npm --prefix frontend run dev
   ```

## 2. Render Deployment

Use the included `render.yaml` Blueprint (native Python runtimes + static Vite build, no Docker):
- Configure `JWT_PRIVATE_KEY_PEM` and `JWT_PUBLIC_KEY_PEM` as environment variables on `kim-identity-service`, and `JWKS_URL` / `IDENTITY_SERVICE_URL` on downstream services.
- Set a shared strong `INTERNAL_SERVICE_SECRET` across all services (or link via Render environment groups).
- On Render starter single-database plans, each service uses `DB_SCHEMA` (`identity`, `inventory`, `recipe`, `billing`, `forecasting`, `expiry_promo`, `vendor`, `procurement`) to maintain strict schema-level isolation.

## 3. AWS Deployment (EC2 / Elastic Beanstalk / App Runner + RDS PostgreSQL)

1. Provision an **Amazon RDS for PostgreSQL 16** instance and run `scripts/bootstrap_dbs.py` to create the 8 isolated service databases (`kim_identity` ... `kim_procurement`).
2. Store `JWT_PRIVATE_KEY_PEM`, `INTERNAL_SERVICE_SECRET`, and service DB URLs in **AWS Secrets Manager** / **SSM Parameter Store**.
3. Deploy each microservice as an independent native Python process (`uvicorn app.main:app`) behind an **Application Load Balancer** or `kim-gateway`, running `alembic upgrade head` in each service's release hook.
4. Build `frontend/dist` with `VITE_API_BASE_URL` pointing to the Gateway URL and host on **Amazon S3 + CloudFront**.
