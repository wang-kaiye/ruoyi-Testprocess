# 若依后台管理系统测试记录

被测系统是 RuoYi-Vue 3.9.2（Spring Boot 3.5 + JDK 17 + MySQL 8 + Redis），本地直接跑的，没用 Docker。仓库里是我做功能测试、接口自动化和 UI 自动化时留下的代码、用例和文档。

仓库地址：https://github.com/wang-kaiye/ruoyi-Testprocess

## 起因

毕业前后一直在补测试相关的东西，看视频、刷题到一定阶段后，觉得还是得找个真实系统从头走一遍：先写用例、提缺陷，再把稳定的用例做成接口自动化，最后补几条 UI 主流程。选若依是因为它开源、模块比较全，很多公司的后台也是这套。

断断续续做了几天，大部分时间花在补用例和调 UI 的等待上。踩的坑都记在下面，数字都是本机跑出来的。

## 仓库结构

```
autotest/        接口自动化，pytest + requests + allure
functional/      功能测试用例（yaml）和执行脚本（生成 Excel、回写结果）
ui_tests/        UI 自动化，selenium + PO 模式 + Chrome
docs/            功能点脑图、测试计划、用例、缺陷、测试报告、环境记录
perf/            locust 压测脚本
postman/         最早调登录接口用的 Postman 集合
scripts/         建库、启动后端、跑测试的批处理脚本
backend/         若依后端源码（Gitee springboot3 分支）
```

前端没放进仓库，用的时候现 clone：

```bash
git clone --depth 1 https://gitee.com/ys-gitee/RuoYi-Vue3.git frontend
```

## 环境

| 组件 | 版本 |
|---|---|
| JDK | 17 |
| Maven | 3.9.4 |
| MySQL | 8.0.40 |
| Redis | 3.2.100 |
| Python | 3.13.7 |
| Chrome | 158.0.8127.108 |

后端 8080，前端 dev server 跑在 1024。

## 怎么跑

### 一键启动 / 停止

```bat
scripts\start-all.bat      rem 启动 MySQL、Redis、后端、前端
scripts\status-all.bat     rem 查看端口和进程
scripts\stop-all.bat       rem 停止前端、后端、Redis（MySQL 默认保留）
```

`stop-all.bat` 如果要连 MySQL 一起停：

```bat
scripts\stop-all.bat -IncludeMysql
```

脚本在 `scripts\services.ps1`，Redis 路径、JDK 路径都在文件开头，换机器改那几行就行。
启动日志在 `runtime\*.log`。

### 手动启动

```bat
scripts\init-db.bat 123456
cd backend
mvn -B -DskipTests package
cd ..
scripts\start-backend.bat
```

### 1. 启动前端

```bat
cd frontend
npm install
npm run dev -- --port 1024 --strictPort
```

### 2. 装测试依赖

```bat
cd autotest
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. 跑测试

```bat
rem 接口：132 条
scripts\run-tests.bat

rem 功能：生成 Excel 再执行，结果会回写到 Excel
cd autotest
.venv\Scripts\python.exe ..\functional\gen_excel.py
.venv\Scripts\python.exe ..\functional\run_cases.py

rem UI：22 条，前端要先起来
cd ..\ui_tests
..\autotest\.venv\Scripts\python.exe -m pytest
```

Allure 报告：

```bat
tools\allure-2.29.0\bin\allure.bat serve autotest\reports\allure-results
tools\allure-2.29.0\bin\allure.bat serve ui_tests\reports\allure-results
```

第一次用先跑 `scripts\install-allure.bat` 下载 Allure，约 37MB。

## 跑出来的结果

### 功能测试

按 6 个模块设计了 110 条用例，全部执行完：

| 模块 | 用例 | 通过 | 失败 |
|---|---:|---:|---:|
| 登录认证 | 12 | 12 | 0 |
| 用户管理 | 40 | 32 | 8 |
| 角色管理 | 20 | 20 | 0 |
| 部门管理 | 14 | 14 | 0 |
| 菜单管理 | 12 | 12 | 0 |
| 岗位/字典/参数 | 12 | 12 | 0 |
| 合计 | 110 | 102 | 8 |

8 条失败都在用户管理，原因比较集中：密码为空或 4 位能创建、手机号 10 位能创建、账号能带 `@#$`、修改/删除不存在的用户只提示「操作失败」、导入非 Excel 文件报 NPE。这些不是脚本问题，是后端确实没校验。

用例和执行结果在 [docs/功能测试/测试用例.xlsx](docs/功能测试/测试用例.xlsx)，缺陷复现步骤在 [缺陷清单](docs/功能测试/缺陷清单.md)。

### 接口自动化

132 条，覆盖登录、用户、角色、部门、菜单、岗位/字典/参数/通知/监控，跑一次 7 秒左右：

```
131 passed, 1 xfailed in 7.05s
```

