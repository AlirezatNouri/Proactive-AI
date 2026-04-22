import logging
import time

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.database import Base, engine


logger = logging.getLogger(__name__)


def wait_for_database(*, service_name: str, attempts: int = 15, delay_seconds: int = 2) -> None:
    for attempt in range(1, attempts + 1):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            Base.metadata.create_all(bind=engine)
            logger.info(
                "database ready for service",
                extra={"event_type": "database_ready", "extra_data": {"service": service_name, "attempt": attempt}},
            )
            return
        except OperationalError:
            logger.warning(
                "database not ready yet",
                extra={
                    "event_type": "database_retry",
                    "extra_data": {"service": service_name, "attempt": attempt, "max_attempts": attempts},
                },
            )
            if attempt == attempts:
                raise
            time.sleep(delay_seconds)
