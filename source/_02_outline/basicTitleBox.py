"""
basicTitleBox.py — '제목 ○○○[색상]' 문단을 보고서 제목 표로 변환
outlineNumber.run_keyword_by_0 에서 좌표를 받아 호출된다.

    from basicTitleBox import make_title_box_at
    make_title_box_at(hwp, list_id, para, title, color_name="파랑")

color_name : _00_common.constants.NUMBER_BOX_COLOR 에 등록된 색상명
             ("빨강", "노랑", "주황", "초록", "파랑", "남색", "보라").
             None 이거나 잘못된 값이면 기본색(DEFAULT_COLOR_NAME)을 사용한다.
"""
from _00_common.constants import NUMBER_BOX_COLOR

# ── 보고서_서식.hwpx 에서 추출한 값 ──
FONT        = "HY헤드라인M"
FONT_TYPE   = 1                 # TTF (원본 파일에서 확인됨)
FONT_SIZE   = 18                # pt
FONT_SPACING = 3                # 자간 %
LINE_WIDTH  = "1.5mm"

DEFAULT_COLOR_NAME = "파랑"      # color_name 이 없거나 잘못된 값일 때 기본값 (기존 하드코딩 #175776 과 동일 계열)

TABLE_WIDTH  = 47620            # HWPUNIT (본문 폭 전체)
TABLE_HEIGHT = 3288
OUT_MARGIN   = 283              # 바깥 여백 (=1mm)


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
# 서식 적용 함수
# ─────────────────────────────────────────────

def _set_cell_border(hwp, line_color):
    """위·아래는 굵은 지정 색 실선, 좌·우는 없음"""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)

    for side in ("Top", "Bottom"):
        setattr(pset, f"BorderType{side}",  hwp.HwpLineType("Solid"))
        setattr(pset, f"BorderWidth{side}", hwp.HwpLineWidth(LINE_WIDTH))
        setattr(pset, f"BorderColor{side}", hwp.RGBColor(*line_color))

    for side in ("Left", "Right"):
        setattr(pset, f"BorderType{side}", hwp.HwpLineType("None"))

    hwp.HAction.Execute("CellBorder", pset.HSet)


def _set_char_shape(hwp):
    """HY헤드라인M 18pt, 자간 3%"""
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    for lang in ("Hangul", "Latin", "Hanja", "Japanese",
                 "Other", "Symbol", "User"):
        setattr(pset, f"FaceName{lang}", FONT)
        setattr(pset, f"FontType{lang}", FONT_TYPE)
        setattr(pset, f"Spacing{lang}", FONT_SPACING)
    pset.Height = hwp.PointToHwpUnit(FONT_SIZE)
    pset.TextColor = hwp.RGBColor(0, 0, 0)
    hwp.HAction.Execute("CharShape", pset.HSet)


def _set_table_size(hwp):
    """표 폭·높이·바깥여백. 실패해도 전체 동작에는 지장 없음."""
    try:
        hwp.SelectCtrlFront()               # 표 컨트롤 선택
        pset = hwp.HParameterSet.HShapeObject
        hwp.HAction.GetDefault("TablePropertyDialog", pset.HSet)
        pset.Width = TABLE_WIDTH
        pset.Height = TABLE_HEIGHT
        pset.TreatAsChar = 1
        pset.OutsideMarginLeft = OUT_MARGIN
        pset.OutsideMarginRight = OUT_MARGIN
        pset.OutsideMarginTop = OUT_MARGIN
        pset.OutsideMarginBottom = OUT_MARGIN
        hwp.HAction.Execute("TablePropertyDialog", pset.HSet)
        hwp.ShapeObjTableSelCell()          # 다시 셀 안으로
    except Exception as e:
        print(f"   (표 크기 지정 건너뜀: {e})")


# ─────────────────────────────────────────────
# 진입점
# ─────────────────────────────────────────────

def make_basic_title_box(hwp, list_id, para, title='', color_name=DEFAULT_COLOR_NAME):
    """
    지정 문단(list_id, para)의 내용을 지우고 제목 표를 만든다.
    title      : 표 안에 들어갈 제목 문자열
    color_name : 위·아래 테두리 색상명 (NUMBER_BOX_COLOR 에 등록된 이름).
                 None 이거나 잘못된 값이면 기본색(DEFAULT_COLOR_NAME) 사용.
    """
    if not title:
        print("⚠️  제목 내용이 비어 있습니다.")
        return False

    line_color = _resolve_color(color_name)

    try:
        # 1) 해당 문단 전체 선택 후 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 1행 1열 표 생성 (커서가 셀 안으로 들어감)
        hwp.set_pos(list_id, para, 0)
        hwp.create_table(1, 1, treat_as_char=True)
        _set_table_size(hwp)

        # 3) 셀 서식 — 테두리(지정 색) + 세로 가운데
        hwp.TableCellBlock()
        _set_cell_border(hwp, line_color)
        hwp.TableVAlignCenter()
        hwp.Cancel()

        # 4) 문단 가운데 정렬 + 글자모양 + 제목 삽입
        hwp.ParagraphShapeAlignCenter()
        _set_char_shape(hwp)
        hwp.insert_text(title)

        # 5) 표 밖으로 나오기 (글자처럼 취급이므로 한 글자 뒤)
        hwp.set_pos(list_id, para, 1)

        print(f"✅ 제목 표 생성 완료: {title} (색상: {color_name or DEFAULT_COLOR_NAME})")
        return True
    except Exception as e:
        print(f"❌ 제목 표 생성 실패: {e}")
        import traceback
        traceback.print_exc()
        return False