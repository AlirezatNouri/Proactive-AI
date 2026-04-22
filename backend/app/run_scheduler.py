from app.bootstrap import wait_for_database
from app.config import settings
from app.observability import configure_logging, set_worker_name
from app.services.workers import SchedulerService


configure_logging()
set_worker_name("scheduler")
wait_for_database(service_name="scheduler")
SchedulerService().run_forever(settings.scheduler_interval_seconds)
