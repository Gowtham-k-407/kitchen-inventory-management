from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from kim_contracts.common import HealthResponse

from kim_common.db import check_db_health
from kim_common.errors import register_exception_handlers
from kim_common.logging import RequestContextMiddleware, configure_logging
from app.config import get_settings
from app.db import SessionLocal, engine
from app.deps import get_key_manager
from app.rbac_seed import seed_permissions_and_roles
from app.routes import auth, internal, rbac, tenants

settings = get_settings()
configure_logging(settings.service_name, settings.log_level)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_key_manager()
    with SessionLocal() as db:
        seed_permissions_and_roles(db)
    yield


app = FastAPI(
    title="KIM Identity & Authorization Service",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)

app.include_router(auth.router)
app.include_router(tenants.router)
app.include_router(rbac.router)
app.include_router(internal.router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    db_ok = check_db_health(engine)
    return HealthResponse(
        service=settings.service_name,
        status="ok" if db_ok else "degraded",
        database="ok" if db_ok else "unreachable",
    )
