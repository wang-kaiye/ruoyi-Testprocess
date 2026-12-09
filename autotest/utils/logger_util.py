"""日志工具：基于 loguru，控制台 + 文件双输出，按天切分。

框架统一用 logger 记录「请求 → 响应 → 断言」，出问题时先看日志再复现，
这也是简历里可以讲的排查链路。
"""
from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# 移除 loguru 默认 handler，避免重复输出
logger.remove()

logger.add(
    sys.stdout,
    level="INFO",
    format="<green>{time:HH:mm:ss}</green> | <level>{level: <7}</level> | <cyan>{name}</cyan> - <level>{message}</level>",
    colorize=True,
)

logger.add(
    LOG_DIR / "api_{time:YYYY-MM-DD}.log",
    level="DEBUG",
    rotation="00:00",
    retention="7 days",
    encoding="utf-8",
    enqueue=False,
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <7} | {name}:{function}:{line} - {message}",
)

__all__ = ["logger"]
