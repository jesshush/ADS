from datetime import datetime, timedelta
import os
from app.config import CLEANUP_CRON_PATTERN, RESULTS_FOLDER, RETENTION_DAYS
from apscheduler.schedulers.background import BackgroundScheduler
from app.core.logger import Logger


logger = Logger().get_logger()


class SchedulerService:
    """Singleton scheduler service to run periodic jobs."""

    _instance = None
    _started = False  # Class-level flag to track if scheduler was started

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.__initialized = False
        return cls._instance

    def __init__(self):
        if self.__initialized:
            return
        self.__initialized = True
        self.scheduler = BackgroundScheduler()

    def _parse_cron_pattern(self, pattern: str):
        parts = pattern.strip().split()

        if len(parts) == 6:
            return {
                "second": parts[0],
                "minute": parts[1],
                "hour": parts[2],
                "day": parts[3],
                "month": parts[4],
                "day_of_week": parts[5],
            }
        elif len(parts) == 5:
            return {
                "minute": parts[0],
                "hour": parts[1],
                "day": parts[2],
                "month": parts[3],
                "day_of_week": parts[4],
            }
        else:
            raise ValueError("Invalid cron pattern. Expected 5 or 6 fields.")

    def start(self) -> None:
        """Start the scheduler if not already running."""
        if not self._started:
            try:
                # For cleanup of files
                cleanup_cron_pattern = CLEANUP_CRON_PATTERN
                cleanup_cron_agrs = self._parse_cron_pattern(cleanup_cron_pattern)

                self.scheduler.add_job(
                    self.cleanup_files,
                    trigger="cron",
                    **cleanup_cron_agrs,
                    name="cleanup_files",
                    misfire_grace_time=300,
                )

                self.scheduler.start()
                self._started = True
                logger.info(
                    f"Scheduler started with the jobs: Cleanup Job: {cleanup_cron_pattern}"
                )
            except Exception as e:
                logger.error(f"Failed to start scheduler: {str(e)}")
                raise
        else:
            logger.info("Scheduler already running - skipping start")

    def stop(self, wait: bool = True) -> None:
        """
        Stop the scheduler and all running jobs.

        Args:
            wait: If True, will wait for currently running jobs to complete
                  If False, will attempt to stop immediately
        """
        if self._started:
            try:
                self.scheduler.shutdown(wait=wait)
                self._started = False
                logger.info("Scheduler stopped successfully")
            except Exception as e:
                logger.error(f"Error stopping scheduler: {str(e)}")
                raise
        else:
            logger.info("Scheduler not running - skipping stop")

    def cleanup_files(self):
        """
        Deletes recognized images older than `retention_days`
        """
        logger.info(f"Cleanup Job is triggered at {str(datetime.today())} ...")

        # Set directory paths
        results_dir = RESULTS_FOLDER

        retention_days = RETENTION_DAYS
        cutoff_time = datetime.now() - timedelta(days=retention_days)

        def delete_old_files_from(dir_path):
            deleted = 0
            if not os.path.exists(dir_path):
                logger.warning(f"Directory does not exist: {dir_path}")
                return deleted
            for root, dirs, files in os.walk(dir_path, topdown=False):
                for file in files:
                    file_path = os.path.join(root, file)
                    try:
                        if (
                            datetime.fromtimestamp(os.path.getmtime(file_path))
                            < cutoff_time
                        ):
                            os.remove(file_path)
                            logger.debug(f"Deleted old file: {file_path}")
                            deleted += 1
                    except Exception as e:
                        logger.error(f"Failed to delete {file_path}: {e}")

                # Now try to delete the folder if empty
                for dir in dirs:
                    dir_path_to_check = os.path.join(root, dir)
                    try:
                        if not os.listdir(dir_path_to_check):  # If directory is empty
                            os.rmdir(dir_path_to_check)
                            logger.debug(f"Deleted empty folder: {dir_path_to_check}")
                    except Exception as e:
                        logger.error(
                            f"Failed to delete folder {dir_path_to_check}: {e}"
                        )
            return deleted

        count_images = delete_old_files_from(results_dir)

        logger.info(
            f"Cleanup complete: Deleted {count_images} from results directory "
            f"older than {retention_days} days."
        )
