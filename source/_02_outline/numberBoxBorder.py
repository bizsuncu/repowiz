"""
numberBoxBorder.py — 번호박스(ㅁ_ · = · ㅁ=)를 '표 없이' 문단 테두리·배경으로 만든다.
                     (문단 서식 유형의 '번호박스 방식'이 문단 테두리일 때 — 예: AI친화 문서용)

표 안의 글자는 AI·문서 변환기가 본문 흐름과 따로 읽거나 빠뜨리는 경우가 많다.
이 방식은 번호·제목을 보통 문단 글자로 두고 모양만 문단 테두리로 낸다.

    색은 표 방식과 똑같다 — '박스색'의 진한 색으로 선·네모 번호를, 그 연한 색으로 배경을
    칠하고(배경은 넣음/뺌), 글자는 늘 검정.
    '제목박스 제목' → "제목"        가운데 정렬 + 위·아래 굵은 선(박스색)
    '_ 제목'   → "1. 제목"         연한 배경 + 아래 선(박스색)
    '= 제목'   → "1. 제목"         연한 배경 + 위·아래 선(박스색)
    'ㅁ_ 제목' → "󰊱 제목"           네모 번호(박스색) + 아래 선(박스색)
    'ㅁ= 제목' → "󰊱 제목"           네모 번호(박스색) + 연한 배경 + 위·아래 선(박스색)
    (󰊱 는 ㅁ1 문단과 같은 네모 숫자 기호. 10 이상은 '10.' 으로 쓴다)

이 파일은 기존 번호박스 파일(numberBoxMieumUnderbar.py, numberBoxEqual.py,
numberBoxMieumEqual.py)을 고치지 않는다. 아래 세 함수가 지금 고른 유형을 보고
  - 문단 테두리 방식 → 이 파일의 make_border_box()
  - 표 방식          → 기존 파일의 함수(글꼴·크기만 유형 값으로 맞춰서)
를 부른다. runByCtrl_0.py · boxPicker.py 는 import 줄만 이 파일로 바꾸면 된다.

    from _02_outline.numberBoxBorder import (make_number_box_mieum_underbar,
                                             make_number_box_equal,
                                             make_number_box_mieum_equal)
"""
import paraStyle
from _00_common.constants import NUMBER_BOX_COLOR
from _02_outline import numberBoxMieumUnderbar as _tbl_underbar
from _02_outline import numberBoxUnderbar as _tbl_plain_underbar
from _02_outline import numberBoxEqual as _tbl_equal
from _02_outline import numberBoxMieumEqual as _tbl_mieum_equal
from _02_outline import basicTitleBox as _tbl_title

NBSP = "\u00a0"
FONT_TYPE = 1                       # TTF

BLACK = (0x00, 0x00, 0x00)          # 글자색 — 늘 검정(표 방식과 같음)
LINE_RGB = BLACK                    # (선 색을 따로 안 주면 검정)
LINE_WIDTH = "0.4mm"
UNDERLINE_WIDTH = "0.4mm"           # ㅁ_ 아래 선

# 테두리 간격(mm) — 좌우 0, 상하 2
OFFSET_TOP_MM = 2.0
OFFSET_BOTTOM_MM = 2.0
OFFSET_LEFT_MM = 0.0
OFFSET_RIGHT_MM = 0.0

# 문단 여백 무시(한글 [문단 모양]-[테두리/배경]의 '문단 여백 무시' 체크)
IGNORE_PARA_MARGIN = 1

# 제목박스(문단 테두리): 가운데 정렬, 위·아래 굵은 선
TITLE_LINE_WIDTH = "1.0mm"

# ㅁ1~ㅁ9 와 같은 네모 숫자 기호(constants.MARKERS 의 'ㅁ1' → '󰊱' …)
BOXED_DIGIT_BASE = 0xF02B1

_TABLE_MODULES = {
    "underbar": (_tbl_plain_underbar, _tbl_plain_underbar.make_number_box_underbar),
    "mieum_underbar": (_tbl_underbar, _tbl_underbar.make_number_box_mieum_underbar),
    "equal": (_tbl_equal, _tbl_equal.make_number_box_equal),
    "mieum_equal": (_tbl_mieum_equal, _tbl_mieum_equal.make_number_box_mieum_equal),
}


