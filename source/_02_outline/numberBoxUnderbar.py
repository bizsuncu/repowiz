"""
numberBoxUnderbar.py — '_숫자[색상] 제목' 문단을 밑줄 강조 박스(표)로 변환
numberBoxEqual.py('=' 박스)와 같은 모양에서 위 선만 없앤 것.
    - 1행 1열 표, 본문 폭 전체
    - 연한 색 배경 + 아래만 진한 색 굵은 선
    - "N. 제목" HY헤드라인M 16pt 검정

    from _02_outline.numberBoxUnderbar import make_number_box_underbar
    make_number_box_underbar(hwp, list_id, para, number, title, color_name="파랑")

문단 서식 유형의 '번호박스 방식'이 '표'일 때 numberBoxBorder.py 가 이 파일을 부른다.
(문단 테두리 방식이면 numberBoxBorder.py 가 직접 문단 테두리로 만든다)
"""
from _00_common.constants import NUMBER_BOX_COLOR
from _02_outline.numberBoxEqual import EQUAL_BOX_BG      # '=' 박스와 같은 연한 배경색

FONT      = "HY헤드라인M"
FONT_TYPE = 1                   # TTF
FONT_SIZE = 16                  # pt

BLACK = (0x00, 0x00, 0x00)      # 글자색은 항상 검정

DEFAULT_COLOR_NAME = "파랑"

BOX_HEIGHT_MM = 9.5              # 표 높이('=' 박스와 같음)
CELL_MARGIN_LEFT_MM  = 1.8
CELL_MARGIN_RIGHT_MM = 1.8
CELL_MARGIN_TOP_MM   = 0.5
CELL_MARGIN_BOTTOM_MM = 0.5
LINE_WIDTH = "0.4mm"             # 아래 선 굵기


def _mm(hwp, v):
    return hwp.MiliToHwpUnit(v)


def _resolve_colors(color_name):
    """색상명 → (아래 선 색, 배경색). 미지정/잘못된 이름이면 기본색."""
    if color_name not in NUMBER_BOX_COLOR:
        if color_name is not None:
            print(f"   ⚠️  '{color_name}' 은 등록된 색상이 아닙니다. "
                  f"기본값({DEFAULT_COLOR_NAME})을 사용합니다.")
        color_name = DEFAULT_COLOR_NAME
    return NUMBER_BOX_COLOR[color_name], EQUAL_BOX_BG[color_name]


# ─────────────────────────────────────────────
# 글자모양 / 채우기 / 테두리
# ─────────────────────────────────────────────

def _char_shape(hwp, color, size):
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    for lang in ("Hangul", "Latin", "Hanja", "Japanese",
                 "Other", "Symbol", "User"):
        setattr(pset, f"FaceName{lang}", FONT)
        setattr(pset, f"FontType{lang}", FONT_TYPE)
    pset.Height = hwp.PointToHwpUnit(size)
    pset.TextColor = hwp.RGBColor(*color)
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


def _set_border(hwp, line_rgb):
    """아래만 지정 색 굵은 실선, 위·좌·우는 없음."""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)
    pset.BorderTypeBottom = hwp.HwpLineType("Solid")
    pset.BorderWidthBottom = hwp.HwpLineWidth(LINE_WIDTH)
    pset.BorderColorBottom = hwp.RGBColor(*line_rgb)
    for side in ("Top", "Left", "Right"):
        setattr(pset, f"BorderType{side}", hwp.HwpLineType("None"))
    hwp.HAction.Execute("CellBorder", pset.HSet)


def _set_cell_margin(hwp):
    pset = hwp.HParameterSet.HShapeObject
    hwp.HAction.GetDefault("TablePropertyDialog", pset.HSet)
    pset.HSet.SetItem("ShapeType", 3)
    margins = {
        "CellMarginLeft":   _mm(hwp, CELL_MARGIN_LEFT_MM),
        "CellMarginRight":  _mm(hwp, CELL_MARGIN_RIGHT_MM),
        "CellMarginTop":    _mm(hwp, CELL_MARGIN_TOP_MM),
        "CellMarginBottom": _mm(hwp, CELL_MARGIN_BOTTOM_MM),
    }
    for item, val in margins.items():
        try:
            pset.HSet.SetItem(item, val)
        except Exception:
            pass
    hwp.HAction.Execute("TablePropertyDialog", pset.HSet)


# ─────────────────────────────────────────────
# 표 생성 / 크기
# ─────────────────────────────────────────────

def _create_box_table(hwp):
    """1행 1열 표를 높이 지정해서 생성한다(폭은 본문 전체 폭)."""
    pset = hwp.HParameterSet.HTableCreation
    hwp.HAction.GetDefault("TableCreate", pset.HSet)
    pset.Rows = 1
    pset.Cols = 1
    pset.WidthType = 0            # 0 = 단에 맞춤(본문 폭 전체)
    pset.HeightType = 1           # 1 = 임의값
    pset.CreateItemArray("RowHeight", 1)
    pset.RowHeight.SetItem(0, _mm(hwp, BOX_HEIGHT_MM))
    try:
        pset.TreatAsChar = 1
    except Exception:
        pass
    hwp.HAction.Execute("TableCreate", pset.HSet)


def _resize_height(hwp, height_mm):
    pset = hwp.HParameterSet.HShapeObject
    hwp.HAction.GetDefault("TablePropertyDialog", pset.HSet)
    pset.HSet.SetItem("ShapeType", 3)
    pset.HSet.SetItem("ShapeCellSize", 1)
    pset.ShapeTableCell.Height = _mm(hwp, height_mm)
    hwp.HAction.Execute("TablePropertyDialog", pset.HSet)


# ─────────────────────────────────────────────
# 진입점
# ─────────────────────────────────────────────

def make_number_box_underbar(hwp, list_id, para, number, title, color_name=DEFAULT_COLOR_NAME):
    """지정 문단(list_id, para)의 내용을 지우고 밑줄 강조 박스를 만든다.
    번호와 제목은 'N. 제목' 형태로 한 셀에 들어간다(번호가 없으면 제목만)."""
    line_rgb, bg_rgb = _resolve_colors(color_name)
    number = (number or "").strip()
    title = (title or "").strip()
    text = f"{number}. {title}" if number else title

    try:
        # 1) 해당 문단 전체 선택 후 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 1행 1열 표 생성 (커서가 셀 안으로)
        _create_box_table(hwp)

        # 3) 셀 서식 — 크기·여백·배경·아래 선
        hwp.TableCellBlock()
        _resize_height(hwp, BOX_HEIGHT_MM)
        _set_cell_margin(hwp)
        _fill_color(hwp, bg_rgb)
        _set_border(hwp, line_rgb)
        hwp.TableVAlignCenter()
        hwp.Cancel()

        # 4) 글자모양 + 'N. 제목'
        _char_shape(hwp, BLACK, FONT_SIZE)
        hwp.insert_text(text)

        print(f"✅ '_' 박스 생성: {text} (색상: {color_name or DEFAULT_COLOR_NAME})")
        return True
    except Exception as e:
        print(f"❌ '_' 박스 생성 실패: {e}")
        import traceback
        traceback.print_exc()
        return False