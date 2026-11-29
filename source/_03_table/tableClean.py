"""
tableClean.py — 엑셀 등에서 붙여넣은 표를 정리한다.

지금 제공하는 정리:
    clear_table_text_background(hwp) — 표의 모든 셀에서 글자 배경색을 지운다
        (엑셀 셀 채우기 색이 한글에서는 글자/문단 배경으로 들어오는 경우).
        셀 배경(셀 채우기)은 건드리지 않는다.
    clean_table_spaces(hwp) — 표의 모든 셀에서 글자 앞뒤 공백만 지운다.
        · 지우는 공백: 일반 공백, 탭, 줄바꿈 없는 공백(NBSP, 웹·업무시스템
          자료에 흔함), 전각 공백, 기타 폭 있는 공백
        · 글자 "사이"의 공백은 건드리지 않는다.
        · 지울 글자만 골라 지우므로 셀의 글꼴·색 등 서식은 그대로 남는다.
        · 셀 안에 문단이 여러 개면 문단마다 앞뒤를 정리한다.

실행 방법(두 가지):
    1) 메뉴 '도구 → 표'(또는 '표' + Ctrl+0)로 여는 표 창의 '표 정리' 탭
    2) 표 셀 안에 '표정리'라고 쓰고 Ctrl+0 (runByCtrl_0.py)

커서는 정리할 표의 셀 안에 있어야 한다. 끝나면 원래 커서 위치로 돌아간다.

셀을 도는 방법:
    한글 표의 셀들은 문서 안에서 연속된 리스트 번호(List)를 가진다.
    표 첫 셀(TableColBegin + TableColPageUp)과 마지막 셀(TableColEnd +
    TableColPageDown)의 리스트 번호를 구한 뒤 그 사이를 차례로 돈다
    (pyhwpx의 goto_addr와 같은 방식). 병합된 셀도 셀 하나로 처리된다.
"""

# 앞뒤에서 지울 공백 문자들
WHITESPACE = (
    " "        # 일반 공백
    "\t"       # 탭
    " "   # 줄바꿈 없는 공백(NBSP)
    "　"   # 전각 공백
    "         "   # 폭 있는 공백들
    "  "
)

MAX_CELLS = 5000        # 안전장치: 아주 큰 표에서 끝없이 돌지 않도록
MAX_PARAS_PER_CELL = 200
MAX_CHARS_PER_PARA = 2000   # 문단 하나에서 지울 공백 최대 개수(안전장치)

# True면 공백 정리 중, 문단 맨 앞/맨 끝에서 멈춘 글자를 콘솔에 보여준다
# (공백처럼 보이는데 안 지워질 때 실제로 어떤 문자인지 확인하는 용도).
DEBUG = True


def _selected_text(hwp):
    """지금 선택된 구간의 글자를 읽는다(선택은 그대로 둔다).

    ※ pyhwpx의 hwp.get_selected_text()는 쓰지 않는다. 그 함수는
      - 읽은 뒤 선택을 해제(Cancel)해 버리고,
      - 선택이 없으면 표 안에서 '셀 전체'를 선택해서 읽는다.
      그래서 "공백을 선택 → 확인 → Delete" 순서로 쓰면 확인하는 순간 선택이
      풀려, Delete가 커서 뒤 글자(예: '500,000'의 '5')를 지우는 문제가 있었다.
    """
    try:
        if hwp.SelectionMode == 0:
            return ""
    except Exception:
        pass
    com = getattr(hwp, "hwp", hwp)       # pyhwpx 래퍼면 실제 COM 객체
    if not com.InitScan(Range=0xFF):     # 0xFF = 선택 구간만
        return ""
    out = ""
    try:
        state = 2
        for _ in range(100000):
            state, text = com.GetText()
            if state in (0, 1):
                break
            out += text or ""
    finally:
        com.ReleaseScan()
    return out


def _para_has_text(hwp, list_id, para):
    """(list_id, para) 문단이 있으면 True(빈 문단 포함), 없으면 False."""
    return bool(hwp.set_pos(list_id, para, 0))


