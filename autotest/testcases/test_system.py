"""基础数据模块用例：岗位 / 字典 / 参数 / 通知 / 监控。

这 5 个模块接口相对简单，但正好覆盖「增删改查 + 缓存刷新 + 关联约束」，
是补充用例数量、练习数据驱动的合适场景。
"""
from __future__ import annotations

import allure
import pytest

from utils.assert_util import Assert
from utils.factory_util import (
    build_config_payload,
    build_dict_data_payload,
    build_dict_type_payload,
    build_notice_payload,
    build_post_payload,
)

pytestmark = [pytest.mark.system]

EPIC = "若依后台管理系统接口自动化"


# --------------------------------------------------------------------- fixtures
@pytest.fixture
def created_post(post_api, db):
    payload = build_post_payload()
    Assert.success(post_api.create(payload))
    row = db.query_one("select * from sys_post where post_code = %s", (payload["postCode"],))
    yield {"id": row["post_id"], "payload": payload, "row": row}
    db.execute("delete from sys_user_post where post_id = %s", (row["post_id"],))
    db.execute("delete from sys_post where post_id = %s", (row["post_id"],))


@pytest.fixture
def created_dict_type(dict_type_api, db):
    payload = build_dict_type_payload()
    Assert.success(dict_type_api.create(payload))
    row = db.query_one("select * from sys_dict_type where dict_type = %s", (payload["dictType"],))
    yield {"id": row["dict_id"], "payload": payload, "row": row}
    db.execute("delete from sys_dict_data where dict_type = %s", (payload["dictType"],))
    db.execute("delete from sys_dict_type where dict_id = %s", (row["dict_id"],))


@pytest.fixture
def created_config(config_api, db):
    payload = build_config_payload()
    Assert.success(config_api.create(payload))
    row = db.query_one("select * from sys_config where config_key = %s", (payload["configKey"],))
    yield {"id": row["config_id"], "payload": payload, "row": row}
    db.execute("delete from sys_config where config_id = %s", (row["config_id"],))


@pytest.fixture
def created_notice(notice_api, db):
    payload = build_notice_payload()
    Assert.success(notice_api.create(payload))
    row = db.query_one("select * from sys_notice where notice_title = %s", (payload["noticeTitle"],))
    yield {"id": row["notice_id"], "payload": payload, "row": row}
    db.execute("delete from sys_notice where notice_id = %s", (row["notice_id"],))


# ------------------------------------------------------------------------- 岗位
@allure.epic(EPIC)
@allure.feature("岗位管理")
class TestPost:
    @allure.story("新增岗位")
    @allure.title("新增岗位成功并落库")
    def test_create(self, created_post):
        Assert.field(created_post["row"], "post_name", created_post["payload"]["postName"])
        Assert.field(created_post["row"], "status", "0")

    @allure.story("唯一性校验")
    @allure.title("岗位编码重复时新增失败")
    def test_duplicate_code(self, post_api, created_post):
        payload = build_post_payload(postCode=created_post["payload"]["postCode"])
        Assert.failure(post_api.create(payload), code=500, msg_contains="岗位编码已存在")

    @allure.story("唯一性校验")
    @allure.title("岗位名称重复时新增失败")
    def test_duplicate_name(self, post_api, created_post):
        payload = build_post_payload(postName=created_post["payload"]["postName"])
        Assert.failure(post_api.create(payload), code=500, msg_contains="岗位名称已存在")

    @allure.story("查询")
    @allure.title("岗位列表返回分页结构")
    def test_list(self, post_api):
        body = Assert.success(post_api.list({"pageNum": 1, "pageSize": 5}))
        assert "total" in body and 0 < len(body["rows"]) <= 5

    @allure.story("查询")
    @allure.title("按岗位编码过滤只返回目标岗位")
    def test_list_filter(self, post_api, created_post):
        rows = Assert.rows(post_api.list({"postCode": created_post["payload"]["postCode"]}))
        assert len(rows) == 1

    @allure.story("查询")
    @allure.title("岗位详情返回岗位信息")
    def test_detail(self, post_api, created_post):
        data = Assert.data(post_api.detail(created_post["id"]))
        Assert.field(data, "postCode", created_post["payload"]["postCode"])

    @allure.story("修改")
    @allure.title("修改岗位名称成功且落库")
    def test_update(self, post_api, db, created_post):
        data = Assert.data(post_api.detail(created_post["id"]))
        data["postName"] = "AT_修改后的岗位"
        Assert.success(post_api.update(data))
        row = db.query_one("select post_name from sys_post where post_id = %s", (created_post["id"],))
        Assert.field(row, "post_name", "AT_修改后的岗位")

    @allure.story("下拉选项")
    @allure.title("岗位下拉选项包含初始化岗位")
    def test_option_select(self, post_api):
        data = Assert.data(post_api.option_select())
        assert any(p["postCode"] == "ceo" for p in data)

    @allure.story("删除")
    @allure.title("删除岗位成功")
    def test_delete(self, post_api, db, created_post):
        Assert.success(post_api.delete(created_post["id"]))
        assert db.query_one("select post_id from sys_post where post_id = %s", (created_post["id"],)) is None


