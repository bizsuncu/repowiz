# calcCommon.py
#
# 계산식 검사(calcCheck · tableSumCheck · calcScanner)가 함께 쓰는 부품.
# 세 검사가 같은 기준으로 숫자를 읽고, 계산하고, "맞다/틀리다"를 판정하도록
# 이 파일 한 곳에 모아 둔다.
#
#   parse_number(text)      : "1,200" "△300" "(300)" "12.5%" "-" → 숫자
#   decimals_of(text)       : 문서에 쓴 소수 자릿수 (반올림 허용 범위 계산용)
#   unit_factor(unit)       : "억원" → 100000000 같은 단위 배수
#   safe_eval(expr)         : 숫자와 + - * / ** ( ) 만 허용하는 안전한 계산기
#   judge(computed, written_text, terms=1)
#                           : "ok" / "round"(반올림 차이일 수 있음) / "wrong"
#   fmt_number(value, decimals)
#                           : 1450.0 → "1,450" (쉼표, 자릿수 맞춤)

import ast
import operator
import re

# ------------------------------------------------------------
# 숫자 읽기
# ------------------------------------------------------------

# 공문서에서 음수를 나타내는 기호
NEG_MARKS = ("△", "▲", "-", "−", "–", "—")

# 빈 값으로 보는 표기(표의 '-' 칸 등) → 0
ZERO_MARKS = ("-", "−", "–", "—", "―", "‐", "0")

_NUM_CORE = re.compile(r"\d[\d,]*(?:\.\d+)?|\.\d+")


def parse_number(text, empty_as_zero=False):
    """칸·문장 속 숫자 하나를 읽는다. 숫자가 아니면 None.

    "1,200" → 1200   "△300" / "▲300" / "-300" / "(300)" → -300
    "12.5%" → 12.5 (퍼센트 기호는 떼고 값만)   "1,200억원" → 1200 (단위는 떼고)
    empty_as_zero=True 이면 빈칸·"-"·"―" 를 0 으로 본다(표 칸용).
    """
    if text is None:
        return None
    s = str(text).strip().replace(" ", "").replace(" ", "")
    if not s:
        return 0.0 if empty_as_zero else None
    if s in ZERO_MARKS[:-1]:
        return 0.0 if empty_as_zero else None

    neg = False
    if s[0] in NEG_MARKS:
        neg, s = True, s[1:]
    if s.startswith("(") and s.endswith(")"):
        neg, s = True, s[1:-1]

    m = _NUM_CORE.match(s)
    if not m:
        return None
    # 숫자 뒤에 붙을 수 있는 것: 단위·% 등 글자. 숫자 다음에 또 숫자가 나오면(예: "1.2.3")
    # 숫자 하나로 보지 않는다.
    rest = s[m.end():]
    if rest[:1].isdigit() or rest[:1] == ".":
        return None
    try:
        v = float(m.group(0).replace(",", ""))
    except ValueError:
        return None
    return -v if neg else v


def decimals_of(text):
    """문서에 쓴 숫자의 소수 자릿수. "12.50" → 2, "1,200" → 0."""
    m = _NUM_CORE.search(str(text or ""))
    if not m or "." not in m.group(0):
        return 0
    return len(m.group(0).split(".", 1)[1])


# ------------------------------------------------------------
# 단위
# ------------------------------------------------------------

# 금액·수량 단위의 배수. 같은 식 안에 단위가 섞여 있을 때(1억원 + 5천만원)
# 같은 기준(원)으로 맞춰 계산하는 데 쓴다. 여기에 없는 단위(명, 개소, 건 …)는 1.
UNIT_FACTORS = {
    "조원": 1e12, "조": 1e12,
    "억원": 1e8, "억": 1e8,
    "천만원": 1e7, "천만": 1e7,
    "백만원": 1e6, "백만": 1e6,
    "십만원": 1e5, "십만": 1e5,
    "만원": 1e4, "만": 1e4,
    "천원": 1e3, "천": 1e3,
    "원": 1.0,
}

# 금액 단위인지(서로 섞여도 환산해서 비교할 수 있는 단위)
MONEY_UNITS = tuple(UNIT_FACTORS.keys())

# 계산식에서 숫자 뒤에 붙을 수 있는 단위(이 목록에 있는 것만 단위로 떼어낸다 —
# "2,000원으로"의 "으로"처럼 뒤의 낱말까지 먹지 않도록).
KNOWN_UNITS = (
    "조원", "억원", "천만원", "백만원", "십만원", "만원", "천원", "원",
    "조", "억", "천만", "백만", "만",
    "개소", "개월", "가구", "세대", "시간", "명", "개", "건", "회", "일", "년",
    "월", "분", "배", "대", "곳", "석", "팀", "kg", "km", "㎡", "t", "m", "%",
)
UNIT_RE = "|".join(sorted((re.escape(u) for u in KNOWN_UNITS), key=len, reverse=True))


