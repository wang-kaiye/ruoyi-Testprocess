"""功能用例执行器：把 110 条功能用例真正跑一遍，并记录实际结果。

设计说明：
- 用例数据在 functional/cases/*.yaml，一条用例对应这里一个 check 函数；
- 接口类用例通过 HTTP + 数据库断言执行，等价于「用 Postman 绕过前端做功能验证」；
- 页面元素类用例用 Selenium + Chrome 执行；
- 执行结果写回 Excel，失败项进入缺陷清单，不伪造「通过」。
"""
from __future__ import annotations

import sys
import time
import uuid
from pathlib import Path
from typing import Any, Callable

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "autotest"))

from utils.config_util import CONFIG  # noqa: E402
from utils.data_util import unique_suffix  # noqa: E402
from utils.db_util import DBClient  # noqa: E402
from utils.factory_util import (  # noqa: E402
    build_config_payload,
    build_dept_payload,
    build_dict_data_payload,
    build_dict_type_payload,
    build_menu_payload,
    build_post_payload,
    build_role_payload,
    build_user_payload,
)
from utils.cleanup_util import cleanup_test_data  # noqa: E402

BASE_URL = CONFIG["base_url"]
FRONTEND_URL = "http://127.0.0.1:1024"
ADMIN = CONFIG["account"]["admin"]
RY = CONFIG["account"]["ry"]
CHROMEDRIVER = ROOT / "tools" / "chromedriver" / "chromedriver-win64" / "chromedriver.exe"

CHECKS: dict[str, Callable[["Context"], dict[str, Any]]] = {}


def check(name: str):
    def wrapper(fn):
        CHECKS[name] = fn
        return fn

    return wrapper


def ok(actual: str, evidence: str = "") -> dict[str, Any]:
    return {"passed": True, "actual": actual, "evidence": evidence}


def bad(actual: str, evidence: str = "") -> dict[str, Any]:
    return {"passed": False, "actual": actual, "evidence": evidence}


def brief(resp: requests.Response, limit: int = 220) -> str:
    body = resp.text.replace("\n", " ")
    if len(body) > limit:
        body = body[:limit] + "..."
    return f"HTTP {resp.status_code} | {body}"


def code_of(resp: requests.Response) -> int:
    try:
        return int(resp.json().get("code"))
    except Exception:  # noqa: BLE001
        return -1


def msg_of(resp: requests.Response) -> str:
    try:
        return str(resp.json().get("msg", ""))
    except Exception:  # noqa: BLE001
        return resp.text[:200]


def rejected(resp: requests.Response, keywords: tuple[str, ...], label: str) -> dict[str, Any]:
    """期望被拒绝：业务码非 200 且提示命中关键字。"""
    if code_of(resp) == 200:
        return bad(f"{label} 未被拒绝：{brief(resp)}")
    msg = msg_of(resp)
    if keywords and not any(k in msg for k in keywords):
        return bad(f"{label} 被拒绝但提示不符：{brief(resp)}")
    return ok(f"{label} 被拒绝：{msg}")


class Context:
    def __init__(self) -> None:
        self.admin = requests.Session()
        self.admin.headers.update({"Content-Type": "application/json;charset=UTF-8"})
        login = self.admin.post(f"{BASE_URL}/login", json={"username": ADMIN["username"], "password": ADMIN["password"]})
        token = login.json().get("token")
        if not token:
            raise RuntimeError(f"admin 登录失败: {login.text}")
        self.admin.headers["Authorization"] = f"Bearer {token}"

        self.ry = requests.Session()
        ry_login = self.ry.post(f"{BASE_URL}/login", json={"username": RY["username"], "password": RY["password"]})
        ry_token = ry_login.json().get("token")
        if ry_token:
            self.ry.headers["Authorization"] = f"Bearer {ry_token}"

        self.db = DBClient()
        self._driver = None
        self._restricted = None
        self.created: list[str] = []

    # ------------------------------------------------------------------ HTTP
    def get(self, path: str, **kw):
        return self.admin.get(f"{BASE_URL}{path}", timeout=15, **kw)

    def post(self, path: str, **kw):
        return self.admin.post(f"{BASE_URL}{path}", timeout=15, **kw)

    def put(self, path: str, **kw):
        return self.admin.put(f"{BASE_URL}{path}", timeout=15, **kw)

    def delete(self, path: str, **kw):
        return self.admin.delete(f"{BASE_URL}{path}", timeout=15, **kw)

    # ------------------------------------------------------------------- DB
    def one(self, sql: str, params=None):
        return self.db.query_one(sql, params)

    def all(self, sql: str, params=None):
        return self.db.query_all(sql, params)

    def value(self, sql: str, params=None):
        return self.db.query_value(sql, params)

    # ---------------------------------------------------------------- driver
    def driver(self):
        if self._driver is None:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.chrome.service import Service

            opts = Options()
            opts.add_argument("--headless=new")
            opts.add_argument("--disable-gpu")
            opts.add_argument("--no-sandbox")
            opts.add_argument("--window-size=1440,900")
            opts.add_argument("--lang=zh-CN")
            self._driver = webdriver.Chrome(service=Service(str(CHROMEDRIVER)), options=opts)
            self._driver.set_page_load_timeout(30)
        return self._driver

    def close(self) -> None:
        if self._driver is not None:
            try:
                self._driver.quit()
            except Exception:  # noqa: BLE001
                pass
            self._driver = None
        cleanup_test_data(self.db)
        self.db.close()

    # ------------------------------------------------------------- factories
    def user(self, **over) -> dict:
        return build_user_payload(**over)

    def role(self, **over) -> dict:
        return build_role_payload(**over)

    def dept(self, **over) -> dict:
        return build_dept_payload(**over)

    def menu(self, **over) -> dict:
        return build_menu_payload(**over)

    def post_payload(self, **over) -> dict:
        return build_post_payload(**over)

    def restricted(self) -> requests.Session:
        """创建一个没有任何菜单权限的受限账号，用于越权测试。

        注意：若依初始化脚本里的 ry（普通角色）其实被授予了全部菜单，
        直接拿 ry 测越权会误报「越权成功」，所以这里专门造一个空权限角色。
        """
        if self._restricted is not None:
            return self._restricted
        role = build_role_payload(menuIds=[])
        self.post("/system/role", json=role)
        rid = self.value("select role_id from sys_role where role_key=%s", (role["roleKey"],))
        user = build_user_payload(roleIds=[rid])
        self.post("/system/user", json=user)
        login = requests.post(
            f"{BASE_URL}/login",
            json={"username": user["userName"], "password": user["password"]},
            timeout=15,
        ).json()
        session = requests.Session()
        session.headers["Authorization"] = "Bearer " + login["token"]
        self._restricted = session
        return session


