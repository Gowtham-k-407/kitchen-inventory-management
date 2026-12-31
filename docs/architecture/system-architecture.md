# KIM System Architecture

## Service Topology

| Service | Default Port | Database | Role |
| :--- | :--- | :--- | :--- |
| `api-gateway` | `8000` | — | Reverse proxy, CORS, rate limit, `X-Request-ID` propagation |
| `identity-service` | `8001` | `kim_identity` | Auth, JWKS, tenants, locations, dynamic RBAC, audit logs |
| `inventory-service` | `8002` | `kim_inventory` | Ingredients, batches, FEFO, movements, thresholds, transfers |
| `recipe-service` | `8003` | `kim_recipe` | Dish catalogue, cuisines, versioned recipes, ingredient math |
| `billing-integration-service` | `8004` | `kim_billing` | POS adapters, CSV/manual/webhook sales ingestion & normalization |
| `forecasting-service` | `8005` | `kim_forecasting` | Statistical & ML demand forecasting, shortage & replenishment |
| `expiry-promotion-service` | `8006` | `kim_expiry_promo` | Expiry alerts, dish matching, promo economics & manager approvals |
| `vendor-service` | `8007` | `kim_vendor` | Vendors, pricing history, MOQ, reliability comparison |
| `procurement-service` | `8008` | `kim_procurement` | Requisitions, purchase orders, approvals, delivery & goods receipt |

## Microservices Communication Diagram

```mermaid
flowchart LR
    SPA["React + Vite Frontend"] --> GW["API Gateway :8000"]
    GW --> ID["Identity :8001"]
    GW --> INV["Inventory :8002"]
    GW --> REC["Recipe :8003"]
    GW --> BIL["Billing :8004"]
    GW --> FCT["Forecasting :8005"]
    GW --> EXP["Expiry & Promo :8006"]
    GW --> VND["Vendor :8007"]
    GW --> PRC["Procurement :8008"]

    FCT -- "GET /internal/sales" --> BIL
    FCT -- "GET /internal/dishes" --> REC
    FCT -- "GET /internal/stock-summary" --> INV

    EXP -- "GET /internal/batches" --> INV
    EXP -- "GET /internal/dishes" --> REC
    EXP -- "GET /internal/sales" --> BIL

    PRC -- "GET /internal/replenishments" --> FCT
    PRC -- "GET /internal/compare" --> VND
    PRC -- "POST /internal/batches/receive (Idempotency-Key)" --> INV
    PRC -- "POST /internal/reliability" --> VND
```

## Security Boundaries
1. The API Gateway is a routing & rate-limiting entry point, **not** the sole security boundary.
2. Every microservice independently verifies RS256 user/service JWTs via `identity-service` JWKS public keys.
3. Every protected endpoint verifies tenant membership, location scope, and current permission via `identity-service` `/internal/authorize`.
