"""
numToKorean.py — 숫자를 한글로 읽은 표기로 바꾼다 + 블록 메뉴 명령 '숫자 → 한글 병기'.

    to_korean(1500000)               → "백오십만"
    to_korean(123456789)             → "일억 이천삼백사십오만 육천칠백팔십구"   (만 단위로 띄어 씀)
    to_korean(113560, money=True)    → "일십일만삼천오백육십"                 (금액: '일'을 모두 쓰고 붙여 씀)
    to_korean("3.14")                → "삼점일사"

블록 메뉴에서 쓰는 모양(원래 숫자는 그대로 두고 바로 뒤에 괄호로 넣는다).
블록이 있으면 블록 글자를, 없으면 커서 바로 앞의 숫자를 쓴다:
    1,500,000         → 1,500,000(백오십만)
    113,560원         → 113,560원(금일십일만삼천오백육십원)
    금113,560원       → 금113,560원(금일십일만삼천오백육십원)
    3.5               → 3.5(삼점오)

금액 표기는 「행정업무운영 편람」 예시('금113,560원(금일십일만삼천오백육십원)')를 따랐다.
금액이 아닌 숫자는 한글 맞춤법 제44항(수를 적을 때는 '만' 단위로 띄어 쓴다)을 따랐다.
"""

import re

DIGITS = "영일이삼사오육칠팔구"
SMALL_UNITS = ("", "십", "백", "천")
BIG_UNITS = ("", "만", "억", "조", "경")
MAX_VALUE = 10 ** 20 - 1

# 선택한 글자: [금] 숫자 [원]   (숫자: 1,500,000 / 1500000 / 3.5)
RE_NUMBER = re.compile(r"^\s*(금\s*)?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(원)?\s*$")


