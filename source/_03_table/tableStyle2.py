# ================================================================
# HWP 표 서식 스타일 모음 v5.0
# ================================================================
# 표1: style_table    — 제목행 노랑 음영 / 위·아래 굵은 테두리 / 좌·우 테두리 없앰
# 표2: style_table_2  — 헤더행 베이지 음영 / 위·아래 이중선 / 좌·우 얇은 테두리
#                        / 맨 아래 굵은 테두리 / 내부 전체 얇은 그리드
#
# 모든 이동은 style_table 에서 이미 검증된 액션만 사용
# (TableColPageUp/Down, TableCellBlockRow, TableColBegin/End)
# ================================================================

import sys

from _00_common.constants import TABLE_FILL_COLORS

#
try:
    import pyhwpx
except ImportError:
    print("❌ pyhwpx 가 설치되지 않았습니다.")
    print("   pip install pyhwpx 실행 후 다시 시도하세요.")
    sys.exit(1)


DEBUG = True   # 문제 진단 중엔 True 로 두고, 안정화되면 False 로


def _log(msg):
    if DEBUG:
        print(f"   [tableStyle] {msg}")


# ================================================================
# 공통 저수준 함수
# ================================================================
def set_border(hwp, which, line_type="Solid", width="0.4mm"):
    """선택된 셀들의 한쪽 테두리를 지정한 선 종류로 바꾼다. 성공 여부(bool) 반환."""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)
    setattr(pset, f"BorderType{which}", hwp.HwpLineType(line_type))
    if line_type != "None":
        setattr(pset, f"BorderWidth{which}", hwp.HwpLineWidth(width))
    ok = hwp.HAction.Execute("CellBorder", pset.HSet)
    _log(f"set_border({which}, {line_type}, {width}) → {ok}")
    return ok


def set_cell_fill(hwp, r, g, b):
    """선택된 셀들의 배경(음영)을 RGB 색으로 채운다. 성공 여부(bool) 반환."""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellFill", pset.HSet)          # 배경은 CellFill
    pset.FillAttr.type = hwp.BrushType("NullBrush|WinBrush")
    pset.FillAttr.WinBrushFaceColor = hwp.RGBColor(r, g, b)
    pset.FillAttr.WinBrushHatchColor = hwp.RGBColor(153, 153, 153)
    pset.FillAttr.WinBrushFaceStyle = hwp.HatchStyle("None")   # 무늬 없음(단색)
    pset.FillAttr.WindowsBrush = 1
    ok = hwp.HAction.Execute("CellFill", pset.HSet)
    _log(f"set_cell_fill({r},{g},{b}) → {ok}")
    return ok


DEFAULT_FILL_COLOR = "파랑"   # 색 이름이 비어 있을 때 쓸 음영 색


def _fill_rgb(color):
    """음영 색 이름 → (R, G, B).
    색 이름이 없거나(None) 목록에 없는 이름이면, 음영을 빼먹지 않도록
    기본 색('파랑')을 쓰고 콘솔에 알린다."""
    if color in TABLE_FILL_COLORS:
        rgb = TABLE_FILL_COLORS[color]
    else:
        # 기본 색은 '파랑'(색 목록에 '파랑'이 없으면 목록의 첫 번째 색)
        fallback = DEFAULT_FILL_COLOR if DEFAULT_FILL_COLOR in TABLE_FILL_COLORS \
            else next(iter(TABLE_FILL_COLORS), None)
        print(f"⚠️  표 음영 색 {color!r} 을(를) 찾지 못해 기본 색 {fallback!r} 으로 칠합니다.")
        if fallback is None:
            return None
        rgb = TABLE_FILL_COLORS[fallback]
    return int(rgb[0]), int(rgb[1]), int(rgb[2])


def select_column(hwp, side):
    """side: "left"면 맨 왼쪽 열, "right"면 맨 오른쪽 열 전체를 선택"""
    if side == "left":
        hwp.TableColBegin()
    else:
        hwp.TableColEnd()
    hwp.TableColPageUp()
    hwp.TableCellBlock()
    hwp.TableCellBlockExtend()
    hwp.TableColPageDown()


def select_all_cells(hwp):
    """표 전체 셀을 블록 선택. TableColBegin/End + PageUp/Down 조합만 사용."""
    hwp.TableColBegin()
    hwp.TableColPageUp()          # 좌상단(1행 1열)으로
    hwp.TableCellBlock()
    hwp.TableCellBlockExtend()
    hwp.TableColEnd()             # 오른쪽 끝 열까지 확장
    hwp.TableColPageDown()        # 맨 아래 행까지 확장 → 전체 선택