# ============================================================ 登录认证
@check("login_success")
def _(ctx: Context):
    r = requests.post(f"{BASE_URL}/login", json={"username": ADMIN["username"], "password": ADMIN["password"]}, timeout=15)
    body = r.json()
    if body.get("code") == 200 and body.get("token"):
        return ok(f"登录成功，token 长度 {len(body['token'])}")
    return bad(f"登录失败：{brief(r)}")


@check("login_wrong_password")
def _(ctx: Context):
    r = requests.post(f"{BASE_URL}/login", json={"username": "admin", "password": "wrong_password"}, timeout=15)
    return rejected(r, ("用户不存在/密码错误",), "错误密码登录")


@check("login_user_not_exist")
def _(ctx: Context):
    r = requests.post(f"{BASE_URL}/login", json={"username": "at_no_such_user", "password": "admin123"}, timeout=15)
    return rejected(r, ("用户不存在/密码错误",), "不存在账号登录")


@check("login_empty_username")
def _(ctx: Context):
    r = requests.post(f"{BASE_URL}/login", json={"username": "", "password": "admin123"}, timeout=15)
    return rejected(r, ("用户不存在/密码错误", "账号"), "空账号登录")


@check("login_empty_password")
def _(ctx: Context):
    r = requests.post(f"{BASE_URL}/login", json={"username": "admin", "password": ""}, timeout=15)
    return rejected(r, ("用户不存在/密码错误", "密码"), "空密码登录")


@check("login_case_sensitive")
def _(ctx: Context):
    r = requests.post(f"{BASE_URL}/login", json={"username": "admin", "password": "ADMIN123"}, timeout=15)
    return rejected(r, ("用户不存在/密码错误",), "大写密码登录")


@check("login_lock_after_failures")
def _(ctx: Context):
    payload = ctx.user()
    r = ctx.post("/system/user", json=payload)
    if code_of(r) != 200:
        return bad(f"准备测试用户失败：{brief(r)}")
    for _ in range(5):
        requests.post(f"{BASE_URL}/login", json={"username": payload["userName"], "password": "Wrong@123"}, timeout=15)
    r = requests.post(f"{BASE_URL}/login", json={"username": payload["userName"], "password": payload["password"]}, timeout=15)
    if code_of(r) == 200:
        return bad(f"连续 5 次失败后仍可登录：{brief(r)}")
    if "封禁" in msg_of(r) or "锁定" in msg_of(r):
        return ok(f"账号已锁定：{msg_of(r)}")
    return bad(f"登录被拒但提示不是锁定：{brief(r)}")


@check("logout_invalidates_token")
def _(ctx: Context):
    s = requests.Session()
    login = s.post(f"{BASE_URL}/login", json={"username": "admin", "password": "admin123"}, timeout=15).json()
    s.headers["Authorization"] = "Bearer " + login["token"]
    s.post(f"{BASE_URL}/logout", timeout=15)
    r = s.get(f"{BASE_URL}/getInfo", timeout=15)
    if code_of(r) == 401:
        return ok("退出后原 token 返回 401")
    return bad(f"退出后 token 仍可用：{brief(r)}")


@check("access_without_token")
def _(ctx: Context):
    r = requests.get(f"{BASE_URL}/getInfo", timeout=15)
    if code_of(r) == 401:
        return ok("未登录访问返回 401")
    return bad(f"未登录访问未被拦截：{brief(r)}")


@check("admin_routers")
def _(ctx: Context):
    r = ctx.get("/getRouters")
    data = r.json().get("data") or []
    names = {item.get("name") for item in data}
    if data and "System" in names:
        return ok(f"菜单路由 {len(data)} 个，包含 System")
    return bad(f"菜单路由异常：{brief(r)}")


@check("disabled_user_login")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    row = ctx.one("select user_id from sys_user where user_name=%s", (payload["userName"],))
    ctx.put("/system/user/changeStatus", json={"userId": row["user_id"], "status": "1"})
    r = requests.post(f"{BASE_URL}/login", json={"username": payload["userName"], "password": payload["password"]}, timeout=15)
    if code_of(r) == 200:
        return bad(f"停用用户仍可登录：{brief(r)}")
    if "封禁" in msg_of(r) or "停用" in msg_of(r):
        return ok(f"停用用户登录被拒：{msg_of(r)}")
    return bad(f"登录被拒但提示异常：{brief(r)}")


@check("ui_login_page")
def _(ctx: Context):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait

    d = ctx.driver()
    d.get(FRONTEND_URL)
    WebDriverWait(d, 15).until(lambda x: len(x.find_elements(By.CSS_SELECTOR, "input")) >= 2)
    inputs = d.find_elements(By.CSS_SELECTOR, "input")
    pwd = [i for i in inputs if i.get_attribute("type") == "password"]
    btn = d.find_elements(By.CSS_SELECTOR, ".el-button--primary")
    remember = [c for c in d.find_elements(By.CSS_SELECTOR, "input[type=checkbox]")]
    shot = ROOT / "docs" / "功能测试" / "screenshots" / "login-page.png"
    shot.parent.mkdir(parents=True, exist_ok=True)
    d.save_screenshot(str(shot))
    if len(inputs) >= 2 and pwd and btn and remember:
        return ok(f"输入框 {len(inputs)} 个、密码框已遮挡、登录按钮存在、记住密码存在", str(shot))
    return bad(f"登录页元素缺失：inputs={len(inputs)}, pwd={len(pwd)}, btn={len(btn)}, remember={len(remember)}", str(shot))


# ============================================================ 用户管理
@check("user_list_structure")
def _(ctx: Context):
    r = ctx.get("/system/user/list", params={"pageNum": 1, "pageSize": 10})
    body = r.json()
    if "total" in body and "rows" in body and len(body["rows"]) <= 10:
        return ok(f"total={body['total']}, rows={len(body['rows'])}")
    return bad(f"分页结构异常：{brief(r)}")


@check("user_filter_username")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    r = ctx.get("/system/user/list", params={"pageNum": 1, "pageSize": 10, "userName": payload["userName"]})
    rows = r.json().get("rows", [])
    if len(rows) == 1 and rows[0]["userName"] == payload["userName"]:
        return ok("按账号精确查询命中 1 条")
    return bad(f"查询结果异常：{brief(r)}")


