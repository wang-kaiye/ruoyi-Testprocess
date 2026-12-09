"""pytest 全局配置：登录态、数据库、API 客户端、测试数据清理。

设计说明：
1. token 用 session 级 fixture，整个测试会话只登录一次，避免每条用例重复登录；
2. 数据库连接同样 session 级，用例里只做查询/清理；
3. 会话开始时清理上次残留的测试数据，保证「今天跑、明天跑、CI 跑」结果一致；
4. 所有 API 对象共享同一个 HttpClient，因此共享同一个 Session 和 token。
"""
from __future__ import annotations

import platform
import time
from pathlib import Path

import pytest

from api import (
    AuthApi,
    ConfigApi,
    DeptApi,
    DictDataApi,
    DictTypeApi,
    MenuApi,
    MonitorApi,
    NoticeApi,
    PostApi,
    ProfileApi,
    RoleApi,
    UserApi,
)
from utils.cleanup_util import cleanup_test_data
from utils.config_util import CONFIG
from utils.db_util import DBClient
from utils.logger_util import logger
from utils.request_util import HttpClient

_SESSION_START = time.time()


def pytest_sessionfinish(session, exitstatus):
    """会话结束：写入 allure 环境信息，失败时推送通知。"""
    results_dir = Path("reports/allure-results")
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "environment.properties").write_text(
        "\n".join(
            [
                f"base_url={CONFIG['base_url']}",
                f"python={platform.python_version()}",
                f"platform={platform.platform()}",
                "framework=pytest+requests+allure",
                "tester=autotest",
            ]
        ),
        encoding="utf-8",
    )

    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is None:
        return
    stats = reporter.stats
    passed = len(stats.get("passed", []))
    failed = len([r for r in stats.get("failed", []) if r.when in ("setup", "call")])
    skipped = len(stats.get("skipped", []))

    if failed and session.config.getoption("--alluredir", default=None):
        logger.error(f"本次执行失败 {failed} 条，请查看 allure 报告定位")

    if failed:
        try:
            from utils.notify_util import notify

            notify(
                {
                    "result": "失败",
                    "passed": passed,
                    "failed": failed,
                    "skipped": skipped,
                    "duration": f"{time.time() - _SESSION_START:.1f}s",
                    "env": CONFIG["base_url"],
                    "report_url": "CI 构建产物 allure-report",
                }
            )
        except Exception as exc:  # noqa: BLE001 - 通知失败不影响测试结果
            logger.warning(f"发送通知失败: {exc}")


@pytest.fixture(scope="session")
def base_url() -> str:
    return CONFIG["base_url"]


@pytest.fixture(scope="session")
def client(base_url: str) -> HttpClient:
    """已完成登录的 HTTP 客户端（session 级，只登录一次）。"""
    http = HttpClient(base_url, timeout=CONFIG.get("timeout", 15), verify=CONFIG.get("verify_ssl", False))
    account = CONFIG["account"]["admin"]
    resp = AuthApi(http).login(account["username"], account["password"])
    body = resp.json()
    if body.get("code") != 200:
        pytest.exit(f"登录失败，请检查服务是否启动: {body}", returncode=1)
    http.set_token(body["token"])
    logger.info(f"登录成功，用户: {account['username']}")
    return http


@pytest.fixture
def http_factory(base_url: str):
    """按需创建独立 HttpClient 的工厂，用于登录失败/退出登录等不能污染全局 token 的用例。"""
    created: list[HttpClient] = []

    def _make() -> HttpClient:
        http = HttpClient(base_url, timeout=CONFIG.get("timeout", 15), verify=CONFIG.get("verify_ssl", False))
        created.append(http)
        return http

    yield _make
    for http in created:
        http.clear_token()


@pytest.fixture(scope="session")
def db() -> DBClient:
    client = DBClient()
    yield client
    client.close()


@pytest.fixture(scope="session", autouse=True)
def prepare_test_env(db: DBClient):
    """用例执行前后各清理一次测试数据，保证可重复执行。"""
    cleanup_test_data(db)
    yield
    cleanup_test_data(db)


# ---------------------------------------------------------------- API fixtures
@pytest.fixture(scope="session")
def auth_api(client: HttpClient) -> AuthApi:
    return AuthApi(client)


@pytest.fixture(scope="session")
def user_api(client: HttpClient) -> UserApi:
    return UserApi(client)


@pytest.fixture(scope="session")
def role_api(client: HttpClient) -> RoleApi:
    return RoleApi(client)


@pytest.fixture(scope="session")
def dept_api(client: HttpClient) -> DeptApi:
    return DeptApi(client)


@pytest.fixture(scope="session")
def menu_api(client: HttpClient) -> MenuApi:
    return MenuApi(client)


@pytest.fixture(scope="session")
def post_api(client: HttpClient) -> PostApi:
    return PostApi(client)


@pytest.fixture(scope="session")
def dict_type_api(client: HttpClient) -> DictTypeApi:
    return DictTypeApi(client)


@pytest.fixture(scope="session")
def dict_data_api(client: HttpClient) -> DictDataApi:
    return DictDataApi(client)


@pytest.fixture(scope="session")
def config_api(client: HttpClient) -> ConfigApi:
    return ConfigApi(client)


@pytest.fixture(scope="session")
def notice_api(client: HttpClient) -> NoticeApi:
    return NoticeApi(client)


@pytest.fixture(scope="session")
def profile_api(client: HttpClient) -> ProfileApi:
    return ProfileApi(client)


@pytest.fixture(scope="session")
def monitor_api(client: HttpClient) -> MonitorApi:
    return MonitorApi(client)
