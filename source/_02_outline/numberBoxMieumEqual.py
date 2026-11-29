"""
numberBoxMieumEqual.py — 'ㅁ숫자[색상] 제목' 문단을 좌측 번호박스 + 우측 제목으로 변환
ㅁ_.hwp 원본 서식 추출.
    - 번호칸: HY헤드라인M 16pt, 흰 굵은 글씨, 진한 색 배경
    - 여백칸: 텍스트 없음
    - 제목칸: HY헤드라인M 16pt, 검정 일반 글씨, 연한 색 배경 + 위아래 진한 색 테두리

    from numberBoxMieumEqual import make_number_box_mieum_equal
    make_number_box_mieum_equal(hwp, list_id, para, number, title, color_name="보라")
"""
from _00_common.constants import NUMBER_BOX_COLOR

FONT      = "HY헤드라인M"
FONT_TYPE = 1                   # TTF
FONT_SIZE = 16                   # pt

WHITE = (0xFF, 0xFF, 0xFF)
BLACK = (0x00, 0x00, 0x00)

DEFAULT_COLOR_NAME = "보라"       # 원본 파일이 보라 계열이라 기본값도 보라로 설정

# ── 셀 크기 (mm) — ㅁ_.hwp 실측값 기준 ──
BOX_HEIGHT_MM = 9.5               # 표 높이 (원본 2693 HWPUNIT ≈ 9.5mm)
W_NUM_MM      = 11                # ① 번호칸 (원본 3118 HWPUNIT ≈ 11.0mm)
W_GAP_MM      = 2                 # ② 여백칸 (원본 566 HWPUNIT ≈ 2.0mm)
W_TITLE_MM    = 155        # ③ 제목칸 (원본은 페이지 폭 가변 ≈148mm이라 임의 고정값)
CELL_MARGIN_MM = 0.5
LINE_WIDTH    = "0.4mm"           # 원본 위아래 테두리 굵기

# 제목칸 연한 배경 — 보라 계열은 원본 실측값(#F0E6F4)을 그대로 사용
_VERIFIED_TITLE_BG = {
    "보라": (0xF0, 0xE6, 0xF4),
}


def _mm(hwp, v):
    return hwp.MiliToHwpUnit(v)


def _lighten(rgb, factor=0.88):
    """진한 색을 흰색 쪽으로 블렌딩해 옅은 톤을 만든다 (보라 외 색상용 근사치)."""
    return tuple(int(c + (255 - c) * factor) for c in rgb)


def _resolve_colors(color_name):
    """색상명을 (진한색, 옅은색) RGB 튜플 쌍으로 변환.
    미지정/잘못된 이름이면 기본색으로 대체."""
    if color_name not in NUMBER_BOX_COLOR:
        if color_name is not None:
            print(f"   ⚠️  '{color_name}' 은 등록된 색상이 아닙니다. "
                  f"기본값({DEFAULT_COLOR_NAME})을 사용합니다. "
                  f"(사용 가능: {', '.join(NUMBER_BOX_COLOR)})")
        color_name = DEFAULT_COLOR_NAME

    dark = NUMBER_BOX_COLOR[color_name]
    light = _VERIFIED_TITLE_BG.get(color_name) or _lighten(dark)
    return dark, light


# ─────────────────────────────────────────────
# 글자모양 / 채우기 / 테두리
# ─────────────────────────────────────────────

def _char_shape(hwp, color, bold=False):
    """HY헤드라인M 16pt + 지정 글자색 (+ 굵게 옵션)"""
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    for lang in ("Hangul", "Latin", "Hanja", "Japanese",
                 "Other", "Symbol", "User"):
        setattr(pset, f"FaceName{lang}", FONT)
        setattr(pset, f"FontType{lang}", FONT_TYPE)
    pset.Height = hwp.PointToHwpUnit(FONT_SIZE)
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


