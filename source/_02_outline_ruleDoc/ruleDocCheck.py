"""
ruleDocCheck.py — 규정 문서(조·항·호·목)의 번호와 형식을 검사한다. 글자는 고치지 않는다.

검사 항목
    ① 번호 순서   편·장·절·관 / 조(가지번호 '제3조의2' 포함) / 항 ①② / 호 1. / 목 가. / 1) / 가)
                  — 빠진 번호, 겹친 번호, 거꾸로 된 번호
    ② 조 제목     '제3조 목적'처럼 괄호 제목이 없는 조 (삭제된 조는 제외)
    ③ 항 개수     항이 하나뿐인데 ①을 붙임 / 한 조에 항이 5개를 넘음(심사기준: 원칙적으로 5개 이내)
    ④ 단서·후단   한 문단에 '다만,'과 '이 경우'가 함께 있음(심사기준: 항으로 나누기)
    ⑤ 인용 띄어쓰기 '제3조 제1항' → '제3조제1항' (조·항·호·목은 붙여 씀)
    ⑥ 없는 조 인용 본문에서 '제12조'를 인용했는데 이 문서에 제12조가 없음
                  (「○○법」 제3조, 법 제3조, 영 제3조처럼 다른 법령 인용은 건너뜀)

termCheckPopup.check_now 에서 부른다:
    from _02_outline_ruleDoc import ruleDocCheck
    findings = ruleDocCheck.scan(hwp)          # 메인 스레드(한글 COM)

결과 모양은 다른 검사와 같다(kind="rule_doc").
    {"kind", "wrong", "correct", "reason", "context", "occurrence_index", "para", "near_para"}
"""

import re

from .ruleDocFormat import (CIRCLED, GANADA, RE_APPENDIX, RE_ARTICLE, RE_IEUNG_HEAD, RE_ITEM,
                            RE_PARAGRAPH, RE_PART, RE_SUB1, RE_SUB2, RE_SUBITEM, WS, classify_head)

PART_ORDER = ("편", "장", "절", "관")
MAX_PARAGRAPHS = 5

RE_ARTICLE_FULL = re.compile(r"^제\s*\d+\s*조(?:\s*의\s*\d+)?")
RE_ARTICLE_PARA = re.compile(rf"^제\s*\d+\s*조(?:\s*의\s*\d+)?\s*(?:[(（][^)）]*[)）])?\s*([{CIRCLED}])")
RE_ARTICLE_TITLE_OK = re.compile(r"^제\s*\d+\s*조(?:\s*의\s*\d+)?\s*([(（]|삭제)")

CITE_SPACING = (
    re.compile(r"(제\d+조(?:의\d+)?)\s+(제\d+항)"),
    re.compile(r"(제\d+조(?:의\d+)?)\s+(제\d+호)"),
    re.compile(r"(제\d+항)\s+(제\d+호)"),
    re.compile(rf"(제\d+호(?:의\d+)?)\s+([{GANADA}]목)"),
)
RE_CITE_ARTICLE = re.compile(r"제(\d+)조(?:의(\d+))?")
# 인용 바로 앞이 다른 법령이면 건너뛴다: 「○○법」 제3조 / 법 제3조 / 같은 법 제3조 / 시행령 제3조
RE_SELF_PREFIX = re.compile(r"이\s*(?:규정|규칙|지침|훈령|예규|법|영|요령|기준)\s*$")
RE_OTHER_PREFIX = re.compile(r"(?:」|법|령|규칙|규정|지침|훈령|예규|조례)\s*$")


def _num_key(n, branch):
    return (int(n), int(branch or 0))


def _label_num(n, branch, unit):
    return f"제{n}{unit}" + (f"의{branch}" if branch else "")


class _Seq:
    """번호 순서 검사기 — (번호, 가지번호) 가 앞 번호 다음인지."""

    def __init__(self):
        self.prev = None

    def reset(self):
        self.prev = None

    def check(self, key, first=1):
        """문제가 없으면 None, 있으면 (사유, 기대값 문자열 key)를 돌려준다."""
        prev, self.prev = self.prev, key
        n, b = key
        if prev is None:
            if b == 0 and n != first:
                return ("첫 번호가 아닙니다", (first, 0))
            return None
        pn, pb = prev
        next_branch = 2 if pb == 0 else pb + 1      # 가지번호는 '의2'부터 시작한다
        if (n == pn and b == next_branch) or (n == pn + 1 and b == 0):
            return None
        if key <= prev:
            return ("앞 번호와 같거나 앞 번호보다 작습니다", (pn + 1, 0))
        if n == pn and b > next_branch:
            return ("가지번호가 빠졌습니다", (pn, next_branch))
        if n > pn + 1 or (n == pn + 1 and b > 0):
            return ("번호가 빠졌습니다", (pn + 1, 0))
        return None


def _context(p, s, e, width=12):
    a, b = max(0, s - width), min(len(p), e + width)
    return ("…" if a > 0 else "") + p[a:b] + ("…" if b < len(p) else "")


