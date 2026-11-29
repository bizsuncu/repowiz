"""
numberBoxMieumUnderbar.py — 'ㄴ숫자[색상] 제목' 문단을 좌측 번호박스 + 우측 제목 표로 변환
보고서_서식.hwpx 원본 서식 + 사용자 지정 셀 크기·여백·색상.

    from basicNumberBox import make_number_box_nieun
    make_number_box_nieun(hwp, list_id, para, number, title, color_name="파랑")
"""
from _00_common.constants import NUMBER_BOX_COLOR

FONT      = "HY헤드라인M"
FONT_TYPE = 1                   # TTF (원본에서 확인됨)
FONT_SIZE = 16                  # pt (번호·제목)
GAP_FONT_SIZE = 1               # pt (여백칸 — 높이 안 키우려고 최소)

WHITE = (0xFF, 0xFF, 0xFF)
BLACK = (0x00, 0x00, 0x00)

# 짙은 색 계열 (셀 배경용) — COLOR_NAMES(constants.py) 와 이름을 통일
DEFAULT_COLOR_NAME = "파랑"       # color_name 이 없거나 잘못된 값일 때 기본값

# ── 셀 크기 (mm) ──
BOX_HEIGHT_MM = 9               # 표 높이
W_NUM_MM      = 10              # ① 번호칸
W_GAP_MM      = 2               # ② 여백칸
W_TITLE_MM    = 100             # ③ 제목칸
CELL_MARGIN_MM = 0.5            # 모든 셀 안 여백(상하좌우)
LINE_WIDTH    = "0.12mm"


def _mm(hwp, v):
    return hwp.MiliToHwpUnit(v)


def _resolve_color(color_name):
    """색상명을 RGB 튜플로 변환. 미지정(None)이나 잘못된 이름이면 기본색으로 대체."""
    if color_name is None:
        return NUMBER_BOX_COLOR[DEFAULT_COLOR_NAME]
    if color_name in NUMBER_BOX_COLOR:
        return NUMBER_BOX_COLOR[color_name]
    print(f"   ⚠️  '{color_name}' 은 등록된 색상이 아닙니다. "
          f"기본값({DEFAULT_COLOR_NAME})을 사용합니다. "
          f"(사용 가능: {', '.join(NUMBER_BOX_COLOR)})")
    return NUMBER_BOX_COLOR[DEFAULT_COLOR_NAME]


# ─────────────────────────────────────────────
# 글자모양 / 채우기 / 테두리
# ─────────────────────────────────────────────

def _char_shape(hwp, color, size=FONT_SIZE, bold=False):
    """HY헤드라인M + 지정 크기(pt) + 글자색 (+ 굵게 옵션)"""
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    for lang in ("Hangul", "Latin", "Hanja", "Japanese",
                 "Other", "Symbol", "User"):
        setattr(pset, f"FaceName{lang}", FONT)
        setattr(pset, f"FontType{lang}", FONT_TYPE)
    pset.Height = hwp.PointToHwpUnit(size)
    pset.TextColor = hwp.RGBColor(*color)
    pset.Bold = 1 if bold else 0
    hwp.HAction.Execute("CharShape", pset.HSet)


def _fill_color(hwp, rgb):
    """현재 셀(블록) 배경을 지정 RGB 색으로."""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellFill", pset.HSet)
    pset.FillAttr.type = hwp.BrushType("NullBrush|WinBrush")
    pset.FillAttr.WinBrushFaceColor = hwp.RGBColor(*rgb)
    pset.FillAttr.WinBrushHatchColor = hwp.RGBColor(153, 153, 153)
    pset.FillAttr.WinBrushFaceStyle = hwp.HatchStyle("None")
    pset.FillAttr.WindowsBrush = 1
    hwp.HAction.Execute("CellFill", pset.HSet)


def _border_bottom(hwp, rgb):
    """현재 셀(블록) 아래 테두리만 지정 색 실선"""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)
    pset.BorderTypeBottom  = hwp.HwpLineType("Solid")
    pset.BorderWidthBottom = hwp.HwpLineWidth(LINE_WIDTH)
    pset.BorderColorBottom = hwp.RGBColor(*rgb)
    hwp.HAction.Execute("CellBorder", pset.HSet)


def _clear_borders(hwp):
    """현재 셀(블록) 네 변 테두리 없애기"""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)
    for side in ("Top", "Bottom", "Left", "Right"):
        setattr(pset, f"BorderType{side}", hwp.HwpLineType("None"))
    hwp.HAction.Execute("CellBorder", pset.HSet)


def _set_cell_margin(hwp):
    """현재 셀(블록)의 안 여백을 상하좌우 CELL_MARGIN_MM 로."""
    m = _mm(hwp, CELL_MARGIN_MM)
    pset = hwp.HParameterSet.HShapeObject
    hwp.HAction.GetDefault("TablePropertyDialog", pset.HSet)
    pset.HSet.SetItem("ShapeType", 3)
    for item in ("CellMarginLeft", "CellMarginRight",
                 "CellMarginTop", "CellMarginBottom"):
        try:
            pset.HSet.SetItem(item, m)
        except Exception:
            pass
    hwp.HAction.Execute("TablePropertyDialog", pset.HSet)


