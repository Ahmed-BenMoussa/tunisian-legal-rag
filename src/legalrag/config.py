"""Load YAML configs from config/. Single place that reads files."""

from pathlib import Path
import yaml

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"

def load(name: str) -> dict:
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)
