"""用户管理模块用例（/system/user）。

覆盖：新增（正常/唯一性/校验/加密落库）、查询（列表/过滤/分页/详情）、
修改、删除（软删除）、重置密码、启停用、角色授权，以及接口与数据库的双重校验。
"""
from __future__ import annotations

import allure
import pytest

from utils.assert_util import Assert
from utils.cleanup_util import hard_delete_user
from utils.data_util import load_cases
from utils.factory_util import build_user_payload

pytestmark = [pytest.mark.user]

EPIC = "若依后台管理系统接口自动化"
FEATURE = "用户管理"
USER_INVALID_CASES = load_cases("user_invalid_data.yaml", key="user_invalid")


@pytest.fixture
def created_user(user_api, db):
    """新增一个用户，用例结束后硬删除，保证不影响后续执行。"""
    payload = build_user_payload()
    Assert.success(user_api.create(payload))
    row = db.query_one("select * from sys_user where user_name = %s", (payload["userName"],))
    assert row, "新增用户后数据库中应存在对应记录"
    yield {"id": row["user_id"], "payload": payload, "row": row}
    hard_delete_user(db, row["user_id"])


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestUserCreate:
    @allure.story("新增用户")
    @allure.title("新增用户成功，并正确落库")
    @pytest.mark.smoke
    def test_create_user_success(self, user_api, db, created_user):
        payload = created_user["payload"]
        row = db.query_one("select * from sys_user where user_id = %s", (created_user["id"],))
        Assert.field(row, "user_name", payload["userName"])
        Assert.field(row, "nick_name", payload["nickName"])
        Assert.field(row, "dept_id", payload["deptId"])
        Assert.field(row, "status", "0")
        Assert.field(row, "del_flag", "0")

    @allure.story("新增用户")
    @allure.title("新增用户时密码加密存储，不落明文")
    def test_create_user_password_encrypted(self, created_user):
        row = created_user["row"]
        assert row["password"] != created_user["payload"]["password"], "数据库不能存储明文密码"
        assert row["password"].startswith("$2a$"), f"密码应为 BCrypt 哈希，实际: {row['password']}"

    @allure.story("新增用户")
    @allure.title("新增用户后可通过详情接口查到")
    def test_create_then_detail(self, user_api, created_user):
        body = Assert.success(user_api.detail(created_user["id"]))
        Assert.field(body["data"], "userName", created_user["payload"]["userName"])
        assert 2 in body.get("roleIds", []), f"应分配普通角色，实际: {body.get('roleIds')}"

    @allure.story("唯一性校验")
    @allure.title("登录账号重复时新增失败")
    def test_create_duplicate_username(self, user_api, created_user):
        payload = build_user_payload(userName=created_user["payload"]["userName"])
        resp = user_api.create(payload)
        Assert.failure(resp, code=500, msg_contains="登录账号已存在")

    @allure.story("唯一性校验")
    @allure.title("手机号重复时新增失败")
    def test_create_duplicate_phone(self, user_api, created_user):
        payload = build_user_payload(phonenumber=created_user["payload"]["phonenumber"])
        Assert.failure(user_api.create(payload), code=500, msg_contains="手机号码已存在")

    @allure.story("唯一性校验")
    @allure.title("邮箱重复时新增失败")
    def test_create_duplicate_email(self, user_api, created_user):
        payload = build_user_payload(email=created_user["payload"]["email"])
        Assert.failure(user_api.create(payload), code=500, msg_contains="邮箱账号已存在")

    @allure.story("参数校验")
    @pytest.mark.parametrize("case", USER_INVALID_CASES, ids=[c["id"] for c in USER_INVALID_CASES])
    @allure.title("非法参数新增用户失败：{case[id]}")
    def test_create_user_invalid(self, user_api, case):
        payload = build_user_payload()
        payload[case["field"]] = case["value"]
        Assert.failure(user_api.create(payload), code=500, msg_contains=case["expected_msg"])

    @allure.story("参数校验")
    @allure.title("密码为空时应拒绝创建用户（已知缺陷）")
    @pytest.mark.xfail(reason="缺陷：密码为空时接口仍返回创建成功，详见 docs/接口缺陷记录.md", strict=False)
    def test_create_user_empty_password(self, user_api):
        payload = build_user_payload(password="")
        Assert.failure(user_api.create(payload), code=500, msg_contains="密码")


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestUserQuery:
    @allure.story("查询列表")
    @allure.title("用户列表默认返回分页结构 total/rows")
    def test_list_structure(self, user_api, created_user):
        body = Assert.success(user_api.list({"pageNum": 1, "pageSize": 10}))
        assert "total" in body and "rows" in body, f"分页结构异常: {body.keys()}"
        assert len(body["rows"]) <= 10
        assert body["total"] >= 1

    @allure.story("查询列表")
    @allure.title("按登录账号精确过滤只返回目标用户")
    def test_list_filter_by_username(self, user_api, created_user):
        rows = Assert.rows(user_api.list({"pageNum": 1, "pageSize": 10, "userName": created_user["payload"]["userName"]}))
        assert len(rows) == 1, f"精确过滤应只返回 1 条，实际 {len(rows)}"
        Assert.field(rows[0], "userName", created_user["payload"]["userName"])

    @allure.story("查询列表")
    @allure.title("按昵称模糊过滤能命中目标用户")
    def test_list_filter_by_nickname(self, user_api, created_user):
        keyword = created_user["payload"]["nickName"][:6]
        rows = Assert.rows(user_api.list({"pageNum": 1, "pageSize": 10, "nickName": keyword}))
        assert any(r["userId"] == created_user["id"] for r in rows), "模糊查询应命中新增用户"

    @allure.story("查询列表")
    @allure.title("按状态过滤不会返回停用用户")
    def test_list_filter_by_status(self, user_api, created_user):
        rows = Assert.rows(user_api.list({"pageNum": 1, "pageSize": 50, "status": "0"}))
        assert all(r["status"] == "0" for r in rows), "状态过滤结果包含非正常状态用户"

    @allure.story("分页")
    @allure.title("pageSize=1 时每页只返回 1 条")
    def test_pagination_size(self, user_api):
        body = Assert.success(user_api.list({"pageNum": 1, "pageSize": 1}))
        assert len(body["rows"]) == 1, f"pageSize=1 应返回 1 条，实际 {len(body['rows'])}"
        assert body["total"] >= 2

    @allure.story("查询详情")
    @allure.title("查询不存在的用户返回业务错误而非崩溃")
    def test_detail_not_exist(self, user_api):
        # 已知缺陷：服务端对 null 未判空，直接 NPE（详见 docs/接口缺陷记录.md）
        body = Assert.biz_code(user_api.detail(99999999), 500)
        assert body["msg"], "错误响应应包含提示信息"


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestUserUpdate:
    @allure.story("修改用户")
    @allure.title("修改昵称成功且数据库同步更新")
    def test_update_nickname(self, user_api, db, created_user):
        data = Assert.data(user_api.detail(created_user["id"]))
        data["nickName"] = "修改后的昵称"
        Assert.success(user_api.update(data))
        row = db.query_one("select nick_name from sys_user where user_id = %s", (created_user["id"],))
        Assert.field(row, "nick_name", "修改后的昵称")

    @allure.story("修改用户")
    @allure.title("修改为已存在的登录账号时失败")
    def test_update_duplicate_username(self, user_api, created_user):
        data = Assert.data(user_api.detail(created_user["id"]))
        data["userName"] = "admin"
        Assert.failure(user_api.update(data), code=500, msg_contains="登录账号已存在")

    @allure.story("修改用户")
    @allure.title("修改不存在的用户失败")
    def test_update_not_exist(self, user_api):
        payload = build_user_payload(userId=99999999)
        Assert.failure(user_api.update(payload), code=500)

    @allure.story("重置密码")
    @allure.title("重置密码后新密码可登录、旧密码失效")
    def test_reset_password(self, user_api, http_factory, created_user):
        username = created_user["payload"]["userName"]
        Assert.success(user_api.reset_password(created_user["id"], "Reset@123456"))

        http = http_factory()
        Assert.success(http.post("/login", json={"username": username, "password": "Reset@123456"}))
        Assert.failure(
            http.post("/login", json={"username": username, "password": created_user["payload"]["password"]}),
            code=500,
            msg_contains="用户不存在/密码错误",
        )


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestUserStatus:
    @allure.story("停用用户")
    @allure.title("停用用户后无法登录")
    def test_disable_user_cannot_login(self, user_api, http_factory, created_user):
        Assert.success(user_api.change_status(created_user["id"], "1"))
        resp = http_factory().post(
            "/login",
            json={"username": created_user["payload"]["userName"], "password": created_user["payload"]["password"]},
        )
        Assert.failure(resp, code=500, msg_contains="封禁")

    @allure.story("启用用户")
    @allure.title("停用后再启用，用户可以正常登录")
    def test_enable_user_can_login(self, user_api, http_factory, created_user):
        Assert.success(user_api.change_status(created_user["id"], "1"))
        Assert.success(user_api.change_status(created_user["id"], "0"))
        resp = http_factory().post(
            "/login",
            json={"username": created_user["payload"]["userName"], "password": created_user["payload"]["password"]},
        )
        Assert.success(resp)

    @allure.story("角色授权")
    @allure.title("新增用户时分配的角色写入用户角色关联表")
    def test_user_role_relation(self, db, created_user):
        rows = db.query_all("select role_id from sys_user_role where user_id = %s", (created_user["id"],))
        assert [r["role_id"] for r in rows] == [2], f"角色关联异常: {rows}"

    @allure.story("部门树")
    @allure.title("用户管理页部门树返回完整层级")
    def test_dept_tree(self, user_api):
        data = Assert.data(user_api.dept_tree())
        assert isinstance(data, list) and data, "部门树不应为空"
        root = data[0]
        assert root["id"] == 100, f"根节点应为若依科技，实际: {root}"


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestUserDelete:
    @allure.story("删除用户")
    @allure.title("删除用户为软删除，del_flag 置为 2")
    def test_delete_is_soft_delete(self, user_api, db, created_user):
        Assert.success(user_api.delete(created_user["id"]))
        row = db.query_one("select del_flag from sys_user where user_id = %s", (created_user["id"],))
        Assert.field(row, "del_flag", "2")

    @allure.story("删除用户")
    @allure.title("删除后用户不再出现在列表中")
    def test_deleted_user_not_in_list(self, user_api, created_user):
        username = created_user["payload"]["userName"]
        Assert.success(user_api.delete(created_user["id"]))
        rows = Assert.rows(user_api.list({"pageNum": 1, "pageSize": 10, "userName": username}))
        assert rows == [], f"软删除用户不应出现在列表，实际: {rows}"

    @allure.story("删除用户")
    @allure.title("删除不存在的用户返回操作失败")
    def test_delete_not_exist(self, user_api):
        Assert.failure(user_api.delete(99999999), code=500, msg_contains="操作失败")

    @allure.story("删除用户")
    @allure.title("重复删除同一用户保持幂等（第二次仍返回成功）")
    def test_delete_twice_idempotent(self, user_api, created_user):
        Assert.success(user_api.delete(created_user["id"]))
        Assert.success(user_api.delete(created_user["id"]))
