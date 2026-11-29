"""
applyTableStyle.py — 문단 어디든 '표스타일N'이 있으면 표에 스타일을 적용
outlineNumber.run_keyword_by_0 에서 호출된다.

    from applyTableStyle import TABLE_STYLE_RE, apply_table_style

사용법:
    표 안 셀에 (앞뒤 다른 문구와 함께) '표스타일1' 이 포함된 문단을 블록 지정 → Ctrl+Alt+0
    → 텍스트는 그대로 두고, 현재 표에 style_table_1 을 적용
    → 표 밖에서 실행하면 오류만 출력하고 아무 것도 하지 않음
"""

import re

from _03_table.tableStyle1 import style_table_1
from _03_table.tableStyle2 import style_table_2
from _03_table.tableStyle3 import style_table_3


TABLE_STYLES = {
    "1": style_table_1,
    "2": style_table_2,
    "3": style_table_3,

}

def apply_table_style(hwp, n, color=None):
    """현재 커서가 있는 표에 표스타일N 을 적용. 성공하면 True."""
    if not hwp.CellShape:
        print("❌ 표 안에서 실행해주세요. ('표스타일N'은 표 셀 안에서만 동작합니다)")
        return False

    func = TABLE_STYLES.get(n)
    if func is None:
        print(f"⚠️  표스타일{n} 은 아직 구현되지 않았습니다.")
        return False

    return func(hwp, color, clearFormat=True)