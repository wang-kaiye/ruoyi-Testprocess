"""统一请求层：封装 requests.Session + 日志 + 重试 + token 管理。

设计说明：
1. 全局只用一个 Session，复用 TCP 连接，登录态只维护一处；
2. 所有请求/响应统一打日志，失败时能直接定位是入参问题还是服务端问题；
3. 只对「网络层/网关层」错误重试，业务错误（如 500 业务码）绝不重试，
   避免重复提交造成脏数据；
4. token 统一在这里注入，用例层不需要关心鉴权头怎么写。
"""
from __future__ import annotations

import json
import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from utils.logger_util import logger

try:  # allure 未安装时框架仍可运行
    import allure
except ImportError:  # pragma: no cover
    allure = None


class HttpClient:
    """带日志与鉴权的 HTTP 客户端。"""

    def __init__(self, base_url: str, timeout: int = 15, verify: bool = False):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.verify = verify
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "ruoyi-autotest/1.0 (pytest)",
                "Accept": "application/json, text/plain, */*",
                "Content-Type": "application/json;charset=UTF-8",
            }
        )
        # 仅重试连接失败与 502/503/504，不重试 4xx/5xx 业务响应
        retry = Retry(
            total=2,
            connect=2,
            read=0,
            status=2,
            backoff_factor=0.3,
            status_forcelist=(502, 503, 504),
            allowed_methods=None,
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=20)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        self._token: str | None = None

    # ------------------------------------------------------------------ token
    @property
    def token(self) -> str | None:
        return self._token

    def set_token(self, token: str) -> None:
        """注入登录态。若依返回的 token 不带 Bearer 前缀，这里统一补齐。"""
        self._token = token if token.startswith("Bearer ") else f"Bearer {token}"
        self.session.headers["Authorization"] = self._token
        logger.debug(f"token 已注入: {self._token[:20]}...")

    def clear_token(self) -> None:
        self._token = None
        self.session.headers.pop("Authorization", None)

    # ----------------------------------------------------------------- request
    def request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = path if path.startswith(("http://", "https://")) else f"{self.base_url}{path}"
        kwargs.setdefault("timeout", self.timeout)
        kwargs.setdefault("verify", self.verify)

        self._log_request(method, url, kwargs)
        start = time.perf_counter()
        try:
            response = self.session.request(method.upper(), url, **kwargs)
        except requests.RequestException as exc:
            logger.error(f"请求异常 {method.upper()} {url}: {exc}")
            raise
        elapsed_ms = (time.perf_counter() - start) * 1000

        self._log_response(response, elapsed_ms)
        self._attach(method, url, response, elapsed_ms)
        return response

    def get(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("DELETE", path, **kwargs)

    # ----------------------------------------------------------------- logging
    def _log_request(self, method: str, url: str, kwargs: dict[str, Any]) -> None:
        parts = [f"--> {method.upper()} {url}"]
        if kwargs.get("params"):
            parts.append(f"params={kwargs['params']}")
        if kwargs.get("json") is not None:
            parts.append(f"json={self._short(kwargs['json'])}")
        if kwargs.get("data"):
            parts.append(f"data={self._short(kwargs['data'])}")
        logger.info(" | ".join(parts))

    def _log_response(self, response: requests.Response, elapsed_ms: float) -> None:
        body = response.text or ""
        if len(body) > 1500:
            body = body[:1500] + "...(truncated)"
        logger.info(f"<-- {response.status_code} {elapsed_ms:.0f}ms | {body}")

    def _attach(self, method: str, url: str, response: requests.Response, elapsed_ms: float) -> None:
        if allure is None:
            return
        try:
            detail = (
                f"{method.upper()} {url}\n"
                f"status={response.status_code}  elapsed={elapsed_ms:.0f}ms\n"
                f"response={response.text[:3000]}"
            )
            allure.attach(detail, name="请求/响应", attachment_type=allure.attachment_type.TEXT)
        except Exception:  # noqa: BLE001 - 报告附加失败不能影响用例
            pass

    @staticmethod
    def _short(value: Any, limit: int = 800) -> str:
        try:
            text = json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            text = str(value)
        return text if len(text) <= limit else text[:limit] + "...(truncated)"
