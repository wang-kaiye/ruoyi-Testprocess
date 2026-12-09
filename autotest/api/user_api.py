"""用户管理接口 /system/user。"""
from __future__ import annotations

from typing import Any

from api.base_api import BaseApi


class UserApi(BaseApi):
    def list(self, params: dict[str, Any] | None = None):
        return self.get("/system/user/list", params=params or {})

    def detail(self, user_id: int):
        return self.get(f"/system/user/{user_id}")

    def create(self, payload: dict[str, Any]):
        return self.post("/system/user", json=payload)

    def update(self, payload: dict[str, Any]):
        return self.put("/system/user", json=payload)

    def delete(self, user_ids: int | str):
        return self.client.delete(f"/system/user/{user_ids}")

    def reset_password(self, user_id: int, password: str):
        return self.put("/system/user/resetPwd", json={"userId": user_id, "password": password})

    def change_status(self, user_id: int, status: str):
        return self.put("/system/user/changeStatus", json={"userId": user_id, "status": status})

    def auth_role(self, user_id: int):
        """查询用户已分配角色 + 全部角色列表。"""
        return self.get(f"/system/user/authRole/{user_id}")

    def insert_auth_role(self, user_id: int, role_ids: list[int]):
        return self.put("/system/user/authRole", params={"userId": user_id, "roleIds": ",".join(map(str, role_ids))})

    def dept_tree(self, params: dict[str, Any] | None = None):
        return self.get("/system/user/deptTree", params=params or {})

