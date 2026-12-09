import json
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path('.')
EXCEL = ROOT / 'docs' / '功能测试' / '测试用例.xlsx'
RESULT = ROOT / 'docs' / '功能测试' / '执行结果.json'
MAPPING = {
    'TC-USER-012': 'BUG-06',
    'TC-USER-014': 'BUG-04',
    'TC-USER-015': 'BUG-01',
    'TC-USER-016': 'BUG-07',
    'TC-USER-018': 'BUG-08',
    'TC-USER-029': 'BUG-09',
    'TC-USER-033': 'BUG-05',
    'TC-USER-039': 'BUG-10',
}
data = json.loads(RESULT.read_text(encoding='utf-8'))
for r in data['results']:
    if r['id'] in MAPPING:
        r['defect'] = MAPPING[r['id']]
RESULT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

wb = load_workbook(EXCEL)
for name in wb.sheetnames:
    if name in ('用例总览', '执行说明'):
        continue
    ws = wb[name]
    for row in range(2, ws.max_row + 1):
        cid = ws.cell(row=row, column=1).value
        if cid in MAPPING:
            ws.cell(row=row, column=16, value=MAPPING[cid])
wb.save(EXCEL)
print('mapped', len(MAPPING), 'failed cases to defects')
