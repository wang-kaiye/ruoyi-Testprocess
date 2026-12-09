"""配置加载工具：读取 config/config.yaml，并支持环境变量覆盖敏感项。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

# autotest/config/config.yaml
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "config.yaml"


def load_config(path: str | Path = CONFIG_PATH) -> dict[str, Any]:
    """加载 YAML 配置，环境变量优先级高于配置文件。"""
    with open(path, encoding="utf-8") as f:
        config: dict[str, Any] = yaml.safe_load(f) or {}

    # CI / 多环境场景下不必改代码，只改环境变量
    if os.getenv("RUOYI_BASE_URL"):
        config["base_url"] = os.environ["RUOYI_BASE_URL"]
    if os.getenv("MYSQL_PASSWORD"):
        config.setdefault("database", {})["password"] = os.environ["MYSQL_PASSWORD"]

    return config


CONFIG = load_config()

BASE_URL: str = CONFIG["base_url"]
TIMEOUT: int = CONFIG.get("timeout", 15)
DATA_PREFIX: str = CONFIG.get("data_prefix", "at_")
