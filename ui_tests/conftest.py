"""UI 自动化基础配置：Chrome/ChromeDriver、登录态、测试账号、失败截图。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "autotest"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.config_util import CONFIG  # noqa: E402
from utils.db_util import DBClient  # noqa: E402
from utils.factory_util import build_role_payload, build_user_payload  # noqa: E402

BASE_URL = os.getenv("UI_BASE_URL", "http://127.0.0.1:1024")
API_URL = CONFIG["base_url"]
CHROMEDRIVER = Path(
    os.getenv("CHROMEDRIVER_PATH", str(ROOT / "tools" / "chromedriver" / "chromedriver-win64" / "chromedriver.exe"))
)
SHOT_DIR = Path(__file__).resolve().parent / "reports" / "screenshots"
ADMIN = CONFIG["account"]["admin"]


def _chrome_options(headless: bool = True):
    import tempfile

    from selenium.webdriver.chrome.options import Options

    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--window-size=1600,1000")
    opts.add_argument("--lang=zh-CN")
    opts.add_argument("--disable-dev-shm-usage")
    # 每次用全新用户目录，避免 Chrome 自动填充已保存的账号密码
    opts.add_argument(f"--user-data-dir={tempfile.mkdtemp(prefix='ruoyi-ui-')}")
    opts.add_argument("--incognito")
    return opts


@pytest.fixture
def driver():
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service

    # 本地有固定版本 driver 时用它；CI/其他机器没有时交给 Selenium Manager 自动匹配
    service = Service(str(CHROMEDRIVER)) if CHROMEDRIVER.exists() else Service()
    browser = webdriver.Chrome(service=service, options=_chrome_options())
    browser.set_page_load_timeout(30)
    browser.implicitly_wait(0)
    yield browser
    browser.quit()


@pytest.fixture(scope="session")
def db():
    client = DBClient()
    yield client
    client.close()


@pytest.fixture(scope="session")
def api_admin():
    import requests

    session = requests.Session()
    session.headers["Content-Type"] = "application/json;charset=UTF-8"
    login = session.post(f"{API_URL}/login", json={"username": ADMIN["username"], "password": ADMIN["password"]})
    session.headers["Authorization"] = "Bearer " + login.json()["token"]
    return session


@pytest.fixture
def restricted_account(api_admin, db):
    """创建没有任何菜单权限的角色和账号，用于权限校验 UI 用例。"""
    role = build_role_payload(menuIds=[])
    api_admin.post(f"{API_URL}/system/role", json=role)
    role_id = db.query_value("select role_id from sys_role where role_key=%s", (role["roleKey"],))
    user = build_user_payload(roleIds=[role_id])
    api_admin.post(f"{API_URL}/system/user", json=user)
    user_id = db.query_value("select user_id from sys_user where user_name=%s", (user["userName"],))
    yield user
    db.execute("delete from sys_user_role where user_id=%s", (user_id,))
    db.execute("delete from sys_user where user_id=%s", (user_id,))
    db.execute("delete from sys_role_menu where role_id=%s", (role_id,))
    db.execute("delete from sys_user_role where role_id=%s", (role_id,))
    db.execute("delete from sys_role where role_id=%s", (role_id,))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    browser = item.funcargs.get("driver")
    if browser is None:
        return
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    name = item.name.replace("/", "_").replace("::", "_")
    path = SHOT_DIR / f"{name}.png"
    try:
        browser.save_screenshot(str(path))
        import allure

        allure.attach.file(str(path), name="失败截图", attachment_type=allure.attachment_type.PNG)
    except Exception:  # noqa: BLE001
        pass

