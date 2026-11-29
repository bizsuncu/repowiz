"""
boldParen.py — 마커(개요번호/기호) 바로 뒤 괄호쌍을 굵게
    from boldParen import bold_paren_block
    bold_paren_block(hwp)
"""

from _00_common.config import MARKER_CHARS, WS


INCLUDE_PARENS = True           # True=괄호까지 굵게, False=괄호 안 글자만


def find_paren_range(line):
    """마커 바로 뒤 '(' 의 위치와 짝이 되는 ')' 위치를 돌려준다.
    조건에 안 맞으면 None."""
    n = len(line)
    i = 0
    while i < n and line[i] in WS:          # ① 앞 공백
        i += 1

    # ② 마커 판별
    if i < n and line[i] in MARKER_CHARS: # 기호 마커
        i += 1
    elif i < n and line[i].isdigit():         # 개요번호 "1." "11." …
        print(line[i].isdigit())
        j = i
        while j < n and line[j].isdigit():
            j += 1
        if j < n and line[j] == ".":
            i = j + 1
        else:
            return None
    else:
        return None

    while i < n and line[i] in WS:          # ③ 마커 뒤 공백(고정폭 빈칸 포함)
        i += 1

    # ④ 여기서 바로 '(' 여야 함
    if i >= n or line[i] != "(":
        return None
    open_pos = i

    # ⑤ 짝이 되는 ')' 찾기 (중첩 괄호 대응)
    depth = 0
    for k in range(open_pos, n):
        if line[k] == "(":
            depth += 1
        elif line[k] == ")":
            depth -= 1
            if depth == 0:
                return (open_pos, k)         # ')' 위치
    return None                              # 닫는 괄호가 없으면 제외


def _apply_bold(hwp, list_id, para, start, end):
    """[start, end) 범위(문단 내 글자 index)를 선택해 굵게."""
    hwp.set_pos(list_id, para, start)
    for _ in range(end - start):
        hwp.MoveSelNextChar()               # 선택 확장
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    pset.Bold = 1                            # 굵게 (0으로 두면 해제)
    hwp.HAction.Execute("CharShape", pset.HSet)
    hwp.Cancel()


def bold_paren_block(hwp):
    """선택한 각 문단에서 마커 뒤 괄호쌍을 굵게 만든다."""
    sel = hwp.get_selected_pos()
    if not sel[0]:
        print("→ 먼저 블록을 지정해주세요.")
        return
    _, list_id, start_para, _, _, end_para, _ = sel

    changed = 0
    for para in range(start_para, end_para + 1):
        if not hwp.set_pos(list_id, para, 0):
            break
        hwp.MoveSelParaEnd()
        line = hwp.get_selected_text()
        hwp.Cancel()

        if line.startswith("\r\n"):          # 표·그림 등 건너뜀
            continue

        rng = find_paren_range(line)
        if rng is None:
            continue
        open_pos, close_pos = rng

        if INCLUDE_PARENS:
            start, end = open_pos, close_pos + 1      # '(' ~ ')' 포함
        else:
            start, end = open_pos + 1, close_pos      # 괄호 안 글자만

        _apply_bold(hwp, list_id, para, start, end)
        changed += 1

    print(f"→ {changed}개 문단의 괄호를 굵게 처리했습니다")


