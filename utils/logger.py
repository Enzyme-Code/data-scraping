import logging
import os
from logging.handlers import TimedRotatingFileHandler
from typing import Optional


def _default_export_file() -> bool:
    return os.getenv("LOG_TO_FILE", "true").strip().lower() in ("1", "true", "yes", "on")


def set_log(
    project_name: str,
    export_file: Optional[bool] = None,
    print_terminal: bool = True,
) -> logging.Logger:
    logger = logging.getLogger(project_name)
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        log_format = "%(asctime)s | %(levelname)-8s | %(name)-24s | %(message)s (%(filename)s:%(lineno)d)"
        formatter = logging.Formatter(log_format, datefmt="%Y-%m-%d %H:%M:%S")

        if print_terminal:
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

        should_export = _default_export_file() if export_file is None else export_file
        if should_export:
            log_dir = os.path.join(os.getcwd(), "logs", project_name)
            os.makedirs(log_dir, exist_ok=True)

            file_handler = TimedRotatingFileHandler(
                os.path.join(log_dir, "app.log"),
                when="midnight",
                interval=1,
                backupCount=14,
                encoding="utf-8",
            )
            file_handler.suffix = "%Y%m%d"
            file_handler.setLevel(logging.DEBUG)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

    return logger
