import json
import logging
import os
import sys
from datetime import datetime, timezone

OWNER = os.getenv("APP_OWNER", "student")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {
            "time": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "owner": OWNER,
            "message": record.getMessage(),
        }
        extra = getattr(record, "extra_data", None)
        if extra:
            data.update(extra)
        return json.dumps(data)


def get_logger(name="family-hub"):
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
