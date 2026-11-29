"""
makeTable.py — '표N R*C' 블록을 제목 + R행 C열 표(서식 적용)로 변환
outlineNumber.run_keyword_by_0 에서 좌표를 받아 호출된다.

    from makeTable import make_table_at
    make_table_at(hwp, list_id, para, n, rows, cols)

입력 예:  표1  3*4
  → ❚제목❚ (맑은 고딕 13)
    [3행 4열 표] (표 안 맑은 고딕 12 + 표1 스타일)
"""

from _03_table.tableStyle1 import style_table_1      # 표1 스타일 
from _03_table.tableStyle2 import style_table_2    # 표2 스타일 
from _03_table.tableStyle3 import style_table_3    # 표2 스타일 


TITLE_TEXT   = "❚제목❚"                    # 표 위 제목(자리표시자)
TITLE_FONT   = "맑은 고딕"
TITLE_SIZE   = 13
CELL_FONT    = "맑은 고딕"
CELL_SIZE    = 12
FONT_TYPE    = 1                           # TTF


def _set_char_shape(hwp, font, size):
    """현재 선택(또는 커서)의 글꼴·크기를 지정."""
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    for lang in ("Hangul", "Latin", "Hanja", "Japanese",
                 "Other", "Symbol", "User"):
        setattr(pset, f"FaceName{lang}", font)
        setattr(pset, f"FontType{lang}", FONT_TYPE)
    pset.Height = hwp.PointToHwpUnit(size)
    hwp.HAction.Execute("CharShape", pset.HSet)


def _select_all_cells(hwp):
    """표 첫 셀(A1)에서 전체 셀을 블록 선택."""
    hwp.TableCellBlock()          # 현재 셀부터
    hwp.TableCellBlockExtend()    # 확장 모드
    hwp.TableColEnd()             # 오른쪽 끝까지(1행 전체)
    hwp.TableColPageDown()        # 아래 끝까지(→ 전체 셀)


def _style_1(hwp, color):
    """표1 = tableBorder.py 의 기본 스타일"""
    return style_table_1(hwp, color)

def _style_2(hwp, color):
    """표2 = tableBorder.py 의 표2 스타일"""
    return style_table_2(hwp, color)

def _style_3(hwp, color):
    """표3 = tableBorder.py 의 표3 스타일"""
    return style_table_3(hwp, color)

# 표 종류별 스타일 — 여기에 표2, 표3 추가
STYLES = {
    "1": _style_1,
    "2": _style_2,
    "3": _style_3,

}


def make_table_at(hwp, list_id, para, n, color, rows, cols):
    """(list_id, para) 문단의 '표N R*C' 를 지우고 제목+표를 만들어 서식 적용."""
    if n not in STYLES:
        print(f"⚠️  표{n} 스타일은 아직 없습니다. (표1 만 구현)")
        return False
    if rows < 1 or cols < 1:
        print(f"⚠️  표 크기가 올바르지 않습니다: {rows}*{cols}")
        return False

    try:
        # 1) '표N R*C' 문단 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 제목 줄 삽입 (맑은 고딕 13) → 줄바꿈
        hwp.set_pos(list_id, para, 0)
        hwp.ParagraphShapeAlignCenter()                # ← 추가: 가운데 정렬
        _set_char_shape(hwp, TITLE_FONT, TITLE_SIZE)   # 커서 글꼴 지정 후 입력
        hwp.insert_text(TITLE_TEXT)
        hwp.BreakPara()                                # 다음 줄로

        # 3) 표 생성 (커서가 첫 셀 A1 안으로 들어감)
        hwp.ParagraphShapeAlignRight()
        hwp.create_table(rows, cols, treat_as_char=True)

        # 4) 표 안 글꼴 지정 (전체 셀 선택 → 맑은 고딕 12)
        _select_all_cells(hwp)
        _set_char_shape(hwp, CELL_FONT, CELL_SIZE)
        hwp.Cancel()

        # 5) 표N 스타일 적용 (테두리·음영 등)
        print(f"ℹ️  표{n} 스타일 적용 — 음영 색: {color!r}")
        STYLES[n](hwp, color)

        print(f"✅ 표{n} 생성 완료: {rows}행 {cols}열 (+제목)")
        return True
    except Exception as e:
        print(f"❌ 표 생성 실패: {e}")
        import traceback
        traceback.print_exc()
        return False