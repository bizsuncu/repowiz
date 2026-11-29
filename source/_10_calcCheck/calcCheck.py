# calcCheck.py
#
# 문단 글자에서 숫자가 맞지 않는 곳을 규칙으로 찾는다(AI를 쓰지 않는다).
# dateCheck.py 와 같은 방식으로 termScanner 가 문단마다 부른다.
#
#   1) 한 줄 계산식      1,200 + 800 − 300 = 1,800      → 실제 1,700
#                        50,000원 × 12개월 = 500,000원  → 실제 600,000원
#                        300 / 1,200 = 25%              → 맞음
#                        1억원 + 5천만원 = 1.5억원      → 단위를 맞춰 계산 → 맞음
#                        100 + 200 = 300 + 50 = 350     → 단계마다 검사
#   2) 총계와 내역       총 5명(과장 1명, 사무관 2명, 주무관 3명)   → 내역 합 6명
#                        1,500억원(국비 1,000억원, 지방비 400억원) → 내역 합 1,400억원
#                        1,000억원(국비 70%, 지방비 20%)          → 비율 합 90%
#   3) 기간 일수·개월    10.14.(수)~10.16.(금), 2일간   → 실제 3일
#                        2박 3일, '26.3월~12월(10개월)
#   4) 두 문단에 걸친 계산식 (find_formula_across)
#                        - 2,000원 × 2명 × 110%(부가가치세)
#                          = 4,100원                      → 실제 4,400원
#
# 반올림: 문서에 쓴 끝자리 한 단위 안의 차이는 맞다고 본다(calcCommon.judge).
# 결과 모양: dateCheck 와 같다 — {"start", "end", "wrong", "correct", "reason"}

import datetime
import re

from .calcCommon import (UNIT_RE, decimals_of, fmt_number, is_money, judge,
                         needed_decimals, parse_number, safe_eval, unit_factor)

# ============================================================
# 1) 한 줄 계산식
# ============================================================

_NUM = r"[△▲]?\d[\d,]*(?:\.\d+)?"
_NUMU = rf"{_NUM}\s*(?:{UNIT_RE})?"
_OP = r"\s*[+\-−–×xX*÷/]\s*"
# 숫자 뒤에 붙는 설명 괄호: 110%(부가가치세), 2명(담당자), 50,000원(VAT 포함)
# — 숫자가 없는 짧은 괄호만. 계산할 때는 떼어 낸다.
_NOTE = r"(?:\s*[(（][^()（）\d=]{1,20}[)）])"
_TERM = rf"(?:\(\s*)*{_NUMU}{_NOTE}?(?:\s*\))*"
_NOTE_RE = re.compile(_NOTE)
_EXPR = rf"{_TERM}(?:{_OP}{_TERM})+"

_FORMULA_RE = re.compile(
    rf"(?<![\d.,])(?P<expr>{_EXPR})\s*(?P<eq>=|≒|≈|≅)\s*(?P<res>{_NUM})\s*(?P<unit>{UNIT_RE})?"
)
_TOKEN_RE = re.compile(rf"(?P<num>{_NUM})\s*(?P<unit>{UNIT_RE})?|(?P<op>[+\-−–×xX*÷/()])")


def _expr_to_python(expr):
    """문서의 식 → (파이썬 식, 금액 단위가 섞였는지, 금액 단위 목록).
    % 가 붙은 숫자는 /100 으로, 금액 단위가 섞여 있으면 원 단위로 바꾼다."""
    tokens = list(_TOKEN_RE.finditer(_NOTE_RE.sub("", expr)))
    units = [t.group("unit") for t in tokens if t.group("num") and t.group("unit")]
    money = [u for u in units if is_money(u)]
    mixed = len(set(unit_factor(u) for u in money)) > 1

    out = []
    for t in tokens:
        if t.group("op"):
            out.append(t.group("op"))
            continue
        v = parse_number(t.group("num"))
        u = t.group("unit") or ""
        if u == "%":
            out.append(f"({v!r}/100)")
        elif mixed and is_money(u):
            out.append(repr(v * unit_factor(u)))
        else:
            out.append(repr(v))
    return "".join(out), mixed, money


