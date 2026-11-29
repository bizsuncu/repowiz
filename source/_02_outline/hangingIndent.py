"""
hangingIndent.py — 마커 문단에 Shift+Tab(내어쓰기)을 그대로 적용
before → after 변환. 커서를 '마커 + 공백' 다음에 두고
hwp.ParagraphShapeIndentAtCaret() 를 호출 = 한글의 Shift+Tab 과 동일.

    from _02_outline.hangingIndent import hanging_indent_block
    hanging_indent_block(hwp, list_id, para)   # 문단 하나(좌표) — 표 셀 안에서도 동작
    hanging_indent_block(hwp)                  # 블록 지정 범위 전체(예전 방식)

표 안 내어쓰기 대응: 예전에는 문단을 블록으로 잡은 뒤 get_selected_pos()로 범위를
다시 읽었는데, 표 셀 안에서는 이 블록 범위가 어긋날 수 있다. 그래서 Ctrl+0 은 좌표를
직접 넘긴다. 값이 안 바뀌면 콘솔에 '⚠️ 내어쓰기 값이 바뀌지 않음'을 남긴다(진단용).
"""


from _00_common.config import MARKER_CHARS, WS


def _hwp_units(s):
    """파이썬 문자열 s 를 HWP 내부 커서 위치 단위(UTF-16 코드 유닛)로 환산.
    BMP 밖 문자(서로게이트 쌍이 필요한 PUA 아이콘 문자 등)는 2칸으로 계산한다.
    일반 문자(BMP 이내)는 1칸."""
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in s)


def find_baseline_pos(line):
    """내어쓰기 기준이 될 커서 위치(=본문 첫 글자, HWP 내부 단위)를 돌려준다.
    마커를 못 찾으면 None."""
    n = len(line)
    i = 0
    while i < n and line[i] in WS:     # ① 앞쪽 공백 건너뜀
        i += 1

    if i < n and line[i] in MARKER_CHARS:  # ②' 기호 마커
        i += 1
    elif i < n and (line[i].isdigit()):    # ② 개요번호 "1." "11." …
        j = i
        while j < n and line[j].isdigit():
            j += 1
        if j < n and line[j] == ".":
            i = j + 1
        else:
            return None
    else:
        return None

    if i < n and line[i] in WS:        # ③ 마커 뒤 공백 건너뜀
        while i < n and line[i] in WS:
            i += 1
    else:
        return None                    # 마커 뒤에 공백이 없으면 마커 아님

    if i >= n:                         # 본문이 없으면 건너뜀
        return None

    return _hwp_units(line[:i])        # ← 파이썬 인덱스가 아니라 HWP 위치 단위로 반환


def _read_indent(hwp):
    """커서 문단의 내어쓰기/들여쓰기 값(HWPUNIT). 읽지 못하면 None (진단용)."""
    try:
        pset = hwp.HParameterSet.HParaShape
        hwp.HAction.GetDefault("ParagraphShape", pset.HSet)
        return pset.Indentation
    except Exception:
        return None


def _indent_one_paragraph(hwp, list_id, para):
    """문단 하나(좌표 지정)에 Shift+Tab 내어쓰기를 적용. 처리하면 True.
    표 셀 안에서도 같은 좌표(list_id = 그 셀)로 동작한다."""
    hwp.Cancel()                       # 남아 있는 블록(표 안에서는 셀 블록) 해제
    if not hwp.set_pos(list_id, para, 0):
        return False
    hwp.MoveSelParaEnd()
    line = hwp.get_selected_text()
    hwp.Cancel()

    if line.startswith("\r\n"):        # 표·그림 등은 건너뜀
        return False

    pos = find_baseline_pos(line)
    if pos is None:
        print(f"   ⚠️ 내어쓰기 기준 위치를 못 찾음: {line[:20]!r}")
        return False

    # 커서를 본문 첫 글자 앞에 두고 (선택 아님) → Shift+Tab(표 안에서는 Alt+Shift+Tab)과 같은 동작
    hwp.set_pos(list_id, para, pos)
    before = _read_indent(hwp)
    hwp.ParagraphShapeIndentAtCaret()
    after = _read_indent(hwp)
    if before is not None and before == after and before >= 0:
        print(f"   ⚠️ 내어쓰기 값이 바뀌지 않음(list_id={list_id}, para={para}, "
              f"pos={pos}, indent={after})")

    # 커서를 본문 중간에 남기지 않고 문단 끝으로 정리
    hwp.set_pos(list_id, para, 0)
    hwp.MoveParaEnd()
    return True


def hanging_indent_block(hwp, list_id=None, para=None):
    """내어쓰기 적용.
    좌표(list_id, para)를 주면 그 문단 하나만 처리한다 — Ctrl+0 은 이 방식(표 안에서도 정확).
    좌표가 없으면 예전처럼 지금 블록 범위의 문단들을 처리한다(하위 호환)."""
    if list_id is not None and para is not None:
        return 1 if _indent_one_paragraph(hwp, list_id, para) else 0

    sel = hwp.get_selected_pos()
    if not sel[0]:
        print("→ 먼저 블록을 지정해주세요.")
        return 0
    _, list_id, start_para, _, _, end_para, _ = sel

    changed = 0
    for p in range(start_para, end_para + 1):
        if _indent_one_paragraph(hwp, list_id, p):
            changed += 1

    print(f"→ {changed}개 문단에 내어쓰기 적용 완료")
    return changed