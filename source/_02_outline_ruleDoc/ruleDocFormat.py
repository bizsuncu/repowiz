"""
ruleDocFormat.py — '규정 문서 작성' 유형을 쓸 때 Ctrl+0 으로 조문 서식을 입힌다.

사용자는 조문 작성 규칙 그대로 문단 첫머리를 쓴다. 이 파일은 글자는 바꾸지 않고
(아래 두 가지만 예외) 첫머리 모양을 보고 단계를 판단해 글자·문단 모양만 입힌다.
    예외 ① 'ㅇ1', 'ㅇ2' … 'ㅇ20' → ①, ② … ⑳   (문단 첫머리, 또는 '제3조(목적) ㅇ1 …')
    예외 ② 문단 앞의 공백·탭은 지운다(위치는 문단 여백으로 맞추므로)

첫머리 → 단계
    제1편 / 제1장 / 제1절 / 제1관 …   → part      (가운데)
    제3조, 제3조의2                    → article   (조)
    ① ~ ⑳                              → paragraph (항) — 부칙 안이면 app_para
    1.  1의2.                          → item      (호)
    가.  나.                            → subitem   (목)
    1)  2)                             → sub1
    가)  나)                            → sub2
    부칙, 부칙 <제5호, 2026. 1. 1.>      → app_title (가운데)
    번호 없는 문단 → 손대지 않는다.

Ctrl+0 은 처리하는 문단(블록) 자체만 읽는다 — 앞 문단은 읽지 않는다.
블록 안에 '부칙'이 함께 잡혀 있으면, 그 뒤의 ①·② 는 부칙 항(app_para)으로 처리한다.

runByCtrl_0.py 사용 예:
    from _02_outline_ruleDoc.ruleDocFormat import is_rule_doc_active, RuleDocContext, format_rule_para
    if is_rule_doc_active():
        ctx = RuleDocContext()                      # 블록 하나 처리하는 동안만 쓴다
        format_rule_para(hwp, list_id, para, line, ctx)

한글 COM 호출이므로 메인 스레드에서 부른다. 문서는 저장하지 않으며 Ctrl+Z 로 되돌릴 수 있다.
"""

import re

from . import ruleDocStyle as rds

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
GANADA = "가나다라마바사아자차카타파하"
WS = " \t　"

RE_PART = re.compile(r"^제\s*(\d+)\s*(편|장|절|관)(?:의\s*(\d+))?(?=\s|$)")
RE_ARTICLE = re.compile(r"^제\s*(\d+)\s*조(?:\s*의\s*(\d+))?(?=[\s(（]|$)")
RE_PARAGRAPH = re.compile(rf"^([{CIRCLED}])")
RE_ITEM = re.compile(r"^(\d+)(?:의(\d+))?\.(?=\s|$)")
RE_SUBITEM = re.compile(rf"^([{GANADA}])(?:의(\d+))?\.(?=\s|$)")
RE_SUB1 = re.compile(r"^(\d+)\)(?=\s|$)")
RE_SUB2 = re.compile(rf"^([{GANADA}])\)(?=\s|$)")
RE_APPENDIX = re.compile(r"^부\s*칙(?:\s*[<〈(（].*)?\s*$")

# 'ㅇ1' → ① (문단 첫머리, 또는 조 제목 바로 뒤)
RE_IEUNG_HEAD = re.compile(r"^ㅇ\s*(\d{1,2})(?=\s|$)")
RE_IEUNG_AFTER_ARTICLE = re.compile(
    r"^(제\s*\d+\s*조(?:\s*의\s*\d+)?\s*(?:[(（][^)）]*[)）])?\s*)ㅇ\s*(\d{1,2})(?=\s|$)")

ALIGN_HWP = {"양쪽": "Justify", "왼쪽": "Left", "가운데": "Center"}

# 조 제목: '제3조(목적)' 까지
RE_ARTICLE_TITLE = re.compile(r"^제\s*\d+\s*조(?:\s*의\s*\d+)?\s*(?:[(（][^)）]*[)）])?")


# ============================================================
# 지금 '규정 문서 작성' 유형을 쓰는지
# ============================================================

def is_rule_doc_active():
    try:
        import paraStyle
        return paraStyle.is_rule_doc(paraStyle.get_active_style())
    except Exception as e:
        print(f"⚠️ 서식 유형을 읽지 못했습니다: {e}")
        return False


def get_active_rule():
    import paraStyle
    style = paraStyle.get_active_style()
    return rds.normalize_rule(style.get("rule"))


# ============================================================
# 첫머리 판단 (한글 없이도 쓰는 순수 함수 — ruleDocCheck 도 쓴다)
# ============================================================

def classify_head(text):
    """문단 첫머리 모양만 보고 단계 key 를 돌려준다(제명·부칙 본문 판단은 하지 않음).
    해당 없으면 None."""
    t = (text or "").lstrip(WS)
    if not t:
        return None
    if RE_APPENDIX.match(t):
        return "app_title"
    if RE_PART.match(t):
        return "part"
    if RE_ARTICLE.match(t):
        return "article"
    if RE_PARAGRAPH.match(t) or RE_IEUNG_HEAD.match(t):
        return "paragraph"
    if RE_ITEM.match(t):
        return "item"
    if RE_SUBITEM.match(t):
        return "subitem"
    if RE_SUB1.match(t):
        return "sub1"
    if RE_SUB2.match(t):
        return "sub2"
    return None


