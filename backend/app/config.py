from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "proactive-followup-mvp"
    database_url: str = Field(
        default="sqlite:///./app.db",
        alias="DATABASE_URL",
    )
    quiet_hours_start: int = Field(default=22, alias="QUIET_HOURS_START")
    quiet_hours_end: int = Field(default=8, alias="QUIET_HOURS_END")
    max_followups_per_week: int = Field(default=3, alias="MAX_FOLLOWUPS_PER_WEEK")
    scheduler_interval_seconds: int = Field(default=60, alias="SCHEDULER_INTERVAL_SECONDS")
    frontend_origin: str = Field(default="http://localhost:5173", alias="FRONTEND_ORIGIN")
    followup_llm_model: str = Field(default="gpt-4o-mini", alias="FOLLOWUP_LLM_MODEL")
    openai_timeout_seconds: float = Field(default=20.0, alias="OPENAI_TIMEOUT_SECONDS")


settings = Settings()
