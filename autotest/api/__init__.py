"""api 包：按业务模块拆分的接口定义。"""
from api.auth_api import AuthApi
from api.dept_api import DeptApi
from api.menu_api import MenuApi
from api.monitor_api import MonitorApi, ProfileApi
from api.role_api import RoleApi
from api.system_api import ConfigApi, DictDataApi, DictTypeApi, NoticeApi, PostApi
from api.user_api import UserApi

__all__ = [
    "AuthApi",
    "UserApi",
    "RoleApi",
    "DeptApi",
    "MenuApi",
    "PostApi",
    "DictTypeApi",
    "DictDataApi",
    "ConfigApi",
    "NoticeApi",
    "ProfileApi",
    "MonitorApi",
]

