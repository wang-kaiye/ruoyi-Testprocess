"""个人中心与监控接口。"""
from __future__ import annotations

from api.base_api import BaseApi


class ProfileApi(BaseApi):
    def profile(self):
        return self.get("/system/user/profile")

    def update_profile(self, payload: dict):
        return self.put("/system/user/profile", json=payload)

    def update_pwd(self, old_password: str, new_password: str):
        return self.put(
            "/system/user/profile/updatePwd",
            json={"oldPassword": old_password, "newPassword": new_password},
        )


class MonitorApi(BaseApi):
    def server(self):
        return self.get("/monitor/server")

    def cache(self):
        return self.get("/monitor/cache")

    def cache_info(self, cache_name: str):
        return self.get(f"/monitor/cache/getNames/{cache_name}")

    def online_list(self):
        return self.get("/monitor/online/list")

    def job_list(self, params: dict | None = None):
        return self.get("/monitor/job/list", params=params or {})

