"""断言封装：HTTP 状态码 + 业务码 + 字段 + JSON Schema + 数据库。

只断 HTTP 200 是不够的：若依内部业务异常同样返回 HTTP 200，
真正的成败在响应体里的 code / msg / data，所以这里把断言分层。
"""
from __future__ import annotations

from typing import Any

from jsonschema import ValidationError
from jsonschema import validate as jsonschema_validate


class Assert:
    """链式断言工具，失败信息直接带上响应体，方便定位。"""

    @staticmethod
    def http_status(response, expected: int = 200):
        actual = response.status_code
        assert actual == expected, (
            f"HTTP 状态码不符: 期望 {expected}, 实际 {actual}\n"
            f"URL: {response.request.method} {response.url}\n响应: {response.text[:500]}"
        )
        return response

    @staticmethod
    def biz_code(response, expected: int = 200):
        """校验若依业务码（响应 JSON 中的 code 字段）。"""
        try:
            body = response.json()
        except ValueError as exc:
            raise AssertionError(f"响应不是合法 JSON: {response.text[:500]}") from exc
        actual = body.get("code")
        assert actual == expected, (
            f"业务码不符: 期望 {expected}, 实际 {actual}, msg={body.get('msg')}\n"
            f"URL: {response.request.method} {response.url}\n响应: {response.text[:500]}"
        )
        return body

    @staticmethod
    def success(response) -> dict[str, Any]:
        """业务成功：HTTP 200 + code 200，返回响应体。"""
        Assert.http_status(response, 200)
        return Assert.biz_code(response, 200)

    @staticmethod
    def failure(response, code: int = 500, msg_contains: str | None = None) -> dict[str, Any]:
        """业务失败：校验业务码与提示文案（用于异常/校验类用例）。"""
        body = Assert.biz_code(response, code)
        if msg_contains:
            actual_msg = str(body.get("msg", ""))
            assert msg_contains in actual_msg, (
                f"错误提示不符: 期望包含「{msg_contains}」, 实际「{actual_msg}」\n"
                f"URL: {response.request.method} {response.url}"
            )
        return body

    @staticmethod
    def field(obj: dict[str, Any], key: str, expected: Any) -> dict[str, Any]:
        actual = obj.get(key)
        assert actual == expected, f"字段 {key} 不符: 期望 {expected!r}, 实际 {actual!r}"
        return obj

    @staticmethod
    def not_empty(obj: dict[str, Any], key: str) -> Any:
        value = obj.get(key)
        assert value not in (None, "", [], {}), f"字段 {key} 不应为空，实际: {value!r}"
        return value

    @staticmethod
    def schema(obj: Any, schema: dict[str, Any]) -> Any:
        try:
            jsonschema_validate(instance=obj, schema=schema)
        except ValidationError as exc:
            raise AssertionError(f"响应结构校验失败: {exc.message}\n路径: {list(exc.absolute_path)}") from exc
        return obj

    @staticmethod
    def data(response) -> Any:
        """取 data 字段（对象/数组/标量均可）。"""
        body = Assert.success(response)
        assert "data" in body, f"响应中不存在 data 字段: {body}"
        return body["data"]

    @staticmethod
    def rows(response) -> list[dict[str, Any]]:
        """取分页列表的 rows。"""
        body = Assert.success(response)
        assert "rows" in body, f"响应中不存在 rows 字段: {body}"
        return body["rows"]

    @staticmethod
    def total(response) -> int:
        body = Assert.success(response)
        assert "total" in body, f"响应中不存在 total 字段: {body}"
        return int(body["total"])
