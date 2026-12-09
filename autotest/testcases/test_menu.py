"""菜单管理模块用例（/system/menu）。"""
from __future__ import annotations

import allure
import pytest

from utils.assert_util import Assert
from utils.cleanup_util import hard_delete_menu, hard_delete_role
from utils.factory_util import build_menu_payload, build_role_payload

pytestmark = [pytest.mark.menu]

EPIC = "若依后台管理系统接口自动化"
FEATURE = "菜单管理"


@pytest.fixture
def created_menu(menu_api, db):
    payload = build_menu_payload()
    Assert.success(menu_api.create(payload))
    row = db.query_one("select * from sys_menu where menu_name = %s", (payload["menuName"],))
    assert row, "新增菜单后数据库应存在记录"
    yield {"id": row["menu_id"], "payload": payload, "row": row}
    hard_delete_menu(db, row["menu_id"])


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestMenuCreate:
    @allure.story("新增菜单")
    @allure.title("新增菜单成功并正确落库")
    @pytest.mark.smoke
    def test_create_menu_success(self, created_menu):
        row = created_menu["row"]
        Assert.field(row, "menu_name", created_menu["payload"]["menuName"])
        Assert.field(row, "path", created_menu["payload"]["path"])
        Assert.field(row, "menu_type", "C")
        Assert.field(row, "perms", created_menu["payload"]["perms"])

    @allure.story("新增菜单")
    @allure.title("新增按钮类型菜单成功")
    def test_create_button_menu(self, menu_api, db, created_menu):
        payload = build_menu_payload(
            parentId=created_menu["id"],
            menuName=f"AT_按钮_{created_menu['id']}",
            menuType="F",
            path="",
            component="",
            perms=f"at:btn{created_menu['id']}:add",
        )
        Assert.success(menu_api.create(payload))
        row = db.query_one("select * from sys_menu where menu_name = %s", (payload["menuName"],))
        try:
            Assert.field(row, "menu_type", "F")
        finally:
            hard_delete_menu(db, row["menu_id"])

    @allure.story("唯一性校验")
    @allure.title("同一父级下菜单名称重复时新增失败")
    def test_create_duplicate_name(self, menu_api, created_menu):
        payload = build_menu_payload(menuName=created_menu["payload"]["menuName"])
        Assert.failure(menu_api.create(payload), code=500, msg_contains="菜单名称已存在")

    @allure.story("参数校验")
    @pytest.mark.parametrize(
        "field,value,expected_msg",
        [
            ("menuName", "", "菜单名称不能为空"),
            ("orderNum", None, "显示顺序不能为空"),
        ],
        ids=["菜单名为空", "显示顺序为空"],
    )
    @allure.title("非法参数新增菜单失败：{expected_msg}")
    def test_create_menu_invalid(self, menu_api, field, value, expected_msg):
        payload = build_menu_payload(**{field: value})
        Assert.failure(menu_api.create(payload), code=500, msg_contains=expected_msg)


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestMenuQuery:
    @allure.story("查询列表")
    @allure.title("菜单列表返回完整树数据")
    def test_list(self, menu_api):
        data = Assert.data(menu_api.list())
        assert len(data) > 10, "初始化菜单数据应足够多"
        assert any(m["menuId"] == 1 for m in data)

    @allure.story("查询列表")
    @allure.title("按菜单名称过滤能命中目标菜单")
    def test_list_filter_by_name(self, menu_api, created_menu):
        data = Assert.data(menu_api.list({"menuName": created_menu["payload"]["menuName"]}))
        assert any(m["menuId"] == created_menu["id"] for m in data)

    @allure.story("查询详情")
    @allure.title("菜单详情返回路由与权限标识")
    def test_detail(self, menu_api, created_menu):
        data = Assert.data(menu_api.detail(created_menu["id"]))
        Assert.field(data, "menuName", created_menu["payload"]["menuName"])
        Assert.field(data, "perms", created_menu["payload"]["perms"])

    @allure.story("菜单树")
    @allure.title("菜单下拉树返回 id/label/children 结构")
    def test_treeselect(self, menu_api):
        data = Assert.data(menu_api.treeselect())
        assert isinstance(data, list) and data
        assert {"id", "label"} <= set(data[0].keys()), f"树节点结构异常: {data[0].keys()}"

    @allure.story("菜单树")
    @allure.title("角色菜单树返回已勾选的菜单 ID")
    def test_role_menu_treeselect(self, menu_api):
        body = Assert.success(menu_api.role_menu_treeselect(2))
        assert "menus" in body and "checkedKeys" in body, f"返回结构异常: {body.keys()}"


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestMenuUpdate:
    @allure.story("修改菜单")
    @allure.title("修改菜单名称成功且落库")
    def test_update_name(self, menu_api, db, created_menu):
        data = Assert.data(menu_api.detail(created_menu["id"]))
        data["menuName"] = "AT_修改后的菜单"
        Assert.success(menu_api.update(data))
        row = db.query_one("select menu_name from sys_menu where menu_id = %s", (created_menu["id"],))
        Assert.field(row, "menu_name", "AT_修改后的菜单")

    @allure.story("修改菜单")
    @allure.title("修改为同级已存在菜单名称失败")
    def test_update_duplicate_name(self, menu_api, created_menu):
        data = Assert.data(menu_api.detail(created_menu["id"]))
        data["menuName"] = "系统管理"
        Assert.failure(menu_api.update(data), code=500, msg_contains="菜单名称已存在")

    @allure.story("修改菜单")
    @allure.title("修改菜单排序成功")
    def test_update_sort(self, menu_api, db, created_menu):
        Assert.success(menu_api.update_sort(str(created_menu["id"]), "1"))
        row = db.query_one("select order_num from sys_menu where menu_id = %s", (created_menu["id"],))
        Assert.field(row, "order_num", 1)


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestMenuDelete:
    @allure.story("删除菜单")
    @allure.title("删除无关联菜单成功")
    def test_delete_menu(self, menu_api, db, created_menu):
        Assert.success(menu_api.delete(created_menu["id"]))
        row = db.query_one("select menu_id from sys_menu where menu_id = %s", (created_menu["id"],))
        assert row is None, "菜单应为物理删除"

    @allure.story("删除菜单")
    @allure.title("存在子菜单时不允许删除")
    def test_delete_with_child(self, menu_api, db, created_menu):
        child = build_menu_payload(
            parentId=created_menu["id"],
            menuName=f"AT_子菜单_{created_menu['id']}",
            menuType="F",
            path="",
            component="",
        )
        Assert.success(menu_api.create(child))
        child_row = db.query_one("select menu_id from sys_menu where menu_name = %s", (child["menuName"],))
        try:
            Assert.biz_code(menu_api.delete(created_menu["id"]), 601)
        finally:
            hard_delete_menu(db, child_row["menu_id"])

    @allure.story("删除菜单")
    @allure.title("菜单已分配给角色时不允许删除")
    def test_delete_assigned_menu(self, menu_api, db, created_menu):
        role_payload = build_role_payload(menuIds=[created_menu["id"]])
        Assert.success(menu_api.client.post("/system/role", json=role_payload))
        role_row = db.query_one("select role_id from sys_role where role_key = %s", (role_payload["roleKey"],))
        try:
            resp = menu_api.delete(created_menu["id"])
            Assert.biz_code(resp, 601)
            assert "分配" in resp.json()["msg"]
        finally:
            hard_delete_role(db, role_row["role_id"])
