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

## Security Boundaries
1. The API Gateway is a routing & rate-limiting entry point, **not** the sole security boundary.
2. Every microservice independently verifies RS256 user/service JWTs via `identity-service` JWKS public keys.
3. Every protected endpoint verifies tenant membership, location scope, and current permission via `identity-service` `/internal/authorize`.
