"""登录流程 UI 自动化用例（Chrome + Selenium + PO）。"""
from __future__ import annotations

import allure
import pytest

from pages.home_page import HomePage
from pages.login_page import LoginPage
from utils.config_util import CONFIG
from helpers.ui_helper import BASE_URL, login_admin

pytestmark = [pytest.mark.ui, pytest.mark.login]

ADMIN = CONFIG["account"]["admin"]


@allure.epic("若依测试体系")
@allure.feature("UI 自动化 - 登录")
class TestLoginUI:
    @allure.story("正常登录")
    @allure.title("正确账号密码登录成功并进入首页")
    @pytest.mark.smoke
    def test_login_success(self, driver):
        LoginPage(driver, BASE_URL).open_page().login(ADMIN["username"], ADMIN["password"])
        home = HomePage(driver, BASE_URL).wait_ready()
        assert home.has_menu("系统管理")

    @allure.story("异常登录")
    @allure.title("密码错误提示用户不存在或密码错误")
    def test_login_wrong_password(self, driver):
        page = LoginPage(driver, BASE_URL).open_page()
        page.login(ADMIN["username"], "wrong_password")
        assert "密码错误" in page.message()
        assert "/login" in driver.current_url

    @allure.story("表单校验")
    @allure.title("账号为空时给出提示且不能登录")
    def test_login_empty_username(self, driver):
        page = LoginPage(driver, BASE_URL).open_page()
        page.clear(page.USERNAME)
        assert page.value_of(page.USERNAME) == ""
        page.click(page.LOGIN_BTN)
        assert "/login" in driver.current_url
        assert page.feedback(), "账号为空时应有校验提示或错误消息"

    @allure.story("表单校验")
    @allure.title("密码为空时给出提示且不能登录")
    def test_login_empty_password(self, driver):
        page = LoginPage(driver, BASE_URL).open_page()
        page.clear(page.PASSWORD)
        assert page.value_of(page.PASSWORD) == ""
        page.click(page.LOGIN_BTN)
        assert "/login" in driver.current_url
        assert page.feedback(), "密码为空时应有校验提示或错误消息"

    @allure.story("安全")
    @allure.title("密码输入框为遮挡类型")
    def test_password_masked(self, driver):
        page = LoginPage(driver, BASE_URL).open_page()
        assert page.password_type() == "password"

    @allure.story("交互")
    @allure.title("支持回车键提交登录")
    def test_login_by_enter(self, driver):
        page = LoginPage(driver, BASE_URL).open_page()
        page.login(ADMIN["username"], ADMIN["password"], press_enter=True)
        HomePage(driver, BASE_URL).wait_ready()

    @allure.story("交互")
    @allure.title("记住密码复选框可勾选")
    def test_remember_me(self, driver):
        page = LoginPage(driver, BASE_URL).open_page()
        checkbox = page.find(page.REMEMBER)
        driver.execute_script("arguments[0].click()", checkbox)
        assert checkbox.is_selected()

    @allure.story("退出登录")
    @allure.title("登录后可正常退出回到登录页")
    def test_logout(self, driver):
        home = login_admin(driver)
        home.logout()
        assert "/login" in driver.current_url

    @allure.story("路由守卫")
    @allure.title("未登录直接访问用户管理被重定向到登录页")
    def test_unauthenticated_redirect(self, driver):
        driver.get(f"{BASE_URL}/system/user")
        page = LoginPage(driver, BASE_URL)
        page.wait_url_contains("/login")
        assert "/login" in driver.current_url

