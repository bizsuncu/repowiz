"""
menuCommands.py — Ctrl+Alt 메뉴에 들어가는 RepoWiz 명령들(기존 기능을 그 자리에서 부른다).

구역별 명령
    어절  특수기호 바꾸기      커서 바로 앞이 '화살표', '->', '당구장', 'ㅇ1' 같은 기호 키워드일 때
    줄    단어 쪼개짐 정리      커서 줄의 처음(또는 끝)에서 어절이 둘로 잘려 있을 때
    문단  Ctrl+0 실행          문단이 키워드('제목박스 …', '_1 …', '표1 3*4', '#키워드' …)이거나
                               이미 ㅁ·ㅇ·-·*·1. 기호 문단일 때(서식 다시 맞추기).
                               '규정 문서 작성' 유형이면 제○조·①·1.·가. 문단(조문 서식)
          ㅁ·ㅇ·- 문단으로      기호 없이 글만 있는 문단 → 앞에 기호를 넣고 서식까지
          괄호 안 글자 작게     기호 문단(* 문단 제외)에서 커서가 괄호 안에 있을 때
                               (표 칸 안에서는 기호가 없어도 된다 — * 문단만 제외)
                               → 괄호를 포함한 그 안 글자를 문단 글자 크기 -2pt 로
    표    표 서식·표 정리       커서가 표 칸 안에 있을 때
    빈 줄 박스 고르기·표 넣기·내 템플릿   (기본용지는 basicPaperCmd.py)

명령 모양은 blockMenu.py 맨 위 설명을 따른다. check 가 돌려주는 계획에 "choices" 가 있으면
메뉴에서 하위 메뉴로 보이고, 고른 항목의 계획(subplan)으로 run 이 불린다.
"""

import re

WS = " \t　 "


def _caret(hwp, ctx):
    """처음 커서 자리로(블록 없이) 돌아간다."""
    hwp.Cancel()
    hwp.set_pos(*ctx["caret"])


def _rule_doc_active():
    try:
        from _02_outline_ruleDoc.ruleDocFormat import is_rule_doc_active
        return is_rule_doc_active()
    except Exception:
        return False


# ============================================================
# 문단 — Ctrl+0 키워드 알아보기
# ============================================================

def _keyword_label(line):
    """문단이 Ctrl+0 키워드면 메뉴 글자, 아니면 None. (runByCtrl_0.py 와 같은 규칙)"""
    import runByCtrl_0 as r0
    checks = [
        (r0.NUMBER_BOX_PICKER_RE, lambda m: "번호박스 고르기 창 열기"),
        (r0.BOX_PICKER_RE, lambda m: "글박스 고르기 창 열기"),
        (r0.TITLE_BOX_PICKER_RE, lambda m: "제목박스 고르기 창 열기"),
        (r0.TABLE_CLEAN_RE, lambda m: "표 정리 창 열기"),
        (r0.TABLE_PICKER_RE, lambda m: "표 고르기 창 열기"),
        (r0.NUM_BOX_UNDERBAR, lambda m: "번호박스(_) 만들기"),
        (r0.NUM_BOX_MIEUM_UNDERBAR, lambda m: "번호박스(ㅁ_) 만들기"),
        (r0.NUM_BOX_EQUAL, lambda m: "번호박스(=) 만들기"),
        (r0.NUM_BOX_MIEUM_EQUAL, lambda m: "번호박스(ㅁ=) 만들기"),
        (r0.BASIC_TITLE_BOX, lambda m: "제목박스 만들기"),
        (r0.BASIC_PAPER_RE, lambda m: "기본용지 적용"),
        (r0.TABLE_RE, lambda m: f"새 표 만들기 ({m.group(3)}×{m.group(4)})"),
        (r0.TABLE_COPY_RE, lambda m: f"내 표 넣기 (표{m.group(1)})"),
        (r0.NUM_BOX_RE_, lambda m: f"번호박스{m.group(1)} 넣기"),
        (r0.TITLE_BOX_RE_, lambda m: f"제목박스{m.group(1)} 넣기"),
        (r0.BOX_RE, lambda m: f"글박스{m.group(1)} 넣기"),
        (r0.USER_TEMPLATE_RE, lambda m: f"템플릿 #{m.group(1)} 넣기"),
    ]
    for rx, label in checks:
        m = rx.match(line)
        if m:
            return label(m)
    m = r0.TABLE_STYLE_RE.search(line)
    if m:
        return f"표스타일{m.group(1)} 적용"
    return None