def _check_formulas(text):
    errors = []
    pos = 0
    while True:
        m = _FORMULA_RE.search(text, pos)
        if not m:
            break
        # 연속 계산(100 + 200 = 300 + 50 = 350): 결과 숫자부터 다시 찾는다.
        pos = m.start("res")

        expr = m.group("expr")
        # 날짜·전화번호 같은 '-' 나열(2026-10-14, 02-123-4567)은 계산식이 아니다.
        if re.fullmatch(r"[\d\s\-]+", expr):
            continue
        try:
            py, mixed, money = _expr_to_python(expr)
            value = safe_eval(py)
        except (ValueError, ZeroDivisionError, SyntaxError):
            continue

        res_text, res_unit = m.group("res"), m.group("unit") or ""
        written = parse_number(res_text)
        if written is None:
            continue

        d = decimals_of(res_text)
        if res_unit == "%":
            value *= 100
            ok = judge(value, written, d) == "ok"
        elif mixed and is_money(res_unit):
            # 단위가 섞인 금액(1억원 + 5천만원)은 가장 작은 단위로 맞춰 비교한다 —
            # 그래야 "= 2억원"을 1.5억원의 반올림으로 봐주지 않는다.
            f_min = min(unit_factor(u) for u in money + [res_unit])
            ok = judge(value / f_min, written * unit_factor(res_unit) / f_min, 0) == "ok"
            value /= unit_factor(res_unit)
            d = needed_decimals(value, d)
        elif mixed:
            continue   # 단위가 섞였는데 결과에 금액 단위가 없으면 판단하지 않는다
        else:
            ok = judge(value, written, d) == "ok"
        if ok:
            continue

        gap = text[m.end("res"):m.start("unit")] if m.group("unit") else ""
        right = fmt_number(value, d) + gap + res_unit
        wrong = m.group(0).rstrip()
        correct = text[m.start():m.start("res")] + right
        errors.append({
            "start": m.start(), "end": m.start() + len(wrong), "wrong": wrong,
            "correct": correct,
            "reason": f"계산 결과는 {right}입니다",
            "res_at": m.start("res") - m.start(),   # wrong 안에서 결과 숫자가 시작하는 위치
            "expr": m.group("expr").strip(),
        })
    return errors


# ============================================================
# 2) 총계와 내역  — "총 5명(과장 1명, 사무관 2명, 주무관 3명)"
# ============================================================

_TOTAL_RE = re.compile(
    rf"(?P<head>(?:총액|총|합계|전체|모두|계)\s*)?"
    rf"(?P<num>{_NUM})\s*(?P<unit>{UNIT_RE})?\s*"
    r"[(（](?P<items>[^()（）]{3,120})[)）]"
)
_ITEM_RE = re.compile(
    rf"^\s*(?P<label>[가-힣A-Za-z][가-힣A-Za-z·\s]{{0,15}}?)\s*(?P<num>{_NUM})\s*(?P<unit>{UNIT_RE})?\s*$"
)
# 내역이 '전부'가 아니거나 계산 관계가 아닌 표현이 있으면 검사하지 않는다.
_SKIP_WORDS = ("등", "약", "이상", "이하", "내외", "초과", "미만", "대비", "증", "감",
               "↑", "↓", "포함", "별도", "제외", "기준", "중", "당")


def _split_items(s):
    # 쉼표로 나누되, 숫자 사이의 쉼표(1,000)는 천 단위 구분이므로 나누지 않는다.
    return [p for p in re.split(r"\s*(?:(?<!\d)[,，]|[,，](?!\d)|[·ㆍ])\s*|\s+및\s+", s) if p.strip()]


