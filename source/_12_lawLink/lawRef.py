"""
lawRef.py — 문단 글자에서 커서가 놓인 법령 인용을 찾는다. (한글·네트워크와 무관한 순수 문자열 처리)

찾는 모양
    「근로기준법」 · ｢근로기준법｣ · 『근로기준법』 → 법령만 (법령 보기)
    「근로기준법」 제23조제1항              → 조문
    「근로기준법 시행령」 제3조의2          → 가지 조문
    근로기준법 제23조 / 근로기준법 시행령 제3조   → 낫표 없이 쓴 경우는 '제N조'가 바로 뒤에 있을 때만
                                            ('방법', '불법' 같은 낱말을 법령으로 잘못 보지 않게)
뺀 것: '같은 법 제5조', '법 제3조', '영 제2조'처럼 앞 문장을 봐야 하는 인용
"""

import re

_ART = (r"제\s?(?P<jo>\d+)\s?조(?:\s?의\s?(?P<br>\d+))?"
        r"(?:\s?제\s?(?P<hang>\d+)\s?항)?"
        r"(?:\s?제\s?(?P<ho>\d+)\s?호)?")

# 「법령명」 + (선택) 조문
# 낫표 모양: 「」(전각) · ｢｣(반각, 한글 문서에서 흔함) · 『』
_OPEN, _CLOSE = "「｢『", "」｣』"
_QUOTED = re.compile(
    r"[" + _OPEN + r"](?P<name>[^" + _OPEN + _CLOSE + r"\r\n]{2,80})[" + _CLOSE + r"]\s?(?:" + _ART + r")?")

# 낫표 없는 법령명 + (필수) 조문
_BARE = re.compile(
    r"(?<![가-힣·ㆍ])(?P<name>[가-힣·ㆍ]{1,60}(?:법률|법)(?:\s?(?:시행령|시행규칙))?)\s?" + _ART)

# 낫표 없이 쓰면 법령명이 아닌 것들
_NOT_LAW = {"방법", "불법", "위법", "적법", "합법", "편법", "문법", "용법", "기법", "수법",
            "어법", "화법", "필법", "탈법", "입법", "공법", "사법", "법"}


def _make(m, quoted):
    name = re.sub(r"\s+", " ", m.group("name")).strip()
    jo = m.group("jo")
    ref = {
        "name": name,
        "jo": int(jo) if jo else None,
        "branch": int(m.group("br")) if m.group("br") else 0,
        "hang": int(m.group("hang")) if m.group("hang") else None,
        "ho": int(m.group("ho")) if m.group("ho") else None,
        "span": (m.start(), m.end()),
        "quoted": quoted,
    }
    ref["label"] = ref_label(ref)
    return ref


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


def find_all(text):
    """문단 글자 안의 법령 인용을 모두 찾는다 (앞에서부터)."""
    out = []
    taken = []
    for m in _QUOTED.finditer(text or ""):
        out.append(_make(m, True))
        taken.append((m.start(), m.end()))
    for m in _BARE.finditer(text or ""):
        if any(s <= m.start() < e for s, e in taken):
            continue
        name = m.group("name").split()[0]
        if name in _NOT_LAW or len(name) < 3:
            continue
        out.append(_make(m, False))
    out.sort(key=lambda r: r["span"][0])
    return out


def find_at(text, cur):
    """커서 자리(cur, 글자 수)가 걸쳐 있는 법령 인용 하나. 없으면 None.
    인용 끝 바로 뒤에 커서가 있어도 그 인용으로 본다."""
    if cur is None:
        return None
    for ref in find_all(text):
        s, e = ref["span"]
        if s <= cur <= e:
            return ref
    return None


def jo_code(ref):
    """API의 JO 값: 조 4자리 + 가지번호 2자리  (제23조 → 002300, 제3조의2 → 000302)."""
    if not ref.get("jo"):
        return None
    return f"{ref['jo']:04d}{ref.get('branch') or 0:02d}"


def norm_name(name):
    """법령명 비교용: 띄어쓰기·가운뎃점 차이를 없앤다."""
    return re.sub(r"[\s·ㆍ]", "", name or "")