# ------------------------------------------------------------------------- 字典
@allure.epic(EPIC)
@allure.feature("字典管理")
class TestDict:
    @allure.story("字典类型")
    @allure.title("新增字典类型成功并落库")
    def test_create_type(self, created_dict_type):
        Assert.field(created_dict_type["row"], "dict_name", created_dict_type["payload"]["dictName"])
        Assert.field(created_dict_type["row"], "status", "0")

    @allure.story("字典类型")
    @allure.title("字典类型重复时新增失败")
    def test_duplicate_type(self, dict_type_api, created_dict_type):
        payload = build_dict_type_payload(dictType=created_dict_type["payload"]["dictType"])
        Assert.failure(dict_type_api.create(payload), code=500, msg_contains="字典类型已存在")

    @allure.story("字典类型")
    @allure.title("字典类型列表返回分页结构")
    def test_type_list(self, dict_type_api):
        body = Assert.success(dict_type_api.list({"pageNum": 1, "pageSize": 5}))
        assert "total" in body and 0 < len(body["rows"]) <= 5

    @allure.story("字典数据")
    @allure.title("新增字典数据并可按字典类型查询")
    def test_create_data_and_query(self, dict_data_api, db, created_dict_type):
        payload = build_dict_data_payload(created_dict_type["payload"]["dictType"])
        Assert.success(dict_data_api.create(payload))
        data = Assert.data(dict_data_api.by_type(created_dict_type["payload"]["dictType"]))
        assert any(d["dictValue"] == payload["dictValue"] for d in data)
        row = db.query_one("select * from sys_dict_data where dict_value = %s", (payload["dictValue"],))
        Assert.field(row, "dict_label", payload["dictLabel"])

    @allure.story("字典数据")
    @allure.title("修改字典数据后查询结果同步更新")
    def test_update_data(self, dict_data_api, created_dict_type):
        payload = build_dict_data_payload(created_dict_type["payload"]["dictType"])
        Assert.success(dict_data_api.create(payload))
        data = Assert.data(dict_data_api.by_type(created_dict_type["payload"]["dictType"]))[0]
        data["dictLabel"] = "AT_修改后的标签"
        Assert.success(dict_data_api.update(data))
        rows = Assert.data(dict_data_api.by_type(created_dict_type["payload"]["dictType"]))
        assert any(d["dictLabel"] == "AT_修改后的标签" for d in rows)

    @allure.story("字典数据")
    @allure.title("删除字典数据后查询结果不再返回")
    def test_delete_data(self, dict_data_api, created_dict_type):
        payload = build_dict_data_payload(created_dict_type["payload"]["dictType"])
        Assert.success(dict_data_api.create(payload))
        data = Assert.data(dict_data_api.by_type(created_dict_type["payload"]["dictType"]))[0]
        Assert.success(dict_data_api.delete(data["dictCode"]))
        rows = Assert.data(dict_data_api.by_type(created_dict_type["payload"]["dictType"]))
        assert all(d["dictCode"] != data["dictCode"] for d in rows)

    @allure.story("字典类型")
    @allure.title("字典类型下存在数据时不允许删除")
    def test_delete_type_with_data(self, dict_type_api, dict_data_api, created_dict_type):
        Assert.success(dict_data_api.create(build_dict_data_payload(created_dict_type["payload"]["dictType"])))
        resp = dict_type_api.delete(created_dict_type["id"])
        Assert.failure(resp, code=500, msg_contains="不能删除")

    @allure.story("缓存")
    @allure.title("刷新字典缓存成功")
    def test_refresh_cache(self, dict_type_api):
        Assert.success(dict_type_api.refresh_cache())


