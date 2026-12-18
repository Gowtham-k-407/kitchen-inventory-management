# KIM End-to-End Business Workflows

## 1. Business Onboarding & Staff Invitation
1. Business owner calls `POST /api/v1/auth/register-business` with business type (`SINGLE_RESTAURANT`, `CHAIN`, `CLOUD_KITCHEN`, `PUSHCART`, `FOOD_TRUCK`, `FOOD_STALL`).
2. `identity-service` atomically creates `User`, `Tenant`, primary `Location`, `TenantMembership`, `LocationMembership`, and `BUSINESS_OWNER` `UserRole`.
3. Multi-branch owners add additional `Location`s and invite `MANAGER` / `COOK` users scoped to specific locations.

## 2. Sales -> Forecast -> Procurement -> Goods Receipt (Phases 3–5)
1. Sales arrive via CSV/manual/webhook into `billing-integration-service` (deduplicated & normalized).
2. `forecasting-service` combines normalized sales, `recipe-service` ratios, and `inventory-service` usable stock to predict dish/ingredient demand and flag shortages.
3. `procurement-service` compares vendors via `vendor-service`, creates and approves POs, verifies delivery, and calls `inventory-service` idempotently to receive new stock batches.

## 3. Expiry Intelligence -> Promotion Recommendation (Phase 4)
1. `expiry-promotion-service` identifies non-expired batches approaching expiry in `inventory-service`.
2. Matches ingredients to popular dishes in `recipe-service` and `billing-integration-service`, evaluates promotion economics when pricing/cost data exists, and submits recommendations for authorized manager approval.
