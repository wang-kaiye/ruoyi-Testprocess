"""菜单管理接口 /system/menu。"""
from __future__ import annotations

from typing import Any

from api.base_api import BaseApi


class MenuApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/menu/list", params=params or {})

    def detail(self, menu_id: int):
        return self.get(f"/system/menu/{menu_id}")

    def treeselect(self, params: dict[str, Any] | None = None):
        return self.get("/system/menu/treeselect", params=params or {})

    def role_menu_treeselect(self, role_id: int):
        return self.get(f"/system/menu/roleMenuTreeselect/{role_id}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/menu", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/menu", json=payload)

    def update_sort(self, menu_ids: str, order_nums: str):
        return self.put("/system/menu/updateSort", json={"menuIds": menu_ids, "orderNums": order_nums})

    def delete(self, menu_id: int | str):
        return self.client.delete(f"/system/menu/{menu_id}")

