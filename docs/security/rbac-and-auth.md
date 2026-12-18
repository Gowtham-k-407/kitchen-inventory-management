# RBAC and Authentication Architecture

## Password & Token Security
- **Password Hashing**: Argon2id (`argon2-cffi`, `time_cost=3`, `memory_cost=65536`, `parallelism=4`).
- **JWT Access Tokens**: RS256 asymmetric signing; short-lived (15 minutes default). Claims: `sub`, `email`, `iss`, `aud`, `iat`, `exp`, `jti`, `token_type`, `ver` (`authz_version`), optional `tenant_id`.
- **Refresh Tokens**: Cryptographically random opaque tokens stored only as SHA-256 hashes in `refresh_tokens`. Every refresh rotates the token within a `family_id`; replaying a rotated token revokes the entire token family immediately.
- **Public Key Verification**: `GET /api/v1/auth/.well-known/jwks.json` publishes the RSA public key; private keys never leave `identity-service`.

## Scope-Aware RBAC
- **Scopes**: `PLATFORM`, `TENANT`, `LOCATION`.
- **System Roles**:
  - `PLATFORM_ADMIN` (`PLATFORM`): Tenant/user platform oversight; bootstrapped strictly via `scripts/bootstrap_admin.py`.
  - `BUSINESS_OWNER` (`TENANT`): Full business permissions across all locations of owned tenant.
  - `BUSINESS_ADMIN` (`TENANT`): Business administration excluding `tenant.update` and platform permissions.
  - `MANAGER` (`LOCATION`): Assigned-branch operations, approvals, vendors, procurement, expiry/promotions.
  - `COOK` (`LOCATION`): Assigned-branch ingredient availability, recipes, FEFO consumption, replenishment requests, expiry warnings.
- **Privilege Escalation Prevention**:
  - Custom roles cannot include `PLATFORM` permissions or cross-scope permissions.
  - Users cannot assign roles containing permissions they do not personally hold.
  - Location-scoped access requires both an active `location_membership` and a matching `user_role` for that `location_id`.
