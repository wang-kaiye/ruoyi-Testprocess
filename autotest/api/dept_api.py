"""部门管理接口 /system/dept。"""
from __future__ import annotations

from typing import Any

from api.base_api import BaseApi


class DeptApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/dept/list", params=params or {})

    def exclude_child(self, dept_id: int):
        return self.get(f"/system/dept/list/exclude/{dept_id}")

    def detail(self, dept_id: int):
        return self.get(f"/system/dept/{dept_id}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/dept", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/dept", json=payload)

    def update_sort(self, dept_ids: str, order_nums: str):
        return self.put("/system/dept/updateSort", json={"deptIds": dept_ids, "orderNums": order_nums})

    def delete(self, dept_id: int | str):
        return self.client.delete(f"/system/dept/{dept_id}")

