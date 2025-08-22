from typing import Tuple, List
from fastapi import FastAPI, Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from app.models import SystemUserTokens
from app.config import SECRET_KEY, ALGORITHM
from app.core.logger import Logger
from app.repositories.server_api_key_repository import ServerApiKeyRepository
from app.constants.error_messages import ErrorMessages

logger = Logger().get_logger()

# exact paths that need NO auth at all (Swagger, health check, etc.)
UNAUTHENTICATED_PATHS: List[str] = ["/", "/docs", "/redoc", "/openapi.json", "/login"]

# paths that can be *prefix-matched* and still be unauthenticated
UNAUTHENTICATED_PREFIXES: List[str] = [
    "/docs",
    "/redoc",
    "/openapi.json",
]

# (method, path) tuples that **require JWT**
TOKEN_ONLY_ROUTES: List[Tuple[str, str]] = [
    ("POST", "/system-users"),
    ("POST", "/applications"),
    ("GET", "/applications"),
    ("POST", "/server-api-keys/generate"),
    ("POST", "/logout"),
    ("POST", "/reload-faiss"),
]


class APIKeyMiddleware(BaseHTTPMiddleware):
    """
    One middleware that accepts either:
        • Authorization: Bearer <JWT>
        • x-api-key: <server api key>
    """

    def __init__(self, app: FastAPI, db_session: Session):
        super().__init__(app)
        self.db_session = db_session
        self.server_repo = ServerApiKeyRepository()

    @staticmethod
    def _is_unauthenticated(request: Request) -> bool:
        """Paths that bypass ALL auth."""
        if request.url.path in UNAUTHENTICATED_PATHS:
            return True
        return any(request.url.path.startswith(pfx) for pfx in UNAUTHENTICATED_PREFIXES)

    @staticmethod
    def _is_token_only(request: Request) -> bool:
        """True if this (method, path) pair demands a JWT."""
        return (request.method, request.url.path) in TOKEN_ONLY_ROUTES

    def _validate_jwt(self, token: str) -> dict:
        """Decode, validate JWT and check if token is active in DB."""
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

            # Check if token exists and is active in DB
            token_record = (
                self.db_session.query(SystemUserTokens)
                .filter_by(token=token, status=1)
                .first()
            )
            if not token_record:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=ErrorMessages.Auth.TOKEN_NOT_FOUND,
                )

            return payload

        except JWTError as e:
            logger.error(f"JWT Decode Error: {e}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"{ErrorMessages.Auth.JWT_DECODE_ERROR}: {e}",
            )

    def _validate_api_key(self, api_key: str):
        """Return ServerApiKeys row or None."""
        return self.server_repo.validate_api_key(api_key, self.db_session)

    def _extract_application_id_from_path(self, request: Request):
        path = request.url.path
        if path.startswith("/applications") and len(path.split("/")) > 2:
            return int(path.split("/")[2])
        return None

    async def dispatch(self, request: Request, call_next):
        try:
            # public paths
            if self._is_unauthenticated(request):
                return await call_next(request)

            # extract credentials
            auth_header = request.headers.get("authorization", None)
            bearer_token = None
            if auth_header and auth_header.lower().startswith("bearer "):
                bearer_token = auth_header.split(" ", 1)[1].strip()

            api_key = request.headers.get("x-api-key", None)

            # JWT flow
            if bearer_token:
                jwt_payload = self._validate_jwt(bearer_token)
                request.state.jwt_payload = jwt_payload
                application_id = self._extract_application_id_from_path(request)
                if application_id:
                    request.state.application_id = application_id
                return await call_next(request)

            # API-key flow
            if api_key:
                # token-only route? -> reject api-key-only access
                if self._is_token_only(request):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=ErrorMessages.Auth.JWT_TOKEN_REQUIRED,
                    )

                key_row = self._validate_api_key(api_key)
                if not key_row:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=ErrorMessages.Auth.INVALID_API_KEY,
                    )
                # attach application_id in the request
                request.state.application_id = key_row.application_id
                return await call_next(request)

            # no credentials
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=ErrorMessages.Auth.MISSING_CREDS,
            )

        except HTTPException as http_exc:
            logger.warning(f"Auth failure: {http_exc.detail}")
            return JSONResponse(
                status_code=http_exc.status_code, content={"detail": http_exc.detail}
            )

        except Exception as exc:
            logger.error(f"Middleware crash: {exc}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"detail": "Internal server error"},
            )