# ================================================================
# 표1 — 기본 스타일
# ================================================================
def style_table(hwp):
    """제목 셀(맨 윗줄) 노랑 음영 / 위·아래 굵은 테두리 / 좌·우 테두리 없앰"""
    if not hwp.CellShape:  # 표 셀 안에 있을 때만 실행
        return False

    # ── 제목 셀(맨 윗줄) → 옅은 노랑 음영 ──
    hwp.TableColPageUp()
    hwp.TableCellBlockRow()
    set_cell_fill(hwp, 255, 255, 155 )   # #FFFFCC
    hwp.Cancel()

    # ── 맨 윗줄 → 위 테두리 굵게 ──
    hwp.TableColPageUp()
    hwp.TableCellBlockRow()
    set_border(hwp, "Top", "Solid")
    hwp.Cancel()

    # ── 맨 아랫줄 → 아래 테두리 굵게 ──
    hwp.TableColPageDown()
    hwp.TableCellBlockRow()
    set_border(hwp, "Bottom", "Solid")
    hwp.Cancel()

    # ── 맨 왼쪽 열 → 왼쪽 테두리 없애기(투명) ──
    select_column(hwp, "left")
    set_border(hwp, "Left", "None")
    hwp.Cancel()

    # ── 맨 오른쪽 열 → 오른쪽 테두리 없애기(투명) ──
    select_column(hwp, "right")
    set_border(hwp, "Right", "None")
    hwp.Cancel()

    return True


def select_all_cells(hwp):
    """표 전체 셀을 블록 선택. TableColBegin/End + PageUp/Down 조합만 사용."""
    hwp.TableColBegin()
    hwp.TableColPageUp()          # 좌상단(1행 1열)으로
    hwp.TableCellBlock()
    hwp.TableCellBlockExtend()
    hwp.TableColEnd()             # 오른쪽 끝 열까지 확장
    hwp.TableColPageDown()        # 맨 아래 행까지 확장 → 전체 선택


def clear_table_format(hwp):
    """표 전체를 한글 기본 테두리(실선 0.12mm, 격자)로 되돌리고,
    안쪽 접합선(이중선 등)과 배경 음영도 모두 초기화한다."""
    select_all_cells(hwp)  # 표 전체 셀 블록 선택

    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorderFill", pset.HSet)
    pset.TypeHorz = hwp.HwpLineType("Solid")  # 안쪽 가로선
    pset.TypeVert = hwp.HwpLineType("Solid")  # 안쪽 세로선
    pset.WidthHorz = hwp.HwpLineWidth("0.12mm")  # 안쪽 가로선 굵기
    pset.WidthVert = hwp.HwpLineWidth("0.12mm")  # 안쪽 세로선 굵기
    for side in ("Top", "Bottom", "Left", "Right"):  # 테두리
        set_border(hwp, side, "Solid", "0.12mm")
    set_cell_fill(hwp, 255, 255, 255)   # 배경을 흰색(무음영)으로
    hwp.HAction.Execute("CellBorderFill", pset.HSet)

    hwp.Cancel()

# ================================================================
# 표2 — 베이지 헤더 그리드 스타일
# ================================================================
def style_table_2(hwp, color, clearFormat=None):
    """헤더행 베이지 음영 + 위·아래 이중선 / 좌·우 얇은 테두리 /
    맨 아래 굵은 테두리 / 내부 전체 얇은 그리드.
    행/열 개수를 별도로 받지 않고, style_table 과 동일한 이동 방식만 사용."""
    if not hwp.CellShape:
        return False

    #기존 적용 서식을 초기화 한다.
    if clearFormat == True:
        clear_table_format(hwp)


    # ── 1) 전체 셀 → 기본 그리드(실선 0.12mm) ──
    select_all_cells(hwp)
    for side in ("Top", "Bottom", "Left", "Right"):
        set_border(hwp, side, "Solid", "0.12mm")
    hwp.Cancel()

    # ── 2) 맨 윗줄(헤더) → 위/아래 이중선 (음영은 맨 마지막에) ──
    hwp.TableColPageUp()
    hwp.TableCellBlockRow()
    # set_border(hwp, "Top", "DoubleSlim", "0.5mm")
    set_border(hwp, "Top", "Solid", "0.1mm")
    set_border(hwp, "Bottom", "DoubleSlim", "0.5mm")
    hwp.Cancel()

    # ── 3) 맨 왼쪽 열 → 왼쪽 테두리 얇게 ──
    select_column(hwp, "left")
    set_border(hwp, "Left", "Solid", "0.1mm")
    hwp.Cancel()

    # ── 4) 맨 오른쪽 열 → 오른쪽 테두리 얇게 ──
    select_column(hwp, "right")
    set_border(hwp, "Right", "Solid", "0.4mm")
    hwp.Cancel()

    # ── 5) 맨 아랫줄 → 아래 테두리 굵게 ──
    hwp.TableColPageDown()
    hwp.TableCellBlockRow()
    set_border(hwp, "Bottom", "Solid", "0.4mm")
    hwp.Cancel()

    # ── 6) 맨 윗줄(헤더) → 음영 ──
    #   테두리를 바꾸는 CellBorder 실행이 셀 배경을 덮어쓸 수 있어서,
    #   음영은 테두리 작업을 모두 끝낸 뒤 마지막에 칠한다.
    rgb = _fill_rgb(color)
    if rgb:
        hwp.TableColPageUp()
        hwp.TableCellBlockRow()
        set_cell_fill(hwp, *rgb)
        hwp.Cancel()

    return True