def _strip_leading(hwp, list_id, para):
    """문단 맨 앞에서부터 한 글자씩 선택해 보고, 공백이면 지운다.
    공백이 아닌 글자(또는 문단 끝)를 만나면 멈춘다. 지운 글자 수를 돌려준다.

    위치를 계산해서 한꺼번에 지우지 않고 '한 글자 선택 → 확인 → 지우기'를
    반복하므로, 개체·특수 공백 때문에 글자 위치가 어긋나도 엉뚱한 글자를
    지우지 않는다."""
    removed = 0
    for _ in range(MAX_CHARS_PER_PARA):
        hwp.set_pos(list_id, para, 0)
        hwp.HAction.Run("MoveSelNextChar")
        ch = _selected_text(hwp)
        if ch and ch.strip(WHITESPACE) == "":
            hwp.HAction.Run("Delete")
            removed += 1
            continue
        if DEBUG and removed == 0:
            print(f"   [표정리] list={list_id} para={para} 맨 앞에서 읽은 글자: "
                  f"{ch!r} {[hex(ord(c)) for c in ch]}")
        hwp.HAction.Run("Cancel")
        break
    return removed


def _strip_trailing(hwp, list_id, para):
    """문단 맨 끝에서부터 한 글자씩 거꾸로 선택해 보고, 공백이면 지운다."""
    removed = 0
    for _ in range(MAX_CHARS_PER_PARA):
        hwp.set_pos(list_id, para, 0)
        hwp.HAction.Run("MoveParaEnd")
        hwp.HAction.Run("MoveSelPrevChar")
        ch = _selected_text(hwp)
        if ch and ch.strip(WHITESPACE) == "":
            hwp.HAction.Run("Delete")
            removed += 1
            continue
        if DEBUG and removed == 0:
            print(f"   [표정리] list={list_id} para={para} 맨 끝에서 읽은 글자: "
                  f"{ch!r} {[hex(ord(c)) for c in ch]}")
        hwp.HAction.Run("Cancel")
        break
    return removed


def _table_list_range(hwp):
    """커서가 있는 표의 (첫 셀 리스트 번호, 마지막 셀 리스트 번호)."""
    hwp.HAction.Run("TableColEnd")
    hwp.HAction.Run("TableColPageDown")
    last = hwp.get_pos()[0]
    hwp.HAction.Run("TableColBegin")
    hwp.HAction.Run("TableColPageUp")
    first = hwp.get_pos()[0]
    return first, last


def clean_table_spaces(hwp):
    """커서가 있는 표의 모든 셀에서 앞뒤 공백을 지운다.

    반환: (정리한 셀 수, 전체 셀 수). 커서가 표 안에 없으면 None.
    """
    if hwp is None or not hwp.is_cell():
        return None

    orig = hwp.get_pos()
    changed_cells = 0
    total_cells = 0

    try:
        first, last = _table_list_range(hwp)
        if last < first or last - first > MAX_CELLS:
            print(f"⚠️ 표 셀 범위를 확인하지 못했습니다(list {first}~{last}).")
            return None

        for list_id in range(first, last + 1):
            if not hwp.set_pos(list_id, 0, 0) or not hwp.is_cell():
                continue        # 표 셀이 아닌 리스트(셀 안 글상자 등)는 건너뜀
            total_cells += 1

            cell_changed = False
            for para in range(MAX_PARAS_PER_CELL):
                if not _para_has_text(hwp, list_id, para):
                    break
                n = _strip_trailing(hwp, list_id, para)   # 뒤부터(앞 위치가 안 바뀌게)
                n += _strip_leading(hwp, list_id, para)
                if n:
                    cell_changed = True
            if cell_changed:
                changed_cells += 1

    finally:
        try:
            hwp.HAction.Run("Cancel")
        except Exception:
            pass
        try:
            hwp.set_pos(*orig)
        except Exception:
            pass

    print(f"✅ 표 공백 정리: {changed_cells}/{total_cells}개 셀")
    return changed_cells, total_cells


# ============================================================
# 글자 배경색 지우기
# ============================================================

NO_COLOR = 0xFFFFFFFF   # 한글에서 '색 없음(투명)'


def _select_all_cells(hwp):
    """커서가 있는 표의 모든 셀을 블록으로 선택한다(makeTable.py와 같은 방식)."""
    hwp.HAction.Run("TableColBegin")
    hwp.HAction.Run("TableColPageUp")
    hwp.HAction.Run("TableCellBlock")
    hwp.HAction.Run("TableCellBlockExtend")
    hwp.HAction.Run("TableColEnd")
    hwp.HAction.Run("TableColPageDown")


def _clear_char_shade(hwp):
    """선택 구간의 글자 음영(글자 모양 > 음영 색)을 없앤다."""
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    pset.ShadeColor = NO_COLOR
    hwp.HAction.Execute("CharShape", pset.HSet)


