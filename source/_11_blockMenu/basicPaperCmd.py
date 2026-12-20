"""
basicPaperCmd.py — Ctrl+Alt 메뉴 명령 '기본용지'.

빈 문단(공백 같은 보이지 않는 글자 말고는 아무것도 없는 문단)에 커서가 있고 블록이 없을 때만
메뉴에 나온다. 누르면 '기본용지' + Ctrl+0 과 같은 일(applyBasicPaper — 용지 여백 설정)을 한다.
"""


def _margin_text():
    """메뉴에 보일 여백 값 — applyBasicPaper.MARGIN_MM 을 그대로 읽는다(값을 바꾸면 메뉴도 따라 바뀜)."""
    try:
        from _07_pageSetup.applyBasicPaper import MARGIN_MM as m
        return (f"여백 위{m['위쪽']}·아래{m['아래쪽']}·왼{m['왼쪽']}·오른{m['오른쪽']}"
                f"·머리말{m['머리말']}·꼬리말{m['꼬리말']}mm")
    except Exception:
        return "용지 여백 설정"


def check(ctx):
    if ctx.get("has_block"):
        return False, "블록을 풀고 빈 줄에서 다시 해 주세요."
    if ctx.get("caret") is None:
        return False, "커서 자리를 읽지 못했습니다."
    if not ctx.get("para_empty"):
        return False, "아무것도 없는 빈 줄에서만 쓸 수 있습니다."
    return True, {}


def run(hwp, ctx, plan):
    from _07_pageSetup.applyBasicPaper import apply_basic_paper
    hwp.Cancel()
    hwp.set_pos(*ctx["caret"])
    ok = apply_basic_paper(hwp)
    print("✅ 기본용지 적용" if ok else "⚠️ 기본용지를 적용하지 못했습니다.")
    return ok


COMMAND = {
    "id": "basic_paper",
    "scope": "empty",
    "label": lambda ctx, plan: f"기본용지   ({_margin_text()})",
    "check": check,
    "run": run,
}