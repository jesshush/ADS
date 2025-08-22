import enum
import os

from dotenv import load_dotenv
load_dotenv()

BASE_DIR = "files"
USER_FOLDER = os.path.join(BASE_DIR, "user_photos")
RESULTS_FOLDER = os.path.join(BASE_DIR, "results")
FAISS_FOLDER = "faiss"

# FAISS configs
FAISS_INIT_MAX_RETRIES = int(os.getenv("FAISS_INIT_MAX_RETRIES", "5"))
FAISS_INIT_DELAY = int(os.getenv("FAISS_INIT_DELAY", "3"))
FAISS_RETRY_INTERVAL = int(os.getenv("FAISS_RETRY_INTERVAL", "60"))

# CLEANUP configs
CLEANUP_CRON_PATTERN = os.getenv("CLEANUP_CRON_PATTERN", "0 0 0 * * *")
RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "7"))

# JWT config
SECRET_KEY = os.getenv("SECRET_KEY", "")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60))

# MODEL
MODEL_NAME = os.getenv("MODEL", "")


class MODELS(enum.Enum):
    FACE_RECOGNITION = "face_recognition"
    BUFFALO_L = "buffalo_l"


def get_model_dimensions():
    try:
        model_enum = MODELS(MODEL_NAME)
    except ValueError:
        raise ValueError(f"Unknown model name: {MODEL_NAME}")

    if model_enum == MODELS.BUFFALO_L:
        dimensions = 512
    elif model_enum == MODELS.FACE_RECOGNITION:
        dimensions = 128
    return dimensions


def create_directories():
    """Create required directories for the application."""
    os.makedirs(BASE_DIR, exist_ok=True)
    os.makedirs(USER_FOLDER, exist_ok=True)
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    os.makedirs(FAISS_FOLDER, exist_ok=True)


def initialise_model():
    """Initializes and returns the model."""
    if MODEL_NAME == "":
        raise ValueError("MODEL name is not set in the environment.")

    try:
        model_enum = MODELS(MODEL_NAME)
    except ValueError:
        raise ValueError(f"Unknown model name: {MODEL_NAME}")

    if model_enum == MODELS.BUFFALO_L:
        from insightface.app import FaceAnalysis

        model = FaceAnalysis(name="buffalo_l")
        model.prepare(ctx_id=-1, det_size=(640, 640))
        return model, MODEL_NAME

    if model_enum == MODELS.FACE_RECOGNITION:
        return None, MODEL_NAME  # No initialization needed

    raise ValueError(f"Unhandled model: {model_enum}")
