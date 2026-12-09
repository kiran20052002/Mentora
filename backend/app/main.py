from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.ai import router as ai_router
from app.api.routes.academics import router as academics_router
from app.api.routes.attendance import router as attendance_router
from app.api.routes.batches import router as batches_router
from app.api.routes.contacts import router as contacts_router
from app.api.routes.health import router as health_router
from app.api.routes.fees import router as fees_router
from app.api.routes.leads import router as leads_router
from app.api.routes.organizations import router as organizations_router
from app.api.routes.students import router as students_router
from app.api.routes.trials import router as trials_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(organizations_router)
    app.include_router(contacts_router)
    app.include_router(leads_router)
    app.include_router(trials_router)
    app.include_router(students_router)
    app.include_router(batches_router)
    app.include_router(attendance_router)
    app.include_router(academics_router)
    app.include_router(fees_router)
    app.include_router(analytics_router)
    app.include_router(ai_router)

    return app


app = create_app()
