"""Config loader/saver (yaml-based)."""
import os, yaml
from pathlib import Path

CONFIG_DIR = Path.home() / ".gpucloud"
CONFIG_FILE = CONFIG_DIR / "config.yaml"


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    with open(CONFIG_FILE) as f:
        return yaml.safe_load(f) or {}


def save_config(cfg: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        yaml.dump(cfg, f, default_flow_style=False)


def get_provider_key(provider: str) -> str:
    cfg = load_config()
    return (
        cfg.get("providers", {}).get(provider, {}).get("api_key")
        or os.getenv(f"{provider.upper()}_API_KEY", "")
    )