# ─────────────────────────────────────────────
# 바깥에서 부르는 함수 — 기존 함수와 이름·인자가 같다
# ─────────────────────────────────────────────

def make_basic_title_box(hwp, list_id, para, title, color_name=None):
    """'제목박스 제목' → 가운데 제목 + 위·아래 굵은 선.
    문단 테두리 방식이면 이 파일에서, 표 방식이면 기존 basicTitleBox.py 로 만든다."""
    mode, font, size, style_color, _bg_on = paraStyle.box_setting("title")
    if mode == "border":
        return make_border_box(hwp, list_id, para, "title", "", title,
                               color_name or style_color, font, size, False)

    # 표 방식 — 기존 함수 그대로(글꼴·크기만 유형 값으로)
    if hasattr(_tbl_title, "FONT"):
        _tbl_title.FONT = font
    if hasattr(_tbl_title, "FONT_SIZE"):
        _tbl_title.FONT_SIZE = size
    if color_name is None:
        return _tbl_title.make_basic_title_box(hwp, list_id, para, title)
    try:
        return _tbl_title.make_basic_title_box(hwp, list_id, para, title, color_name)
    except TypeError:                       # 색 인자를 받지 않는 예전 판
        return _tbl_title.make_basic_title_box(hwp, list_id, para, title)


def make_number_box_underbar(hwp, list_id, para, number, title, color_name=None):
    """'_1 제목' → "1. 제목" + 아래 선.
    표 방식이면 numberBoxUnderbar.py(연한 배경 + 아래 진한 선 표), 문단 테두리 방식이면 이 파일."""
    return _dispatch("underbar", hwp, list_id, para, number, title, color_name)


def make_number_box_mieum_underbar(hwp, list_id, para, number, title, color_name=None):
    return _dispatch("mieum_underbar", hwp, list_id, para, number, title, color_name)


def make_number_box_equal(hwp, list_id, para, number, title, color_name=None):
    return _dispatch("equal", hwp, list_id, para, number, title, color_name)


def make_number_box_mieum_equal(hwp, list_id, para, number, title, color_name=None):
    return _dispatch("mieum_equal", hwp, list_id, para, number, title, color_name)


def _dispatch(kind, hwp, list_id, para, number, title, color_name):
    mode, font, size, style_color, bg_on = paraStyle.box_setting(kind)
    color_name = color_name or style_color
    if mode == "border":
        return make_border_box(hwp, list_id, para, kind, number, title, color_name, font, size,
                               bg_on)

    # 표 방식 — 기존 파일 함수를 그대로 부른다. 글꼴·크기만 유형 값으로 맞춘다
    # (기존 파일은 FONT / FONT_SIZE 모듈 값을 글자 넣을 때마다 읽는다).
    module, func = _TABLE_MODULES[kind]
    module.FONT, module.FONT_SIZE = font, size
    if color_name not in NUMBER_BOX_COLOR:      # '검정' 등 표 방식에 없는 색
        color_name = module.DEFAULT_COLOR_NAME
    ok = func(hwp, list_id, para, number, title, color_name)

    # 배경 빼기 — 기존 함수가 끝나면 커서가 제목 칸(_·= 는 하나뿐인 칸) 안에 있다.
    # 그 칸의 연한 배경만 지운다(선·번호칸은 그대로).
    if ok and not bg_on and kind in paraStyle.TABLE_BG_KINDS:
        try:
            hwp.TableCellBlock()
            _cell_no_fill(hwp)
            hwp.Cancel()
        except Exception as e:
            print(f"⚠️ 번호박스 배경을 빼지 못했습니다: {e}")
    return ok


def _cell_no_fill(hwp):
    """선택한 셀의 배경 채우기를 없앤다."""
    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellFill", pset.HSet)
    pset.FillAttr.type = hwp.BrushType("NullBrush")
    pset.FillAttr.WindowsBrush = 0
    hwp.HAction.Execute("CellFill", pset.HSet)


# ─────────────────────────────────────────────
# 문단 테두리 방식
# ─────────────────────────────────────────────

