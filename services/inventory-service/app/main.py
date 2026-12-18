from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from kim_contracts.common import HealthResponse

from kim_common.db import check_db_health
from kim_common.errors import register_exception_handlers
from kim_common.logging import RequestContextMiddleware, configure_logging
from app.config import get_settings
from app.db import engine
from app.routes import internal, inventory, transfers

settings = get_settings()
configure_logging(settings.service_name, settings.log_level)

app = FastAPI(title="KIM Inventory Management Service", version="0.1.0")
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)

app.include_router(inventory.router)
app.include_router(transfers.router)
app.include_router(internal.router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    db_ok = check_db_health(engine)
    return HealthResponse(
        service=settings.service_name,
        status="ok" if db_ok else "degraded",
        database="ok" if db_ok else "unreachable",
    )