def check_paragraphs(paragraphs):
    """문단 글자 목록을 검사한다(한글 없이도 동작 — 시험용). 반환: findings."""
    findings = []
    counts = {}                    # wrong 글자 → 지금까지 나온 횟수(문서 앞에서부터)

    def occ_before(idx, needle, s):
        before = sum(p.count(needle) for p in paragraphs[:idx])
        return before + paragraphs[idx][:s].count(needle) + 1

    def add(idx, s, e, wrong, correct, reason):
        p = paragraphs[idx]
        findings.append({
            "kind": "rule_doc",
            "wrong": wrong,
            "correct": correct,
            "reason": reason,
            "context": _context(p, s, e),
            "occurrence_index": occ_before(idx, wrong, s),
            "para": None, "near_para": None,
        })

    parts = {u: _Seq() for u in PART_ORDER}
    art, para, item, sub, s1, s2 = _Seq(), _Seq(), _Seq(), _Seq(), _Seq(), _Seq()
    in_appendix = False
    defined = set()                         # 본칙에 있는 조 번호
    article_count = 0
    cur_article = None                      # (문단 번호, 글자) — 항 개수 경고용
    para_count = 0
    para_first = None                       # (idx, s, e, 글자)

    def close_article():
        if cur_article is None:
            return
        if para_count == 1 and para_first:
            idx, s, e, w = para_first
            add(idx, s, e, w, "(번호 빼기)", "항이 하나뿐이면 항 번호(①)를 붙이지 않습니다")
        elif para_count > MAX_PARAGRAPHS:
            idx, text = cur_article
            m = RE_ARTICLE_FULL.match(text)
            add(idx, 0, m.end(), m.group(0), "조 나누기 검토",
                f"한 조의 항이 {para_count}개입니다 — 원칙적으로 5개를 넘지 않게 합니다")

    for idx, raw in enumerate(paragraphs):
        text = (raw or "").rstrip("\r\n")
        lead = len(text) - len(text.lstrip(WS))
        t = text[lead:]
        head = classify_head(t)

        if head == "app_title":
            close_article()
            cur_article, para_count, para_first = None, 0, None
            in_appendix = True
            art.reset(); para.reset(); item.reset(); sub.reset(); s1.reset(); s2.reset()
            continue

        if head == "part":
            m = RE_PART.match(t)
            unit = m.group(2)
            key = _num_key(m.group(1), m.group(3))
            # 상위 단위가 바뀌면 하위 단위 번호는 처음부터
            for u in PART_ORDER[PART_ORDER.index(unit) + 1:]:
                parts[u].reset()
            bad = parts[unit].check(key)
            if bad:
                reason, exp = bad
                w = m.group(0).strip()
                add(idx, lead, lead + m.end(), w, _label_num(exp[0], exp[1], unit),
                    f"{unit} 번호: {reason}")
            continue

        if head == "article":
            close_article()
            m = RE_ARTICLE.match(t)
            key = _num_key(m.group(1), m.group(2))
            if not in_appendix:
                defined.add(key)
                article_count += 1
            cur_article, para_count, para_first = (idx, t), 0, None
            para.reset(); item.reset(); sub.reset(); s1.reset(); s2.reset()
            w = RE_ARTICLE_FULL.match(t).group(0)
            bad = art.check(key)
            if bad:
                reason, exp = bad
                add(idx, lead, lead + len(w), w, _label_num(exp[0], exp[1], "조"),
                    f"조 번호: {reason}" + (" (부칙)" if in_appendix else ""))
            if not RE_ARTICLE_TITLE_OK.match(t):
                add(idx, lead, lead + len(w), w, f"{w}(제목)",
                    "조 번호 다음에 괄호로 제목을 붙입니다")
            mp = RE_ARTICLE_PARA.match(t)            # '제3조(목적) ① …' — 같은 줄의 항
            if mp:
                ch = mp.group(1)
                para_count += 1
                para_first = (idx, lead + mp.start(1), lead + mp.end(1), ch)
                bad = para.check((CIRCLED.index(ch) + 1, 0))
                if bad:
                    add(idx, lead + mp.start(1), lead + mp.end(1), ch,
                        CIRCLED[bad[1][0] - 1] if bad[1][0] <= len(CIRCLED) else "?", f"항 번호: {bad[0]}")
        elif head == "paragraph":
            m = RE_PARAGRAPH.match(t)
            if m:
                ch, n = m.group(1), CIRCLED.index(m.group(1)) + 1
            else:                                    # 아직 바꾸지 않은 'ㅇ1'
                m = RE_IEUNG_HEAD.match(t)
                ch, n = m.group(0), int(m.group(1))
            para_count += 1
            if para_first is None:
                para_first = (idx, lead, lead + len(ch), ch)
            item.reset(); sub.reset(); s1.reset(); s2.reset()
            bad = para.check((n, 0))
            if bad:
                exp = bad[1][0]
                add(idx, lead, lead + len(ch), ch, CIRCLED[exp - 1] if exp <= len(CIRCLED) else "?",
                    f"항 번호: {bad[0]}")
        elif head == "item":
            m = RE_ITEM.match(t)
            sub.reset(); s1.reset(); s2.reset()
            bad = item.check(_num_key(m.group(1), m.group(2)))
            if bad:
                n, b = bad[1]
                add(idx, lead, lead + m.end(), m.group(0), f"{n}" + (f"의{b}" if b else "") + ".",
                    f"호 번호: {bad[0]}")
        elif head == "subitem":
            m = RE_SUBITEM.match(t)
            s1.reset(); s2.reset()
            bad = sub.check((GANADA.index(m.group(1)) + 1, int(m.group(2) or 0)))
            if bad:
                n, b = bad[1]
                exp = GANADA[n - 1] if n <= len(GANADA) else "?"
                add(idx, lead, lead + m.end(), m.group(0), exp + (f"의{b}" if b else "") + ".",
                    f"목 번호: {bad[0]}")
        elif head == "sub1":
            m = RE_SUB1.match(t)
            s2.reset()
            bad = s1.check((int(m.group(1)), 0))
            if bad:
                add(idx, lead, lead + m.end(), m.group(0), f"{bad[1][0]})", f"목 아래 번호: {bad[0]}")
        elif head == "sub2":
            m = RE_SUB2.match(t)
            bad = s2.check((GANADA.index(m.group(1)) + 1, 0))
            if bad:
                n = bad[1][0]
                add(idx, lead, lead + m.end(), m.group(0), (GANADA[n - 1] if n <= len(GANADA) else "?") + ")",
                    f"목 아래 번호: {bad[0]}")

        # ── 단서와 후단을 함께 씀 ──
        if "다만," in text and "이 경우" in text:
            s = text.index("다만,")
            add(idx, s, s + 3, "다만,", "항으로 나누기 검토",
                "한 문단에 단서('다만,')와 후단('이 경우')이 함께 있습니다")

        # ── 인용 띄어쓰기 ──
        for rx in CITE_SPACING:
            for m in rx.finditer(text):
                add(idx, m.start(), m.end(), m.group(0), m.group(1) + m.group(2),
                    "조·항·호·목은 붙여 씁니다")

    close_article()

    # ── 없는 조 인용(본칙에 조가 3개 이상 있을 때만) ──
    if article_count >= 3:
        for idx, raw in enumerate(paragraphs):
            text = (raw or "").rstrip("\r\n")
            body_start = len(text) - len(text.lstrip(WS))
            for m in RE_CITE_ARTICLE.finditer(text):
                if m.start() == body_start:          # 문단 첫머리의 '제3조(…)'는 조 자체
                    continue
                prefix = text[max(0, m.start() - 12):m.start()]
                if not RE_SELF_PREFIX.search(prefix) and RE_OTHER_PREFIX.search(prefix):
                    continue                          # 다른 법령 인용
                key = _num_key(m.group(1), m.group(2))
                if key not in defined:
                    add(idx, m.start(), m.end(), m.group(0), "인용 확인",
                        f"이 문서에 {m.group(0)}가 없습니다(다른 법령 인용이면 법령 이름을 앞에 적어 주세요)")

    return findings


