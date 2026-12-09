"""执行 110 条功能用例，把结果写回 Excel 并生成 JSON 执行记录。

用法：
    autotest\.venv\Scripts\python.exe functional\run_cases.py
    autotest\.venv\Scripts\python.exe functional\run_cases.py --only TC-LOGIN,TC-USER
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import yaml
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import checks  # noqa: E402
from checks import CHECKS, Context  # noqa: E402

CASES_DIR = HERE / "cases"
FILES = ["login.yaml", "user.yaml", "role.yaml", "dept.yaml", "menu.yaml", "system.yaml"]
EXCEL = ROOT / "docs" / "功能测试" / "测试用例.xlsx"
RESULT_JSON = ROOT / "docs" / "功能测试" / "执行结果.json"
EXECUTOR = "autotest"
TODAY = datetime.now().strftime("%Y-%m-%d")


def load_cases() -> list[dict]:
    cases: list[dict] = []
    for name in FILES:
        with open(CASES_DIR / name, encoding="utf-8") as f:
            cases.extend(yaml.safe_load(f) or [])
    return cases


def update_excel(results: list[dict]) -> None:
    wb = load_workbook(EXCEL)
    by_id = {r["id"]: r for r in results}

    for sheet_name in wb.sheetnames:
        if sheet_name in ("用例总览", "执行说明"):
            continue
        ws = wb[sheet_name]
        for row in range(2, ws.max_row + 1):
            case_id = ws.cell(row=row, column=1).value
            result = by_id.get(case_id)
            if not result:
                continue
            ws.cell(row=row, column=12, value=result["status"])
            ws.cell(row=row, column=13, value=result["actual"][:800])
            ws.cell(row=row, column=14, value=EXECUTOR)
            ws.cell(row=row, column=15, value=TODAY)
            ws.cell(row=row, column=16, value=result.get("defect", ""))
            ws.cell(row=row, column=17, value=result.get("evidence", ""))

    # 更新总览统计
    ws = wb["用例总览"]
    counts = {
        "未执行": sum(1 for r in results if r["status"] == "未执行"),
        "通过": sum(1 for r in results if r["status"] == "通过"),
        "失败": sum(1 for r in results if r["status"] == "失败"),
        "阻塞": sum(1 for r in results if r["status"] == "阻塞"),
    }
    for row in range(1, ws.max_row + 1):
        label = ws.cell(row=row, column=1).value
        if label in counts:
            ws.cell(row=row, column=2, value=counts[label])
    wb.save(EXCEL)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="只执行指定前缀，逗号分隔，如 TC-LOGIN,TC-USER")
    args = parser.parse_args()
    prefixes = tuple(p.strip() for p in args.only.split(",") if p.strip())

    cases = [c for c in load_cases() if not prefixes or c["id"].startswith(prefixes)]
    print(f"待执行用例 {len(cases)} 条")

    ctx = Context()
    results: list[dict] = []
    started = time.time()
    try:
        for index, case in enumerate(cases, start=1):
            check_name = case.get("check", "")
            fn = CHECKS.get(check_name)
            t0 = time.perf_counter()
            if fn is None:
                result = {"passed": False, "actual": f"未实现检查函数 {check_name}", "evidence": "", "status": "未执行"}
            else:
                try:
                    output = fn(ctx)
                    result = {
                        "passed": bool(output["passed"]),
                        "actual": output.get("actual", ""),
                        "evidence": output.get("evidence", ""),
                        "status": "通过" if output["passed"] else "失败",
                    }
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    result = {
                        "passed": False,
                        "actual": f"执行异常：{type(exc).__name__}: {exc}",
                        "evidence": "",
                        "status": "阻塞",
                    }
            elapsed = round(time.perf_counter() - t0, 2)
            record = {
                "id": case["id"],
                "module": case["module"],
                "title": case["title"],
                "priority": case["priority"],
                "status": result["status"],
                "passed": result["passed"],
                "actual": result["actual"],
                "evidence": result.get("evidence", ""),
                "elapsed": elapsed,
                "defect": "",
            }
            results.append(record)
            flag = "PASS" if result["passed"] else result["status"]
            print(f"[{index:03d}/{len(cases)}] {case['id']} {flag} {elapsed}s | {result['actual'][:90]}")
    finally:
        ctx.close()
        update_excel(results)

    summary = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "total": len(results),
        "passed": sum(1 for r in results if r["status"] == "通过"),
        "failed": sum(1 for r in results if r["status"] == "失败"),
        "blocked": sum(1 for r in results if r["status"] == "阻塞"),
        "not_run": sum(1 for r in results if r["status"] == "未执行"),
        "duration": round(time.time() - started, 1),
        "results": results,
    }
    RESULT_JSON.parent.mkdir(parents=True, exist_ok=True)
    RESULT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"\n完成：通过 {summary['passed']} / 失败 {summary['failed']} / 阻塞 {summary['blocked']} / 未执行 {summary['not_run']}"
        f"，耗时 {summary['duration']}s"
    )
    print(f"结果：{RESULT_JSON}")
    print(f"Excel：{EXCEL}")


if __name__ == "__main__":
    main()
