"""接口压测脚本：登录后循环访问用户列表 / 部门列表 / 角色列表。

运行方式（先启动后端）：
    locust -f perf/locustfile.py --host http://127.0.0.1:8080

无界面压测：
    locust -f perf/locustfile.py --headless -u 20 -r 5 -t 60s \
        --host http://127.0.0.1:8080 --csv reports/locust --html reports/locust.html
"""
from __future__ import annotations

import os
import random

from locust import HttpUser, between, task

ADMIN_USER = os.getenv("RUOYI_USERNAME", "admin")
ADMIN_PWD = os.getenv("RUOYI_PASSWORD", "admin123")
# 想压吞吐量时把等待时间调到 0.1s：LOCUST_WAIT_MIN=0 LOCUST_WAIT_MAX=0.1
WAIT_MIN = float(os.getenv("LOCUST_WAIT_MIN", "1"))
WAIT_MAX = float(os.getenv("LOCUST_WAIT_MAX", "2"))


class RuoYiUser(HttpUser):
    """模拟一个登录后的后台用户，按 5:3:2 的比例访问三个查询接口。"""

    wait_time = between(WAIT_MIN, WAIT_MAX)
    headers: dict[str, str] = {}

    def on_start(self) -> None:
        with self.client.post(
            "/login",
            json={"username": ADMIN_USER, "password": ADMIN_PWD},
            name="/login 登录",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"登录 HTTP 异常: {resp.status_code}")
                return
            body = resp.json()
            if body.get("code") != 200 or not body.get("token"):
                resp.failure(f"登录业务异常: {body}")
                return
            resp.success()
            self.headers = {"Authorization": f"Bearer {body['token']}"}

    @task(5)
    def user_list(self) -> None:
        page = random.randint(1, 3)
        with self.client.get(
            f"/system/user/list?pageNum={page}&pageSize=10",
            headers=self.headers,
            name="/system/user/list 用户列表",
            catch_response=True,
        ) as resp:
            body = resp.json()
            if body.get("code") != 200:
                resp.failure(f"业务码异常: {body.get('msg')}")
            else:
                resp.success()

    @task(3)
    def dept_list(self) -> None:
        with self.client.get(
            "/system/dept/list",
            headers=self.headers,
            name="/system/dept/list 部门列表",
            catch_response=True,
        ) as resp:
            body = resp.json()
            if body.get("code") != 200:
                resp.failure(f"业务码异常: {body.get('msg')}")
            else:
                resp.success()

    @task(2)
    def role_list(self) -> None:
        with self.client.get(
            "/system/role/list?pageNum=1&pageSize=10",
            headers=self.headers,
            name="/system/role/list 角色列表",
            catch_response=True,
        ) as resp:
            body = resp.json()
            if body.get("code") != 200:
                resp.failure(f"业务码异常: {body.get('msg')}")
            else:
                resp.success()