def scan(hwp):
    """열린 문서 전체를 검사한다(메인 스레드). 조문이 하나도 없으면 빈 목록."""
    from _08_textCheck.typoScanner import get_paragraphs
    paragraphs = get_paragraphs(hwp) or []
    if not any(classify_head(p) in ("article", "part") for p in paragraphs):
        print("ℹ️ 규정 문서 검사: 조문(제○조)이 없어 건너뜁니다.")
        return []
    return check_paragraphs(paragraphs)


if __name__ == "__main__":
    sample = [
        "○○ 규정",
        "제1장 총칙",
        "제1조(목적) 이 규정은 ○○에 관하여 필요한 사항을 정함을 목적으로 한다.",
        "제2조 정의",
        "① 이 규정에서 사용하는 용어의 뜻은 다음과 같다.",
        "1. \"○○\"란 …",
        "3. \"△△\"란 …",
        "가. …",
        "다. …",
        "제4조(책무) 이 규정 제9조에 따라 … 「행정기본법」 제30조에 따른다. 다만, … 이 경우 …",
        "제3조(적용) 제2조 제1항에 따른 …",
        "제3조의2(특례) ① …",
        "③ …",
        "제2장 운영",
        "제3장 보칙",
        "제1절 통칙",
        "제5조(위임) …",
        "부칙",
        "제1조(시행일) 이 규정은 발령한 날부터 시행한다.",
    ]
    for f in check_paragraphs(sample):
        print(f"{f['wrong']!r:14} → {f['correct']!r:16} {f['reason']}  [{f['occurrence_index']}번째]")