# ------------------------------------------------------------------------- 参数
@allure.epic(EPIC)
@allure.feature("参数管理")
class TestConfig:
    @allure.story("新增参数")
    @allure.title("新增参数成功并落库")
    def test_create(self, created_config):
        Assert.field(created_config["row"], "config_key", created_config["payload"]["configKey"])
        Assert.field(created_config["row"], "config_value", created_config["payload"]["configValue"])

    @allure.story("唯一性校验")
    @allure.title("参数键名重复时新增失败")
    def test_duplicate_key(self, config_api, created_config):
        payload = build_config_payload(configKey=created_config["payload"]["configKey"])
        Assert.failure(config_api.create(payload), code=500, msg_contains="参数键名已存在")

    @allure.story("查询")
    @allure.title("按参数键名查询返回参数值")
    def test_get_by_key(self, config_api, created_config):
        body = Assert.success(config_api.by_key(created_config["payload"]["configKey"]))
        # 若依该接口把值直接放在 msg 字段中返回
        Assert.field(body, "msg", created_config["payload"]["configValue"])

    @allure.story("查询")
    @allure.title("参数列表返回分页结构")
    def test_list(self, config_api):
        body = Assert.success(config_api.list({"pageNum": 1, "pageSize": 5}))
        assert "total" in body and 0 < len(body["rows"]) <= 5

    @allure.story("修改")
    @allure.title("修改参数值并刷新缓存后按 key 查询到新值")
    def test_update_and_refresh(self, config_api, created_config):
        data = Assert.data(config_api.detail(created_config["id"]))
        data["configValue"] = "value_v2"
        Assert.success(config_api.update(data))
        Assert.success(config_api.refresh_cache())
        body = Assert.success(config_api.by_key(created_config["payload"]["configKey"]))
        Assert.field(body, "msg", "value_v2")

    @allure.story("删除")
    @allure.title("删除参数成功")
    def test_delete(self, config_api, db, created_config):
        Assert.success(config_api.delete(created_config["id"]))
        assert db.query_one("select config_id from sys_config where config_id = %s", (created_config["id"],)) is None


# ------------------------------------------------------------------------- 通知
@allure.epic(EPIC)
@allure.feature("通知公告")
class TestNotice:
    @allure.story("新增通知")
    @allure.title("新增通知成功并落库")
    def test_create(self, created_notice):
        Assert.field(created_notice["row"], "notice_title", created_notice["payload"]["noticeTitle"])
        Assert.field(created_notice["row"], "notice_type", "1")

    @allure.story("查询")
    @allure.title("通知详情返回公告内容")
    def test_detail(self, notice_api, created_notice):
        data = Assert.data(notice_api.detail(created_notice["id"]))
        Assert.field(data, "noticeContent", created_notice["payload"]["noticeContent"])

    @allure.story("查询")
    @allure.title("通知列表支持标题模糊查询")
    def test_list_filter(self, notice_api, created_notice):
        rows = Assert.rows(notice_api.list({"pageNum": 1, "pageSize": 10, "noticeTitle": "AT_通知"}))
        assert any(r["noticeId"] == created_notice["id"] for r in rows)

    @allure.story("修改")
    @allure.title("修改通知标题成功且落库")
    def test_update(self, notice_api, db, created_notice):
        data = Assert.data(notice_api.detail(created_notice["id"]))
        data["noticeTitle"] = "AT_修改后的通知"
        Assert.success(notice_api.update(data))
        row = db.query_one("select notice_title from sys_notice where notice_id = %s", (created_notice["id"],))
        Assert.field(row, "notice_title", "AT_修改后的通知")

    @allure.story("删除")
    @allure.title("删除通知成功")
    def test_delete(self, notice_api, db, created_notice):
        Assert.success(notice_api.delete(created_notice["id"]))
        assert db.query_one("select notice_id from sys_notice where notice_id = %s", (created_notice["id"],)) is None


# ------------------------------------------------------------------------- 监控
@allure.epic(EPIC)
@allure.feature("系统监控")
class TestMonitor:
    @allure.story("服务监控")
    @allure.title("服务监控返回 CPU / 内存 / JVM 信息")
    def test_server(self, monitor_api):
        data = Assert.data(monitor_api.server())
        assert "cpu" in data and "mem" in data and "jvm" in data, f"监控字段缺失: {data.keys()}"

    @allure.story("缓存监控")
    @allure.title("缓存监控返回 Redis 基本信息")
    def test_cache(self, monitor_api):
        data = Assert.data(monitor_api.cache())
        assert "info" in data or "dbSize" in data, f"缓存信息缺失: {data.keys()}"

    @allure.story("在线用户")
    @allure.title("在线用户列表返回分页结构")
    def test_online(self, monitor_api):
        body = Assert.success(monitor_api.online_list())
        assert "rows" in body

    @allure.story("定时任务")
    @allure.title("定时任务列表返回分页结构")
    def test_job_list(self, monitor_api):
        body = Assert.success(monitor_api.job_list({"pageNum": 1, "pageSize": 5}))
        assert "total" in body and "rows" in body


# ------------------------------------------------------------------------- 个人中心
@allure.epic(EPIC)
@allure.feature("个人中心")
class TestProfile:
    @allure.story("个人信息")
    @allure.title("个人中心返回当前登录用户信息")
    def test_profile(self, profile_api):
        body = Assert.success(profile_api.profile())
        data = body["data"]
        Assert.field(data, "userName", "admin")
        assert body.get("roleGroup"), "应返回角色分组"
