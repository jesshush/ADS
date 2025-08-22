from fastapi import APIRouter
from app.response_models import HealthCheckResponse

router = APIRouter(tags=["Health Check"])


@router.get(
    "/",
    response_model=HealthCheckResponse,
    summary="Health Check API",
    description="Checks if the server is running properly.",
    responses={200: {"description": "Server is running"}},
)
async def health_check():
    """
    Perform a health check to verify server status.
    """
    return {"status": "Server is running"}
