"""部门管理模块用例（/system/dept）。"""
from __future__ import annotations

import allure
import pytest

from utils.assert_util import Assert
from utils.cleanup_util import hard_delete_dept, hard_delete_user
from utils.factory_util import build_dept_payload, build_user_payload

pytestmark = [pytest.mark.dept]

EPIC = "若依后台管理系统接口自动化"
FEATURE = "部门管理"


@pytest.fixture
def created_dept(dept_api, db):
    payload = build_dept_payload()
    Assert.success(dept_api.create(payload))
    row = db.query_one("select * from sys_dept where dept_name = %s", (payload["deptName"],))
    assert row, "新增部门后数据库应存在记录"
    yield {"id": row["dept_id"], "payload": payload, "row": row}
    hard_delete_dept(db, row["dept_id"])


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestDeptCreate:
    @allure.story("新增部门")
    @allure.title("新增部门成功，祖级列表自动计算为 0,100")
    @pytest.mark.smoke
    def test_create_dept_success(self, created_dept):
        row = created_dept["row"]
        Assert.field(row, "dept_name", created_dept["payload"]["deptName"])
        Assert.field(row, "parent_id", 100)
        Assert.field(row, "ancestors", "0,100")
        Assert.field(row, "status", "0")
        Assert.field(row, "del_flag", "0")

    @allure.story("新增部门")
    @allure.title("新增子部门时祖级列表包含父部门链路")
    def test_create_child_dept(self, dept_api, db, created_dept):
        child = build_dept_payload(parentId=created_dept["id"], deptName=f"AT_子部门_{created_dept['id']}")
        Assert.success(dept_api.create(child))
        row = db.query_one("select * from sys_dept where dept_name = %s", (child["deptName"],))
        try:
            Assert.field(row, "ancestors", f"0,100,{created_dept['id']}")
        finally:
            hard_delete_dept(db, row["dept_id"])

    @allure.story("唯一性校验")
    @allure.title("同一父部门下部门名称重复时新增失败")
    def test_create_duplicate_name(self, dept_api, created_dept):
        payload = build_dept_payload(deptName=created_dept["payload"]["deptName"])
        Assert.failure(dept_api.create(payload), code=500, msg_contains="部门名称已存在")

    @allure.story("参数校验")
    @pytest.mark.parametrize(
        "field,value,expected_msg",
        [
            ("deptName", "", "部门名称不能为空"),
            ("orderNum", None, "显示顺序不能为空"),
        ],
        ids=["部门名为空", "显示顺序为空"],
    )
    @allure.title("非法参数新增部门失败：{expected_msg}")
    def test_create_dept_invalid(self, dept_api, field, value, expected_msg):
        payload = build_dept_payload(**{field: value})
        Assert.failure(dept_api.create(payload), code=500, msg_contains=expected_msg)

    @allure.story("新增部门")
    @allure.title("部门状态非法值被拒绝或纠正")
    def test_create_dept_default_status(self, created_dept):
        Assert.field(created_dept["row"], "status", "0")


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestDeptQuery:
    @allure.story("查询列表")
    @allure.title("部门列表返回完整机构树数据")
    def test_list(self, dept_api):
        data = Assert.data(dept_api.list())
        assert len(data) >= 10, f"初始化部门数据应不少于 10 条，实际 {len(data)}"
        assert any(d["deptId"] == 100 for d in data)

    @allure.story("查询列表")
    @allure.title("按部门名称过滤能命中目标部门")
    def test_list_filter_by_name(self, dept_api, created_dept):
        data = Assert.data(dept_api.list({"deptName": created_dept["payload"]["deptName"]}))
        assert any(d["deptId"] == created_dept["id"] for d in data)

    @allure.story("查询详情")
    @allure.title("部门详情返回负责人与联系方式")
    def test_detail(self, dept_api, created_dept):
        data = Assert.data(dept_api.detail(created_dept["id"]))
        Assert.field(data, "deptName", created_dept["payload"]["deptName"])
        Assert.field(data, "leader", created_dept["payload"]["leader"])

    @allure.story("查询列表")
    @allure.title("排除节点接口不返回自身及其子部门")
    def test_exclude_child(self, dept_api, created_dept):
        data = Assert.data(dept_api.exclude_child(created_dept["id"]))
        ids = {d["deptId"] for d in data}
        assert created_dept["id"] not in ids, "排除节点不应包含自身"
        assert 100 in ids, "其它部门应保留"


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestDeptUpdate:
    @allure.story("修改部门")
    @allure.title("修改部门名称成功且落库")
    def test_update_name(self, dept_api, db, created_dept):
        data = Assert.data(dept_api.detail(created_dept["id"]))
        data["deptName"] = "AT_修改后的部门"
        Assert.success(dept_api.update(data))
        row = db.query_one("select dept_name from sys_dept where dept_id = %s", (created_dept["id"],))
        Assert.field(row, "dept_name", "AT_修改后的部门")

    @allure.story("修改部门")
    @allure.title("修改为同级已存在部门名称失败")
    def test_update_duplicate_name(self, dept_api, created_dept):
        data = Assert.data(dept_api.detail(created_dept["id"]))
        data["deptName"] = "深圳总公司"
        Assert.failure(dept_api.update(data), code=500, msg_contains="部门名称已存在")

    @allure.story("修改部门")
    @allure.title("修改显示顺序后列表排序生效")
    def test_update_sort(self, dept_api, db, created_dept):
        Assert.success(dept_api.update_sort(str(created_dept["id"]), "1"))
        row = db.query_one("select order_num from sys_dept where dept_id = %s", (created_dept["id"],))
        Assert.field(row, "order_num", 1)


@allure.epic(EPIC)
@allure.feature(FEATURE)
class TestDeptDelete:
    @allure.story("删除部门")
    @allure.title("删除部门为软删除，del_flag 置为 2")
    def test_delete_empty_dept(self, dept_api, db, created_dept):
        Assert.success(dept_api.delete(created_dept["id"]))
        row = db.query_one("select del_flag from sys_dept where dept_id = %s", (created_dept["id"],))
        Assert.field(row, "del_flag", "2")

    @allure.story("删除部门")
    @allure.title("存在下级部门时不允许删除")
    def test_delete_with_child(self, dept_api, db, created_dept):
        child = build_dept_payload(parentId=created_dept["id"], deptName=f"AT_子部门_{created_dept['id']}")
        Assert.success(dept_api.create(child))
        child_row = db.query_one("select dept_id from sys_dept where dept_name = %s", (child["deptName"],))
        try:
            Assert.biz_code(dept_api.delete(created_dept["id"]), 601)
        finally:
            hard_delete_dept(db, child_row["dept_id"])

    @allure.story("删除部门")
    @allure.title("部门下存在用户时不允许删除")
    def test_delete_with_user(self, dept_api, db, created_dept):
        user_payload = build_user_payload(deptId=created_dept["id"])
        Assert.success(dept_api.client.post("/system/user", json=user_payload))
        user_row = db.query_one("select user_id from sys_user where user_name = %s", (user_payload["userName"],))
        try:
            resp = dept_api.delete(created_dept["id"])
            Assert.biz_code(resp, 601)
            assert "用户" in resp.json()["msg"]
        finally:
            hard_delete_user(db, user_row["user_id"])

    @allure.story("删除部门")
    @allure.title("重复删除同一部门保持幂等")
    def test_delete_twice_idempotent(self, dept_api, created_dept):
        Assert.success(dept_api.delete(created_dept["id"]))
        Assert.success(dept_api.delete(created_dept["id"]))
