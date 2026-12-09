"""权限校验 UI 用例：受限账号看不到管理菜单，也无法直接访问管理页。"""
from __future__ import annotations

import allure
import pytest

from helpers.ui_helper import BASE_URL, login_admin
from pages.home_page import HomePage
from pages.login_page import LoginPage

pytestmark = [pytest.mark.ui, pytest.mark.permission]


@allure.epic("若依测试体系")
@allure.feature("UI 自动化 - 权限校验")
class TestPermissionUI:
    @allure.story("菜单权限")
    @allure.title("超级管理员可以看到系统管理菜单")
    def test_admin_sees_system_menu(self, driver):
        home = login_admin(driver)
        assert home.has_menu("系统管理")

    @allure.story("菜单权限")
    @allure.title("受限账号登录后看不到系统管理菜单")
    def test_restricted_user_menu_hidden(self, driver, restricted_account):
        LoginPage(driver, BASE_URL).open_page().login(
            restricted_account["userName"], restricted_account["password"]
        )
        home = HomePage(driver, BASE_URL).wait_ready()
        assert not home.has_menu("系统管理")

    @allure.story("路由权限")
    @allure.title("受限账号直接访问用户管理页被拦截")
    def test_restricted_user_direct_access(self, driver, restricted_account):
        LoginPage(driver, BASE_URL).open_page().login(
            restricted_account["userName"], restricted_account["password"]
        )
        HomePage(driver, BASE_URL).wait_ready()
        driver.get(f"{BASE_URL}/system/user")
        import time

        time.sleep(2)
        # 前端路由守卫会跳到 401，或页面没有渲染出「新增」按钮
        has_add = any("新增" in b.text for b in driver.find_elements("tag name", "button"))
        assert "/401" in driver.current_url or not has_add
