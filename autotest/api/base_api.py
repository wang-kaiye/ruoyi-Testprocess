"""API 层基类：只负责「拼路径 + 发请求」，不做断言。

分层原则：
- api 层：一个接口一个方法，参数与返回值保持原样（response），便于断言层灵活处理；
- testcases 层：组织业务步骤、做断言；
- utils 层：与业务无关的通用能力（请求、日志、数据库、数据生成）。
"""
from __future__ import annotations

from typing import Any

from utils.request_util import HttpClient


class BaseApi:
    def __init__(self, client: HttpClient):
        self.client = client

    def get(self, path: str, **kwargs: Any):
        return self.client.get(path, **kwargs)

    def post(self, path: str, **kwargs: Any):
        return self.client.post(path, **kwargs)

    def put(self, path: str, **kwargs: Any):
        return self.client.put(path, **kwargs)

    def delete(self, path: str, **kwargs: Any):
        return self.client.delete(path, **kwargs)

