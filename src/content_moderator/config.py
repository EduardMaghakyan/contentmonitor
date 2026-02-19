from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    assemblyai_api_key: str = ""
    sightengine_api_user: str = ""
    sightengine_api_secret: str = ""
    anthropic_api_key: str = ""

    claude_model: str = "claude-haiku-4-5-20251001"
    claude_max_tokens: int = 2048
    sightengine_models: str = "nudity-2.1,violence,weapon,gore-2.0,offensive-2.0"
    sightengine_timeout: float = 90.0
    assemblyai_timeout: float = 120.0

    use_fake_services: bool = False
    debug: bool = False
    log_level: str = "INFO"

    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "content-moderator"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}
