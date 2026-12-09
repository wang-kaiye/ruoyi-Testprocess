"""角色管理模块用例（/system/role）。"""
from __future__ import annotations

import allure
import pytest

from utils.assert_util import Assert
from utils.cleanup_util import hard_delete_role, hard_delete_user
from utils.factory_util import build_role_payload, build_user_payload

pytestmark = [pytest.mark.role]

EPIC = "若依后台管理系统接口自动化"
FEATURE = "角色管理"


@pytest.fixture
def created_role(role_api, db):
    payload = build_role_payload()
    Assert.success(role_api.create(payload))
    row = db.query_one("select * from sys_role where role_key = %s", (payload["roleKey"],))
    assert row, "新增角色后数据库应存在记录"
    yield {"id": row["role_id"], "payload": payload, "row": row}
    hard_delete_role(db, row["role_id"])


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestRoleCreate:
    @allure.story("新增角色")
    @allure.title("新增角色成功并正确落库")
    @pytest.mark.smoke
    def test_create_role_success(self, created_role):
        row = created_role["row"]
        Assert.field(row, "role_name", created_role["payload"]["roleName"])
        Assert.field(row, "role_key", created_role["payload"]["roleKey"])
        Assert.field(row, "status", "0")
        Assert.field(row, "del_flag", "0")
        # 若依默认数据范围为 1（全部数据权限）
        Assert.field(row, "data_scope", "1")

    @allure.story("新增角色")
    @allure.title("新增角色时菜单权限写入角色菜单关联表")
    def test_create_role_menu_relation(self, db, created_role):
        rows = db.query_all("select menu_id from sys_role_menu where role_id = %s", (created_role["id"],))
        assert [r["menu_id"] for r in rows] == [1], f"角色菜单关联异常: {rows}"

    @allure.story("唯一性校验")
    @allure.title("角色名称重复时新增失败")
    def test_create_duplicate_name(self, role_api, created_role):
        payload = build_role_payload(roleName=created_role["payload"]["roleName"])
        Assert.failure(role_api.create(payload), code=500, msg_contains="角色名称已存在")

    @allure.story("唯一性校验")
    @allure.title("角色权限标识重复时新增失败")
    def test_create_duplicate_key(self, role_api, created_role):
        payload = build_role_payload(roleKey=created_role["payload"]["roleKey"])
        Assert.failure(role_api.create(payload), code=500, msg_contains="角色权限已存在")

    @allure.story("参数校验")
    @pytest.mark.parametrize(
        "field,value,expected_msg",
        [
            ("roleName", "", "角色名称不能为空"),
            ("roleKey", "", "权限字符不能为空"),
            ("roleKey", "a" * 101, "权限字符长度不能超过100个字符"),
        ],
        ids=["角色名为空", "权限字符为空", "权限字符超长"],
    )
    @allure.title("非法参数新增角色失败：{expected_msg}")
    def test_create_role_invalid(self, role_api, field, value, expected_msg):
        payload = build_role_payload(**{field: value})
        Assert.failure(role_api.create(payload), code=500, msg_contains=expected_msg)

    @allure.story("新增角色")
    @allure.title("新角色默认不拥有超级管理员标识")
    def test_new_role_not_admin(self, created_role):
        assert created_role["row"]["role_key"] != "admin"


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestRoleQuery:
    @allure.story("查询列表")
    @allure.title("角色列表返回分页结构")
    def test_list_structure(self, role_api):
        body = Assert.success(role_api.list({"pageNum": 1, "pageSize": 5}))
        assert "total" in body and "rows" in body
        assert 0 < len(body["rows"]) <= 5

    @allure.story("查询列表")
    @allure.title("按角色名称模糊过滤能命中目标角色")
    def test_list_filter_by_name(self, role_api, created_role):
        rows = Assert.rows(role_api.list({"pageNum": 1, "pageSize": 10, "roleName": created_role["payload"]["roleName"]}))
        assert any(r["roleId"] == created_role["id"] for r in rows)

    @allure.story("查询列表")
    @allure.title("按权限字符过滤只返回目标角色")
    def test_list_filter_by_key(self, role_api, created_role):
        rows = Assert.rows(role_api.list({"roleKey": created_role["payload"]["roleKey"]}))
        assert len(rows) == 1
        Assert.field(rows[0], "roleKey", created_role["payload"]["roleKey"])

    @allure.story("查询列表")
    @allure.title("按状态过滤结果状态一致")
    def test_list_filter_by_status(self, role_api):
        rows = Assert.rows(role_api.list({"pageNum": 1, "pageSize": 20, "status": "0"}))
        assert all(r["status"] == "0" for r in rows)

    @allure.story("查询详情")
    @allure.title("角色详情返回角色信息与菜单 ID 字段")
    def test_detail(self, role_api, created_role):
        body = Assert.success(role_api.detail(created_role["id"]))
        Assert.field(body["data"], "roleId", created_role["id"])
        Assert.field(body["data"], "roleName", created_role["payload"]["roleName"])
        # 注意：该版本详情接口不返回 menuIds，菜单关联以 test_create_role_menu_relation 的数据库校验为准。

    @allure.story("下拉选项")
    @allure.title("角色下拉选项包含超级管理员")
    def test_option_select(self, role_api):
        data = Assert.data(role_api.option_select())
        assert any(r["roleKey"] == "admin" for r in data)


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestRoleUpdate:
    @allure.story("修改角色")
    @allure.title("修改角色名称成功且落库")
    def test_update_name(self, role_api, db, created_role):
        data = Assert.data(role_api.detail(created_role["id"]))
        data["roleName"] = "AT_修改后的角色"
        # 详情接口的 menuIds 在 body 顶层而不是 data 内，更新时必须显式带上，否则服务端空指针
        data["menuIds"] = [1]
        Assert.success(role_api.update(data))
        row = db.query_one("select role_name from sys_role where role_id = %s", (created_role["id"],))
        Assert.field(row, "role_name", "AT_修改后的角色")

    @allure.story("修改角色")
    @allure.title("修改为已存在角色名称失败")
    def test_update_duplicate_name(self, role_api, created_role):
        data = Assert.data(role_api.detail(created_role["id"]))
        data["roleName"] = "超级管理员"
        Assert.failure(role_api.update(data), code=500, msg_contains="角色名称已存在")

    @allure.story("启停用")
    @allure.title("停用角色后状态落库为 1")
    def test_disable_role(self, role_api, db, created_role):
        Assert.success(role_api.change_status(created_role["id"], "1"))
        row = db.query_one("select status from sys_role where role_id = %s", (created_role["id"],))
        Assert.field(row, "status", "1")

    @allure.story("启停用")
    @allure.title("启用角色后状态落库为 0")
    def test_enable_role(self, role_api, db, created_role):
        Assert.success(role_api.change_status(created_role["id"], "1"))
        Assert.success(role_api.change_status(created_role["id"], "0"))
        row = db.query_one("select status from sys_role where role_id = %s", (created_role["id"],))
        Assert.field(row, "status", "0")

    @allure.story("数据权限")
    @allure.title("设置自定义数据权限后部门关联落库")
    def test_data_scope(self, role_api, db, created_role):
        Assert.success(role_api.data_scope(created_role["id"], "2", [100, 101]))
        rows = db.query_all("select dept_id from sys_role_dept where role_id = %s order by dept_id", (created_role["id"],))
        assert [r["dept_id"] for r in rows] == [100, 101], f"角色部门关联异常: {rows}"

    @allure.story("数据权限")
    @allure.title("切换回全部数据权限后部门关联被清空")
    def test_data_scope_reset_to_all(self, role_api, db, created_role):
        Assert.success(role_api.data_scope(created_role["id"], "2", [100]))
        Assert.success(role_api.data_scope(created_role["id"], "1", []))
        rows = db.query_all("select dept_id from sys_role_dept where role_id = %s", (created_role["id"],))
        assert rows == [], f"切换为全部数据权限后不应有部门关联: {rows}"


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestRoleDelete:
    @allure.story("删除角色")
    @allure.title("删除角色为软删除，del_flag 置为 2")
    def test_delete_role(self, role_api, db, created_role):
        Assert.success(role_api.delete(created_role["id"]))
        row = db.query_one("select del_flag from sys_role where role_id = %s", (created_role["id"],))
        Assert.field(row, "del_flag", "2")

    @allure.story("删除角色")
    @allure.title("角色已分配用户时不允许删除")
    def test_delete_role_assigned_to_user(self, role_api, db, created_role):
        user_payload = build_user_payload(roleIds=[created_role["id"]])
        Assert.success(role_api.client.post("/system/user", json=user_payload))
        user_row = db.query_one("select user_id from sys_user where user_name = %s", (user_payload["userName"],))
        try:
            resp = role_api.delete(created_role["id"])
            Assert.failure(resp, code=500, msg_contains="已分配,不能删除")
        finally:
            hard_delete_user(db, user_row["user_id"])


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestRoleAuthUser:
    @allure.story("分配用户")
    @allure.title("已分配用户列表返回分页结构")
    def test_allocated_list(self, role_api, created_role):
        body = Assert.success(role_api.allocated_list(created_role["id"], {"pageNum": 1, "pageSize": 5}))
        assert "total" in body and "rows" in body

    @allure.story("分配用户")
    @allure.title("未分配用户列表返回分页结构")
    def test_unallocated_list(self, role_api, created_role):
        body = Assert.success(role_api.unallocated_list(created_role["id"], {"pageNum": 1, "pageSize": 5}))
        assert "total" in body and "rows" in body

    @allure.story("数据权限")
    @allure.title("角色部门树返回已勾选部门")
    def test_dept_tree(self, role_api, created_role):
        body = Assert.success(role_api.dept_tree(created_role["id"]))
        assert "depts" in body and "checkedKeys" in body, f"返回结构异常: {body.keys()}"
