"""
lawRef.py — 문단 글자에서 커서가 놓인 법령·행정규칙 인용을 찾는다. (한글·네트워크와 무관한 순수 문자열 처리)

커서가 법령명 위에 있든, 조문 번호(제50조·제1항·제3호) 위에 있든 같은 문단의 '커서 앞'에서
법령명을 찾아 붙인다.

    「소프트웨어 진흥법」 제50조, 같은 법 제47조제1항제2호, 제3호에 따른
      · '제50조'      → 소프트웨어 진흥법 제50조
      · '제47조…제2호' → 소프트웨어 진흥법 제47조제1항제2호   ('같은 법' = 바로 앞에 나온 법)
      · '제3호'       → 소프트웨어 진흥법 제47조제1항제3호   (앞 인용의 조·항을 이어받음)

법령명으로 알아보는 것 — 묶여 있는 이름만
    · 꺽쇠(낫표) 「…」 ｢…｣ 『…』 안의 이름 (무엇이든)
    · 홑따옴표 '…' ‘…’, 꺾은 괄호 <…> 〈…〉 《…》 안의 이름
        — 법·법률·령·규칙·규정·지침·고시 등으로 끝날 때만 (<참고> 같은 것을 법령으로 보지 않게)
    · 같은 법 / 같은 법 시행령 / 같은 법 시행규칙 / 같은 영 / 같은 규칙 / 같은 규정 …
      (앞에 묶인 법령명이 있을 때)
    묶지 않은 이름(근로기준법 제23조)은 찾지 않는다 → find_hint_at() 이 True 를 돌려주어
    메뉴에 '법규정명을 꺽쇠로 묶어야 검색 가능' 안내만 보이게 한다.

이어받는 규칙 (법령 문장 작성 관례)
    법령명 뒤에 쉼표·및·또는·부터·까지·와/과 등으로만 이어진 조문은 그 법령의 것으로 본다.
    중간에 다른 말이 끼어든 뒤 법령명 없이 나온 '제5조'는 그 문서 자신(이 법)의 조문일 수 있으므로
    찾지 않는다. ('같은 법 제5조'처럼 쓰면 찾는다)
    '이 법 제3조' · '이 규정 제2조'처럼 문서 자신을 가리키는 인용도 찾지 않는다.
"""

import re

# ── 법령명 ─────────────────────────────────
_OPEN, _CLOSE = "「｢『", "」｣』"
_LAW_END = r"(?:법률|법)(?:\s?(?:시행령|시행규칙))?"
_ADM_END = r"(?:규정|규칙|세칙|지침|훈령|예규|고시|요령|준칙|기준)"
_ANY_END = r"(?:" + _LAW_END + "|령|" + _ADM_END + ")"

_Q_BRACKET = re.compile(r"[" + _OPEN + r"](?P<name>[^" + _OPEN + _CLOSE + r"\r\n]{2,80})[" + _CLOSE + r"]")
_Q_QUOTE = re.compile(r"['‘](?P<name>[^'‘’\r\n]{2,80}?" + _ANY_END + r")['’]")
_Q_ANGLE = re.compile(r"[<〈《](?P<name>[^<>〈〉《》\r\n]{2,80}?" + _ANY_END + r")[>〉》]")
_BARE = re.compile(
    r"(?<![가-힣·ㆍ])(?P<name>[가-힣·ㆍ]{1,60}(?:" + _LAW_END + "|" + _ADM_END + r"))(?=\s?제\s?\d+\s?조)")
_SAME = re.compile(r"같은\s?(?P<what>법률|법|영|규칙|규정|세칙|지침|훈령|예규|고시|요령|준칙|기준)"
                   r"(?P<sub>\s?시행령|\s?시행규칙)?")
_SELF = re.compile(r"(?<![가-힣])(?:이|본)\s?(?:법률|법|영|규칙|규정|세칙|지침|훈령|예규|고시|요령|준칙|기준)"
                   r"(?=\s?제\s?\d)")

# 낫표 없이 쓰면 법령명이 아닌 것들
_NOT_LAW = {"방법", "불법", "위법", "적법", "합법", "편법", "문법", "용법", "기법", "수법",
            "어법", "화법", "필법", "탈법", "입법", "공법", "사법", "기준", "규정", "규칙", "지침"}

# 이 끝말이면 행정규칙부터 찾는다 (규정·규칙은 대통령령·부령일 때도 많아 법령부터)
_ADM_FIRST = ("세칙", "지침", "훈령", "예규", "고시", "요령", "준칙", "기준", "매뉴얼", "가이드라인")

