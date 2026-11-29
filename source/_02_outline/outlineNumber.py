import re

from _00_common.config import *
from _00_common.constants import MARKERS, NUMBER_STYLE, PARA_INDENT
from _02_outline.hangingIndent import hanging_indent_block
from _02_outline.boldParen import bold_paren_block

NBSP = "\u00a0"

FONT_TYPE = 1  # 1=TTF(윈도우 글꼴), 2=HFT(한컴 전용 글꼴)

# 공백류(화면에 '보이는' 것만) — 고정폭 빈칸은 텍스트에 안 잡히므로 여기 넣을 필요 없음
WS = " \t\u3000" + NBSP


def classify(line):
    """문단 첫머리를 보고 규칙을 고른다. 앞 공백은 무시한다.
    반환: (지울 글자 수, 새 기호, 글꼴, 크기) / 해당 없으면 None
    지울 글자 수가 0이면 텍스트는 건드리지 않고 글꼴만 바꾼다."""
    stripped = line.lstrip(WS)

    m = re.match(r"\d+\.", stripped)  # "1.", "2.", "11." …
    if m:
        # 숫자·마침표는 원문 그대로 유지 (뒤 공백도 안 건드림) → 글꼴·크기·색만 적용
        # (문단 서식 유형의 '1. 문단' 값 — 예전에는 HY헤드라인M 16pt 고정)
        return (0, None, NUMBER_STYLE["font"], NUMBER_STYLE["size"], NUMBER_STYLE["color"])

    n_ws = len(line) - len(stripped)
    for head, symbol, font, size, color in MARKERS:
        if stripped.startswith(head):
            return (n_ws + len(head), symbol, font, size, color)
    return None


def _hex_to_rgb(hex_str):
    """'#RRGGBB' 또는 'RRGGBB' 문자열을 (r, g, b) 정수 튜플로 변환."""
    hex_str = hex_str.lstrip("#")
    return tuple(int(hex_str[i:i + 2], 16) for i in (0, 2, 4))


def set_char_shape(hwp, font, size, color):
    """선택 영역의 글꼴과 크기를 바꾼다."""
    pset = hwp.HParameterSet.HCharShape
    hwp.HAction.GetDefault("CharShape", pset.HSet)
    for lang in ("Hangul", "Latin", "Hanja", "Japanese",
                 "Other", "Symbol", "User"):
        setattr(pset, f"FaceName{lang}", font)
        setattr(pset, f"FontType{lang}", FONT_TYPE)
    pset.Height = hwp.PointToHwpUnit(size)
    if color != None:
        r, g, b = _hex_to_rgb(color)
        pset.TextColor = hwp.RGBColor(r, g, b)  # ← 색상은 언어별 반복 없이 한 번만
    hwp.HAction.Execute("CharShape", pset.HSet)


def _consume_separator(hwp, list_id, para, start_step, max_steps=6):
    """마커 직후(start_step)에서 오른쪽으로 한 걸음씩 이동하며,
    '텍스트에 안 잡히는 글자'(고정폭 빈칸) 또는 '공백류(WS)'인 동안 계속 지나간다.
    실제 내용 글자를 만나면 그 앞에서 멈춘다.
    반환: 건너뛴 스텝 수(문서상 실제 위치 기준, 문자열 길이 기준 아님)."""
    steps = 0
    seen_len = 0
    for _ in range(max_steps):
        hwp.set_pos(list_id, para, start_step)
        for _ in range(steps + 1):
            hwp.MoveSelNextChar()
        cur = hwp.get_selected_text()
        hwp.Cancel()

        if len(cur) == seen_len:
            # 이번 한 걸음은 텍스트로 안 잡힘 → 고정폭 빈칸으로 간주, 계속 진행
            steps += 1
            continue

        last_ch = cur[-1] if cur else ""
        if last_ch in WS:
            # 일반 공백류 → 계속 진행
            steps += 1
            seen_len = len(cur)
            continue

        # 실제 내용 글자를 만남 → 이번 스텝은 포함하지 않고 멈춤
        break

    return steps


