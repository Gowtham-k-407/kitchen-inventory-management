# RBAC Permission Matrix

| Permission | Scope(s) | PLATFORM_ADMIN | BUSINESS_OWNER | BUSINESS_ADMIN | MANAGER | COOK |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `platform.tenants.read` / `manage` | PLATFORM | Yes | — | — | — | — |
| `platform.users.manage` / `audit.read` | PLATFORM | Yes | — | — | — | — |
| `tenant.read` | TENANT, LOCATION | — | Yes | Yes | Yes | Yes |
| `tenant.update` | TENANT | — | Yes | — | — | — |
| `location.read` | TENANT, LOCATION | — | Yes | Yes | Yes | Yes |
| `location.manage` | TENANT | — | Yes | Yes | — | — |
| `users.read` / `roles.read` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
| `users.manage` / `roles.manage` / `audit.read` | TENANT | — | Yes | Yes | — | — |
| `inventory.read` | TENANT, LOCATION | — | Yes | Yes | Yes | Yes |
| `inventory.consume` / `restock_request` | TENANT, LOCATION | — | Yes | Yes | Yes | Yes |
| `inventory.create` / `update` / `adjust` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
| `inventory.transfer.request` / `approve` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
| `recipe.read` | TENANT, LOCATION | — | Yes | Yes | Yes | Yes |
| `recipe.create` / `update` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
| `billing.read` / `import` / `manage` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
| `forecast.read` / `run` / `analytics.read` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
| `expiry.read` | TENANT, LOCATION | — | Yes | Yes | Yes | Yes |
| `promotion.read` / `recommend` / `recommendation.approve` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
| `vendor.read` / `create` / `update` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
| `procurement.read` / `create` / `approve` / `receive` | TENANT, LOCATION | — | Yes | Yes | Yes | — |