那 1 条 xfail 是「密码为空也能创建用户」，缺陷还挂着，修好之后会变成 XPASS 提醒我改用例。

### UI 自动化

22 条，三条流程：登录、用户增删改查、权限校验。每条用例新开一个 Chrome，全部跑完 2 分钟左右，最近一次 `22 passed in 121.69s`。

### 压测

locust 压了登录、用户列表、部门列表、角色列表。100 并发 30 秒：

```
24,697 个请求，0 失败，聚合 839 RPS，P95 80ms
```

用户列表最热，420 RPS。登录平均 318ms，是 BCrypt 故意慢，不是性能问题。P99 有 140ms 的毛刺，看了下配置，Druid 连接池 `maxActive` 只有 20，100 并发会排队。

## 用例怎么设计的

先按模块把功能点列出来（[脑图](docs/功能测试/功能点脑图.png)），再按功能点写用例。主要用了这几种方法：

- 等价类和边界值：账号、密码、手机号、备注这些单输入字段；
- 判定表：菜单类型（目录/菜单/按钮）和它下面字段的联动；
- 场景法：新增用户 → 分配角色 → 登录看菜单 → 删除；
- 状态迁移：用户正常 ↔ 停用，停用后还能不能登录；
- 错误推测：重复提交、特殊字符、SQL 注入、越权。

Excel 里除了编号、模块、标题、前置、步骤、数据、预期、优先级，还加了「设计方法」和「执行结果/实际结果/关联缺陷」，方便后面回写和统计。

## 发现的问题

一共记了 10 个，比较值得说的是：

| 编号 | 问题 | 严重程度 |
|---|---|---|
| BUG-01 | 新增用户密码为空也能创建成功 | 中 |
| BUG-02 | 查询不存在的用户返回 500，报 NPE | 中 |
| BUG-06 | 登录账号允许 `@#$` 等特殊字符 | 中 |
| BUG-07 | 密码最小长度没校验，4 位也能建 | 中 |
| BUG-08 | 手机号 10 位也能建 | 中 |

其余 5 个是提示不明确、返回码不一致、导入报 NPE 这类。完整列表和复现命令在 [功能测试/缺陷清单.md](docs/功能测试/缺陷清单.md)，接口自动化单独发现的几个在 [接口缺陷记录.md](docs/接口缺陷记录.md)。

## 踩过的坑

1. `java -version` 是 1.8，但 `JAVA_HOME` 指到了 17，Maven 编译用 17、启动用 1.8，直接 `UnsupportedClassVersionError`。后来启动脚本里强制用 `%JAVA_HOME%\bin\java.exe`。
2. 若依强依赖 Redis，只起 MySQL 的时候后端能启动，但登录一直 500。
3. 验证码默认开着，自动化登录拿不到 token，只能先去 `sys_config` 把 `sys.account.captchaEnabled` 关掉。
4. MySQL 8 导入 SQL 要指定 `utf8mb4`，不然中文是乱的。
5. GitHub 当时访问不稳定，源码是从 Gitee 拉的；Allure 从 Maven Central 下。
6. Chrome 会记住密码，UI 用例里测试空账号/空密码时被自动填充坑了一次，后来每条用例用独立用户目录 + 键盘清空才稳定。
7. 若依的用户、角色、部门删除都是软删除，接口删完数据还在表里，清理测试数据必须走 SQL。

## 还没做完的

- GitHub Actions 的配置是按官方文档写的，本机访问 GitHub 不稳定，没在云端真正跑过一次；
- 兼容性只测了 Chrome 158，Edge 和不同分辨率没覆盖；
- 导入只验证了模板下载和非法文件拦截，真实的批量导入没造数据测；
- 8 条失败用例对应的缺陷还没修，所以这批测试还没到「bug 清零」的退出标准。

## 文档

| 文档 | 内容 |
|---|---|
| [环境搭建](docs/环境搭建.md) | 从零部署若依的过程和坑 |
| [功能点脑图](docs/功能测试/功能点脑图.png) | 6 个模块的功能点，另有可交互 HTML |
| [测试计划](docs/功能测试/测试计划.md) | 范围、策略、进度、风险、退出标准 |
| [测试用例](docs/功能测试/测试用例.xlsx) | 110 条，含执行结果 |
| [功能测试缺陷清单](docs/功能测试/缺陷清单.md) | 10 个问题的复现和建议 |
| [测试报告](docs/功能测试/测试报告.md) | 执行统计、覆盖率、结论 |
| [接口用例清单](docs/接口用例清单.md) | 132 条接口用例 |
| [接口缺陷记录](docs/接口缺陷记录.md) | 接口自动化发现的 5 个问题 |
| [压测记录](docs/压测记录.md) | 场景、数据、瓶颈分析 |
| [搭建过程](docs/搭建过程.md) | 搭框架时的记录，偏流水账 |
| [运行记录](docs/运行记录/README.md) | 环境版本、登录响应、pytest 日志、压测原始数据 |
