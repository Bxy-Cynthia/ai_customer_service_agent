from dataclasses import dataclass
from pathlib import Path
import os
from urllib.parse import quote_plus


def get_env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value:
        return value

    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
            ) as key:
                value, _ = winreg.QueryValueEx(key, name)
                return value
        except OSError:
            pass

    return default


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = DATA_DIR / "docs"
SQL_DIR = DATA_DIR / "sql"


@dataclass(frozen=True)
class Settings:
    dashscope_api_key: str | None = get_env("DASHSCOPE_API_KEY")
    deepseek_api_key: str | None = get_env("Deepseek_Key")
    hunyuan_api_key: str | None = get_env("HUNYUAN_API_KEY")
    tencent_secret_id: str | None = get_env("Tencent_SecretId")
    tencent_secret_key: str | None = get_env("Tencent_SecretKey")
    baichuan_api_key: str | None = get_env("Baichuan_API_Key")

    mysql_host: str = get_env("MYSQL_HOST", "127.0.0.1") or "127.0.0.1"
    mysql_port: str = get_env("MYSQL_PORT", "3306") or "3306"
    mysql_database: str = get_env("MYSQL_DATABASE", "world") or "world"
    mysql_user: str = get_env("MYSQL_USER", "root") or "root"
    mysql_password: str | None = get_env("MYSQL_PASSWORD")

    redis_url: str = get_env("REDIS_URL", "redis://localhost:6379/0") or "redis://localhost:6379/0"
    vector_store_path: str = get_env(
        "VECTOR_STORE_PATH",
        str(DATA_DIR / "vector_store"),
    ) or str(DATA_DIR / "vector_store")

    @property
    def mysql_uri(self) -> str:
        if not self.mysql_password:
            raise ValueError("MYSQL_PASSWORD is required to build mysql_uri")
        user = quote_plus(self.mysql_user)
        password = quote_plus(self.mysql_password)
        return (
            f"mysql+mysqldb://{user}:{password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            "?charset=utf8mb4"
        )


settings = Settings()
