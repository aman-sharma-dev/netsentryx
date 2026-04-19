import logging
import json
from typing import Any, Optional
from src.core.time_utils import get_now

def safe_json(data: Any):
    try:
        return json.dumps(data)
    except Exception:
        return str(data)

class DBHandler(logging.Handler):
    def __init__(self, db_manager):
        super().__init__()
        self.db_manager = db_manager

    def emit(self, record):
        try:
            log_entry = {
                "timestamp": get_now(),
                "level": record.levelname,
                "module": record.name,
                "message": record.getMessage(),
                "raw_data": getattr(record, "raw_data", None)
            }
            self.db_manager.add_log(log_entry)
        except Exception as e:
            # Fallback to console if DB logging fails
            print(f"CRITICAL: DB log insert failed: {e}")

def setup_logger(name: str, db_manager: Optional[Any] = None, level: int = logging.INFO):
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.handlers.clear()

    # Console handler
    console_handler = logging.StreamHandler()
    console_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    # DB handler
    if db_manager:
        logger.addHandler(DBHandler(db_manager))

    return logger

def log_event(logger: logging.Logger, level: int, message: str, raw_data: Any = None):
    extra = {"raw_data": safe_json(raw_data)}
    logger.log(level, message, extra=extra)