# ── 조문 번호 ───────────────────────────────
_N = r"\s?(\d+)\s?"
_ART = re.compile(
    r"제" + _N + r"조(?:\s?의\s?(?P<br>\d+))?"           # 제47조(의2)
    r"(?:\s?제\s?(?P<hang>\d+)\s?항)?"                  #   제1항
    r"(?:\s?제\s?(?P<ho>\d+)\s?호)?"                    #   제2호
    r"|제\s?(?P<hang2>\d+)\s?항(?:\s?제\s?(?P<ho2>\d+)\s?호)?"   # 제2항(제3호)  — 앞 조를 이어받음
    r"|제\s?(?P<ho3>\d+)\s?호"                          # 제3호         — 앞 조·항을 이어받음
)

# 앞 인용과 '이어져 있다'고 보는 사이 글자
_LINK = re.compile(r"^[\s,，·ㆍ]*(?:및|또는|그리고|와|과|이나|나|부터|까지|에서)?[\s,，·ㆍ]*"
                   r"(?:및|또는|부터|까지)?[\s,，·ㆍ]*$")
_PAREN = re.compile(r"\([^()]*\)|（[^（）]*）")


def _linked(gap):
    """두 인용 사이 글자가 쉼표·및·부터 등뿐이면 True. 괄호 안 설명((이하 "법"이라 한다) 등)은 무시."""
    return bool(_LINK.match(_PAREN.sub("", gap)))


def _clean(name):
    return re.sub(r"\s+", " ", name).strip()


def _base(name):
    """'근로기준법 시행령' → '근로기준법'."""
    return re.sub(r"\s?(?:시행령|시행규칙)$", "", name or "")


def _tokens(text):
    """문단을 [(시작, 끝, 종류, 값)] 로 나눈다. 종류: law · same · self · art"""
    toks = []

    def add(m, kind, val):
        s, e = m.span()
        if any(not (e <= a or s >= b) for a, b, *_ in toks):   # 이미 잡힌 자리와 겹치면 버림
            return
        toks.append((s, e, kind, val))

    for m in _Q_BRACKET.finditer(text):
        add(m, "law", _clean(m.group("name")))
    for m in _Q_QUOTE.finditer(text):
        add(m, "law", _clean(m.group("name")))
    for m in _Q_ANGLE.finditer(text):
        add(m, "law", _clean(m.group("name")))
    for m in _SAME.finditer(text):
        add(m, "same", (m.group("what"), (m.group("sub") or "").strip()))
    for m in _SELF.finditer(text):
        add(m, "self", None)
    for m in _BARE.finditer(text):                 # 묶지 않은 법령명: 자리만 차지하고 법령으로는 안 씀
        name = _clean(m.group("name"))
        if name.split()[0] in _NOT_LAW or len(name) < 3:
            continue
        add(m, "bare", name)
    for m in _ART.finditer(text):
        g = m.groupdict()
        if m.group(1):
            val = ("jo", int(m.group(1)), int(g["br"] or 0),
                   int(g["hang"]) if g["hang"] else None, int(g["ho"]) if g["ho"] else None)
        elif g["hang2"]:
            val = ("hang", None, 0, int(g["hang2"]), int(g["ho2"]) if g["ho2"] else None)
        else:
            val = ("ho", None, 0, None, int(g["ho3"]))
        add(m, "art", val)
    toks.sort(key=lambda t: t[0])
    return toks


def _make(name, jo, br, hang, ho, span, quoted=True):
    ref = {"name": name, "jo": jo, "branch": br or 0, "hang": hang, "ho": ho,
           "span": span, "quoted": quoted}
    ref["label"] = ref_label(ref)
    ref["hint"] = "admrul" if name.replace(" ", "").endswith(_ADM_FIRST) else "law"
    return ref


def find_all(text):
    """문단 안의 인용을 모두 풀어서 돌려준다 (앞에서부터).
    법령명 자리에는 법령만(조 없음), 조문 번호 자리에는 법령명이 붙은 조문."""
    return _resolve(text)[0]