def box_colors(kind, color_name):
    """박스색 이름 → (진한 색, 연한 배경색) — 표 방식 번호박스 파일과 똑같은 값.
    _ · = : numberBoxEqual 의 연한 색표 / ㅁ= : numberBoxMieumEqual 의 연한 색 / 나머지: 연한 색 없음."""
    name = color_name if color_name in NUMBER_BOX_COLOR else "파랑"
    if kind == "mieum_equal":
        return _tbl_mieum_equal._resolve_colors(name)
    dark = NUMBER_BOX_COLOR[name]
    light = _tbl_equal.EQUAL_BOX_BG.get(name) if kind in ("underbar", "equal") else None
    return dark, light


def _boxed_number(number):
    """'1'~'9' → 네모 숫자 기호, 그 밖(10 이상)은 '10.' 처럼. 빈 값이면 ''."""
    number = (number or "").strip()
    if not number:
        return ""
    if number.isdigit() and 1 <= int(number) <= 9:
        return chr(BOXED_DIGIT_BASE + int(number) - 1)
    return f"{number}."


def _head_text(kind, number, title, font):
    title = (title or "").strip()
    number = (number or "").strip()
    if kind == "title":
        return title
    if kind in ("equal", "underbar"):
        head = f"{number}." if number else ""
    else:
        head = _boxed_number(number)
    if not head:
        return title
    # HY헤드라인M 은 NBSP 가 네모로 깨지므로 일반 띄어쓰기(outlineNumber.replace_head 와 같은 규칙)
    sep = " " if font == "HY헤드라인M" or kind in ("equal", "underbar") else NBSP
    return head + sep + title


def _char_shape(hwp, font, size, rgb):
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    for lang in ("Hangul", "Latin", "Hanja", "Japanese", "Other", "Symbol", "User"):
        setattr(pset, f"FaceName{lang}", font)
        setattr(pset, f"FontType{lang}", FONT_TYPE)
    pset.Height = hwp.PointToHwpUnit(size)
    pset.TextColor = hwp.RGBColor(*rgb)
    pset.Bold = 0
    hwp.HAction.Execute("CharShape", pset.HSet)


def _set_line(bf, hwp, side, line_type, width=None, rgb=None):
    """문단 테두리 한 변. line_type: "Solid" / "None"."""
    setattr(bf, f"BorderType{side}", hwp.HwpLineType(line_type))
    if line_type != "None":
        setattr(bf, f"BorderWidth{side}", hwp.HwpLineWidth(width))
        setattr(bf, f"BorderColor{side}", hwp.RGBColor(*rgb))


def _para_border(hwp, top, bottom, fill_rgb, line_rgb=None, line_width=None):
    """커서가 있는 문단에 문단 테두리·배경을 넣는다(한글 [모양]-[문단 모양]-[테두리/배경]).
    top/bottom: True 면 검정 실선. fill_rgb: 배경색(None 이면 배경 없음).
    왼쪽·오른쪽 선은 없음. 왼쪽 여백·들여쓰기는 0 으로(제목 문단이므로)."""
    pset = hwp.HParameterSet.HParaShape
    hwp.HAction.GetDefault("ParagraphShape", pset.HSet)
    bf = pset.BorderFill

    line_rgb = line_rgb or LINE_RGB
    _set_line(bf, hwp, "Top", "Solid" if top else "None", line_width or LINE_WIDTH, line_rgb)
    _set_line(bf, hwp, "Bottom", "Solid" if bottom else "None",
              line_width or (LINE_WIDTH if top else UNDERLINE_WIDTH), line_rgb)
    _set_line(bf, hwp, "Left", "None")
    _set_line(bf, hwp, "Right", "None")

    if fill_rgb:
        bf.FillAttr.type = hwp.BrushType("NullBrush|WinBrush")
        bf.FillAttr.WinBrushFaceColor = hwp.RGBColor(*fill_rgb)
        bf.FillAttr.WinBrushHatchColor = hwp.RGBColor(153, 153, 153)
        bf.FillAttr.WinBrushFaceStyle = hwp.HatchStyle("None")
        bf.FillAttr.WindowsBrush = 1
    else:
        bf.FillAttr.type = hwp.BrushType("NullBrush")

    pset.BorderOffsetTop = hwp.MiliToHwpUnit(OFFSET_TOP_MM)
    pset.BorderOffsetBottom = hwp.MiliToHwpUnit(OFFSET_BOTTOM_MM)
    pset.BorderOffsetLeft = hwp.MiliToHwpUnit(OFFSET_LEFT_MM)
    pset.BorderOffsetRight = hwp.MiliToHwpUnit(OFFSET_RIGHT_MM)
    pset.BorderConnect = 0                  # 앞뒤 문단과 테두리를 잇지 않음
    pset.BorderText = IGNORE_PARA_MARGIN    # 문단 여백 무시
    pset.LeftMargin = 0
    pset.Indentation = 0
    hwp.HAction.Execute("ParagraphShape", pset.HSet)


