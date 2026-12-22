"""
lawArticleCmd.py — Ctrl+Alt 메뉴 명령 '조문 보기'.

커서가 법령 인용 위에 있을 때 메뉴에 나온다.
    「근로기준법」 제23조제1항   → 조문 보기 — 근로기준법 제23조제1항
    「근로기준법」               → 법령 보기 — 근로기준법
    근로기준법 시행령 제3조      → (낫표가 없으면 '제N조'가 붙어 있을 때만)
행정규칙(「○○ 관리지침」 제5조, ○○운영규정 제3조 등 훈령·예규·고시·지침)도 같다.
누르면 법제처 OPEN API로 조문을 받아 작은 창에 보여 준다(_12_lawLink).
문서는 바꾸지 않으므로 블록이 있어도, 표 안에서도 쓸 수 있다.
법령명이 꺽쇠·홑따옴표·<>로 묶여 있지 않으면 찾지 않고, 메뉴에
'조문 보기  법규정명을 꺽쇠로 묶어야 검색 가능' 을 흐리게(누를 수 없게) 보여 준다.
"""


HINT = "법규정명을 꺽쇠로 묶어야 검색 가능"


def check(ctx):
    from _12_lawLink.lawRef import find_at, find_hint_at
    line, cur = ctx.get("line") or "", ctx.get("cur")
    ref = find_at(line, cur)
    if ref is not None:
        return True, {"ref": ref}
    # 조문 번호 위인데 앞에 꺽쇠·홑따옴표·<>로 묶인 법규정명이 없을 때: 메뉴에 안내만 (누를 수 없음)
    if find_hint_at(line, cur):
        return True, {"disabled": True, "note": HINT}
    return False, "커서를 「법령명」 제N조 같은 법령 인용 위에 두고 다시 해 주세요."


def label(ctx, plan):
    ref = plan.get("ref")
    if ref is None:
        return "조문 보기"
    return ("조문 보기 — " if ref.get("jo") else "법령 보기 — ") + ref["label"]


def run(hwp, ctx, plan):
    if not plan or plan.get("ref") is None:
        return False
    import tkinter as tk
    from _12_lawLink.lawViewer import open_law_viewer
    root = tk._default_root
    if root is None:
        print("⚠️ 창을 띄울 tkinter 루트가 없습니다.")
        return False
    open_law_viewer(root, plan["ref"])
    return True


COMMAND = {
    "id": "law_article",
    "scope": "word",
    "in_table": True,
    "label": label,
    "check": check,
    "run": run,
}