def _resolve(text):
    """(찾은 인용 목록, 못 찾은 조문 자리 목록[(시작, 끝, 까닭)]).
    까닭: 'nolaw' = 그 앞에 묶인 법령명이 하나도 없음 (→ 꺽쇠 안내)
          'self'  = 이 법·이 규정 등 문서 자신, 또는 앞 법령과 이어지지 않은 조문 (→ 안내 없음)"""
    text = text or ""
    out = []
    missed = []
    seen_law = False    # 이 문단에서 묶인 법령명을 한 번이라도 봤는지
    self_ref = False    # 바로 앞이 '이 법'·'이 규정' 인지
    law = None          # 지금 이어지고 있는 법령명 (None = 모름/문서 자신)
    jo = br = hang = None
    last_end = 0
    last_name = None    # '같은 법'이 가리킬 바로 앞 법령명

    for s, e, kind, val in _tokens(text):
        linked = _linked(text[last_end:s])
        if kind == "law":
            seen_law = True
            self_ref = False
            law = last_name = val
            jo = br = hang = None
            out.append(_make(val, None, 0, None, None, (s, e)))
        elif kind == "same":
            what, sub = val
            if last_name is None:
                law = None
            elif what in ("법", "법률"):
                law = _base(last_name) + (" " + sub if sub else "")
            elif what == "영":
                law = _base(last_name) + " 시행령"
            elif what == "규칙" and re.search(r"(?:법률|법)(?:\s?시행령)?$", last_name):
                law = _base(last_name) + " 시행규칙"
            else:
                law = last_name
            jo = br = hang = None
            self_ref = False
            if law:
                out.append(_make(law, None, 0, None, None, (s, e)))
        elif kind in ("self", "bare"):
            law = None                  # 문서 자신 / 묶지 않은 법령명 → 이어지는 조문은 찾지 않는다
            jo = br = hang = None
            self_ref = (kind == "self")
        else:  # art
            level, a_jo, a_br, a_hang, a_ho = val
            if not linked:
                law = None              # 이어지지 않은 조문 → 문서 자신의 조문일 수 있음
            if level == "jo":
                jo, br, hang = a_jo, a_br, a_hang
                ho = a_ho
            elif level == "hang":
                if jo is None:
                    law = None
                hang, ho = a_hang, a_ho
            else:
                if jo is None:
                    law = None
                ho = a_ho
            if law:
                out.append(_make(law, jo, br, hang, ho, (s, e)))
            else:
                if not linked:
                    self_ref = False
                missed.append((s, e, "self" if (self_ref or seen_law) else "nolaw"))
        last_end = e
    return out, missed


def find_at(text, cur):
    """커서 자리(cur, 글자 수)가 걸쳐 있는 인용 하나. 없으면 None.
    · 법규정 명칭(「근로기준법」, 같은 법 …) 위 → 법규정 자체 (조 없음 → 법령 전체 보기)
    · 조문 번호(제23조·제1항·제3호) 위        → 그 조문"""
    if cur is None:
        return None
    for ref in find_all(text):
        s, e = ref["span"]
        if s <= cur <= e:
            return ref
    return None


def find_hint_at(text, cur):
    """커서가 조문 번호(제N조·제N항·제N호)나 묶지 않은 법령명 위에 있는데 find_at 으로 못 찾는 경우 True.
    → 메뉴에 '법규정명을 꺽쇠로 묶어야 검색 가능' 안내를 띄우는 데 쓴다."""
    if cur is None or find_at(text, cur) is not None:
        return False
    _, missed = _resolve(text)
    if any(s <= cur <= e and why == "nolaw" for s, e, why in missed):
        return True
    return any(kind == "bare" and s <= cur <= e for s, e, kind, _ in _tokens(text or ""))


def parse_query(query):
    """조문 창 제목에 직접 입력한 글자 → ref. 묶지 않고 써도 된다.
        '근로기준법 제23조제1항'   → 근로기준법 제23조제1항
        '「개인정보 보호법」 제15조' → 개인정보 보호법 제15조
        '공공데이터 관리지침'        → 공공데이터 관리지침 (전체)
    알아볼 수 없으면 None."""
    q = re.sub(r"\s+", " ", (query or "").strip())
    if not q:
        return None
    m = re.search(r"제\s?\d+\s?조", q)
    name_part = q[:m.start()] if m else q
    name = re.sub("[" + _OPEN + _CLOSE + r"'‘’<>〈〉《》\"“”]", "", name_part).strip(" ,·")
    if len(name) < 2:
        return None
    jo = br = hang = ho = None
    if m:
        a = _ART.match(q, m.start())
        if a and a.group(1):
            jo, br = int(a.group(1)), int(a.group("br") or 0)
            hang = int(a.group("hang")) if a.group("hang") else None
            ho = int(a.group("ho")) if a.group("ho") else None
    return _make(name, jo, br or 0, hang, ho, (0, len(q)))


def ref_label(ref):
    """'근로기준법 제23조제1항' 같은 사람이 읽는 표기."""
    s = ref["name"]
    if ref.get("jo"):
        s += f" 제{ref['jo']}조"
        if ref.get("branch"):
            s += f"의{ref['branch']}"
        if ref.get("hang"):
            s += f"제{ref['hang']}항"
        if ref.get("ho"):
            s += f"제{ref['ho']}호"
    return s


def jo_code(ref):
    """API의 JO 값: 조 4자리 + 가지번호 2자리  (제23조 → 002300, 제3조의2 → 000302)."""
    if not ref.get("jo"):
        return None
    return f"{ref['jo']:04d}{ref.get('branch') or 0:02d}"


def norm_name(name):
    """법령명 비교용: 띄어쓰기·가운뎃점 차이를 없앤다."""
    return re.sub(r"[\s·ㆍ]", "", name or "")