"""把 functional/cases/*.yaml 生成可执行的 Excel 测试用例。

输出：docs/功能测试/测试用例.xlsx
包含：用例总览、6 个模块明细（带筛选/冻结/数据验证）、执行说明。
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
CASES_DIR = ROOT / "functional" / "cases"
OUTPUT = ROOT / "docs" / "功能测试" / "测试用例.xlsx"

FILES = ["login.yaml", "user.yaml", "role.yaml", "dept.yaml", "menu.yaml", "system.yaml"]
HEADERS = [
    "用例编号",
    "模块",
    "子功能",
    "用例标题",
    "前置条件",
    "操作步骤",
    "测试数据",
    "预期结果",
    "优先级",
    "用例类型",
    "设计方法",
    "执行结果",
    "实际结果",
    "执行人",
    "执行日期",
    "关联缺陷",
    "证据",
    "备注",
]
WIDTHS = [14, 10, 14, 34, 30, 40, 24, 44, 8, 9, 11, 10, 46, 9, 12, 11, 26, 20]

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
TITLE_FONT = Font(bold=True, size=16, color="1F4E79")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)


def load_cases() -> list[dict]:
    cases: list[dict] = []
    for name in FILES:
        with open(CASES_DIR / name, encoding="utf-8") as f:
            cases.extend(yaml.safe_load(f) or [])
    return cases


def build_overview(wb: Workbook, cases: list[dict]) -> None:
    ws = wb.active
    ws.title = "用例总览"
    ws["A1"] = "若依后台管理系统 功能测试用例"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A1:F1")

    info = [
        ("被测系统", "RuoYi-Vue 3.9.2 / Spring Boot 3.5.16 / JDK 17"),
        ("测试模块", "登录认证、用户管理、角色管理、部门管理、菜单管理、基础数据"),
        ("用例总数", len(cases)),
        ("用例格式", "Excel（本文件），字段含前置、步骤、数据、预期、优先级、设计方法"),
        ("编写日期", "2026-12-09"),
        ("编写人", "本人"),
    ]
    row = 3
    for key, value in info:
        ws.cell(row=row, column=1, value=key).font = Font(bold=True)
        ws.cell(row=row, column=2, value=value)
        row += 1

    row += 1
    ws.cell(row=row, column=1, value="一、模块与优先级分布").font = Font(bold=True, size=12)
    row += 1
    headers = ["模块", "用例数", "P0", "P1", "P2"]
    for col, text in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col, value=text)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER
    modules = ["登录认证", "用户管理", "角色管理", "部门管理", "菜单管理", "基础数据"]
    row += 1
    for module in modules:
        subset = [c for c in cases if c["module"] == module]
        priority = Counter(c["priority"] for c in subset)
        values = [module, len(subset), priority.get("P0", 0), priority.get("P1", 0), priority.get("P2", 0)]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=row, column=col, value=value)
            cell.border = BORDER
            cell.alignment = CENTER if col > 1 else Alignment(vertical="center")
        row += 1
    totals = [len(cases)] + [sum(1 for c in cases if c["priority"] == p) for p in ("P0", "P1", "P2")]
    for col, value in enumerate(["合计"] + totals, start=1):
        cell = ws.cell(row=row, column=col, value=value)
        cell.font = Font(bold=True)
        cell.border = BORDER
        cell.alignment = CENTER if col > 1 else Alignment(vertical="center")

    row += 2
    ws.cell(row=row, column=1, value="二、设计方法分布").font = Font(bold=True, size=12)
    row += 1
    for method, count in Counter(c["method"] for c in cases).most_common():
        ws.cell(row=row, column=1, value=method).border = BORDER
        ws.cell(row=row, column=2, value=count).border = BORDER
        row += 1

    row += 1
    ws.cell(row=row, column=1, value="三、执行结果统计").font = Font(bold=True, size=12)
    row += 1
    for result in ("未执行", "通过", "失败", "阻塞"):
        ws.cell(row=row, column=1, value=result).border = BORDER
        ws.cell(row=row, column=2, value=0).border = BORDER
        row += 1

    ws.column_dimensions["A"].width = 18
    for col in "BCDEF":
        ws.column_dimensions[col].width = 24


def build_module_sheet(wb: Workbook, module: str, cases: list[dict]) -> None:
    ws = wb.create_sheet(module)
    for col, header in enumerate(HEADERS, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col)].width = WIDTHS[col - 1]
    ws.row_dimensions[1].height = 24

    for idx, case in enumerate(cases, start=2):
        values = [
            case["id"],
            case["module"],
            case["sub"],
            case["title"],
            case["pre"],
            case["steps"],
            case["data"],
            case["expected"],
            case["priority"],
            case["type"],
            case["method"],
            "未执行",
            "",
            "",
            "",
            "",
            "",
            "",
        ]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=idx, column=col, value=value)
            cell.border = BORDER
            cell.alignment = CENTER if col in (9, 10, 11, 12, 14, 15) else WRAP
            cell.font = Font(size=9)

    last_row = len(cases) + 1
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:R{last_row}"

    priority_dv = DataValidation(type="list", formula1='"P0,P1,P2"', allow_blank=False)
    result_dv = DataValidation(type="list", formula1='"未执行,通过,失败,阻塞"', allow_blank=False)
    ws.add_data_validation(priority_dv)
    ws.add_data_validation(result_dv)
    priority_dv.add(f"I2:I{last_row}")
    result_dv.add(f"L2:L{last_row}")


def build_guide(wb: Workbook) -> None:
    ws = wb.create_sheet("执行说明")
    lines = [
        ("用例编号", "TC-模块-序号，模块内唯一"),
        ("前置条件", "执行前必须满足的账号、数据、页面状态"),
        ("操作步骤", "按编号执行，步骤需可复现"),
        ("测试数据", "具体输入值，含边界值/非法值"),
        ("预期结果", "可观察、可判定；来自需求与实际业务规则"),
        ("优先级", "P0 核心流程 / P1 重要功能 / P2 次要或体验"),
        ("用例类型", "功能 / 界面 / 权限 / 安全 / 兼容性"),
        ("设计方法", "等价类 / 边界值 / 判定表 / 场景法 / 状态迁移 / 错误推测"),
        ("执行结果", "未执行 / 通过 / 失败 / 阻塞；失败必须关联缺陷编号"),
        ("证据", "截图、日志或接口响应文件路径"),
        ("填写原则", "正向用例一条覆盖多个测试点；逆向用例一个测试点一条"),
    ]
    ws["A1"] = "测试用例执行说明"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A1:B1")
    for idx, (key, value) in enumerate(lines, start=3):
        ws.cell(row=idx, column=1, value=key).font = Font(bold=True)
        ws.cell(row=idx, column=1).border = BORDER
        ws.cell(row=idx, column=2, value=value).border = BORDER
        ws.cell(row=idx, column=2).alignment = WRAP
    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 80


def main() -> None:
    cases = load_cases()
    assert len(cases) == 110, f"用例数应为 110，实际 {len(cases)}"
    wb = Workbook()
    build_overview(wb, cases)
    for module in ["登录认证", "用户管理", "角色管理", "部门管理", "菜单管理", "基础数据"]:
        subset = [c for c in cases if c["module"] == module]
        build_module_sheet(wb, module, subset)
    build_guide(wb)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUTPUT)
    print(f"已生成 {OUTPUT}，共 {len(cases)} 条用例")


if __name__ == "__main__":
    main()
