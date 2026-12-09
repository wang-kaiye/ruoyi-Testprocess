"""岗位 / 字典 / 参数 / 通知 等基础数据接口。"""
from __future__ import annotations

from typing import Any

from api.base_api import BaseApi


class PostApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/post/list", params=params or {})

    def detail(self, post_id: int):
        return self.get(f"/system/post/{post_id}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/post", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/post", json=payload)

    def delete(self, post_ids: int | str):
        return self.client.delete(f"/system/post/{post_ids}")

    def option_select(self):
        return self.get("/system/post/optionselect")


class DictTypeApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/dict/type/list", params=params or {})

    def detail(self, dict_id: int):
        return self.get(f"/system/dict/type/{dict_id}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/dict/type", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/dict/type", json=payload)

    def delete(self, dict_ids: int | str):
        return self.client.delete(f"/system/dict/type/{dict_ids}")

    def option_select(self):
        return self.get("/system/dict/type/optionselect")

    def refresh_cache(self):
        return self.client.delete("/system/dict/type/refreshCache")


class DictDataApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/dict/data/list", params=params or {})

    def detail(self, dict_code: int):
        return self.get(f"/system/dict/data/{dict_code}")

    def by_type(self, dict_type: str):
        return self.get(f"/system/dict/data/type/{dict_type}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/dict/data", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/dict/data", json=payload)

    def delete(self, dict_codes: int | str):
        return self.client.delete(f"/system/dict/data/{dict_codes}")


class ConfigApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/config/list", params=params or {})

    def detail(self, config_id: int):
        return self.get(f"/system/config/{config_id}")

    def by_key(self, config_key: str):
        return self.get(f"/system/config/configKey/{config_key}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/config", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/config", json=payload)

    def delete(self, config_ids: int | str):
        return self.client.delete(f"/system/config/{config_ids}")

    def refresh_cache(self):
        return self.client.delete("/system/config/refreshCache")


class NoticeApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/notice/list", params=params or {})

    def detail(self, notice_id: int):
        return self.get(f"/system/notice/{notice_id}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/notice", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/notice", json=payload)

    def delete(self, notice_ids: int | str):
        return self.client.delete(f"/system/notice/{notice_ids}")