# ─────────────────────────────────────────────
# 표 생성 / 셀 크기
# ─────────────────────────────────────────────

def _create_sized_table(hwp):
    """1행 3열 표를, 열 너비/행 높이/안 여백을 지정해서 생성한다."""
    m = _mm(hwp, CELL_MARGIN_MM)
    pset = hwp.HParameterSet.HTableCreation
    hwp.HAction.GetDefault("TableCreate", pset.HSet)
    pset.Rows = 1
    pset.Cols = 3
    pset.WidthType = 2          # 2 = 임의값(우리가 폭 지정)
    pset.HeightType = 1         # 1 = 임의값
    pset.CreateItemArray("ColWidth", 3)
    pset.ColWidth.SetItem(0, _mm(hwp, W_NUM_MM))
    pset.ColWidth.SetItem(1, _mm(hwp, W_GAP_MM))
    pset.ColWidth.SetItem(2, _mm(hwp, W_TITLE_MM))
    pset.CreateItemArray("RowHeight", 1)
    pset.RowHeight.SetItem(0, _mm(hwp, BOX_HEIGHT_MM))
    for item in ("CellMarginLeft", "CellMarginRight",
                 "CellMarginTop", "CellMarginBottom"):
        try:
            pset.HSet.SetItem(item, m)
        except Exception:
            pass
    try:
        pset.TreatAsChar = 1
    except Exception:
        pass
    hwp.HAction.Execute("TableCreate", pset.HSet)


def _resize_cell(hwp, width_mm, height_mm):
    """현재 셀 블록의 크기를 조정 (생성값 보정).
    포럼 검증 패턴: ShapeType + ShapeCellSize 아이템을 함께 세팅."""
    pset = hwp.HParameterSet.HShapeObject
    hwp.HAction.GetDefault("TablePropertyDialog", pset.HSet)
    pset.HSet.SetItem("ShapeType", 3)
    pset.HSet.SetItem("ShapeCellSize", 1)
    pset.ShapeTableCell.Width = _mm(hwp, width_mm)
    pset.ShapeTableCell.Height = _mm(hwp, height_mm)
    hwp.HAction.Execute("TablePropertyDialog", pset.HSet)


# ─────────────────────────────────────────────
# 진입점
# ─────────────────────────────────────────────

def make_number_box_mieum_underbar(hwp, list_id, para, number, title, color_name=DEFAULT_COLOR_NAME):
    """
    지정 문단(list_id, para)의 내용을 지우고 번호박스 표를 만든다.
    color_name : NUMBER_BOX_COLOR 에 등록된 색상명 ("빨강", "노랑", "주황", "초록",
                 "파랑", "남색", "보라"). None 이거나 잘못된 값이면 기본색 사용.
    """
    fill_rgb = _resolve_color(color_name)      # 컬러를 3개로 분리 구분

    try:
        # 1) 해당 문단 전체 선택 후 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 열 너비·안 여백 지정해서 표 생성 (커서가 첫 셀 안으로)
        _create_sized_table(hwp)

        # 3) ① 번호칸 — 크기·여백·지정 색 배경·흰 굵은 글씨(16pt, bold)
        hwp.TableCellBlock()
        _resize_cell(hwp, W_NUM_MM, BOX_HEIGHT_MM)
        _set_cell_margin(hwp)
        _fill_color(hwp, fill_rgb)
        _clear_borders(hwp)
        hwp.Cancel()
        hwp.ParagraphShapeAlignCenter()
        _char_shape(hwp, WHITE, FONT_SIZE, bold=True)
        hwp.insert_text(number)
        ZWS = "\u200b"
        hwp.insert_text(ZWS)

        # 4) ② 여백칸 — 크기·여백·글자 1pt
        hwp.TableRightCell()
        hwp.TableCellBlock()
        _resize_cell(hwp, W_GAP_MM, BOX_HEIGHT_MM)
        _set_cell_margin(hwp)
        _clear_borders(hwp)
        hwp.Cancel()
        _char_shape(hwp, BLACK, GAP_FONT_SIZE)

        # 5) ③ 제목칸 — 크기·여백·아래 밑줄(지정 색)·검정 글씨(16pt)
        hwp.TableRightCell()
        hwp.TableCellBlock()
        _resize_cell(hwp, W_TITLE_MM, BOX_HEIGHT_MM)
        _set_cell_margin(hwp)
        _clear_borders(hwp)
        _border_bottom(hwp, fill_rgb)
        hwp.Cancel()
        _char_shape(hwp, BLACK, FONT_SIZE)
        hwp.insert_text(title)

        print(f"✅ 번호박스 생성: [{number}] {title} (색상: {color_name or DEFAULT_COLOR_NAME})  "
              f"({W_NUM_MM}/{W_GAP_MM}/{W_TITLE_MM}mm, h{BOX_HEIGHT_MM}mm, "
              f"여백 {CELL_MARGIN_MM}mm)")
        return True
    except Exception as e:
        print(f"❌ 번호박스 생성 실패: {e}")
        import traceback
        traceback.print_exc()
        return False