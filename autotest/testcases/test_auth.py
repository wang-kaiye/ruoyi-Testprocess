"""登录 / 鉴权模块用例。

覆盖点：
- 正常登录、错误密码、用户不存在、空参数；
- token 缺失 / 伪造 / 退出后失效；
- 登录后能取到用户信息、角色、权限、动态路由。
"""
from __future__ import annotations

import allure
import pytest

from utils.assert_util import Assert
from utils.config_util import CONFIG
from utils.data_util import load_cases

pytestmark = [pytest.mark.auth]

EPIC = "若依后台管理系统接口自动化"
ADMIN = CONFIG["account"]["admin"]
LOGIN_FAILED_CASES = load_cases("login_data.yaml", key="login_failed")

# 登录成功响应的结构约束（D4：不只断状态码，还要断结构）
LOGIN_SCHEMA = {
    "type": "object",
    "required": ["code", "msg", "token"],
    "properties": {
        "code": {"type": "integer"},
        "msg": {"type": "string"},
        "token": {"type": "string", "minLength": 20},
    },
}


@allure.epic(EPIC)
@allure.feature("登录认证")
class TestLogin:
    @allure.story("正常登录")
    @allure.title("正确的账号密码可以登录并拿到 token")
    @pytest.mark.smoke
    def test_login_success(self, http_factory):
        http = http_factory()
        resp = http.post("/login", json={"username": ADMIN["username"], "password": ADMIN["password"]})
        body = Assert.success(resp)
        Assert.schema(body, LOGIN_SCHEMA)
        assert body["token"].count(".") == 2, "token 应为三段式 JWT"
        allure.attach(body["token"], name="token", attachment_type=allure.attachment_type.TEXT)

    @allure.story("异常登录")
    @pytest.mark.parametrize("case", LOGIN_FAILED_CASES, ids=[c["id"] for c in LOGIN_FAILED_CASES])
    @allure.title("非法凭证登录失败：{case[id]}")
    def test_login_failed(self, http_factory, case):
        http = http_factory()
        resp = http.post("/login", json={"username": case["username"], "password": case["password"]})
        Assert.failure(resp, code=case.get("expected_code", 500), msg_contains=case["expected_msg"])
        assert "token" not in resp.json(), "登录失败不应返回 token"

    @allure.story("验证码")
    @allure.title("关闭验证码后 captchaImage 返回 captchaEnabled=false")
    def test_captcha_disabled(self, auth_api):
        body = Assert.success(auth_api.captcha_image())
        Assert.field(body, "captchaEnabled", False)


@allure.epic(EPIC)
@allure.feature("登录认证")
class TestToken:
    @allure.story("鉴权")
    @allure.title("不带 token 访问受保护接口返回 401")
    def test_access_without_token(self, http_factory):
        http = http_factory()
        resp = http.get("/getInfo")
        Assert.http_status(resp, 200)
        Assert.biz_code(resp, 401)

    @allure.story("鉴权")
    @allure.title("伪造 token 访问受保护接口返回 401")
    def test_access_with_invalid_token(self, http_factory):
        http = http_factory()
        http.set_token("Bearer fake.token.value")
        resp = http.get("/getInfo")
        Assert.biz_code(resp, 401)

    @allure.story("用户信息")
    @allure.title("登录后可获取用户信息、角色与权限")
    def test_get_info(self, auth_api):
        body = Assert.success(auth_api.get_info())
        Assert.field(body["user"], "userName", "admin")
        assert "admin" in body["roles"], f"admin 角色缺失: {body['roles']}"
        assert "*:*:*" in body["permissions"], f"超级管理员权限缺失: {body['permissions']}"

    @allure.story("用户信息")
    @allure.title("登录后可获取动态路由菜单")
    def test_get_routers(self, auth_api):
        data = Assert.data(auth_api.get_routers())
        assert isinstance(data, list) and len(data) > 0, "动态路由不应为空"
        names = {item.get("name") for item in data}
        assert "System" in names, f"路由中应包含系统管理菜单，实际: {names}"

    @allure.story("退出登录")
    @allure.title("退出登录后原 token 立即失效")
    def test_logout_invalidates_token(self, http_factory):
        # 用独立客户端登录，避免影响全局 session 的 token
        http = http_factory()
        login = Assert.success(
            http.post("/login", json={"username": ADMIN["username"], "password": ADMIN["password"]})
        )
        http.set_token(login["token"])
        Assert.success(http.get("/getInfo"))

        resp = http.post("/logout")
        Assert.success(resp)

        Assert.biz_code(http.get("/getInfo"), 401)