def _check_totals(text):
    errors = []
    for m in _TOTAL_RE.finditer(text):
        items_text = m.group("items")
        parts = _split_items(items_text)
        if len(parts) < 2:
            continue
        if any(w in items_text for w in _SKIP_WORDS):
            continue

        items = []
        for p in parts:
            im = _ITEM_RE.match(p)
            if not im:
                items = None
                break
            items.append((im.group("label").strip(), parse_number(im.group("num")),
                          im.group("unit") or "", decimals_of(im.group("num"))))
        if not items or any(v is None for _, v, _, _ in items):
            continue

        total = parse_number(m.group("num"))
        t_unit = m.group("unit") or ""
        t_dec = decimals_of(m.group("num"))
        units = {u for _, _, u, _ in items}

        if units == {"%"} and t_unit != "%":
            # 비율 내역 — 합이 100% 여야 한다.
            s = sum(v for _, v, _, _ in items)
            d = max(dd for _, _, _, dd in items)
            if judge(s, 100.0, d, len(items)) == "wrong":
                errors.append({
                    "start": m.start("items"), "end": m.end("items"),
                    "wrong": items_text, "correct": "비율 합계 100%",
                    "reason": f"내역 비율을 더하면 {fmt_number(s, d)}%입니다(100%가 아님)",
                })
            continue

        if "%" in units:
            continue
        # 내역에 단위가 없으면 총계 단위와 같다고 본다. 금액 단위가 섞이면 원으로 환산.
        money_mode = is_money(t_unit) or any(is_money(u) for u in units)
        f_min = 1.0
        if money_mode:
            if not all(is_money(u or t_unit) for u in units):
                continue
            # 단위가 섞이면(2억원, 5천만원) 가장 작은 단위로 맞춰 비교한다.
            f_min = min(unit_factor(u or t_unit) for u in units | {t_unit})
            s = sum(v * unit_factor(u or t_unit) for _, v, u, _ in items) / unit_factor(t_unit or "원")
        else:
            if any(u and u != t_unit for u in units):
                continue
            s = sum(v for _, v, _, _ in items)

        # 총계라는 말이 없고 내역이 총계보다 작기만 한 경우는 "일부 내역"일 수 있어 건너뛴다.
        if not m.group("head") and s < total and t_unit not in ("명", "개소", "건"):
            # 금액은 "1,500억원(국비 1,000억원, 지방비 400억원)"처럼 총 없이도 많이 쓰므로
            # 내역이 2개 이상이고 금액이면 검사한다.
            if not money_mode:
                continue

        d = max([t_dec] + [dd for _, _, _, dd in items])
        scale = unit_factor(t_unit) / f_min if money_mode else 1.0
        # 문장 속 내역은 칸마다 반올림한 표와 달리 정확히 맞아야 한다(terms=1).
        if judge(s * scale, total * scale, d) != "wrong":
            continue
        d = needed_decimals(s, d)

        num_start, num_end = m.start("num"), m.end("unit") if m.group("unit") else m.end("num")
        errors.append({
            "start": m.start(), "end": m.end(), "wrong": m.group(0),
            "correct": text[m.start():num_start] + fmt_number(s, d) + t_unit + text[num_end:m.end()],
            "reason": f"내역을 더하면 {fmt_number(s, d)}{t_unit}입니다(총계 {m.group('num')}{t_unit})",
        })
    return errors


# ============================================================
# 3) 기간 일수 · 개월 수
# ============================================================

_D = r"(?:(?P<{p}y4>\d{{4}})\s*\.\s*|['’‘`](?P<{p}y2>\d{{2}})\s*\.\s*)?(?P<{p}m>\d{{1,2}})\s*\.\s*(?P<{p}d>\d{{1,2}})\s*\.?\s*(?:[(（]\s*[월화수목금토일](?:요일)?\s*[)）])?"
_DAYS_RE = re.compile(
    r"(?<![\d.])" + _D.format(p="a") + r"\s*[~∼～〜\-–]\s*" + _D.format(p="b")
    + r"[\s,(（]*(?:(?P<nights>\d+)\s*박\s*)?(?P<days>\d+)\s*일(?P<gan>간)?(?![\d가-힣])[)）]?"
)
_M = r"(?:(?P<{p}y4>\d{{4}})\s*\.\s*|['’‘`](?P<{p}y2>\d{{2}})\s*\.\s*)?(?P<{p}m>\d{{1,2}})\s*(?:월|\.)"
_MONTHS_RE = re.compile(
    r"(?<![\d.])" + _M.format(p="a") + r"\s*[~∼～〜\-–]\s*" + _M.format(p="b")
    + r"\s*[,(（]?\s*(?P<months>\d+)\s*개월[)）]?"
)


def _year(m, p):
    if m.group(p + "y4"):
        return int(m.group(p + "y4"))
    if m.group(p + "y2"):
        return 2000 + int(m.group(p + "y2"))
    return None


