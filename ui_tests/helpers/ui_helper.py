"""UI 公用辅助：登录、测试数据。"""
from __future__ import annotations

from pages.home_page import HomePage
from pages.login_page import LoginPage
from utils.config_util import CONFIG

BASE_URL = "http://127.0.0.1:1024"
ADMIN = CONFIG["account"]["admin"]


def login_admin(driver) -> HomePage:
    LoginPage(driver, BASE_URL).open_page().login(ADMIN["username"], ADMIN["password"])
    return HomePage(driver, BASE_URL).wait_ready()