def _marker_label(line):
    """이미 기호 문단(보고서) 또는 조문(규정 문서)이면 메뉴 글자, 아니면 None."""
    if _rule_doc_active():
        from _02_outline_ruleDoc.ruleDocFormat import classify_head
        return "조문 서식 맞추기" if classify_head(line) else None
    from _02_outline.outlineNumber import classify
    return "문단 서식 다시 맞추기" if classify(line) else None


def check_para_ctrl0(ctx):
    if ctx["has_block"] or ctx.get("caret") is None:
        return False, "블록 없이 문단에 커서를 두고 해 주세요."
    line = ctx.get("line", "")
    if not line.strip(WS):
        return False, "빈 문단입니다."
    label = _keyword_label(line) or _marker_label(line)
    if not label:
        return False, "Ctrl+0 으로 처리할 문단이 아닙니다."
    return True, {"label": label}


def run_para_ctrl0(hwp, ctx, plan):
    from runByCtrl_0 import run_keyword_by_0
    _caret(hwp, ctx)
    run_keyword_by_0(hwp)                 # 커서 문단 하나를 Ctrl+0 과 똑같이 처리
    return True


PARA_CTRL0 = {
    "id": "para_ctrl0", "scope": "para",
    "label": lambda ctx, plan: f"{plan['label']}   (Ctrl+0)",
    "check": check_para_ctrl0, "run": run_para_ctrl0,
}


# ============================================================
# 문단 — ㅁ·ㅇ·-·* 문단으로 바꾸기
# ============================================================

MARK_CHOICES = (
    ("ㅁ", "ㅁ 문단으로"),
    ("ㅇ", "ㅇ 문단으로"),
    ("-", "- 문단으로"),
    ("*", "* 참고 문단으로"),
)


def check_make_marker(ctx):
    if ctx["has_block"] or ctx.get("caret") is None:
        return False, "블록 없이 문단에 커서를 두고 해 주세요."
    line = ctx.get("line", "")
    if not line.strip(WS):
        return False, "빈 문단입니다."
    if _rule_doc_active():
        return False, "규정 문서 작성 유형에서는 쓰지 않습니다."
    if _keyword_label(line) or _marker_label(line):
        return False, "이미 기호 문단이거나 키워드 문단입니다."
    return True, {"choices": [(label, {"mark": mark}) for mark, label in MARK_CHOICES]}


def run_make_marker(hwp, ctx, plan):
    from runByCtrl_0 import run_keyword_by_0
    lst, para, _ = ctx["caret"]
    hwp.Cancel()
    hwp.set_pos(lst, para, 0)
    hwp.insert_text(plan["mark"] + " ")   # 앞 공백·간격은 Ctrl+0 처리가 정리한다
    hwp.set_pos(lst, para, 0)
    run_keyword_by_0(hwp)
    return True


MAKE_MARKER = {
    "id": "make_marker", "scope": "para",
    "label": "기호 문단으로 바꾸기",
    "check": check_make_marker, "run": run_make_marker,
}


# ============================================================
# 줄 — 단어 쪼개짐 정리 (lineTighten)
# ============================================================

def _tail_end(line, i):
    while i < len(line) and line[i] not in WS:
        i += 1
    return i


def check_tighten(ctx):
    if ctx["has_block"] or ctx.get("vstart") is None:
        return False, "블록 없이 줄에 커서를 두고 해 주세요."
    line, vs, ve = ctx["line"], ctx["vstart"], ctx["vend"]

    def broken(i):                         # i 자리에서 줄이 바뀌는데 어절이 이어짐
        return 0 < i < len(line) and line[i - 1] not in WS and line[i] not in WS

    # ① 이 줄 첫머리가 윗줄에서 잘려 내려온 어절  ② 이 줄 끝 어절이 아랫줄로 잘려 넘어감
    for cut in (vs, ve):
        if broken(cut):
            s = cut
            while s > 0 and line[s - 1] not in WS:
                s -= 1
            end = _tail_end(line, cut)
            return True, {"move": end - ctx["cur"],
                          "shown": f"'{line[s:cut]}|{line[cut:end]}' 붙이기"}
    return False, "커서 줄에 잘린 어절이 없습니다."


def run_tighten(hwp, ctx, plan):
    from _02_outline.lineTighten import tighten_line_at_cursor
    from .blockMenu import move_from_caret
    move_from_caret(hwp, ctx, plan["move"])   # 잘린 어절 끝(아랫줄)으로 커서를 옮긴 뒤
    return tighten_line_at_cursor(hwp)        # 기존 Ctrl+Alt+← 와 같은 처리


TIGHTEN = {
    "id": "tighten", "scope": "line",
    "label": lambda ctx, plan: f"단어 쪼개짐 정리   {plan['shown']}",
    "check": check_tighten, "run": run_tighten,
}