def _hex_rgb(hex_str):
    """'#RRGGBB' → (r, g, b). 빈 값·잘못된 값이면 None(배경 없음)."""
    try:
        h = (hex_str or "").strip().lstrip("#")
        if len(h) != 6:
            return None
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def _ensure_para_below(hwp, list_id, para):
    """번호박스를 만들기 '전에', 이 문단 아래에 문단(빈 줄 포함)이 없으면 하나 만들어 둔다.
    아직 테두리를 넣기 전이라 새 문단은 평범한 문단 모양을 이어받는다.
    (번호박스를 만든 뒤에 엔터로 만들면 새 문단이 테두리까지 이어받기 때문)"""
    try:
        if hwp.set_pos(list_id, para + 1, 0):
            return True                 # 이미 아래 문단이 있음
        hwp.set_pos(list_id, para, 0)
        hwp.MoveParaEnd()
        hwp.BreakPara()
        return True
    except Exception as e:
        print(f"   ⚠️ 번호박스 아래 빈 줄을 만들지 못했습니다: {e}")
        return False


def make_border_box(hwp, list_id, para, kind, number, title, color_name, font, size, bg_on=True):
    """지정 문단을 '번호 + 제목' 글자로 바꾸고 문단 테두리·배경으로 꾸민다.
    kind : "title"(제목박스) / "underbar"(_) / "mieum_underbar"(ㅁ_) / "equal"(=) / "mieum_equal"(ㅁ=)
    색은 표 방식과 같다 — 선·네모 번호는 박스색(진한 색), 배경은 그 연한 색(bg_on 일 때), 글자는 검정."""
    dark, light = box_colors(kind, color_name)
    bg_rgb = light if (bg_on and light) else None
    text = _head_text(kind, number, title, font)
    head_len = len(text) - len((title or "").strip()) if kind in ("mieum_underbar", "mieum_equal") else 0
    try:
        # 0) 아래에 줄이 없으면 미리 빈 줄을 만들어 둔다(테두리 넣기 전에)
        has_below = _ensure_para_below(hwp, list_id, para)

        # 1) 문단 내용 지우고 새 글자 넣기
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()
        hwp.insert_text(text)

        # 2) 글꼴·크기·글자색(검정) — ㅁ_·ㅁ= 의 네모 번호만 박스색
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        _char_shape(hwp, font, size, BLACK)
        hwp.Cancel()
        if head_len:
            hwp.set_pos(list_id, para, 0)
            for _ in range(head_len):
                hwp.MoveSelNextChar()
            _char_shape(hwp, font, size, dark)
            hwp.Cancel()

        # 3) 문단 테두리·배경
        hwp.set_pos(list_id, para, 0)
        if kind == "title":
            _para_border(hwp, top=True, bottom=True, fill_rgb=None,
                         line_rgb=dark, line_width=TITLE_LINE_WIDTH)
            hwp.set_pos(list_id, para, 0)
            hwp.ParagraphShapeAlignCenter()
        elif kind in ("mieum_underbar", "underbar"):
            _para_border(hwp, top=False, bottom=True, fill_rgb=bg_rgb, line_rgb=dark)
        else:
            _para_border(hwp, top=True, bottom=True, fill_rgb=bg_rgb, line_rgb=dark)

        # 4) 커서는 번호박스 아래 문단 맨 앞으로 — 제목 끝에서 엔터를 치면 새 문단이
        #    테두리를 이어받으므로, 엔터 칠 일이 없도록 아래로 내려 둔다.
        if not (has_below and hwp.set_pos(list_id, para + 1, 0)):
            hwp.set_pos(list_id, para, len(text))
        print(f"✅ 번호박스(문단 테두리) 생성: {text} ({font} {size}pt, 박스색 {color_name}, "
              f"배경 {'넣음' if bg_rgb else '없음'})")
        return True
    except Exception as e:
        print(f"❌ 번호박스(문단 테두리) 생성 실패: {e}")
        import traceback
        traceback.print_exc()
        return False