def _set_top_bottom_border(hwp, rgb):
    """현재 셀(블록) 위·아래만 지정 색 굵은 실선, 좌·우는 없음."""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)
    for side in ("Top", "Bottom"):
        setattr(pset, f"BorderType{side}", hwp.HwpLineType("Solid"))
        setattr(pset, f"BorderWidth{side}", hwp.HwpLineWidth(LINE_WIDTH))
        setattr(pset, f"BorderColor{side}", hwp.RGBColor(*rgb))
    for side in ("Left", "Right"):
        setattr(pset, f"BorderType{side}", hwp.HwpLineType("None"))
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
    """1행 3열 표를, 열 너비/행 높이/안 여백을 지정해서 생성한다.
    표 전체 폭은 본문 폭에 맞추고(WidthType=0), 번호칸·여백칸만 고정 mm로,
    제목칸은 나머지 폭을 자동으로 채운다."""
    m = _mm(hwp, CELL_MARGIN_MM)
    pset = hwp.HParameterSet.HTableCreation
    hwp.HAction.GetDefault("TableCreate", pset.HSet)
    pset.Rows = 1
    pset.Cols = 3
    pset.WidthType = 0          # ← 2(임의값)에서 0(단에 맞춤)으로 변경
    pset.HeightType = 1         # 1 = 임의값 (높이는 그대로 고정)
    pset.CreateItemArray("ColWidth", 3)
    pset.ColWidth.SetItem(0, _mm(hwp, W_NUM_MM))
    pset.ColWidth.SetItem(1, _mm(hwp, W_GAP_MM))
    pset.ColWidth.SetItem(2, _mm(hwp, W_TITLE_MM))   # 아래 설명 참고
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
    """현재 셀 블록의 크기를 조정 (생성값 보정)."""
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

def make_number_box_mieum_equal(hwp, list_id, para, number, title, color_name=DEFAULT_COLOR_NAME):
    """
    지정 문단(list_id, para)의 내용을 지우고 2톤 번호박스를 만든다.
    번호칸: 진한 색 배경 + 흰 굵은 글씨 / 제목칸: 연한 색 배경 + 위아래 진한 테두리.
    color_name : NUMBER_BOX_COLOR 에 등록된 색상명. None/잘못된 값이면 기본색(보라) 사용.
    """
    dark_rgb, light_rgb = _resolve_colors(color_name)

    try:
        # 1) 해당 문단 전체 선택 후 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 열 너비·안 여백 지정해서 표 생성 (커서가 첫 셀 안으로)
        _create_sized_table(hwp)

        # 3) ① 번호칸 — 크기·여백·진한 색 배경·흰 굵은 글씨
        hwp.TableCellBlock()
        _resize_cell(hwp, W_NUM_MM, BOX_HEIGHT_MM)
        _set_cell_margin(hwp)
        _fill_color(hwp, dark_rgb)
        _clear_borders(hwp)
        hwp.Cancel()
        hwp.ParagraphShapeAlignCenter()
        _char_shape(hwp, WHITE, bold=True)
        hwp.insert_text(number)

        # 4) ② 여백칸 — 크기·여백만, 텍스트/배경 없음
        hwp.TableRightCell()
        hwp.TableCellBlock()
        _resize_cell(hwp, W_GAP_MM, BOX_HEIGHT_MM)
        _set_cell_margin(hwp)
        _clear_borders(hwp)
        hwp.Cancel()

        # 5) ③ 제목칸 — 크기·여백·연한 색 배경·위아래 진한 테두리·검정 일반 글씨
        hwp.TableRightCell()
        hwp.TableCellBlock()
        _resize_cell(hwp, W_TITLE_MM, BOX_HEIGHT_MM)
        _set_cell_margin(hwp)
        _fill_color(hwp, light_rgb)
        _set_top_bottom_border(hwp, dark_rgb)
        hwp.Cancel()
        _char_shape(hwp, BLACK, bold=False)
        hwp.insert_text(title)

        print(f"✅ 번호박스 생성: [{number}] {title} (색상: {color_name or DEFAULT_COLOR_NAME})  "
              f"({W_NUM_MM}/{W_GAP_MM}/{W_TITLE_MM}mm, h{BOX_HEIGHT_MM}mm)")
        return True
    except Exception as e:
        print(f"❌ 번호박스 생성 실패: {e}")
        import traceback
        traceback.print_exc()
        return False