@check("user_filter_phone")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    r = ctx.get("/system/user/list", params={"pageNum": 1, "pageSize": 10, "phonenumber": payload["phonenumber"]})
    rows = r.json().get("rows", [])
    if any(row["phonenumber"] == payload["phonenumber"] for row in rows):
        return ok("按手机号查询命中目标用户")
    return bad(f"未按手机号命中：{brief(r)}")


@check("user_filter_status")
def _(ctx: Context):
    r = ctx.get("/system/user/list", params={"pageNum": 1, "pageSize": 50, "status": "0"})
    rows = r.json().get("rows", [])
    if rows and all(row["status"] == "0" for row in rows):
        return ok(f"状态筛选返回 {len(rows)} 条，全部为正常")
    return bad(f"状态筛选结果异常：{brief(r)}")


@check("user_filter_dept")
def _(ctx: Context):
    r = ctx.get("/system/user/list", params={"pageNum": 1, "pageSize": 50, "deptId": 103})
    rows = r.json().get("rows", [])
    if rows:
        return ok(f"部门筛选返回 {len(rows)} 条")
    return bad(f"部门筛选无结果：{brief(r)}")


@check("user_empty_result")
def _(ctx: Context):
    r = ctx.get("/system/user/list", params={"pageNum": 1, "pageSize": 10, "userName": "at_not_exist_zzz"})
    body = r.json()
    if body.get("rows") == [] and int(body.get("total", -1)) == 0:
        return ok("空结果返回 rows=[], total=0")
    return bad(f"空结果异常：{brief(r)}")


@check("user_create_success")
def _(ctx: Context):
    payload = ctx.user()
    r = ctx.post("/system/user", json=payload)
    row = ctx.one("select * from sys_user where user_name=%s", (payload["userName"],))
    if code_of(r) == 200 and row and row["del_flag"] == "0":
        return ok(f"新增成功，userId={row['user_id']}")
    return bad(f"新增失败或未落库：{brief(r)}")


@check("user_create_username_required")
def _(ctx: Context):
    return rejected(ctx.post("/system/user", json=ctx.user(userName="")), ("用户账号不能为空",), "空账号新增")


@check("user_create_username_len1")
def _(ctx: Context):
    import random
    import string

    username = random.choice(string.ascii_lowercase)
    payload = ctx.user(userName=username)
    r = ctx.post("/system/user", json=payload)
    uid = ctx.value("select user_id from sys_user where user_name=%s", (username,))
    if uid:
        ctx.db.execute("delete from sys_user_role where user_id=%s", (uid,))
        ctx.db.execute("delete from sys_user where user_id=%s", (uid,))
    return ok("1 位账号新增成功") if code_of(r) == 200 else bad(f"1 位账号被拒绝：{brief(r)}")


@check("user_create_username_len30")
def _(ctx: Context):
    payload = ctx.user(userName="at_" + unique_suffix(20))
    r = ctx.post("/system/user", json=payload)
    return ok(f"30 位账号新增成功") if code_of(r) == 200 else bad(f"30 位账号被拒绝：{brief(r)}")


@check("user_create_username_len31")
def _(ctx: Context):
    return rejected(ctx.post("/system/user", json=ctx.user(userName="a" * 31)), ("长度不能超过30",), "31 位账号新增")


@check("user_create_username_special")
def _(ctx: Context):
    r = ctx.post("/system/user", json=ctx.user(userName="at_@#$" + unique_suffix(3)))
    if code_of(r) == 200:
        return bad(f"特殊字符账号被接受：{brief(r)}")
    return ok(f"特殊字符账号被拒绝：{msg_of(r)}")


@check("user_create_username_duplicate")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    r = ctx.post("/system/user", json=ctx.user(userName=payload["userName"]))
    return rejected(r, ("登录账号已存在",), "重复账号新增")


@check("user_create_nickname_required")
def _(ctx: Context):
    r = ctx.post("/system/user", json=ctx.user(nickName=""))
    if code_of(r) == 200:
        return bad(f"空昵称被接受：{brief(r)}")
    if "昵称" not in msg_of(r):
        return bad(f"空昵称被拒但提示不友好：{msg_of(r)}")
    return ok(f"被拒绝：{msg_of(r)}")


@check("user_create_password_required")
def _(ctx: Context):
    r = ctx.post("/system/user", json=ctx.user(password=""))
    if code_of(r) == 200:
        return bad(f"空密码被接受：{brief(r)}")
    return ok(f"空密码被拒绝：{msg_of(r)}")


@check("user_create_password_len4")
def _(ctx: Context):
    r = ctx.post("/system/user", json=ctx.user(password="Abc1"))
    if code_of(r) == 200:
        return bad(f"4 位密码被接受：{brief(r)}")
    return ok(f"4 位密码被拒绝：{msg_of(r)}")


@check("user_create_password_len20")
def _(ctx: Context):
    r = ctx.post("/system/user", json=ctx.user(password="Aa1@" + "x" * 16))
    return ok("20 位密码新增成功") if code_of(r) == 200 else bad(f"20 位密码被拒：{brief(r)}")


@check("user_create_phone_len10")
def _(ctx: Context):
    r = ctx.post("/system/user", json=ctx.user(phonenumber="1380000000"))
    if code_of(r) == 200:
        return bad(f"10 位手机号被接受：{brief(r)}")
    return ok(f"10 位手机号被拒绝：{msg_of(r)}")


@check("user_create_phone_len12")
def _(ctx: Context):
    return rejected(ctx.post("/system/user", json=ctx.user(phonenumber="138000000000")), ("手机号码长度",), "12 位手机号新增")


@check("user_create_phone_duplicate")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    r = ctx.post("/system/user", json=ctx.user(phonenumber=payload["phonenumber"]))
    return rejected(r, ("手机号码已存在",), "重复手机号新增")


@check("user_create_email_invalid")
def _(ctx: Context):
    return rejected(ctx.post("/system/user", json=ctx.user(email="not-an-email")), ("邮箱格式",), "非法邮箱新增")


@check("user_create_email_duplicate")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    r = ctx.post("/system/user", json=ctx.user(email=payload["email"]))
    return rejected(r, ("邮箱账号已存在", "邮箱已存在"), "重复邮箱新增")


