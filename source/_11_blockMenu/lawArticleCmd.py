"""
lawArticleCmd.py — Ctrl+Alt 메뉴 명령 '조문 보기'.

커서가 법령 인용 위에 있을 때 메뉴에 나온다.
    「근로기준법」 제23조제1항   → 조문 보기 — 근로기준법 제23조제1항
    「근로기준법」               → 법령 보기 — 근로기준법
    근로기준법 시행령 제3조      → (낫표가 없으면 '제N조'가 붙어 있을 때만)
누르면 법제처 OPEN API로 조문을 받아 작은 창에 보여 준다(_12_lawLink).
문서는 바꾸지 않으므로 블록이 있어도, 표 안에서도 쓸 수 있다.
"""


def check(ctx):
    from _12_lawLink.lawRef import find_at
    ref = find_at(ctx.get("line") or "", ctx.get("cur"))
    if ref is None:
        return False, "커서를 「법령명」 제N조 같은 법령 인용 위에 두고 다시 해 주세요."
    return True, {"ref": ref}


def label(ctx, plan):
    ref = plan["ref"]
    return ("조문 보기 — " if ref.get("jo") else "법령 보기 — ") + ref["label"]


def run(hwp, ctx, plan):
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
