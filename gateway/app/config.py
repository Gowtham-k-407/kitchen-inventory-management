from functools import lru_cache
from kim_common.config import BaseServiceSettings


class GatewaySettings(BaseServiceSettings):
    service_name: str = "api-gateway"
    inventory_service_url: str = "http://127.0.0.1:8002"
    recipe_service_url: str = "http://127.0.0.1:8003"
    billing_service_url: str = "http://127.0.0.1:8004"
    forecasting_service_url: str = "http://127.0.0.1:8005"
    expiry_service_url: str = "http://127.0.0.1:8006"
    vendor_service_url: str = "http://127.0.0.1:8007"
    procurement_service_url: str = "http://127.0.0.1:8008"
    rate_limit_requests_per_minute: int = 300


@lru_cache
def get_settings() -> GatewaySettings:
    return GatewaySettings()