@check("user_create_role_relation")
def _(ctx: Context):
    payload = ctx.user(roleIds=[2])
    ctx.post("/system/user", json=payload)
    row = ctx.one("select user_id from sys_user where user_name=%s", (payload["userName"],))
    rel = ctx.all("select role_id from sys_user_role where user_id=%s", (row["user_id"],))
    if [r["role_id"] for r in rel] == [2]:
        return ok("sys_user_role 写入角色 2")
    return bad(f"角色关联异常：{rel}")


@check("user_create_remark_500")
def _(ctx: Context):
    r = ctx.post("/system/user", json=ctx.user(remark="测" * 500))
    return ok("500 字备注新增成功") if code_of(r) == 200 else bad(f"500 字备注被拒：{brief(r)}")


@check("user_create_double_submit")
def _(ctx: Context):
    payload = ctx.user()
    r1 = ctx.post("/system/user", json=payload)
    r2 = ctx.post("/system/user", json=payload)
    count = ctx.value("select count(*) from sys_user where user_name=%s", (payload["userName"],))
    if code_of(r1) == 200 and code_of(r2) != 200 and count == 1:
        return ok("第一次成功、第二次提示重复，库中仅 1 条")
    return bad(f"双击提交异常：first={code_of(r1)}, second={code_of(r2)}, count={count}")


@check("user_create_password_encrypted")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    pwd = ctx.value("select password from sys_user where user_name=%s", (payload["userName"],))
    if pwd and pwd != payload["password"] and pwd.startswith("$2"):
        return ok(f"密码为 BCrypt 哈希：{pwd[:12]}...")
    return bad(f"密码存储异常：{pwd}")


@check("user_update_nickname")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    row = ctx.one("select * from sys_user where user_name=%s", (payload["userName"],))
    data = ctx.get(f"/system/user/{row['user_id']}").json()["data"]
    data["nickName"] = "修改后的昵称"
    r = ctx.put("/system/user", json=data)
    nick = ctx.value("select nick_name from sys_user where user_id=%s", (row["user_id"],))
    if code_of(r) == 200 and nick == "修改后的昵称":
        return ok("昵称修改成功并落库")
    return bad(f"修改失败：{brief(r)}")


@check("user_update_username_duplicate")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    row = ctx.one("select * from sys_user where user_name=%s", (payload["userName"],))
    data = ctx.get(f"/system/user/{row['user_id']}").json()["data"]
    data["userName"] = "admin"
    r = ctx.put("/system/user", json=data)
    return rejected(r, ("登录账号已存在",), "修改为重复账号")


@check("user_update_not_exist")
def _(ctx: Context):
    payload = ctx.user(userId=99999999)
    r = ctx.put("/system/user", json=payload)
    if code_of(r) == 200:
        return bad(f"修改不存在用户居然成功：{brief(r)}")
    if "用户不存在" in msg_of(r):
        return ok(f"返回用户不存在：{msg_of(r)}")
    return bad(f"返回错误但提示不明确：{msg_of(r)}")


@check("user_delete_soft")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    uid = ctx.value("select user_id from sys_user where user_name=%s", (payload["userName"],))
    r = ctx.delete(f"/system/user/{uid}")
    flag = ctx.value("select del_flag from sys_user where user_id=%s", (uid,))
    if code_of(r) == 200 and flag == "2":
        return ok("删除成功，del_flag=2")
    return bad(f"删除异常：{brief(r)}, del_flag={flag}")


@check("user_delete_not_in_list")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    uid = ctx.value("select user_id from sys_user where user_name=%s", (payload["userName"],))
    ctx.delete(f"/system/user/{uid}")
    rows = ctx.get("/system/user/list", params={"pageNum": 1, "pageSize": 10, "userName": payload["userName"]}).json()["rows"]
    return ok("删除后列表不再返回") if rows == [] else bad(f"删除后仍出现在列表：{rows}")


@check("user_delete_self")
def _(ctx: Context):
    r = ctx.delete("/system/user/1")
    if code_of(r) == 200:
        return bad(f"当前登录用户被删除：{brief(r)}")
    return ok(f"删除自己被拦截：{msg_of(r)}")


@check("user_delete_not_exist")
def _(ctx: Context):
    r = ctx.delete("/system/user/99999999")
    if code_of(r) == 200:
        return ok("删除不存在用户返回幂等成功")
    if "用户不存在" in msg_of(r):
        return ok(f"返回用户不存在：{msg_of(r)}")
    return bad(f"返回错误但提示不明确：{msg_of(r)}")


@check("user_disable")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    uid = ctx.value("select user_id from sys_user where user_name=%s", (payload["userName"],))
    r = ctx.put("/system/user/changeStatus", json={"userId": uid, "status": "1"})
    status = ctx.value("select status from sys_user where user_id=%s", (uid,))
    if code_of(r) == 200 and status == "1":
        return ok("停用成功，status=1")
    return bad(f"停用异常：{brief(r)}, status={status}")


@check("user_enable")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    uid = ctx.value("select user_id from sys_user where user_name=%s", (payload["userName"],))
    ctx.put("/system/user/changeStatus", json={"userId": uid, "status": "1"})
    r = ctx.put("/system/user/changeStatus", json={"userId": uid, "status": "0"})
    status = ctx.value("select status from sys_user where user_id=%s", (uid,))
    if code_of(r) == 200 and status == "0":
        return ok("启用成功，status=0")
    return bad(f"启用异常：{brief(r)}, status={status}")


@check("user_reset_password")
def _(ctx: Context):
    payload = ctx.user()
    ctx.post("/system/user", json=payload)
    uid = ctx.value("select user_id from sys_user where user_name=%s", (payload["userName"],))
    ctx.put("/system/user/resetPwd", json={"userId": uid, "password": "Reset@123456"})
    new_login = requests.post(f"{BASE_URL}/login", json={"username": payload["userName"], "password": "Reset@123456"}, timeout=15)
    old_login = requests.post(f"{BASE_URL}/login", json={"username": payload["userName"], "password": payload["password"]}, timeout=15)
    if code_of(new_login) == 200 and code_of(old_login) != 200:
        return ok("新密码登录成功，旧密码失效")
    return bad(f"重置密码异常：new={code_of(new_login)}, old={code_of(old_login)}")


@check("user_export_excel")
def _(ctx: Context):
    r = ctx.post("/system/user/export", data={"pageNum": 1, "pageSize": 10})
    ctype = r.headers.get("Content-Type", "")
    if r.status_code == 200 and ("spreadsheet" in ctype or "excel" in ctype or "octet-stream" in ctype):
        return ok(f"返回文件流，Content-Type={ctype}, 大小={len(r.content)}")
    return bad(f"导出异常：HTTP {r.status_code}, Content-Type={ctype}")


