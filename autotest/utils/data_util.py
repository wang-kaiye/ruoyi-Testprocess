"""测试数据工具：yaml 读取 + 唯一数据生成。

用例必须可重复执行，所以：
- 所有新增数据都带唯一后缀（时间戳 + 随机串），不会撞唯一索引；
- 统一 at_ 前缀，方便识别测试数据、批量清理。
"""
from __future__ import annotations

import random
import string
import time
from pathlib import Path
from typing import Any

import yaml

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_yaml(relative_path: str) -> dict[str, Any]:
    """读取 data/ 下的 yaml，例如 load_yaml("user_data.yaml")。"""
    path = DATA_DIR / relative_path
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_cases(relative_path: str, key: str = "cases") -> list[dict[str, Any]]:
    """读取数据驱动用例列表。"""
    data = load_yaml(relative_path)
    cases = data.get(key, [])
    assert isinstance(cases, list), f"{relative_path} 中的 {key} 必须是列表"
    return cases


def unique_suffix(length: int = 6) -> str:
    """毫秒时间戳 + 随机串，保证并发执行时也不重复。"""
    rand = "".join(random.choices(string.ascii_lowercase + string.digits, k=length))
    return f"{int(time.time() * 1000) % 10_000_000}{rand}"


def unique_name(prefix: str = "at_", max_len: int = 30) -> str:
    name = f"{prefix}{unique_suffix()}"
    return name[:max_len]


def random_phone() -> str:
    """生成符合 ^1[3-9]\\d{9}$ 的手机号。"""
    return "1" + random.choice("3456789") + "".join(random.choices(string.digits, k=9))


def random_email(prefix: str = "at") -> str:
    return f"{prefix}_{unique_suffix(4)}@example.com"


def random_nickname(prefix: str = "自动化") -> str:
    return f"{prefix}{unique_suffix(4)}"