# ============================================================
# 어절 — 특수기호 바꾸기 (symbolReplace 의 키워드 목록)
# ============================================================

def check_symbol(ctx):
    if ctx["has_block"] or ctx.get("cur") is None:
        return False, "블록 없이 키워드 바로 뒤에 커서를 두고 해 주세요."
    from symbolReplace import SYMBOL_MAP
    before = ctx.get("before", "")
    for kw in sorted(SYMBOL_MAP, key=len, reverse=True):
        if before.endswith(kw):
            return True, {"keyword": kw, "symbol": SYMBOL_MAP[kw]}
    return False, "커서 바로 앞에 기호 키워드가 없습니다."


def run_symbol(hwp, ctx, plan):
    _caret(hwp, ctx)
    for _ in range(len(plan["keyword"])):     # 커서에서 키워드만큼 뒤로 잡아서
        hwp.Run("MoveSelPrevChar")
    hwp.Delete()
    hwp.insert_text(plan["symbol"])
    print(f"✅ '{plan['keyword']}' → '{plan['symbol']}'")
    return True


SYMBOL = {
    "id": "symbol", "scope": "word",
    "label": lambda ctx, plan: f"특수기호로 바꾸기   {plan['keyword']} → {plan['symbol']}",
    "check": check_symbol, "run": run_symbol,
}


# ============================================================
# 표 — 표 서식·표 정리
# ============================================================

def check_table(ctx):
    if not ctx.get("in_table"):
        return False, "표 칸 안에서 해 주세요."
    choices = [(f"표{n} 서식 적용", {"style": n}) for n in ("1", "2", "3")]
    choices.append(("표 정리…", {"clean": True}))
    return True, {"choices": choices}


def run_table(hwp, ctx, plan):
    _caret(hwp, ctx)
    lst, para, _ = ctx["caret"]
    if plan.get("clean"):
        from _03_table.tablePicker import open_table_picker
        open_table_picker(hwp, lst, para, from_menu=True, tab="표 정리")
        return True
    from _03_table.applyTableStyle import apply_table_style
    from settings import get_setting
    return apply_table_style(hwp, plan["style"], get_setting("table_fill_color"))


TABLE = {
    "id": "table", "scope": "table",
    "label": "표 서식 · 표 정리",
    "check": check_table, "run": run_table,
}


# ============================================================
# 빈 줄 — 박스 고르기 · 표 넣기 · 내 템플릿
# ============================================================

def _check_empty(ctx):
    if ctx["has_block"] or ctx.get("caret") is None:
        return False, "블록을 풀고 빈 줄에서 다시 해 주세요."
    if not ctx.get("para_empty"):
        return False, "아무것도 없는 빈 줄에서만 쓸 수 있습니다."
    return True, None


def check_box_picker(ctx):
    ok, why = _check_empty(ctx)
    if not ok:
        return ok, why
    return True, {"choices": [("번호박스 고르기…", {"tab": 0}), ("글박스 고르기…", {"tab": 1}),
                              ("제목박스 고르기…", {"tab": 2})]}


def run_box_picker(hwp, ctx, plan):
    from runByCtrl_0 import open_box_picker_from_menu
    _caret(hwp, ctx)
    open_box_picker_from_menu(hwp, tab=plan["tab"])
    return True


BOX_PICKER = {
    "id": "box_picker", "scope": "empty",
    "label": "박스 넣기 (번호·글·제목)",
    "check": check_box_picker, "run": run_box_picker,
}


def check_table_picker(ctx):
    ok, why = _check_empty(ctx)
    return (True, {}) if ok else (False, why)


def run_table_picker(hwp, ctx, plan):
    from runByCtrl_0 import open_table_picker_from_menu
    _caret(hwp, ctx)
    open_table_picker_from_menu(hwp)
    return True


TABLE_PICKER = {
    "id": "table_picker", "scope": "empty",
    "label": "표 넣기…",
    "check": check_table_picker, "run": run_table_picker,
}


def check_user_template(ctx):
    ok, why = _check_empty(ctx)
    if not ok:
        return ok, why
    from _04_box.userTemplate import list_user_templates
    names = list_user_templates()
    if not names:
        return False, "등록된 템플릿이 없습니다."
    return True, {"choices": [(f"#{k}", {"keyword": k}) for k in names]}


def run_user_template(hwp, ctx, plan):
    from _04_box.userTemplate import make_user_template_at
    _caret(hwp, ctx)
    lst, para, _ = ctx["caret"]
    return make_user_template_at(hwp, lst, para, plan["keyword"])


USER_TEMPLATE = {
    "id": "user_template", "scope": "empty",
    "label": "내 템플릿 넣기",
    "check": check_user_template, "run": run_user_template,
}


