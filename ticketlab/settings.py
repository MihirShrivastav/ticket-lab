"""Load local configuration without overriding explicit process settings."""

from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_project_env(path: Path | None = None) -> bool:
    return load_dotenv(path or PROJECT_ROOT / ".env", override=False)
