# Database Ownership and Multi-Tenant Schema Policy

## Ownership Boundaries
Each microservice owns its PostgreSQL database (or isolated schema via `DB_SCHEMA`):
- **Identity Service (`kim_identity`)**: `users`, `tenants`, `locations`, `tenant_memberships`, `location_memberships`, `permissions`, `roles`, `role_permissions`, `user_roles`, `refresh_tokens`, `invitations`, `password_reset_tokens`, `audit_logs`.
- **Inventory Service (`kim_inventory`)**: `ingredient_categories`, `ingredients`, `stock_batches`, `stock_movements`, `stock_thresholds`, `stock_transfers`, `stock_transfer_items`.
- **Recipe Service (`kim_recipe`)**: `cuisine_categories`, `dishes`, `recipes`, `recipe_ingredients`.
- **Billing Service (`kim_billing`)**: `pos_integrations`, `import_jobs`, `imported_sales`.
- **Forecasting Service (`kim_forecasting`)**: `forecast_runs`, `forecast_results`, `model_metrics`, `replenishment_recommendations`.
- **Expiry & Promotion Service (`kim_expiry_promo`)**: `expiry_alerts`, `promotion_recommendations`, `promotion_approvals`.
- **Vendor Service (`kim_vendor`)**: `vendors`, `vendor_ingredients`, `vendor_price_history`.
- **Procurement Service (`kim_procurement`)**: `purchase_requisitions`, `purchase_orders`, `purchase_order_items`, `delivery_records`.

## Cross-Service References
- Services never query or modify another service's database tables.
- Cross-service references store UUID identifiers and exchange data exclusively through authenticated REST contracts.