def _para_face_color(hwp):
    """커서가 있는 문단의 배경 '면 색'을 읽는다(문단 모양 > 테두리/배경 > 배경 > 면 색).
    읽지 못하면 None."""
    try:
        pset = hwp.HParameterSet.HParaShape
        hwp.HAction.GetDefault("ParagraphShape", pset.HSet)
        return int(pset.BorderFill.FillAttr.WinBrushFaceColor)
    except Exception:
        return None


def _set_para_face_none(hwp, variant):
    """선택 구간 문단의 배경 '면 색'을 '없음'으로 바꾼다.

    한글 화면의 [문단 모양 > 테두리/배경 > 배경 > 면 색: 없음]과 같은 동작.
    한글 버전에 따라 받아들이는 값 조합이 조금씩 달라서 두 가지 방식을 둔다.
      variant 1: 한글 매크로 기록과 같은 형태(면 브러시 + 면 색 '없음')
      variant 2: 채우기 자체를 '없음'으로
    """
    pset = hwp.HParameterSet.HParaShape
    hwp.HAction.GetDefault("ParagraphShape", pset.HSet)
    fill = pset.BorderFill.FillAttr
    if variant == 1:
        fill.type = hwp.BrushType("NullBrush|WinBrush")
        fill.WinBrushFaceColor = NO_COLOR          # 면 색: 없음
        fill.WinBrushHatchColor = 0                # 무늬 색(검정, 화면 기본값)
        try:
            fill.WinBrushFaceStyle = hwp.HatchStyle("None")   # 무늬 모양: 없음
        except Exception:
            pass
        try:
            fill.WindowsBrush = 1
        except Exception:
            pass
    else:
        fill.type = hwp.BrushType("NullBrush")
        fill.WinBrushFaceColor = NO_COLOR
    hwp.HAction.Execute("ParagraphShape", pset.HSet)


def _cells_with_para_fill(hwp, first, last):
    """배경 면 색이 남아 있는 셀(리스트 번호) 목록."""
    left = []
    for list_id in range(first, last + 1):
        if not hwp.set_pos(list_id, 0, 0) or not hwp.is_cell():
            continue
        color = _para_face_color(hwp)
        if color is not None and color != NO_COLOR:
            left.append(list_id)
    return left


def _clear_para_fill(hwp, orig):
    """표 전체 문단의 배경 면 색을 '없음'으로. 적용 뒤 실제로 지워졌는지 셀마다
    확인하고, 남아 있으면 다른 방식으로 한 번 더 시도한다. 다 지워졌으면 True."""
    hwp.set_pos(*orig)
    first, last = _table_list_range(hwp)

    for variant in (1, 2):
        hwp.set_pos(*orig)
        _select_all_cells(hwp)
        try:
            _set_para_face_none(hwp, variant)
        except Exception as e:
            print(f"⚠️ 문단 배경 지우기(방식 {variant}) 실패: {e}")
        hwp.HAction.Run("Cancel")

        left = _cells_with_para_fill(hwp, first, last)
        if not left:
            return True
        print(f"ℹ️ 방식 {variant} 적용 후에도 배경이 남은 셀 {len(left)}개")
    return False


def clear_table_text_background(hwp):
    """커서가 있는 표의 모든 셀에서 글자 배경색(글자 음영 + 문단 배경)을 지운다.
    셀 배경(셀 채우기)은 건드리지 않는다.

    반환: {"char": 성공 여부, "para": 성공 여부}. 커서가 표 안에 없으면 None.
    """
    if hwp is None or not hwp.is_cell():
        return None

    orig = hwp.get_pos()
    result = {"char": False, "para": False}
    try:
        _select_all_cells(hwp)
        try:
            _clear_char_shade(hwp)
            result["char"] = True
        except Exception as e:
            print(f"⚠️ 글자 음영 지우기 실패: {e}")

        hwp.HAction.Run("Cancel")

        # 엑셀 셀 색은 대부분 이쪽(문단 모양 > 테두리/배경 > 배경 > 면 색)으로 들어온다.
        try:
            result["para"] = _clear_para_fill(hwp, orig)
        except Exception as e:
            print(f"⚠️ 문단 배경 지우기 실패: {e}")
    finally:
        try:
            hwp.HAction.Run("Cancel")
        except Exception:
            pass
        try:
            hwp.set_pos(*orig)
        except Exception:
            pass

    mark = "✅" if result["para"] else "⚠️"
    print(f"{mark} 표 글자 배경 지우기: 글자 음영={result['char']}, 문단 배경(면 색)={result['para']}")
    return result