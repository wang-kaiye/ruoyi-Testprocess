"""从 pytest --collect-only 输出生成 Markdown 用例清单。

用法：
    python -m pytest --collect-only -q > reports/collect.log
    python scripts/gen_case_list.py reports/collect.log docs/接口用例清单.md
"""
from __future__ import annotations

import re
import sys
from collections import OrderedDict
from pathlib import Path

MODULE_NAMES = {
    "test_auth.py": "登录认证",
    "test_user.py": "用户管理",
    "test_role.py": "角色管理",
    "test_dept.py": "部门管理",
    "test_menu.py": "菜单管理",
    "test_system.py": "岗位/字典/参数/通知/监控",
}


def parse(collect_log: Path) -> "OrderedDict[str, list[tuple[str, str]]]":
    grouped: "OrderedDict[str, list[tuple[str, str]]]" = OrderedDict()
    for raw in collect_log.read_text(encoding="utf-8").splitlines():
        # pytest 把参数化 ID 里的中文转成了 \uXXXX，这里还原成可读中文
        line = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), raw.strip())
        if not line.startswith("testcases/") or "::" not in line:
            continue
        parts = line.split("::")
        file_part = parts[0].split("/")[-1]
        class_name = parts[1] if len(parts) >= 3 else ""
        test_name = parts[-1]
        grouped.setdefault(file_part, []).append((class_name, test_name))
    return grouped


def render(grouped: dict[str, list[tuple[str, str]]]) -> str:
    total = sum(len(v) for v in grouped.values())
    lines = [
        "# 接口自动化测试用例清单",
        "",
        f"> 总用例数：**{total}** 条（由 `pytest --collect-only` 自动生成，不要手工维护）",
        "> 生成命令：`python scripts/gen_case_list.py reports/collect.log docs/接口用例清单.md`",
        "",
    ]
    for file_part, cases in grouped.items():
        title = MODULE_NAMES.get(file_part, file_part)
        lines.append(f"## {title}（`{file_part}`）— {len(cases)} 条")
        lines.append("")
        lines.append("| # | 测试类 | 用例 |")
        lines.append("|---|---|---|")
        for index, (class_name, test_name) in enumerate(cases, start=1):
            lines.append(f"| {index} | {class_name} | {test_name} |")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "reports/collect.log")
    dest = Path(sys.argv[2] if len(sys.argv) > 2 else "docs/接口用例清单.md")
    grouped = parse(src)
    if not grouped:
        raise SystemExit(f"未从 {src} 解析到用例，请先执行 pytest --collect-only")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(render(grouped), encoding="utf-8")
    total = sum(len(v) for v in grouped.values())
    print(f"已生成 {dest}，共 {total} 条用例")


if __name__ == "__main__":
    main()
