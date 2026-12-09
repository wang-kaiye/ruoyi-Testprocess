"""用户管理 CRUD 的 UI 自动化用例（Chrome + Selenium + PO）。"""
from __future__ import annotations

import allure
import pytest

from helpers.ui_helper import BASE_URL, login_admin
from pages.user_page import UserPage
from utils.config_util import CONFIG
from utils.factory_util import build_user_payload

pytestmark = [pytest.mark.ui, pytest.mark.user]

API_URL = CONFIG["base_url"]


@pytest.fixture
def ui_user(api_admin, db):
    payload = build_user_payload()
    api_admin.post(f"{API_URL}/system/user", json=payload)
    uid = db.query_value("select user_id from sys_user where user_name=%s", (payload["userName"],))
    yield payload
    db.execute("delete from sys_user_role where user_id=%s", (uid,))
    db.execute("delete from sys_user_post where user_id=%s", (uid,))
    db.execute("delete from sys_user where user_id=%s", (uid,))


@allure.epic("若依测试体系")
@allure.feature("UI 自动化 - 用户管理")
class TestUserCrudUI:
    @allure.story("页面")
    @allure.title("用户管理页面表格与操作按钮完整")
    @pytest.mark.smoke
    def test_page_layout(self, driver):
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        headers = page.texts(("css selector", ".el-table__header th"))
        for column in ("用户名称", "用户昵称", "手机号码", "状态", "操作"):
            assert column in headers
        assert page.exists(("css selector", ".el-pagination"))

    @allure.story("新增")
    @allure.title("通过页面新增用户成功并可在列表查到")
    def test_add_user(self, driver, db, api_admin):
        payload = build_user_payload()
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.open_add()
        page.fill_user(payload["nickName"], payload["userName"], payload["password"], payload["phonenumber"], payload["email"])
        page.save()
        assert "成功" in page.message()
        page.search(payload["userName"])
        assert page.has_user(payload["userName"])
        uid = db.query_value("select user_id from sys_user where user_name=%s", (payload["userName"],))
        db.execute("delete from sys_user_role where user_id=%s", (uid,))
        db.execute("delete from sys_user where user_id=%s", (uid,))

    @allure.story("新增")
    @allure.title("新增用户必填项为空时校验拦截")
    def test_add_required_validation(self, driver):
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.open_add()
        page.save()
        assert page.feedback(), "空表单提交应有校验提示"
        assert page.exists(page.DIALOG), "校验失败时弹窗不应关闭"

    @allure.story("新增")
    @allure.title("新增重复账号时提示账号已存在")
    def test_add_duplicate_username(self, driver, ui_user):
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.open_add()
        page.fill_user("重复账号", ui_user["userName"], "At@123456", "13800001234", "dup@example.com")
        page.save()
        assert "已存在" in page.message()

    @allure.story("查询")
    @allure.title("按登录账号搜索命中目标用户")
    def test_search_user(self, driver, ui_user):
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.search(ui_user["userName"])
        assert page.has_user(ui_user["userName"])

    @allure.story("查询")
    @allure.title("搜索不存在的用户显示暂无数据")
    def test_search_not_exist(self, driver):
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.search("at_not_exist_zzz")
        assert "暂无数据" in page.empty_text()

    @allure.story("查询")
    @allure.title("重置查询条件恢复完整列表")
    def test_reset_search(self, driver, ui_user):
        import time

        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.search(ui_user["userName"])
        assert len(page.rows()) == 1
        page.reset()
        end = time.time() + 10
        while time.time() < end and len(page.rows()) < 2:
            time.sleep(0.3)
        assert len(page.rows()) >= 2

    @allure.story("修改")
    @allure.title("修改用户昵称成功并落库")
    def test_edit_user(self, driver, db, ui_user):
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.search(ui_user["userName"])
        page.edit_nickname(ui_user["userName"], "UI修改后的昵称")
        assert "成功" in page.message()
        nickname = db.query_value("select nick_name from sys_user where user_name=%s", (ui_user["userName"],))
        assert nickname == "UI修改后的昵称"

    @allure.story("删除")
    @allure.title("删除用户成功并从列表消失")
    def test_delete_user(self, driver, ui_user):
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.search(ui_user["userName"])
        page.delete_user(ui_user["userName"])
        assert "成功" in page.message()
        page.search(ui_user["userName"])
        assert "暂无数据" in page.empty_text()

    @allure.story("新增")
    @allure.title("取消新增不产生数据")
    def test_cancel_add(self, driver, db):
        login_admin(driver)
        page = UserPage(driver, BASE_URL).goto()
        page.open_add()
        page.fill_user("取消用户", "at_cancel_ui", "At@123456", "13800001234", "cancel@example.com")
        page.click(page.BTN_CANCEL)
        assert page.invisible(page.DIALOG, timeout=5)
        count = db.query_value("select count(*) from sys_user where user_name=%s", ("at_cancel_ui",))
        assert count == 0
