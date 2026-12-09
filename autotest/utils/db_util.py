"""数据库工具：pymysql 封装，用于接口 + 落库双重校验。

为什么要有它：
- 接口返回「操作成功」不代表数据真的写对了，要回查数据库；
- UI/接口看不出软删除，只能靠 del_flag 判断；
- 造数/清数直接走 SQL 更彻底，保证用例可重复执行。
"""
from __future__ import annotations

from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from utils.config_util import CONFIG
from utils.logger_util import logger


class DBClient:
    def __init__(self, config: dict[str, Any] | None = None):
        cfg = config or CONFIG["database"]
        self.conn = pymysql.connect(
            host=cfg["host"],
            port=int(cfg["port"]),
            user=cfg["user"],
            password=cfg["password"],
            database=cfg["database"],
            charset=cfg.get("charset", "utf8mb4"),
            cursorclass=DictCursor,
            autocommit=True,
            connect_timeout=5,
        )

    def query_one(self, sql: str, params: tuple | list | None = None) -> dict[str, Any] | None:
        with self.conn.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    def query_all(self, sql: str, params: tuple | list | None = None) -> list[dict[str, Any]]:
        with self.conn.cursor() as cursor:
            cursor.execute(sql, params)
            return list(cursor.fetchall())

    def query_value(self, sql: str, params: tuple | list | None = None) -> Any:
        row = self.query_one(sql, params)
        if not row:
            return None
        return next(iter(row.values()))

    def execute(self, sql: str, params: tuple | list | None = None) -> int:
        with self.conn.cursor() as cursor:
            affected = cursor.execute(sql, params)
        logger.debug(f"SQL 执行: {sql} | params={params} | affected={affected}")
        return affected

    def execute_many(self, sql: str, params_list: list[tuple]) -> int:
        with self.conn.cursor() as cursor:
            affected = cursor.executemany(sql, params_list)
        return affected

    def ping(self) -> None:
        self.conn.ping(reconnect=True)

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass

    def __enter__(self) -> "DBClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
