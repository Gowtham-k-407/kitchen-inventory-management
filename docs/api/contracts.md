# KIM API Contracts & Gateway Routing

## Gateway Route Mapping

| Path Prefix | Target Service |
| :--- | :--- |
| `/api/v1/auth`, `/api/v1/tenants`, `/api/v1/permissions`, `/api/v1/invitations`, `/api/v1/platform` | `identity-service` |
| `/api/v1/ingredients`, `/api/v1/inventory`, `/api/v1/stock`, `/api/v1/transfers` | `inventory-service` |
| `/api/v1/dishes`, `/api/v1/recipes`, `/api/v1/cuisines` | `recipe-service` |
| `/api/v1/pos`, `/api/v1/sales`, `/api/v1/billing` | `billing-integration-service` |
| `/api/v1/forecasts` | `forecasting-service` |
| `/api/v1/expiry`, `/api/v1/promotions` | `expiry-promotion-service` |
| `/api/v1/vendors` | `vendor-service` |
| `/api/v1/procurement`, `/api/v1/purchase-orders`, `/api/v1/requisitions` | `procurement-service` |

## Standard Context Headers
- `Authorization: Bearer <access_jwt>` — User RS256 access token.
- `X-Tenant-ID: <uuid>` — Target business tenant context (validated against active membership).
- `X-Location-ID: <uuid>` — Target branch/location context (validated against membership & scope).
- `X-Request-ID: <uuid>` — Correlation ID propagated across gateway and downstream services.
- `Idempotency-Key: <string>` — Used on retryable cross-service mutations (e.g., PO goods receipt, POS import).

## Standard Error Response
```json
{
  "code": "FORBIDDEN",
  "message": "Missing permission 'inventory.adjust' for requested scope",
  "details": null,
  "request_id": "...",
  "timestamp": "2026-12-18T00:00:00Z"
}
```