class RuleDocContext:
    """블록 하나를 처리하는 동안 '부칙' 제목을 지났는지 기억한다(앞 문단은 읽지 않음)."""

    def __init__(self):
        self.in_appendix = False                  # 블록 안에서 '부칙' 제목을 지났는지

    def decide(self, text):
        """이 문단에 입힐 서식 key(번호 없는 문단이면 None)를 정한다."""
        head = classify_head(text)
        if head == "app_title":
            self.in_appendix = True
            return head
        if head == "paragraph" and self.in_appendix:
            return "app_para"
        return head


# ============================================================
# 한글 조작
# ============================================================

def _units(s):
    """파이썬 글자 수 → 한글 커서 위치 단위(BMP 밖 글자는 2)."""
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in s)


def _read_para(hwp, list_id, para):
    if not hwp.set_pos(list_id, para, 0):
        return None
    hwp.MoveSelParaEnd()
    line = hwp.get_selected_text() or ""
    hwp.Cancel()
    if line.startswith("\r\n"):          # 표·그림 등
        return None
    return line.rstrip("\r\n")


def _replace(hwp, list_id, para, start, length, new_text):
    """문단의 start(한글 위치)부터 length 칸을 new_text 로 바꾼다."""
    hwp.set_pos(list_id, para, start)
    for _ in range(length):
        hwp.MoveSelNextChar()
    if length:
        hwp.Delete()
    if new_text:
        hwp.insert_text(new_text)


def _fix_text(hwp, list_id, para, line):
    """앞 공백 지우기 + ㅇN → 동그라미 숫자. 바뀐 문단 글자를 돌려준다."""
    lead = len(line) - len(line.lstrip(WS))
    if lead:
        _replace(hwp, list_id, para, 0, _units(line[:lead]), "")
        line = line[lead:]

    m = RE_IEUNG_HEAD.match(line)
    if m and 1 <= int(m.group(1)) <= len(CIRCLED):
        new = CIRCLED[int(m.group(1)) - 1]
        _replace(hwp, list_id, para, 0, _units(m.group(0)), new)
        line = new + line[m.end():]
    else:
        m = RE_IEUNG_AFTER_ARTICLE.match(line)
        if m and 1 <= int(m.group(2)) <= len(CIRCLED):
            new = CIRCLED[int(m.group(2)) - 1]
            start = len(m.group(1))
            _replace(hwp, list_id, para, _units(line[:start]), _units(line[start:m.end()]), new)
            line = line[:start] + new + line[m.end():]
    return line


def _apply(hwp, list_id, para, line, key, rule):
    el = rule["elements"][key]
    cell = rds.cell_pt(rule)

    # 글자 모양 — 문단 전체
    hwp.set_pos(list_id, para, 0)
    hwp.MoveSelParaEnd()
    hwp.set_font(FaceName=el["font"], Height=el["size"], Bold=bool(el["bold"]),
                 Ratio=rule["ratio"], Spacing=rule["spacing"])
    hwp.Cancel()

    # 조 번호·제목만 굵게(선택)
    if key == "article" and rule.get("bold_article_title") and not el["bold"]:
        m = RE_ARTICLE_TITLE.match(line)
        if m and m.end() > 0:
            hwp.set_pos(list_id, para, 0)
            for _ in range(_units(m.group(0))):
                hwp.MoveSelNextChar()
            hwp.set_font(Bold=True)
            hwp.Cancel()

    # 문단 모양 — 첫 줄 위치·둘째 줄 위치(칸) → 왼쪽 여백·들여쓰기/내어쓰기(pt)
    if el["align"] == "가운데":
        left, indent = 0, 0
    else:
        first, second = el["first"] * cell, el["second"] * cell
        if second >= first:                 # 내어쓰기: 첫 줄은 왼쪽 여백, 둘째 줄부터 더 들어감
            left, indent = first, -(second - first)
        else:                               # 들여쓰기: 첫 줄이 더 들어감
            left, indent = second, first - second
    hwp.set_pos(list_id, para, 0)
    hwp.set_para(AlignType=ALIGN_HWP.get(el["align"], "Justify"),
                 LineSpacing=rule["line_spacing"],
                 LeftMargin=left, RightMargin=0, Indentation=indent,
                 PrevSpacing=0, NextSpacing=0)
    hwp.set_pos(list_id, para, 0)
    hwp.MoveParaEnd()


def format_rule_para(hwp, list_id, para, line, ctx, rule=None):
    """문단 하나에 규정 문서 서식을 입힌다. 처리하면 True."""
    line = (line or "").rstrip("\r\n")
    if not line.strip(WS):
        return False
    try:
        rule = rule or get_active_rule()
        line = _fix_text(hwp, list_id, para, line)
        key = ctx.decide(line)
        if key is None:
            print(f"   (규정 서식) 번호 없는 문단이라 건너뜀: {line[:20]!r}")
            return False
        _apply(hwp, list_id, para, line, key, rule)
        return True
    except Exception as e:
        print(f"⚠️ 규정 문서 서식 적용 실패(문단 {para}): {e}")
        try:
            hwp.Cancel()
        except Exception:
            pass
        return False