@check("user_import_template")
def _(ctx: Context):
    r = ctx.post("/system/user/importTemplate")
    ctype = r.headers.get("Content-Type", "")
    if r.status_code == 200 and len(r.content) > 1000 and "html" not in ctype:
        return ok(f"返回模板文件，大小={len(r.content)}")
    return bad(f"模板下载异常：HTTP {r.status_code}, type={ctype}, size={len(r.content)}")


@check("user_import_invalid_file")
def _(ctx: Context):
    files = {"file": ("test.txt", b"not an excel file", "text/plain")}
    r = ctx.post("/system/user/importData", params={"updateSupport": "false"}, files=files)
    if code_of(r) == 200:
        return bad(f"非 Excel 文件导入未被拒绝：{brief(r)}")
    msg = msg_of(r)
    if any(k in msg for k in ("格式", "Excel", "excel", "文件")):
        return ok(f"非 Excel 文件被拒绝：{msg}")
    return bad(f"被拒绝但抛的是系统异常：{msg}")


@check("user_forbidden_list")
def _(ctx: Context):
    r = ctx.restricted().get(f"{BASE_URL}/system/user/list", params={"pageNum": 1, "pageSize": 10}, timeout=15)
    if code_of(r) in (401, 403):
        return ok(f"无权限账号被拦截：HTTP {r.status_code}, {msg_of(r)}")
    return bad(f"无权限账号可访问用户列表：{brief(r)}")


# ============================================================ 角色管理
@check("role_list_structure")
def _(ctx: Context):
    r = ctx.get("/system/role/list", params={"pageNum": 1, "pageSize": 10})
    body = r.json()
    if "total" in body and "rows" in body and len(body["rows"]) <= 10:
        return ok(f"total={body['total']}, rows={len(body['rows'])}")
    return bad(f"分页结构异常：{brief(r)}")


@check("role_filter_name")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rows = ctx.get("/system/role/list", params={"roleName": payload["roleName"]}).json()["rows"]
    if any(row["roleName"] == payload["roleName"] for row in rows):
        return ok("按角色名称命中")
    return bad(f"未命中：{rows}")


@check("role_filter_key")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rows = ctx.get("/system/role/list", params={"roleKey": payload["roleKey"]}).json()["rows"]
    if len(rows) == 1 and rows[0]["roleKey"] == payload["roleKey"]:
        return ok("按权限字符精确命中")
    return bad(f"未命中：{rows}")


@check("role_create_success")
def _(ctx: Context):
    payload = ctx.role()
    r = ctx.post("/system/role", json=payload)
    row = ctx.one("select * from sys_role where role_key=%s", (payload["roleKey"],))
    if code_of(r) == 200 and row and row["status"] == "0":
        return ok(f"新增成功，roleId={row['role_id']}")
    return bad(f"新增失败：{brief(r)}")


@check("role_create_name_required")
def _(ctx: Context):
    return rejected(ctx.post("/system/role", json=ctx.role(roleName="")), ("角色名称不能为空",), "空角色名新增")


@check("role_create_name_duplicate")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    return rejected(ctx.post("/system/role", json=ctx.role(roleName=payload["roleName"])), ("角色名称已存在",), "重复角色名新增")


@check("role_create_key_required")
def _(ctx: Context):
    return rejected(ctx.post("/system/role", json=ctx.role(roleKey="")), ("权限字符不能为空",), "空权限字符新增")


@check("role_create_key_duplicate")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    return rejected(ctx.post("/system/role", json=ctx.role(roleKey=payload["roleKey"])), ("角色权限已存在",), "重复权限字符新增")


@check("role_create_menu_relation")
def _(ctx: Context):
    payload = ctx.role(menuIds=[1])
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    rows = ctx.all("select menu_id from sys_role_menu where role_id=%s", (rid,))
    if [r["menu_id"] for r in rows] == [1]:
        return ok("sys_role_menu 写入菜单 1")
    return bad(f"菜单关联异常：{rows}")


@check("role_menu_treeselect")
def _(ctx: Context):
    r = ctx.get("/system/menu/roleMenuTreeselect/2")
    body = r.json()
    if "menus" in body and "checkedKeys" in body and body["menus"]:
        return ok(f"菜单树 {len(body['menus'])} 个根节点，checkedKeys={len(body['checkedKeys'])} 个")
    return bad(f"菜单树异常：{brief(r)}")


@check("role_datascope_custom")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    r = ctx.put("/system/role/dataScope", json={"roleId": rid, "dataScope": "2", "deptIds": [100, 101]})
    rows = ctx.all("select dept_id from sys_role_dept where role_id=%s order by dept_id", (rid,))
    if code_of(r) == 200 and [x["dept_id"] for x in rows] == [100, 101]:
        return ok("自定义数据权限写入部门 100、101")
    return bad(f"数据权限异常：{brief(r)}, rows={rows}")


@check("role_datascope_all")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    ctx.put("/system/role/dataScope", json={"roleId": rid, "dataScope": "2", "deptIds": [100]})
    r = ctx.put("/system/role/dataScope", json={"roleId": rid, "dataScope": "1", "deptIds": []})
    rows = ctx.all("select dept_id from sys_role_dept where role_id=%s", (rid,))
    if code_of(r) == 200 and rows == []:
        return ok("切换全部数据权限后部门关联清空")
    return bad(f"清空异常：{brief(r)}, rows={rows}")


@check("role_allocated_list")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    r = ctx.get("/system/role/authUser/allocatedList", params={"roleId": rid, "pageNum": 1, "pageSize": 5})
    body = r.json()
    if "total" in body and "rows" in body:
        return ok(f"已分配列表 total={body['total']}")
    return bad(f"已分配列表异常：{brief(r)}")


@check("role_unallocated_list")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    r = ctx.get("/system/role/authUser/unallocatedList", params={"roleId": rid, "pageNum": 1, "pageSize": 5})
    body = r.json()
    if "total" in body and "rows" in body:
        return ok(f"未分配列表 total={body['total']}")
    return bad(f"未分配列表异常：{brief(r)}")


@check("role_disable")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    r = ctx.put("/system/role/changeStatus", json={"roleId": rid, "status": "1"})
    status = ctx.value("select status from sys_role where role_id=%s", (rid,))
    if code_of(r) == 200 and status == "1":
        return ok("停用成功，status=1")
    return bad(f"停用异常：{brief(r)}, status={status}")


