"""角色管理接口 /system/role。"""
from __future__ import annotations

from typing import Any

from api.base_api import BaseApi


class RoleApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/role/list", params=params or {})

    def detail(self, role_id: int):
        return self.get(f"/system/role/{role_id}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/role", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/role", json=payload)

    def delete(self, role_ids: int | str):
        return self.client.delete(f"/system/role/{role_ids}")

    def change_status(self, role_id: int, status: str):
        return self.put("/system/role/changeStatus", json={"roleId": role_id, "status": status})

    def data_scope(self, role_id: int, data_scope: str, dept_ids: list[int] | None = None):
        return self.put(
            "/system/role/dataScope",
            json={"roleId": role_id, "dataScope": data_scope, "deptIds": dept_ids or []},
        )

    def option_select(self):
        return self.get("/system/role/optionselect")

    def allocated_list(self, role_id: int, params: dict[str, Any] | None = None):
        return self.get("/system/role/authUser/allocatedList", params={"roleId": role_id, **(params or {})})

    def unallocated_list(self, role_id: int, params: dict[str, Any] | None = None):
        return self.get("/system/role/authUser/unallocatedList", params={"roleId": role_id, **(params or {})})

    def dept_tree(self, role_id: int):
        return self.get(f"/system/role/deptTree/{role_id}")

