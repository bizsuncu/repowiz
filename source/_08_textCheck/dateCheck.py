# dateCheck.py
#
# 날짜와 요일이 맞지 않는 곳을 찾는다(규칙 기반 — AI를 쓰지 않는다).
# 용어 검사(termScanner)가 문단을 검사할 때 항상 함께 불린다(설정으로 끄지 않음).
#
# 찾는 모양 (점 앞뒤 띄어쓰기, 마지막 점 생략, 전각 괄호, '수요일'도 허용):
#     2026.10.14.(수)      → 2026년 10월 14일
#     '26.10.14.(수)       → 앞 2자리 연도는 2000년대(2026)로 본다.
#                            한글이 ' 를 ’ 로 자동으로 바꾸므로 ' ’ ‘ ` 모두 허용
#     10.14.(수)           → 연도 없는 날짜: 같은 문단의 '앞쪽' 날짜에서 연도를 가져온다.
#                            같은 문단 앞쪽에 연도가 있는 날짜가 없으면 검사하지 않는다.
#     2026.10.14.(수)~10.16.(금)
#                          → 기간 표기. 뒤쪽 날짜는 위 규칙대로 앞 날짜의 연도를 쓴다.
#                            단 2025.12.31.(수)~1.2.(금)처럼 기간의 끝 날짜가 시작 날짜보다
#                            앞서면 해가 바뀐 것으로 보고 다음 해(2026)로 계산한다.
#
# 괄호 안의 요일 글자가 있어야 날짜로 본다 — "1.2.3." 같은 번호·버전 표기는 대상이 아니다.
# 2월 30일처럼 없는 날짜도 함께 알려준다.

import datetime
import re

WEEKDAYS = "월화수목금토일"          # datetime.weekday(): 월요일=0

# 두 날짜 사이에 이것만 있으면 '기간'(시작~끝)으로 본다.
_RANGE_MARKS = ("~", "∼", "～", "〜", "-", "–", "—")

_DATE_RE = re.compile(
    r"(?:"
    r"(?<![\d.])(?P<y4>\d{4})\s*\.\s*"             # 2026.
    r"|(?<![\d.])['’‘`](?P<y2>\d{2})\s*\.\s*"      # '26.
    r"|(?<![\d.'’‘`])"                              # 연도 없음(앞이 숫자·점·따옴표가 아님)
    r")"
    r"(?P<m>\d{1,2})\s*\.\s*"
    r"(?P<d>\d{1,2})\s*\.?\s*"
    r"[(（]\s*(?P<w>[월화수목금토일])(?:요일)?\s*[)）]"
)


def find_date_errors(text, year=None):
    """문단 text에서 요일이 틀린 날짜(또는 없는 날짜)를 찾는다.

    year: 이 조각보다 앞에서 이미 나온 연도(한 문단이 표 때문에 여러 조각으로
          나뉘어 올 때, 앞 조각의 연도를 이어받기 위함). 없으면 None.

    반환: (errors, last_year)
        errors: [{"start", "end", "wrong", "correct", "reason"}, ...]
                wrong 은 본문에 있는 그대로의 날짜 문자열(찾기·이동에 그대로 쓴다)
        last_year: 이 조각까지 본 마지막 연도(다음 조각에 넘겨준다)
    """

    errors = []
    last_year = year
    prev = None          # 바로 앞 날짜: (끝 위치, 연도, 월, 일)

    for m in _DATE_RE.finditer(text):

        mo, d, written = int(m.group("m")), int(m.group("d")), m.group("w")

        inherited = False
        if m.group("y4"):
            y = int(m.group("y4"))
        elif m.group("y2"):
            y = 2000 + int(m.group("y2"))
        elif last_year is not None:
            y = last_year
            inherited = True
            # 기간의 끝 날짜가 시작 날짜보다 앞서면 해가 바뀐 것(12.31.~1.2.)
            if (prev is not None and text[prev[0]:m.start()].strip() in _RANGE_MARKS
                    and (mo, d) < (prev[2], prev[3])):
                y = prev[1] + 1
        else:
            continue                      # 같은 문단 앞쪽에 연도가 없음 → 검사하지 않음

        if not inherited:
            last_year = y                 # 이후 연도 없는 날짜가 이 연도를 쓴다
        prev = (m.end(), y, mo, d)

        wrong = m.group(0)
        year_note = f" (연도는 같은 문단 앞 날짜 기준 {y}년)" if inherited else ""

        try:
            actual = WEEKDAYS[datetime.date(y, mo, d).weekday()]
        except ValueError:
            errors.append({
                "start": m.start(), "end": m.end(), "wrong": wrong,
                "correct": "날짜 확인 필요",
                "reason": f"{y}년 {mo}월 {d}일은 없는 날짜입니다{year_note}",
            })
            continue

        if actual == written:
            continue

        # 쓴 모양(띄어쓰기·괄호·'요일')은 그대로 두고 요일 글자만 바꾼다.
        w_start = m.start("w") - m.start()
        correct = wrong[:w_start] + actual + wrong[w_start + 1:]

        errors.append({
            "start": m.start(), "end": m.end(), "wrong": wrong, "correct": correct,
            "reason": f"{y}년 {mo}월 {d}일은 {actual}요일입니다{year_note}",
        })

    return errors, last_year