def replace_head(hwp, list_id, para, old_len, new_symbol, font=None):
    """문단 맨 앞 old_len(마커 글자 수)까지 지우고,
    그 뒤에 있던 간격(공백/NBSP/고정폭빈칸 몇 개든)도 모두 지운 뒤
    'new_symbol + 구분자 1개' 로 교체한다.
    font 가 HY헤드라인M 이면 NBSP 대신 일반 스페이스를 쓴다
    (HY헤드라인M 은 NBSP 글리프가 없어 네모로 깨지는 문제 회피)."""
    if old_len == 0 and not new_symbol:
        return

    # ① 마커 뒤에 실제로 몇 스텝의 간격이 있는지 확인
    sep_steps = _consume_separator(hwp, list_id, para, old_len)
    total = old_len + sep_steps

    # ② 마커+간격 전체 삭제
    hwp.set_pos(list_id, para, 0)
    for _ in range(total):
        hwp.MoveSelNextChar()
    if total:
        hwp.Delete()

    # ③ 기호 + 구분자 1개 삽입
    if new_symbol:
        # HY헤드라인M 폰트 일때는 NBSP문자가 네모로 표시되기 때문에, 해당 폰트 일때만 일반 띄어쓰기를 사용
        separator = " " if font == "HY헤드라인M" else NBSP
        hwp.insert_text(new_symbol + separator)

    hwp.Cancel()


def _leading_ws_count(hwp, list_id, para):
    """해당 문단 첫 줄의 앞공백(WS 기준) 개수를 반환.
    문단이 없거나(문서 맨 앞 등) 읽기 실패하면 0."""
    if para < 0:
        return 0
    try:
        if not hwp.set_pos(list_id, para, 0):
            return 0
        hwp.MoveSelParaEnd()
        line = hwp.get_selected_text()
        hwp.Cancel()
    except Exception:
        return 0

    if not line or line.startswith("\r\n"):
        return 0
    stripped = line.lstrip(WS)
    return len(line) - len(stripped)


def _format_one_para(hwp, list_id, para, line, orig_list_id, orig_para):
    """일반 마커 문단 하나에 서식·괄호볼드·내어쓰기를 적용. 처리하면 True."""
    print(list_id, para, line, orig_list_id, orig_para)
    rule = classify(line)
    if rule is None:
        return False
    old_len, new_symbol, font, size, color = rule
    # hwp.Cancel()
    # import time
    # time.sleep(3)
    if new_symbol == "*":
        # '* 내용' → 이전 문단 앞공백 개수 + N칸(문단 서식 유형의 '* 앞 칸')을 '*' 앞에 새로 넣는다
        prev_ws = _leading_ws_count(hwp, list_id, para - 1)
        # 이전 문단이 ㅁ·ㅇ·- 중 가장 깊은 앞 칸보다 더 들어가 있으면(이미 * 문단 등) 미적용
        if prev_ws > PARA_INDENT["max_parent"]:
            return True
        target_spaces = prev_ws + PARA_INDENT["asterisk"]

        stripped = line.lstrip(WS)
        n_ws = len(line) - len(stripped)  # 이 문단의 기존 앞공백 개수

        if n_ws:  # 기존 앞공백 삭제
            hwp.set_pos(list_id, para, 0)
            for _ in range(n_ws):
                hwp.MoveSelNextChar()
            hwp.Delete()

        hwp.set_pos(list_id, para, 0)  # 새 앞공백 삽입 ('*'는 그대로 둠)
        hwp.insert_text(" " * target_spaces)
    else:
        # 그 외 마커는 기존 로직 그대로
        replace_head(hwp, list_id, para, old_len, new_symbol, font)

        # ② 글꼴·크기
    hwp.set_pos(list_id, para, 0)
    hwp.MoveSelParaEnd()
    set_char_shape(hwp, font, size, color)
    # ③ 괄호 제목 볼드

    hwp.set_pos(list_id, para, 0)
    hwp.MoveSelParaEnd()
    bold_paren_block(hwp)

    # ④ 내어쓰기 — 블록 대신 좌표로 넘긴다(표 셀 안에서는 블록이 셀 블록이 되어 안 먹던 문제)
    hwp.Cancel()
    hanging_indent_block(hwp, list_id, para)

    # hwp.Cancel()
    hwp.Cancel()

    return True