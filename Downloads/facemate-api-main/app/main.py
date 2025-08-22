import asyncio
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from contextlib import asynccontextmanager
from sqlalchemy.exc import OperationalError, ProgrammingError
from app.auth_middleware import APIKeyMiddleware
from app.config import (
    MODELS,
    create_directories,
    initialise_model,
)
from app.core.scheduler import SchedulerService
from app.routes import router
from app.db.session import get_db
from app.dependencies import user_repository, faiss_manager
from app.core.logger import Logger
from app.config import FAISS_INIT_MAX_RETRIES, FAISS_INIT_DELAY, FAISS_RETRY_INTERVAL

logger = Logger().get_logger()


async def try_faiss_init(app):
    import app.globals as globals_module

    max_retries = FAISS_INIT_MAX_RETRIES
    delay = FAISS_INIT_DELAY
    retry_interval = FAISS_RETRY_INTERVAL
    logger.info("Starting FAISS initialization in background...")

    while True:  # Keep trying indefinitely
        for attempt in range(max_retries):
            try:
                logger.debug(f"FAISS init attempt {attempt+1}/{max_retries}")
                db = next(get_db())
                faiss_manager.load_faiss_index(session=db, user_repo=user_repository)
                globals_module.faiss_ready = True
                logger.info("FAISS index initialized successfully in background.")
                return  # Success - exit the function
            except (OperationalError, ProgrammingError) as e:
                logger.warning(
                    f"FAISS init attempt {attempt+1}/{max_retries} failed (DB not ready): {e}"
                )
                await asyncio.sleep(delay)
            except FileNotFoundError as e:
                logger.warning(
                    f"FAISS init attempt {attempt+1}/{max_retries} failed (FAISS file not found): {e}"
                )
                await asyncio.sleep(delay)
            except Exception as e:
                # Check if it's a database-related error that should be retried
                error_message = str(e).lower()
                is_db_error = any(
                    keyword in error_message
                    for keyword in [
                        "relation",
                        "table",
                        "does not exist",
                        "connection",
                        "database",
                        "psycopg2",
                        "sqlalchemy",
                        "operational",
                        "programming",
                    ]
                )

                if is_db_error:
                    logger.warning(
                        f"FAISS init attempt {attempt+1}/{max_retries} failed (DB error): {e}"
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        f"Fatal error during FAISS init attempt {attempt+1}/{max_retries}: {e}"
                    )
                    # Don't sleep on fatal errors for the last attempt
                    if attempt < max_retries - 1:
                        await asyncio.sleep(delay)

        # If we reach here, all attempts failed
        logger.error(
            f"FAISS index failed to initialize after {max_retries} attempts. "
            f"Will retry in {retry_interval} seconds..."
        )
        await asyncio.sleep(retry_interval)  # Wait before starting next retry cycle


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title="Face Recognition API",
        version="2.0.0",
        description="A simple face recognition API using FastAPI, FAISS, and SQLAlchemy.",
        routes=app.routes,
    )
    openapi_schema["components"]["securitySchemes"] = {
        "APIKeyHeader": {
            "type": "apiKey",
            "in": "header",
            "name": "x-api-key",
        },
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        },
    }

    for path in openapi_schema["paths"].values():
        for method in path.values():
            method["security"] = [
                {"APIKeyHeader": []},
                {"BearerAuth": []},
            ]

    app.openapi_schema = openapi_schema
    return app.openapi_schema


# Define the lifespan context
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up: running lifespan startup tasks...")

    # Create directories during startup
    create_directories()
    logger.info("Directories created successfully.")

    # Initialize model (downloads if not already)
    try:
        model, model_name = initialise_model()
        if model_name == MODELS.BUFFALO_L.value:
            app.state.model = model
            logger.info(f"Model {model_name} initialized successfully.")
        elif model_name == MODELS.FACE_RECOGNITION.value:
            # face_recognition doesn't need initialisation
            app.state.model = None
            logger.info(f"Model {model_name} selected (no init needed).")
    except Exception as e:
        logger.error(f"Error initializing model: {e}")
        raise

    # Initialize FAISS as background task
    asyncio.create_task(try_faiss_init(app))

    # Start Scheduler here
    scheduler_service = SchedulerService()
    scheduler_service.start()

    logger.info("Server is up and running.")
    yield  # Application is running

    # Save FAISS index and mappings on shutdown
    logger.info("Shutting down...")

    faiss_manager.save_faiss_index()
    scheduler_service.stop()

    logger.info("Server shutdown complete. Bye !!")


# Create the main FastAPI app instance
app = FastAPI(
    lifespan=lifespan,  # Attach the lifespan context manager
    openapi_tags=[
        {
            "name": "Authentication",
            "description": "Endpoints that require API key authentication",
        },
    ],
    swagger_ui_parameters={"persistAuthorization": True},  # Keeps API key in Swagger
)

# Use the custom OpenAPI schema
app.openapi = custom_openapi
logger.info("Custom OpenAPI schema set.")

# Define allowed origins
origins = ["*"]

# Add CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,  # List of allowed origins
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods (GET, POST, etc.)
    allow_headers=["*"],  # Allow all headers
)
logger.info("CORS middleware configured.")

# Get a database session instance
db_session = next(get_db())

# Register API Key Middleware
app.add_middleware(APIKeyMiddleware, db_session=db_session)
logger.info("API Key middleware registered.")

# Include the routers
app.include_router(router)
logger.info("Router included in FastAPI application.")

# Run the application if executed directly
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
