import logging
import os
from dotenv import load_dotenv

load_dotenv()

LOGGING_LEVEL = os.getenv("LOGGING_LEVEL", "info")


class Singleton(type):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]


class Logger(metaclass=Singleton):
    def __init__(self, log_dir="logs", filename="facemate.log"):
        # Ensure the logs directory exists
        os.makedirs(log_dir, exist_ok=True)
        log_file_path = os.path.join(log_dir, filename)

        self.logger = logging.getLogger()
        self.logger.setLevel(self._get_logging_level())
        formatter = logging.Formatter("%(asctime)s %(levelname)s:%(message)s")
        file_handler = logging.FileHandler(log_file_path)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

    def _get_logging_level(self):
        level = LOGGING_LEVEL.lower()
        if level == "debug":
            return logging.DEBUG
        elif level == "info":
            return logging.INFO
        elif level == "warning":
            return logging.WARNING
        elif level == "error":
            return logging.ERROR
        elif level == "critical":
            return logging.CRITICAL
        else:
            return logging.INFO  # default fallback if invalid level

    def get_logger(self):
        return self.logger
