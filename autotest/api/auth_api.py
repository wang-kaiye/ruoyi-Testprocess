"""登录 / 认证相关接口。"""
from __future__ import annotations

from api.base_api import BaseApi


class AuthApi(BaseApi):
    def login(self, username: str, password: str, code: str = "", uuid: str = ""):
        """账号密码登录，验证码关闭时 code/uuid 传空字符串即可。"""
        payload = {"username": username, "password": password, "code": code, "uuid": uuid}
        return self.post("/login", json=payload)

    def captcha_image(self):
        """获取图形验证码（返回 base64 图片与 uuid）。"""
        return self.get("/captchaImage")

    def get_info(self):
        """获取当前登录用户信息、角色、权限。"""
        return self.get("/getInfo")

    def get_routers(self):
        """获取当前用户的动态路由菜单。"""
        return self.get("/getRouters")

    def logout(self):
        """退出登录（服务端删除 token 缓存）。"""
        return self.post("/logout")

