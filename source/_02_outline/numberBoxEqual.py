"""
numberBoxEqual.py — '=숫자[색상] 제목' 문단을 밑줄 강조 박스로 변환
모양.hwp 원본 서식 (연한 배경 + 위아래 굵은 라인).

    from numberBoxEqual import make_number_box_equal
    make_number_box_equal(hwp, list_id, para, number, title, color_name="파랑")
"""
from _00_common.constants import NUMBER_BOX_COLOR
from settings import get_setting


FONT      = "HY헤드라인M"
FONT_TYPE = 1                   # TTF
FONT_SIZE = 16                  # pt

BLACK = (0x00, 0x00, 0x00)      # 글자색은 항상 검정 (원본과 동일)

# 색상별 배경(연한 톤) + 위아래 선 색(진한 톤)
# NUMBER_BOX_COLOR(진한 색)를 라인 색으로 재사용하고,
# 배경은 그 색을 아주 옅게 섞은 톤으로 별도 관리
EQUAL_BOX_BG = {
    "빨강": (0xFB, 0xE9, 0xE9),
    "노랑": (0xFB, 0xF3, 0xDA),
    "주황": (0xFB, 0xEC, 0xDD),
    "초록": (0xE3, 0xF3, 0xE6),
    "파랑": (0xE8, 0xF7, 0xFC),   # #E8F7FC — 원본 파일 값
    "남색": (0xE3, 0xE8, 0xF3),
    "보라": (0xF0, 0xE6, 0xF4),
}
DEFAULT_COLOR_NAME = "파랑"

BOX_HEIGHT_MM = 9.5              # 표 높이 (원본 2692 HWPUNIT ≈ 9.5mm)
BOX_WIDTH_MM  = None             # None 이면 본문 폭 그대로 (원본이 특정 폭 고정이 아님)
CELL_MARGIN_LEFT_MM  = 1.8       # 원본 padding-left 510 ≈ 1.8mm
CELL_MARGIN_RIGHT_MM = 1.8
CELL_MARGIN_TOP_MM   = 0.5
CELL_MARGIN_BOTTOM_MM = 0.5
LINE_WIDTH = "0.4mm"             # 원본 위아래 선 굵기


def _mm(hwp, v):
    return hwp.MiliToHwpUnit(v)


FALLBACK_COLOR_NAME = "파랑"   # settings.txt 에도 값이 없을 때의 최종 안전망


def _resolve_colors(color_name):
    """색상명을 (라인색, 배경색) RGB 튜플 쌍으로 변환.
    미지정/잘못된 이름이면 설정값(eqbox_color) → 그래도 없으면 기본색 순으로 대체."""
    if color_name not in NUMBER_BOX_COLOR:
        if color_name is not None:
            print(f"   ⚠️  '{color_name}' 은 등록된 색상이 아닙니다.")
        color_name = get_setting("eqbox_color") or FALLBACK_COLOR_NAME
        if color_name not in NUMBER_BOX_COLOR:
            color_name = FALLBACK_COLOR_NAME
    return NUMBER_BOX_COLOR[color_name], EQUAL_BOX_BG[color_name]


# ─────────────────────────────────────────────
# 글자모양 / 채우기 / 테두리
# ─────────────────────────────────────────────

def _char_shape(hwp, color, size=FONT_SIZE):
    """HY헤드라인M + 지정 크기(pt) + 글자색"""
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
    """위·아래만 지정 색 굵은 실선, 좌·우는 없음."""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)
    for side in ("Top", "Bottom"):
        setattr(pset, f"BorderType{side}", hwp.HwpLineType("Solid"))
        setattr(pset, f"BorderWidth{side}", hwp.HwpLineWidth(LINE_WIDTH))
        setattr(pset, f"BorderColor{side}", hwp.RGBColor(*line_rgb))
    for side in ("Left", "Right"):
        setattr(pset, f"BorderType{side}", hwp.HwpLineType("None"))
    hwp.HAction.Execute("CellBorder", pset.HSet)


def _set_cell_margin(hwp):
    """현재 셀(블록)의 안 여백을 원본과 동일하게(좌우 1.8mm, 상하 0.5mm)."""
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
    """1행 1열 표를 높이 지정해서 생성한다 (폭은 본문 전체 폭 사용)."""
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
    """현재 셀 블록의 높이만 보정 (WidthType=0 이라 폭은 자동)."""
    pset = hwp.HParameterSet.HShapeObject
    hwp.HAction.GetDefault("TablePropertyDialog", pset.HSet)
    pset.HSet.SetItem("ShapeType", 3)
    pset.HSet.SetItem("ShapeCellSize", 1)
    pset.ShapeTableCell.Height = _mm(hwp, height_mm)
    hwp.HAction.Execute("TablePropertyDialog", pset.HSet)


# ─────────────────────────────────────────────
# 진입점
# ─────────────────────────────────────────────

def make_number_box_equal(hwp, list_id, para, number, title, color_name=DEFAULT_COLOR_NAME):
    """
    지정 문단(list_id, para)의 내용을 지우고 밑줄 강조 박스를 만든다.
    번호와 제목은 'number. title' 형태로 한 셀에 함께 들어간다.
    color_name : NUMBER_BOX_COLOR 에 등록된 색상명. None/잘못된 값이면 기본색 사용.
    """
    line_rgb, bg_rgb = _resolve_colors(color_name)

    try:
        # 1) 해당 문단 전체 선택 후 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 1행 1열 표 생성 (커서가 셀 안으로)
        _create_box_table(hwp)

        # 3) 셀 서식 — 크기·여백·배경·위아래 라인
        hwp.TableCellBlock()
        _resize_height(hwp, BOX_HEIGHT_MM)
        _set_cell_margin(hwp)
        _fill_color(hwp, bg_rgb)
        _set_border(hwp, line_rgb)
        hwp.TableVAlignCenter()
        hwp.Cancel()

        # 4) 글자모양 + 'N. 제목' 텍스트 삽입
        _char_shape(hwp, BLACK, FONT_SIZE)
        hwp.insert_text(f"{number}. {title}")

        print(f"✅ '=' 박스 생성: {number}. {title} (색상: {color_name or DEFAULT_COLOR_NAME})")
        return True
    except Exception as e:
        print(f"❌ '=' 박스 생성 실패: {e}")
        import traceback
        traceback.print_exc()
        return False