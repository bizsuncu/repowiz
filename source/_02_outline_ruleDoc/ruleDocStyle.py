"""
ruleDocStyle.py — '규정 문서 작성' 서식 유형의 값(글꼴·크기·정렬·들여쓰기)을 정한다.

기본값은 국가인권위원회 「규칙·훈령·예규 등 규정문서 작성에 관한 지침」(2014)을 따른다.
    - 글자: 기본 14pt 신명조, 부칙 제목 16pt 고딕 (제명은 번호 없는 문단이라 Ctrl+0 대상이 아님)
    - 줄 간격 230%, 장평 100%, 자간 0%
    - 조문 배치(좌측 기준선에서 띄우는 칸 수 — 첫 줄 / 둘째 줄부터)
        조 0 / 2,  항 2 / 2,  호 2 / 4,  목 4 / 6
        부칙 항 0 / 0 (부칙의 조·호·목은 본문과 같음)
    - 편·장·절·관, 부칙 제목은 가운데 정렬(2018년 개정판)
    지침에 없는 목 아래 단계(1) · 가))는 2칸씩 더 들여 쓴다.

paraStyle.py 가 이 값을 서식 유형 JSON 의 "rule" 항목으로 저장한다.
    {"name": "규정 문서 작성", "kind": "ruleDoc", "rule": {...}, "levels": {...}, "boxes": {...}}
("levels"·"boxes" 는 다른 모듈이 get_setting 으로 읽어도 깨지지 않게 보고서 기본값을 그대로 둔다)

이 파일은 paraStyle 을 import 하지 않는다(paraStyle 이 이 파일을 import 한다).
"""

import copy

RULE_DOC_KIND = "ruleDoc"
BUILTIN_NAME = "규정 문서 작성"

# 서식을 입히는 대상: (key, 화면 표시, 첫머리 예)
ELEMENTS = (
    ("part",      "편·장·절·관",    "제1장 총칙"),
    ("article",   "조",            "제1조(목적)"),
    ("paragraph", "항",            "① ②  (ㅇ1, ㅇ2)"),
    ("item",      "호",            "1.  1의2."),
    ("subitem",   "목",            "가.  나."),
    ("sub1",      "목 아래 1)",     "1)  2)"),
    ("sub2",      "목 아래 가)",    "가)  나)"),
    ("app_title", "부칙 제목",      "부칙"),
    ("app_para",  "부칙 항",        "①  (블록에 '부칙'이 함께 있을 때)"),
)
ELEMENT_KEYS = tuple(k for k, _, _ in ELEMENTS)

ALIGNS = ("양쪽", "왼쪽", "가운데")          # 화면 표시 → ruleDocFormat 에서 한글 값으로 바꾼다
CELL_UNITS = (     # 기본은 띄어쓰기 폭
    ("char",  "한 글자 폭 (글자 크기)"),
    ("space", "띄어쓰기 폭 (글자 크기의 1/2)"),
)
FONT_NAMES = ["신명조", "견고딕", "휴먼명조", "한컴바탕", "맑은 고딕", "HY헤드라인M", "HY견고딕"]
CELL_MAX = 30


def _el(font, size, align="양쪽", first=0, second=0, bold=False):
    return {"font": font, "size": size, "bold": bold, "align": align,
            "first": first, "second": second}


BODY_FONT = "신명조"
TITLE_FONT = "견고딕"

DEFAULT_RULE = {
    "elements": {
        "part":      _el(TITLE_FONT, 14, "가운데"),
        "article":   _el(BODY_FONT, 14, "양쪽", 0, 2),
        "paragraph": _el(BODY_FONT, 14, "양쪽", 2, 2),
        "item":      _el(BODY_FONT, 14, "양쪽", 2, 4),
        "subitem":   _el(BODY_FONT, 14, "양쪽", 4, 6),
        "sub1":      _el(BODY_FONT, 14, "양쪽", 6, 8),
        "sub2":      _el(BODY_FONT, 14, "양쪽", 8, 10),
        "app_title": _el(TITLE_FONT, 16, "가운데"),
        "app_para":  _el(BODY_FONT, 14, "양쪽", 0, 0),
    },
    "line_spacing": 230,          # 줄 간격(%)
    "ratio": 100,                 # 장평(%)
    "spacing": 0,                 # 자간(%)
    "cell_unit": "space",         # 1칸 = 띄어쓰기 폭(space, 기본) / 한 글자 폭(char)
    "bold_article_title": False,  # '제3조(목적)'의 번호·제목 부분만 굵게
}


def default_rule():
    return copy.deepcopy(DEFAULT_RULE)


def _int(v, lo, hi, default):
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def normalize_rule(data):
    """빠진 값은 기본값으로 채우고, 잘못된 값은 고친다."""
    out = default_rule()
    data = data if isinstance(data, dict) else {}
    els = data.get("elements") if isinstance(data.get("elements"), dict) else {}
    for key in ELEMENT_KEYS:
        src = els.get(key) if isinstance(els.get(key), dict) else {}
        dst = out["elements"][key]
        if isinstance(src.get("font"), str) and src["font"].strip():
            dst["font"] = src["font"].strip()
        dst["size"] = _int(src.get("size", dst["size"]), 5, 72, dst["size"])
        if "bold" in src:
            dst["bold"] = bool(src["bold"])
        if src.get("align") in ALIGNS:
            dst["align"] = src["align"]
        dst["first"] = _int(src.get("first", dst["first"]), 0, CELL_MAX, dst["first"])
        dst["second"] = _int(src.get("second", dst["second"]), 0, CELL_MAX, dst["second"])
    out["line_spacing"] = _int(data.get("line_spacing", out["line_spacing"]), 50, 500, out["line_spacing"])
    out["ratio"] = _int(data.get("ratio", out["ratio"]), 50, 200, out["ratio"])
    out["spacing"] = _int(data.get("spacing", out["spacing"]), -50, 50, out["spacing"])
    if data.get("cell_unit") in dict(CELL_UNITS):
        out["cell_unit"] = data["cell_unit"]
    if "bold_article_title" in data:
        out["bold_article_title"] = bool(data["bold_article_title"])
    return out


def cell_pt(rule):
    """1칸의 폭(pt) — 조 본문 글자 크기 기준."""
    size = rule["elements"]["article"]["size"]
    return size if rule.get("cell_unit", "space") == "char" else size / 2.0