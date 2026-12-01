from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..observability import RequestObservabilityMiddleware
from ..settings import settings
from .body_limits import RequestBodyLimitMiddleware
from .rate_limits import limit_public_questions, limit_workspace_uploads
from .security_headers import add_security_headers


def configure_middleware(app) -> None:
    app.add_middleware(RequestObservabilityMiddleware)
    app.add_middleware(RequestBodyLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origin_list,
        # Next.js may choose 3002+ when older local dev servers hold 3000/3001.
        # Keep this convenience limited to loopback origins in development.
        allow_origin_regex=(
            r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
            if settings.environment == "development"
            else None
        ),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "X-Workspace-Token"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_host_list)
    for middleware in (add_security_headers, limit_public_questions, limit_workspace_uploads):
        app.middleware("http")(middleware)