def _check_periods(text):
    errors = []

    for m in _DAYS_RE.finditer(text):
        ya, yb = _year(m, "a"), _year(m, "b")
        ya = ya or yb
        yb = yb or ya
        try:
            ma, da, mb, db = (int(m.group(k)) for k in ("am", "ad", "bm", "bd"))
            if ya is None:
                # 연도가 없으면 2월 29일이 끼지 않는 경우만 계산(윤년 여부를 모름)
                y0 = 2025 if (ma, da) <= (mb, db) else None
                if y0 is None or (ma <= 2 <= mb and (mb > 2 or db >= 29)):
                    continue
                ya = yb = y0
            elif (ma, da) > (mb, db) and yb == ya and not m.group("by4") and not m.group("by2"):
                yb = ya + 1   # 12.30.~1.2. — 해가 바뀜
            start, end = datetime.date(ya, ma, da), datetime.date(yb, mb, db)
        except (TypeError, ValueError):
            continue
        days = (end - start).days + 1
        if days < 1:
            continue

        written_days = int(m.group("days"))
        nights = m.group("nights")
        if written_days == days and (nights is None or int(nights) == days - 1):
            continue

        right = f"{days - 1}박 {days}일" if nights is not None else f"{days}일"
        s = m.start("nights") if nights else m.start("days")
        tail = m.group(0)[-1] if m.group(0)[-1] in ")）" else ""
        errors.append({
            "start": m.start(), "end": m.end(), "wrong": m.group(0),
            "correct": text[m.start():s] + right + ("간" if m.group("gan") else "") + tail,
            "reason": f"기간을 세면 {right}입니다(첫날·마지막 날 포함)",
        })

    for m in _MONTHS_RE.finditer(text):
        ya, yb = _year(m, "a"), _year(m, "b")
        ma, mb = int(m.group("am")), int(m.group("bm"))
        if not (1 <= ma <= 12 and 1 <= mb <= 12):
            continue
        if ya is None and yb is None:
            ya = yb = 0
            if mb < ma:
                yb = 1
        else:
            ya = ya or yb
            yb = yb or ya
            if yb == ya and mb < ma and not (m.group("by4") or m.group("by2")):
                yb += 1
        months = (yb - ya) * 12 + (mb - ma) + 1
        if months < 1 or months == int(m.group("months")):
            continue
        errors.append({
            "start": m.start(), "end": m.end(), "wrong": m.group(0),
            "correct": text[m.start():m.start("months")] + f"{months}개월" + text[m.end("months") + 2:m.end()],
            "reason": f"기간을 세면 {months}개월입니다(첫 달·마지막 달 포함)",
        })

    return errors


# ============================================================
# 진입점
# ============================================================

# ============================================================
# 4) 두 문단에 걸친 계산식
# ============================================================

_OP_END = ("+", "-", "−", "–", "×", "x", "X", "*", "÷", "/", "=", "≒", "≈")
_EQ_START = ("=", "≒", "≈", "≅")


def should_join(prev_text, next_text):
    """앞 문단과 다음 문단을 이어서 계산식으로 볼지: 다음 문단이 = 로 시작하거나,
    앞 문단이 연산 기호(× + = …)로 끝나는 경우."""
    p, n = (prev_text or "").rstrip(), (next_text or "").lstrip()
    if not p or not n or not any(ch.isdigit() for ch in p + n):
        return False
    return n.startswith(_EQ_START) or p.endswith(_OP_END)


def find_formula_across(prev_text, next_text):
    """앞 문단 + 다음 문단을 이어 붙였을 때만 생기는 계산식 오류를 찾는다.
    위치(start/end/wrong/correct)는 '다음 문단' 기준으로 돌려준다 — 결과 숫자가 있는
    문단으로 이동하도록. 결과 숫자가 앞 문단에 있으면(드묾) 돌려주지 않는다."""
    if not should_join(prev_text, next_text):
        return []
    sep = " "
    joined = prev_text + sep + next_text
    boundary = len(prev_text) + len(sep)
    out = []
    for e in _check_formulas(joined):
        if not (e["start"] < len(prev_text) and e["end"] > boundary):
            continue                       # 두 문단에 걸친 것만(한 문단 안은 이미 따로 검사)
        cut = boundary - e["start"]        # wrong 에서 다음 문단이 시작하는 위치
        if cut > e["res_at"]:
            continue
        wrong_tail = e["wrong"][cut:].lstrip()
        lead = len(e["wrong"][cut:]) - len(wrong_tail)
        correct_tail = e["correct"][cut + lead:]
        start = e["start"] + cut + lead - boundary
        out.append({
            "start": start, "end": start + len(wrong_tail),
            "wrong": wrong_tail, "correct": correct_tail,
            "reason": f"{e['reason']} (앞 문단의 식: {e['expr']})",
        })
    return out


def find_calc_errors(text):
    """문단 하나에서 숫자가 맞지 않는 곳을 모두 찾는다. 같은 자리를 여러 규칙이
    겹쳐 잡으면 먼저 찾은 것 하나만 남긴다."""
    if not text or not any(ch.isdigit() for ch in text):
        return []
    found = []
    for e in _check_formulas(text) + _check_totals(text) + _check_periods(text):
        if any(e["start"] < f["end"] and f["start"] < e["end"] for f in found):
            continue
        found.append(e)
    found.sort(key=lambda e: e["start"])
    return found