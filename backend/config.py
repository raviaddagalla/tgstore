from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    telegram_api_id: int
    telegram_api_hash: str
    telegram_string_session: str
    telegram_storage_channel: int

    mongo_uri: str
    mongo_db_name: str = "tgstore"

    secret_key: str
    admin_username: str
    admin_password: str

    allowed_origins: str = "*"

    max_file_size_mb: int = 2048

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8"
    )

    @property
    def max_file_size_bytes(self):
        return self.max_file_size_mb * 1024 * 1024

    @property
    def origins_list(self):
        return [o.strip() for o in self.allowed_origins.split(",")]


def get_settings():
    return Settings()