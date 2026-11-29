"""
basicTitleBox.py — '제목 ○○○' 문단을 보고서 제목 표로 변환
outlineNumber.run_keyword_by_0 에서 좌표를 받아 호출된다.

    from basicTitleBox import make_title_box_at
    make_title_box_at(hwp, list_id, para, title)
"""

# ── 보고서_서식.hwpx 에서 추출한 값 ──
FONT        = "HY헤드라인M"
FONT_TYPE   = 1                 # TTF (원본 파일에서 확인됨)
FONT_SIZE   = 18                # pt
FONT_SPACING = 3                # 자간 %
LINE_COLOR  = (0x17, 0x57, 0x76)   # #175776 진남색
LINE_WIDTH  = "1.5mm"

TABLE_WIDTH  = 47620            # HWPUNIT (본문 폭 전체)
TABLE_HEIGHT = 3288
OUT_MARGIN   = 283              # 바깥 여백 (=1mm)


# ─────────────────────────────────────────────
# 서식 적용 함수
# ─────────────────────────────────────────────

def _set_cell_border(hwp):
    """위·아래는 굵은 남색 실선, 좌·우는 없음"""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)

    for side in ("Top", "Bottom"):
        setattr(pset, f"BorderType{side}",  hwp.HwpLineType("Solid"))
        setattr(pset, f"BorderWidth{side}", hwp.HwpLineWidth(LINE_WIDTH))
        setattr(pset, f"BorderColor{side}", hwp.RGBColor(*LINE_COLOR))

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

def make_basic_title_box(hwp, list_id, para, title):
    """
    지정 문단(list_id, para)의 내용을 지우고 제목 표를 만든다.
    title : 표 안에 들어갈 제목 문자열
    """
    if not title:
        print("⚠️  제목 내용이 비어 있습니다.")
        return False

    try:
        # 1) 해당 문단 전체 선택 후 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 1행 1열 표 생성 (커서가 셀 안으로 들어감)
        hwp.set_pos(list_id, para, 0)
        hwp.create_table(1, 1, treat_as_char=True)
        _set_table_size(hwp)

        # 3) 셀 서식 — 테두리 + 세로 가운데
        hwp.TableCellBlock()
        _set_cell_border(hwp)
        hwp.TableVAlignCenter()
        hwp.Cancel()

        # 4) 문단 가운데 정렬 + 글자모양 + 제목 삽입
        hwp.ParagraphShapeAlignCenter()
        _set_char_shape(hwp)
        hwp.insert_text(title)

        # 5) 표 밖으로 나오기 (글자처럼 취급이므로 한 글자 뒤)
        hwp.set_pos(list_id, para, 1)

        print(f"✅ 제목 표 생성 완료: {title}")
        return True
    except Exception as e:
        print(f"❌ 제목 표 생성 실패: {e}")
        import traceback
        traceback.print_exc()
        return False