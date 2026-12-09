"""测试数据工厂：统一构造各模块的新增入参。

好处：
- 字段集中维护，若依加字段只改一处；
- 每条数据都带唯一后缀，避免唯一索引冲突；
- 测试用例只关心「本用例要覆盖的字段」，其余用默认值。
"""
from __future__ import annotations

from typing import Any

from utils.data_util import random_email, random_phone, unique_suffix


def build_user_payload(**overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(5)
    payload = {
        "userName": f"at_u{suffix}",
        "nickName": f"自动化用户{suffix[:5]}",
        "password": "At@123456",
        "deptId": 103,
        "phonenumber": random_phone(),
        "email": f"at_u{suffix}@example.com",
        "sex": "0",
        "status": "0",
        "roleIds": [2],
        "postIds": [1],
        "remark": "自动化测试创建",
    }
    payload.update(overrides)
    return payload


def build_role_payload(**overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(5)
    payload = {
        "roleName": f"AT_自动化角色_{suffix}",
        "roleKey": f"at_{suffix}",
        "roleSort": 9,
        "status": "0",
        "menuIds": [1],
        "remark": "自动化测试创建",
    }
    payload.update(overrides)
    return payload


def build_dept_payload(**overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(5)
    payload = {
        "parentId": 100,
        "deptName": f"AT_测试部门_{suffix}",
        "orderNum": 9,
        "leader": "自动化",
        "phone": random_phone(),
        "email": random_email(),
        "status": "0",
    }
    payload.update(overrides)
    return payload


def build_menu_payload(**overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(5)
    payload = {
        "parentId": 0,
        "menuName": f"AT_测试菜单_{suffix}",
        "orderNum": 9,
        "path": f"at_{suffix}",
        "component": "system/user/index",
        "query": "",
        "routeName": "",
        "isFrame": "1",
        "isCache": "0",
        "menuType": "C",
        "visible": "0",
        "status": "0",
        "perms": f"at:{suffix}:list",
        "icon": "user",
    }
    payload.update(overrides)
    return payload


def build_post_payload(**overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(5)
    payload = {
        "postCode": f"at_{suffix}",
        "postName": f"AT_岗位_{suffix}",
        "postSort": 9,
        "status": "0",
        "remark": "自动化测试创建",
    }
    payload.update(overrides)
    return payload


def build_dict_type_payload(**overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(5)
    payload = {
        "dictName": f"AT_字典_{suffix}",
        "dictType": f"at_{suffix}",
        "status": "0",
        "remark": "自动化测试创建",
    }
    payload.update(overrides)
    return payload


def build_dict_data_payload(dict_type: str, **overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(4)
    payload = {
        "dictSort": 1,
        "dictLabel": f"AT标签{suffix}",
        "dictValue": f"at_value_{suffix}",
        "dictType": dict_type,
        "cssClass": "",
        "listClass": "",
        "isDefault": "N",
        "status": "0",
        "remark": "自动化测试创建",
    }
    payload.update(overrides)
    return payload


def build_config_payload(**overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(5)
    payload = {
        "configName": f"AT_参数_{suffix}",
        "configKey": f"at_{suffix}",
        "configValue": "test_value",
        "configType": "N",
        "remark": "自动化测试创建",
    }
    payload.update(overrides)
    return payload


def build_notice_payload(**overrides: Any) -> dict[str, Any]:
    suffix = unique_suffix(5)
    payload = {
        "noticeTitle": f"AT_通知_{suffix}",
        "noticeType": "1",
        "noticeContent": "自动化测试通知内容",
        "status": "0",
    }
    payload.update(overrides)
    return payload
