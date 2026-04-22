from app.bootstrap import wait_for_database
from app.config import settings
from app.observability import configure_logging, set_worker_name
from app.services.workers import NotificationService


configure_logging()
set_worker_name("notifier")
wait_for_database(service_name="notifier")
NotificationService().run_forever(settings.scheduler_interval_seconds)
