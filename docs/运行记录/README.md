# 运行记录

本地跑测试时随手存下来的几个文件，换机器或者过一段时间可以拿来对比。

| 文件 | 是什么 | 怎么来的 |
|---|---|---|
| [环境信息.txt](环境信息.txt) | JDK、Maven、MySQL、Redis、Python 和测试依赖的版本 | 启动后端后采集 |
| [接口验证.txt](接口验证.txt) | `/login` 和 `/getInfo` 的返回，token 截断了 | curl 调本地 8080 |
| [pytest-final.txt](pytest-final.txt) | 接口全量回归的输出 | `python -m pytest` |
| [locust-100u_stats.csv](locust-100u_stats.csv) | 100 并发压测的原始统计 | locust `--headless` |

报告截图在 `docs/images/`：`allure-overview.png`、`locust.png`。

一些数字：

- 接口 132 条，131 通过，1 个已知缺陷用 xfail 挂着，跑完 7 秒左右；
- 压测 100 并发 30 秒，24,697 个请求，0 失败，839 RPS，P95 80ms；
- `/login` 能拿到 JWT，`/getInfo` 返回 admin 和 `*:*:*` 权限。

`autotest/reports/`、`ui_tests/reports/` 和根目录 `reports/` 是每次跑都会重新生成的，没提交到仓库。