@check("role_update_name")
def _(ctx: Context):
    payload = ctx.role(menuIds=[1])
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    data = ctx.get(f"/system/role/{rid}").json()["data"]
    data["roleName"] = "AT_修改后的角色"
    data["menuIds"] = [1]
    r = ctx.put("/system/role", json=data)
    name = ctx.value("select role_name from sys_role where role_id=%s", (rid,))
    if code_of(r) == 200 and name == "AT_修改后的角色":
        return ok("角色名称修改成功并落库")
    return bad(f"修改异常：{brief(r)}")


@check("role_delete_soft")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    r = ctx.delete(f"/system/role/{rid}")
    flag = ctx.value("select del_flag from sys_role where role_id=%s", (rid,))
    if code_of(r) == 200 and flag == "2":
        return ok("删除成功，del_flag=2")
    return bad(f"删除异常：{brief(r)}, del_flag={flag}")


@check("role_delete_assigned")
def _(ctx: Context):
    payload = ctx.role()
    ctx.post("/system/role", json=payload)
    rid = ctx.value("select role_id from sys_role where role_key=%s", (payload["roleKey"],))
    ctx.post("/system/user", json=ctx.user(roleIds=[rid]))
    r = ctx.delete(f"/system/role/{rid}")
    if code_of(r) == 200:
        return bad(f"已分配角色被删除：{brief(r)}")
    if "已分配" in msg_of(r):
        return ok(f"删除被拦截：{msg_of(r)}")
    return bad(f"被拦截但提示异常：{msg_of(r)}")


@check("role_forbidden_list")
def _(ctx: Context):
    r = ctx.restricted().get(f"{BASE_URL}/system/role/list", params={"pageNum": 1, "pageSize": 10}, timeout=15)
    if code_of(r) in (401, 403):
        return ok(f"无权限账号被拦截：HTTP {r.status_code}, {msg_of(r)}")
    return bad(f"无权限账号可访问角色列表：{brief(r)}")


@check("role_delete_not_exist")
def _(ctx: Context):
    r = ctx.delete("/system/role/99999999")
    if code_of(r) == 500 and ("不存在" in msg_of(r) or "失败" in msg_of(r)):
        return ok(f"返回业务错误：{msg_of(r)}")
    if code_of(r) == 200:
        return ok("删除不存在角色返回幂等成功")
    return bad(f"返回异常：{brief(r)}")


# ============================================================ 部门管理
@check("dept_tree")
def _(ctx: Context):
    body = ctx.get("/system/dept/list").json()
    data = body.get("data") or []
    ids = {d["deptId"] for d in data}
    if len(data) >= 10 and 100 in ids:
        return ok(f"部门 {len(data)} 个，包含根部门 100")
    return bad(f"部门数据异常：{brief(ctx.get('/system/dept/list'))}")


@check("dept_filter_name")
def _(ctx: Context):
    payload = ctx.dept()
    ctx.post("/system/dept", json=payload)
    data = ctx.get("/system/dept/list", params={"deptName": payload["deptName"]}).json()["data"]
    if any(d["deptName"] == payload["deptName"] for d in data):
        return ok("按名称命中部门")
    return bad(f"未命中：{data}")


@check("dept_create_success")
def _(ctx: Context):
    payload = ctx.dept()
    r = ctx.post("/system/dept", json=payload)
    row = ctx.one("select * from sys_dept where dept_name=%s", (payload["deptName"],))
    if code_of(r) == 200 and row and row["ancestors"] == "0,100":
        return ok(f"新增成功，ancestors={row['ancestors']}")
    return bad(f"新增异常：{brief(r)}")


@check("dept_create_child_ancestors")
def _(ctx: Context):
    parent = ctx.dept()
    ctx.post("/system/dept", json=parent)
    pid = ctx.value("select dept_id from sys_dept where dept_name=%s", (parent["deptName"],))
    child = ctx.dept(parentId=pid, deptName=f"AT_子部门_{pid}")
    ctx.post("/system/dept", json=child)
    row = ctx.one("select * from sys_dept where dept_name=%s", (child["deptName"],))
    if row and row["ancestors"] == f"0,100,{pid}":
        return ok(f"子部门 ancestors={row['ancestors']}")
    return bad(f"ancestors 异常：{row}")


@check("dept_create_name_required")
def _(ctx: Context):
    return rejected(ctx.post("/system/dept", json=ctx.dept(deptName="")), ("部门名称不能为空",), "空部门名新增")


@check("dept_create_name_duplicate")
def _(ctx: Context):
    payload = ctx.dept()
    ctx.post("/system/dept", json=payload)
    return rejected(ctx.post("/system/dept", json=ctx.dept(deptName=payload["deptName"])), ("部门名称已存在",), "同级重名新增")


@check("dept_create_same_name_diff_parent")
def _(ctx: Context):
    name = f"AT_同名部门_{unique_suffix(4)}"
    r1 = ctx.post("/system/dept", json=ctx.dept(parentId=100, deptName=name))
    r2 = ctx.post("/system/dept", json=ctx.dept(parentId=101, deptName=name))
    if code_of(r1) == 200 and code_of(r2) == 200:
        return ok("不同父级下同名部门均新增成功")
    return bad(f"不同父级同名异常：first={code_of(r1)}, second={code_of(r2)}")


@check("dept_update_name")
def _(ctx: Context):
    payload = ctx.dept()
    ctx.post("/system/dept", json=payload)
    did = ctx.value("select dept_id from sys_dept where dept_name=%s", (payload["deptName"],))
    data = ctx.get(f"/system/dept/{did}").json()["data"]
    data["deptName"] = "AT_修改后的部门"
    r = ctx.put("/system/dept", json=data)
    name = ctx.value("select dept_name from sys_dept where dept_id=%s", (did,))
    if code_of(r) == 200 and name == "AT_修改后的部门":
        return ok("部门名称修改成功并落库")
    return bad(f"修改异常：{brief(r)}")


@check("dept_parent_self")
def _(ctx: Context):
    payload = ctx.dept()
    ctx.post("/system/dept", json=payload)
    did = ctx.value("select dept_id from sys_dept where dept_name=%s", (payload["deptName"],))
    data = ctx.get(f"/system/dept/{did}").json()["data"]
    data["parentId"] = did
    r = ctx.put("/system/dept", json=data)
    if code_of(r) == 200:
        return bad(f"上级部门设为自己居然成功：{brief(r)}")
    return ok(f"被拒绝：{msg_of(r)}")