def unit_factor(unit):
    return UNIT_FACTORS.get((unit or "").strip(), 1.0)


def is_money(unit):
    return (unit or "").strip() in UNIT_FACTORS


_KOR_AMOUNT = re.compile(
    r"(?:(?P<jo>\d[\d,]*(?:\.\d+)?)\s*조\s*)?"
    r"(?:(?P<eok>\d[\d,]*(?:\.\d+)?)\s*억\s*)?"
    r"(?:(?P<cheonman>\d[\d,]*(?:\.\d+)?)\s*천\s*(?=만))?"
    r"(?:(?P<man>\d[\d,]*(?:\.\d+)?)\s*만\s*)?"
)


def parse_korean_amount(text):
    """"3억 5천만원" "1조 2,000억원" 처럼 여러 단위를 이어 쓴 금액 → 원 단위 숫자.
    이어 쓴 모양이 아니면 None (단일 단위는 parse_number + unit_factor 로 처리)."""
    s = (text or "").replace(" ", "")
    m = _KOR_AMOUNT.match(s)
    if not m or m.end() == 0:
        return None
    parts = [g for g in ("jo", "eok", "cheonman", "man") if m.group(g)]
    if len(parts) < 2:
        return None
    total = 0.0
    for g, f in (("jo", 1e12), ("eok", 1e8), ("cheonman", 1e7), ("man", 1e4)):
        if m.group(g):
            total += float(m.group(g).replace(",", "")) * f
    return total


# ------------------------------------------------------------
# 안전한 계산기 (eval 을 쓰지 않는다)
# ------------------------------------------------------------

_BIN_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def normalize_ops(expr):
    """문서에 쓰는 연산 기호를 파이썬 기호로: × x X → *, ÷ → /, − – → -"""
    return (expr.replace("×", "*").replace("÷", "/")
                .replace("−", "-").replace("–", "-").replace("—", "-")
                .replace("x", "*").replace("X", "*").replace(",", ""))


def safe_eval(expr):
    """숫자와 + - * / ** ( ) 로만 된 식을 계산한다. 그 밖의 것이 있으면 ValueError."""
    tree = ast.parse(normalize_ops(expr), mode="eval")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("거듭제곱이 너무 큽니다")
            return _BIN_OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](ev(node.operand))
        raise ValueError("허용되지 않는 식")

    return ev(tree)


# ------------------------------------------------------------
# 판정
# ------------------------------------------------------------

def judge(computed, written, decimals=0, terms=1):
    """계산한 값(computed)과 문서에 쓴 값(written)을 비교한다.

    decimals: 문서에 쓴 값의 소수 자릿수 → 끝자리 단위 u = 10^-decimals
    terms   : 더한 값의 개수(표 합계). 칸마다 반올림해서 적었으면 합계가
              최대 0.5u × 개수 만큼 어긋날 수 있다.

    반환:
      "ok"    — 같음, 또는 (계산값이 자릿수로 딱 떨어지지 않을 때) 끝자리 한
                단위(u) 안의 차이(반올림·버림·올림)
      "round" — 칸마다 반올림해서 생길 수 있는 범위 안의 차이(약하게 알림)
      "wrong" — 그보다 큰 차이(오류)
    """
    u = 10 ** (-decimals)
    diff = abs(computed - written)
    eps = 1e-9 * max(1.0, abs(computed), abs(written))
    if diff <= eps:
        return "ok"
    # 계산값이 문서에 쓴 자릿수로 딱 떨어지면(1,200 + 800 = 2,000 처럼) 반올림할
    # 일이 없으므로 조금이라도 다르면 틀린 것이다. 딱 떨어지지 않을 때만(1,000 ÷ 3)
    # 끝자리 한 단위 안의 차이(반올림·버림·올림)를 맞다고 본다.
    exact = abs(computed - round(computed, decimals)) <= eps
    if not exact and diff < u + eps:
        return "ok"
    if terms > 2 and diff <= 0.5 * u * terms + eps:
        return "round"
    return "wrong"


def needed_decimals(value, at_least=0, at_most=4):
    """value 를 정확히 보여 주는 데 필요한 소수 자릿수(at_least ~ at_most)."""
    for d in range(at_least, at_most + 1):
        if abs(value - round(value, d)) <= 1e-9 * max(1.0, abs(value)):
            return d
    return at_most


def fmt_number(value, decimals=0):
    """1450.0 → "1,450", 12.345(decimals=1) → "12.3". 음수는 "-" 로."""
    if decimals <= 0:
        return f"{round(value):,}"
    return f"{value:,.{decimals}f}"