# ============================================================
# 문단 — 괄호 안 글자 작게 (기호 문단, * 문단 제외)
# ============================================================

PAREN_SHRINK_PT = 2
OPEN_PARENS, CLOSE_PARENS = "(（", ")）"


def _enclosing_paren(line, cur):
    """cur 를 감싸는 가장 안쪽 괄호의 (여는 위치, 닫는 위치). 없으면 None.
    '괄호 안'은 여는 괄호 바로 뒤 ~ 닫는 괄호 바로 앞까지."""
    stack, best = [], None
    for i, ch in enumerate(line):
        if ch in OPEN_PARENS:
            stack.append(i)
        elif ch in CLOSE_PARENS and stack:
            o = stack.pop()
            if o < cur <= i and (best is None or i - o < best[1] - best[0]):
                best = (o, i)
    return best


def check_paren_small(ctx):
    if ctx["has_block"] or ctx.get("cur") is None:
        return False, "블록 없이 괄호 안에 커서를 두고 해 주세요."
    line = ctx.get("line", "")
    stripped = line.lstrip(WS)
    if stripped.startswith("*"):
        return False, "* 문단에서는 쓰지 않습니다."
    if not ctx.get("in_table"):              # 표 칸 안에서는 기호 없는 문단도 된다
        from _02_outline.outlineNumber import classify
        if not classify(line):
            return False, "ㅁ·ㅇ·- 같은 기호 문단에서만 쓸 수 있습니다."
    pair = _enclosing_paren(line, ctx["cur"])
    if pair is None:
        return False, "커서가 괄호 안에 있지 않습니다."
    o, c = pair
    # 문단 원래 글자 크기를 읽을 글자: 괄호 바로 앞(공백 제외), 없으면 괄호 바로 뒤
    ref = o - 1
    while ref >= 0 and line[ref] in WS:
        ref -= 1
    if ref < 0:
        ref = c + 1
        while ref < len(line) and line[ref] in WS:
            ref += 1
        if ref >= len(line):
            ref = None
    shown = line[o:c + 1]
    if len(shown) > 24:
        shown = shown[:22] + "…)"
    return True, {"open": o, "close": c, "ref": ref, "shown": shown}


def _char_height_pt(hwp):
    """선택한 글자의 크기(pt). 못 읽으면 None."""
    try:
        h = hwp.get_charshape_as_dict().get("Height")
        return round(int(h) / 100, 1) if h else None
    except Exception:
        return None


def run_paren_small(hwp, ctx, plan):
    from .blockMenu import move_from_caret
    cur = ctx["cur"]

    # ① 문단의 원래 글자 크기 — 괄호 밖 글자 하나를 잡아 읽는다(여러 번 눌러도 계속 작아지지 않게)
    base = None
    if plan["ref"] is not None:
        move_from_caret(hwp, ctx, plan["ref"] - cur)
        hwp.Run("MoveSelNextChar")
        base = _char_height_pt(hwp)
        hwp.Cancel()
    if base is None:                                   # 못 읽으면 문단 서식 유형의 크기
        from _02_outline.outlineNumber import classify
        rule = classify(ctx["line"])
        base = float(rule[3]) if rule and rule[3] else None
    if base is None:                                   # 그래도 없으면(표 칸의 기호 없는 문단 등) 커서 자리 글자
        move_from_caret(hwp, ctx, -1 if cur > 0 else 0)
        hwp.Run("MoveSelNextChar")
        base = _char_height_pt(hwp)
        hwp.Cancel()
    if not base:
        print("⚠️ 문단 글자 크기를 읽지 못했습니다.")
        return False
    size = max(1.0, base - PAREN_SHRINK_PT)

    # ② 괄호를 포함한 괄호 안 글자를 잡아 크기만 바꾼다
    move_from_caret(hwp, ctx, plan["open"] - cur)
    for _ in range(plan["close"] - plan["open"] + 1):
        hwp.Run("MoveSelNextChar")
    hwp.set_font(Height=size)
    hwp.Cancel()
    move_from_caret(hwp, ctx, 0)                       # 커서는 원래 자리로
    print(f"✅ 괄호 안 글자 작게: {plan['shown']}  {base:g}pt → {size:g}pt")
    return True


PAREN_SMALL = {
    "id": "paren_small", "scope": "para",
    "in_table": True,                        # 표 칸 안에서도 메뉴에 나온다
    "label": lambda ctx, plan: f"괄호 안 글자 작게 (-{PAREN_SHRINK_PT}pt)   {plan['shown']}",
    "check": check_paren_small, "run": run_paren_small,
}