@check("dept_delete_with_child")
def _(ctx: Context):
    payload = ctx.dept()
    ctx.post("/system/dept", json=payload)
    did = ctx.value("select dept_id from sys_dept where dept_name=%s", (payload["deptName"],))
    ctx.post("/system/dept", json=ctx.dept(parentId=did, deptName=f"AT_子部门_{did}"))
    r = ctx.delete(f"/system/dept/{did}")
    if code_of(r) == 601:
        return ok(f"返回 601：{msg_of(r)}")
    return bad(f"未按 601 拦截：{brief(r)}")


@check("dept_delete_with_user")
def _(ctx: Context):
    payload = ctx.dept()
    ctx.post("/system/dept", json=payload)
    did = ctx.value("select dept_id from sys_dept where dept_name=%s", (payload["deptName"],))
    ctx.post("/system/user", json=ctx.user(deptId=did))
    r = ctx.delete(f"/system/dept/{did}")
    if code_of(r) == 601:
        return ok(f"返回 601：{msg_of(r)}")
    return bad(f"未按 601 拦截：{brief(r)}")


@check("dept_delete_soft")
def _(ctx: Context):
    payload = ctx.dept()
    ctx.post("/system/dept", json=payload)
    did = ctx.value("select dept_id from sys_dept where dept_name=%s", (payload["deptName"],))
    r = ctx.delete(f"/system/dept/{did}")
    flag = ctx.value("select del_flag from sys_dept where dept_id=%s", (did,))
    if code_of(r) == 200 and flag == "2":
        return ok("删除成功，del_flag=2")
    return bad(f"删除异常：{brief(r)}, del_flag={flag}")


@check("dept_update_sort")
def _(ctx: Context):
    payload = ctx.dept()
    ctx.post("/system/dept", json=payload)
    did = ctx.value("select dept_id from sys_dept where dept_name=%s", (payload["deptName"],))
    r = ctx.put("/system/dept/updateSort", json={"deptIds": str(did), "orderNums": "1"})
    order = ctx.value("select order_num from sys_dept where dept_id=%s", (did,))
    if code_of(r) == 200 and order == 1:
        return ok("排序更新为 1")
    return bad(f"排序异常：{brief(r)}, order={order}")


@check("dept_forbidden_list")
def _(ctx: Context):
    r = ctx.restricted().get(f"{BASE_URL}/system/dept/list", timeout=15)
    if code_of(r) in (401, 403):
        return ok(f"无权限账号被拦截：HTTP {r.status_code}, {msg_of(r)}")
    return bad(f"无权限账号可访问部门列表：{brief(r)}")


# ============================================================ 菜单管理
@check("menu_tree")
def _(ctx: Context):
    body = ctx.get("/system/menu/list").json()
    data = body.get("data") or []
    if len(data) > 10 and any(m["menuId"] == 1 for m in data):
        return ok(f"菜单 {len(data)} 条，包含系统管理")
    return bad(f"菜单数据异常：{brief(ctx.get('/system/menu/list'))}")


@check("menu_filter_name")
def _(ctx: Context):
    payload = ctx.menu()
    ctx.post("/system/menu", json=payload)
    data = ctx.get("/system/menu/list", params={"menuName": payload["menuName"]}).json()["data"]
    if any(m["menuName"] == payload["menuName"] for m in data):
        return ok("按名称命中菜单")
    return bad(f"未命中：{data}")


@check("menu_create_dir")
def _(ctx: Context):
    payload = ctx.menu(menuType="M", component=None, perms="")
    r = ctx.post("/system/menu", json=payload)
    row = ctx.one("select * from sys_menu where menu_name=%s", (payload["menuName"],))
    if code_of(r) == 200 and row and row["menu_type"] == "M":
        return ok("目录新增成功，menu_type=M")
    return bad(f"目录新增异常：{brief(r)}")


@check("menu_create_menu")
def _(ctx: Context):
    payload = ctx.menu(menuType="C")
    r = ctx.post("/system/menu", json=payload)
    row = ctx.one("select * from sys_menu where menu_name=%s", (payload["menuName"],))
    if code_of(r) == 200 and row and row["menu_type"] == "C":
        return ok("菜单新增成功，menu_type=C")
    return bad(f"菜单新增异常：{brief(r)}")


@check("menu_create_button")
def _(ctx: Context):
    parent = ctx.menu()
    ctx.post("/system/menu", json=parent)
    pid = ctx.value("select menu_id from sys_menu where menu_name=%s", (parent["menuName"],))
    payload = ctx.menu(parentId=pid, menuType="F", path="", component="", menuName=f"AT_按钮_{pid}")
    r = ctx.post("/system/menu", json=payload)
    row = ctx.one("select * from sys_menu where menu_name=%s", (payload["menuName"],))
    if code_of(r) == 200 and row and row["menu_type"] == "F":
        return ok("按钮新增成功，menu_type=F")
    return bad(f"按钮新增异常：{brief(r)}")


@check("menu_create_name_required")
def _(ctx: Context):
    return rejected(ctx.post("/system/menu", json=ctx.menu(menuName="")), ("菜单名称不能为空",), "空菜单名新增")


@check("menu_create_name_duplicate")
def _(ctx: Context):
    payload = ctx.menu()
    ctx.post("/system/menu", json=payload)
    return rejected(ctx.post("/system/menu", json=ctx.menu(menuName=payload["menuName"])), ("菜单名称已存在",), "同级重名新增")


@check("menu_create_perms")
def _(ctx: Context):
    payload = ctx.menu(perms=f"at:{unique_suffix(4)}:list")
    ctx.post("/system/menu", json=payload)
    perms = ctx.value("select perms from sys_menu where menu_name=%s", (payload["menuName"],))
    if perms == payload["perms"]:
        return ok(f"权限标识落库：{perms}")
    return bad(f"权限标识异常：{perms}")


@check("menu_update_name")
def _(ctx: Context):
    payload = ctx.menu()
    ctx.post("/system/menu", json=payload)
    mid = ctx.value("select menu_id from sys_menu where menu_name=%s", (payload["menuName"],))
    data = ctx.get(f"/system/menu/{mid}").json()["data"]
    data["menuName"] = "AT_修改后的菜单"
    r = ctx.put("/system/menu", json=data)
    name = ctx.value("select menu_name from sys_menu where menu_id=%s", (mid,))
    if code_of(r) == 200 and name == "AT_修改后的菜单":
        return ok("菜单名称修改成功")
    return bad(f"修改异常：{brief(r)}")