def _group(n, money):
    """0~9999 를 읽는다."""
    out = []
    for i in range(3, -1, -1):
        d = (n // 10 ** i) % 10
        if d == 0:
            continue
        if d == 1 and i > 0 and not money:
            out.append(SMALL_UNITS[i])            # 십, 백, 천 (일 생략)
        else:
            out.append(DIGITS[d] + SMALL_UNITS[i])
    return "".join(out)


def to_korean(value, money=False):
    """숫자(정수·소수, 또는 '1,500' 같은 글자)를 한글 읽기로 바꾼다."""
    s = str(value).replace(",", "").strip()
    int_part, _, frac = s.partition(".")
    n = int(int_part or "0")
    if n > MAX_VALUE:
        raise ValueError("너무 큰 숫자입니다.")

    if n == 0:
        text = "영"
    else:
        parts = []
        k = 0
        while n > 0:
            g = n % 10000
            if g:
                word = _group(g, money)
                if k == 1 and g == 1 and not money:
                    word = ""                       # 10000 → '만' (일만 아님)
                parts.append(word + BIG_UNITS[k])
            n //= 10000
            k += 1
        parts.reverse()
        text = "".join(parts) if money else " ".join(parts)

    if frac:
        text += "점" + "".join(DIGITS[int(ch)] for ch in frac)
    return text


def parse_selection(text):
    """선택한 글자가 [금]숫자[원] 모양이면 (금액인지, 한글 표기) 를, 아니면 None."""
    m = RE_NUMBER.match(text or "")
    if not m:
        return None
    has_geum, number, frac, won = m.group(1), m.group(2), m.group(3) or "", m.group(4)
    money = bool(has_geum or won)
    if money and frac:
        return None                                 # 금액은 소수점 없이
    try:
        korean = to_korean(number + frac, money=money)
    except ValueError:
        return None
    if money:
        return True, f"금{korean}원"
    return False, korean


# ============================================================
# 블록 메뉴 명령
# ============================================================

# 문단 안의 숫자: [금]숫자  (뒤의 '원'은 따로 본다)
RE_NUMBER_IN_LINE = re.compile(r"(금\s*)?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?")
RE_WON_AFTER = re.compile(r"[ \t]*원")
WS_CHARS = " \t\u3000"


def _plan(line, cur, start, end):
    """line[start:end] 가 숫자일 때 넣을 자리·글자를 정한다.
    넣는 자리는 숫자 바로 뒤 — 숫자 뒤에 '원'이 있으면 '원' 다음.
    자리는 '처음 커서에서 몇 글자 움직이는지'(move)로 적는다."""
    w = RE_WON_AFTER.match(line[end:])
    number_text = line[start:end]
    if w and not number_text.rstrip().endswith("원"):
        end += w.end()
        number_text = line[start:end]
    r = parse_selection(number_text)
    if r is None:
        return None
    return {"move": end - cur, "insert": f"({r[1]})", "shown": f"{number_text.strip()}({r[1]})"}


def check(ctx):
    """실행할 수 있는지 먼저 본다. 반환: (True, 계획) 또는 (False, 안내문).
    블록이 있으면 블록 글자를, 없으면 커서가 닿아 있는 숫자(또는 커서 바로 앞 숫자)를 본다."""
    if ctx.get("caret") is None or ctx.get("cur") is None:
        return False, "커서 자리의 글자를 읽지 못했습니다."
    line, cur = ctx["line"], ctx["cur"]

    if ctx["has_block"]:
        if parse_selection(ctx["text"]) is None:
            return False, ("블록에 숫자만 잡아 주세요.\n"
                           "예) 1,500,000  /  113,560원  /  금113,560원  /  3.5")
        if ctx.get("start") is None:
            return False, "한 문단 안에서 숫자만 블록으로 잡아 주세요."
        start, end = ctx["start"], ctx["end"]
        while end > start and line[end - 1] in WS_CHARS:     # 블록 끝·앞 공백은 빼고
            end -= 1
        while start < end and line[start] in WS_CHARS:
            start += 1
        plan = _plan(line, cur, start, end)
        return (True, plan) if plan else (False, "블록의 숫자를 읽지 못했습니다.")

    # 커서가 있는 어절 안의 숫자만 본다
    ws, we = ctx.get("word_start"), ctx.get("word_end")
    if ws is None:
        return False, "커서 자리에 어절이 없습니다."
    word = line[ws:we]
    found, nearest = None, None
    for m in RE_NUMBER_IN_LINE.finditer(word):
        a, b = ws + m.start(), ws + m.end()
        if a <= cur <= b:                                # 커서가 숫자 안·앞·뒤에 닿아 있음
            found = (a, b)
            break
        if nearest is None or b <= cur:                  # 아니면 커서 앞의 가장 가까운 숫자(없으면 첫 숫자)
            nearest = (a, b)
    found = found or nearest
    if found is None:
        return False, ("커서가 있는 어절에 숫자가 없습니다.\n"
                       "숫자에 커서를 두거나, 숫자를 블록으로 잡고 다시 해 주세요.")
    plan = _plan(line, cur, found[0], found[1])
    if plan is None:
        return False, "숫자를 읽지 못했습니다(금액은 소수점 없이 적어 주세요)."
    return True, plan


def run(hwp, ctx, plan):
    """처음 커서 자리로 돌아가서, 숫자(원) 바로 뒤로 움직여 '(한글 표기)'를 넣는다."""
    from .blockMenu import move_from_caret
    move_from_caret(hwp, ctx, plan["move"])
    hwp.insert_text(plan["insert"])
    print(f"✅ 한글 병기: {plan['shown']}")
    return True


COMMAND = {
    "id": "num_to_korean",
    "scope": "word",
    "label": lambda ctx, plan: f"한글 병기   {plan['shown']}",
    "check": check,
    "run": run,
}


if __name__ == "__main__":
    from _11_blockMenu.blockMenu import _word_around

    def ctx_cursor(line, cur):
        ws, we = _word_around(line, cur)
        return {"has_block": False, "caret": (0, 0, cur), "line": line, "cur": cur,
                "start": cur, "end": cur, "word_start": ws, "word_end": we}

    def ctx_block(line, a, b, caret_at_end=True):
        cur = b if caret_at_end else a
        return {"has_block": True, "text": line[a:b], "caret": (0, 0, cur), "line": line,
                "cur": cur, "start": a, "end": b}

    def show(ctx, label):
        ok, r = check(ctx)
        if ok:
            pos = ctx["cur"] + r["move"]
            line = ctx["line"]
            print(f"{label:30} 커서{ctx['cur']:>3} 이동{r['move']:>+3} → {line[:pos]}{r['insert']}{line[pos:]}")
        else:
            print(f"{label:30} → ✗ {r.splitlines()[0]}")

    L = "총사업비는 1,500,000원으로 한다."
    show(ctx_block(L, 6, 15), "블록 '1,500,000' →")
    show(ctx_block(L, 6, 15, False), "블록 '1,500,000' ←(거꾸로 잡음)")
    show(ctx_cursor(L, 15), "커서: 숫자 바로 뒤(원 앞)")
    show(ctx_cursor(L, 16), "커서: 원 바로 뒤")
    show(ctx_cursor(L, 9), "커서: 숫자 가운데")
    show(ctx_cursor(L, 6), "커서: 숫자 바로 앞")
    show(ctx_cursor("참석 인원 150명", 9), "커서: '150' 뒤(명 앞)")
    show(ctx_cursor("추진 계획", 5), "숫자 없음")
    show(ctx_cursor(L, 18), "커서: '원으로' 뒤")
    show(ctx_cursor("1,500,000원 대비 증액", 13), "커서: 숫자 없는 다음 어절")