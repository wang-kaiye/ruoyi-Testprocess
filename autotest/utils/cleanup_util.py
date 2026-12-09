"""测试数据清理：在会话开始/结束时清理 at_ 前缀的脏数据。

解决什么问题：
上一次执行中途失败，残留的用户/角色/部门会占用唯一索引或影响列表断言；
每次跑之前先清一遍，用例才能真正「可重复执行」。
"""
from __future__ import annotations

from utils.db_util import DBClient
from utils.logger_util import logger

PREFIX = "at_"


def cleanup_test_data(db: DBClient) -> dict[str, int]:
    """按依赖顺序删除测试数据，返回各表删除行数。"""
    stats: dict[str, int] = {}

    # 用户：先删关联表，再删主表（测试账号 userName 以 at_ 开头）
    user_ids = db.query_all("select user_id from sys_user where user_name like %s", (f"{PREFIX}%",))
    ids = [row["user_id"] for row in user_ids]
    if ids:
        placeholders = ",".join(["%s"] * len(ids))
        db.execute(f"delete from sys_user_role where user_id in ({placeholders})", ids)
        db.execute(f"delete from sys_user_post where user_id in ({placeholders})", ids)
        stats["sys_user"] = db.execute(f"delete from sys_user where user_id in ({placeholders})", ids)

    # 角色：先删角色-菜单、角色-部门关联
    role_ids = db.query_all("select role_id from sys_role where role_key like %s", (f"{PREFIX}%",))
    rids = [row["role_id"] for row in role_ids]
    if rids:
        placeholders = ",".join(["%s"] * len(rids))
        db.execute(f"delete from sys_role_menu where role_id in ({placeholders})", rids)
        db.execute(f"delete from sys_role_dept where role_id in ({placeholders})", rids)
        db.execute(f"delete from sys_user_role where role_id in ({placeholders})", rids)
        stats["sys_role"] = db.execute(f"delete from sys_role where role_id in ({placeholders})", rids)

    # 部门（存在子部门时先删子级，测试数据 parent_id 均指向 100）
    dept_ids = db.query_all("select dept_id from sys_dept where dept_name like %s order by dept_id desc", (f"AT%",))
    if dept_ids:
        dids = [row["dept_id"] for row in dept_ids]
        placeholders = ",".join(["%s"] * len(dids))
        db.execute(f"delete from sys_role_dept where dept_id in ({placeholders})", dids)
        stats["sys_dept"] = db.execute(f"delete from sys_dept where dept_id in ({placeholders})", dids)

    # 菜单
    menu_ids = db.query_all("select menu_id from sys_menu where menu_name like %s", (f"AT%",))
    if menu_ids:
        mids = [row["menu_id"] for row in menu_ids]
        placeholders = ",".join(["%s"] * len(mids))
        db.execute(f"delete from sys_role_menu where menu_id in ({placeholders})", mids)
        stats["sys_menu"] = db.execute(f"delete from sys_menu where menu_id in ({placeholders})", mids)

    # 岗位 / 字典 / 参数 / 通知
    stats["sys_post"] = db.execute("delete from sys_post where post_code like %s", (f"{PREFIX}%",))
    stats["sys_dict_type"] = db.execute("delete from sys_dict_type where dict_type like %s", (f"{PREFIX}%",))
    stats["sys_dict_data"] = db.execute("delete from sys_dict_data where dict_type like %s", (f"{PREFIX}%",))
    stats["sys_config"] = db.execute("delete from sys_config where config_key like %s", (f"{PREFIX}%",))
    stats["sys_notice"] = db.execute("delete from sys_notice where notice_title like %s", (f"AT%",))

    cleaned = {k: v for k, v in stats.items() if v}
    if cleaned:
        logger.info(f"清理历史测试数据: {cleaned}")
    else:
        logger.debug("无历史测试数据需要清理")
    return cleaned


# ---------------------------------------------------------------------------
# 单条数据硬删除：fixture teardown 使用，避免软删除数据越积越多
# ---------------------------------------------------------------------------
def hard_delete_user(db: DBClient, user_id: int) -> None:
    db.execute("delete from sys_user_role where user_id = %s", (user_id,))
    db.execute("delete from sys_user_post where user_id = %s", (user_id,))
    db.execute("delete from sys_user where user_id = %s", (user_id,))


def hard_delete_role(db: DBClient, role_id: int) -> None:
    db.execute("delete from sys_role_menu where role_id = %s", (role_id,))
    db.execute("delete from sys_role_dept where role_id = %s", (role_id,))
    db.execute("delete from sys_user_role where role_id = %s", (role_id,))
    db.execute("delete from sys_role where role_id = %s", (role_id,))


def hard_delete_dept(db: DBClient, dept_id: int) -> None:
    db.execute("delete from sys_role_dept where dept_id = %s", (dept_id,))
    db.execute("delete from sys_dept where dept_id = %s", (dept_id,))


def hard_delete_menu(db: DBClient, menu_id: int) -> None:
    db.execute("delete from sys_role_menu where menu_id = %s", (menu_id,))
    db.execute("delete from sys_menu where menu_id = %s", (menu_id,))


def hard_delete_post(db: DBClient, post_id: int) -> None:
    db.execute("delete from sys_user_post where post_id = %s", (post_id,))
    db.execute("delete from sys_post where post_id = %s", (post_id,))