@check("menu_delete_with_child")
def _(ctx: Context):
    payload = ctx.menu()
    ctx.post("/system/menu", json=payload)
    mid = ctx.value("select menu_id from sys_menu where menu_name=%s", (payload["menuName"],))
    ctx.post("/system/menu", json=ctx.menu(parentId=mid, menuName=f"AT_子菜单_{mid}", menuType="F", path="", component=""))
    r = ctx.delete(f"/system/menu/{mid}")
    if code_of(r) == 601:
        return ok(f"返回 601：{msg_of(r)}")
    return bad(f"未按 601 拦截：{brief(r)}")


@check("menu_delete_assigned")
def _(ctx: Context):
    payload = ctx.menu()
    ctx.post("/system/menu", json=payload)
    mid = ctx.value("select menu_id from sys_menu where menu_name=%s", (payload["menuName"],))
    ctx.post("/system/role", json=ctx.role(menuIds=[mid]))
    r = ctx.delete(f"/system/menu/{mid}")
    if code_of(r) == 601:
        return ok(f"返回 601：{msg_of(r)}")
    return bad(f"未按 601 拦截：{brief(r)}")


@check("menu_role_menu_treeselect")
def _(ctx: Context):
    r = ctx.get("/system/menu/roleMenuTreeselect/2")
    body = r.json()
    if "menus" in body and "checkedKeys" in body:
        return ok(f"menus={len(body['menus'])}, checkedKeys={len(body['checkedKeys'])}")
    return bad(f"结构异常：{brief(r)}")


# ============================================================ 基础数据
@check("post_list")
def _(ctx: Context):
    body = ctx.get("/system/post/list", params={"pageNum": 1, "pageSize": 5}).json()
    if "total" in body and "rows" in body:
        return ok(f"total={body['total']}")
    return bad(f"分页异常：{body}")


@check("post_create")
def _(ctx: Context):
    payload = ctx.post_payload()
    r = ctx.admin.post(f"{BASE_URL}/system/post", json=payload, timeout=15)
    row = ctx.one("select * from sys_post where post_code=%s", (payload["postCode"],))
    if code_of(r) == 200 and row:
        return ok(f"新增成功，postId={row['post_id']}")
    return bad(f"新增异常：{brief(r)}")


@check("post_code_duplicate")
def _(ctx: Context):
    payload = ctx.post_payload()
    ctx.admin.post(f"{BASE_URL}/system/post", json=payload, timeout=15)
    r = ctx.admin.post(f"{BASE_URL}/system/post", json=ctx.post_payload(postCode=payload["postCode"]), timeout=15)
    return rejected(r, ("岗位编码已存在",), "重复岗位编码新增")


@check("post_delete")
def _(ctx: Context):
    payload = ctx.post_payload()
    ctx.admin.post(f"{BASE_URL}/system/post", json=payload, timeout=15)
    pid = ctx.value("select post_id from sys_post where post_code=%s", (payload["postCode"],))
    r = ctx.delete(f"/system/post/{pid}")
    left = ctx.one("select post_id from sys_post where post_id=%s", (pid,))
    if code_of(r) == 200 and left is None:
        return ok("岗位删除成功")
    return bad(f"删除异常：{brief(r)}")


@check("dict_type_create")
def _(ctx: Context):
    payload = build_dict_type_payload()
    r = ctx.post("/system/dict/type", json=payload)
    row = ctx.one("select * from sys_dict_type where dict_type=%s", (payload["dictType"],))
    if code_of(r) == 200 and row:
        return ok(f"字典类型新增成功，dictId={row['dict_id']}")
    return bad(f"新增异常：{brief(r)}")


@check("dict_type_duplicate")
def _(ctx: Context):
    payload = build_dict_type_payload()
    ctx.post("/system/dict/type", json=payload)
    return rejected(ctx.post("/system/dict/type", json=build_dict_type_payload(dictType=payload["dictType"])), ("字典类型已存在",), "重复字典类型")


@check("dict_data_create_by_type")
def _(ctx: Context):
    dtype = build_dict_type_payload()
    ctx.post("/system/dict/type", json=dtype)
    data = build_dict_data_payload(dtype["dictType"])
    r = ctx.post("/system/dict/data", json=data)
    rows = ctx.get(f"/system/dict/data/type/{dtype['dictType']}").json().get("data") or []
    if code_of(r) == 200 and any(x["dictValue"] == data["dictValue"] for x in rows):
        return ok("字典数据新增并可按类型查询")
    return bad(f"字典数据异常：{brief(r)}")


@check("dict_type_delete_with_data")
def _(ctx: Context):
    dtype = build_dict_type_payload()
    ctx.post("/system/dict/type", json=dtype)
    did = ctx.value("select dict_id from sys_dict_type where dict_type=%s", (dtype["dictType"],))
    ctx.post("/system/dict/data", json=build_dict_data_payload(dtype["dictType"]))
    r = ctx.delete(f"/system/dict/type/{did}")
    if code_of(r) == 200:
        return bad(f"有数据的字典类型被删除：{brief(r)}")
    return ok(f"删除被拦截：{msg_of(r)}")


@check("config_create")
def _(ctx: Context):
    payload = build_config_payload()
    r = ctx.post("/system/config", json=payload)
    row = ctx.one("select * from sys_config where config_key=%s", (payload["configKey"],))
    if code_of(r) == 200 and row:
        return ok(f"参数新增成功，configId={row['config_id']}")
    return bad(f"新增异常：{brief(r)}")


@check("config_get_by_key")
def _(ctx: Context):
    payload = build_config_payload()
    ctx.post("/system/config", json=payload)
    r = ctx.get(f"/system/config/configKey/{payload['configKey']}")
    if r.json().get("msg") == payload["configValue"]:
        return ok(f"按 key 返回参数值 {payload['configValue']}")
    return bad(f"查询异常：{brief(r)}")


@check("config_key_duplicate")
def _(ctx: Context):
    payload = build_config_payload()
    ctx.post("/system/config", json=payload)
    return rejected(ctx.post("/system/config", json=build_config_payload(configKey=payload["configKey"])), ("参数键名已存在",), "重复参数键名")


@check("config_refresh_cache")
def _(ctx: Context):
    r = ctx.delete("/system/config/refreshCache")
    return ok("缓存刷新成功") if code_of(r) == 200 else bad(f"刷新失败：{brief(r)}")
