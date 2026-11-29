"""
helpTip.py — 설정 화면의 항목 옆에 붙이는 '?' 도움말 아이콘 + 말풍선.

    from _00_common.helpTip import help_icon, HELP_TEXTS

    row = tk.Frame(parent, bg=CARD_BG)
    tk.Checkbutton(row, text="용어 검사", ...).pack(side="left")
    help_icon(row, HELP_TEXTS["term"], bg=CARD_BG).pack(side="left", padx=(4, 0))

- '?' 를 누르면 아이콘 아래에 말풍선이 뜬다(위쪽에 아이콘을 가리키는 꼬리).
- 말풍선 바깥을 누르거나, Esc, 또는 '?' 를 한 번 더 누르면 닫힌다.
- 한 번에 말풍선 하나만 뜬다(다른 '?' 를 누르면 앞의 것은 닫힘).
"""

import tkinter as tk

UI_FONT = "맑은 고딕"

ICON_BG = "#E5E7EB"          # 아이콘 원 바탕
ICON_FG = "#4B5563"
ICON_HOVER_BG = "#2563EB"    # 마우스를 올렸을 때 / 말풍선이 열려 있을 때
ICON_HOVER_FG = "white"

TIP_BG = "#1F2937"           # 말풍선 바탕(진한 남회색)
TIP_FG = "#F9FAFB"
TIP_TITLE_FG = "#93C5FD"
TIP_WIDTH = 500              # 말풍선 글 폭(px)
TAIL = 7                     # 꼬리 크기(px)
# 검사 항목별 설명 — 키는 화면 코드에서 고르기 쉽게 짧게.
HELP_TEXTS = {
    "term": ("용어 검사",
             "* 용어 사전을 기준으로 잘못 쓰인 행정용어를 찾아 바른 말을 알려 줍니다. 용어사전은 기관(사용자)별로 등록할 수 있습니다.\n"
             "* 날짜와 요일이 서로 맞는지도 함께 봅니다. 예) 2026. 11. 28.(금) → 토요일\n"
             "* 실시간 검사에서도 쓸 수 있습니다."),
    "public_lang": ("공공언어 바로 쓰기",
                    "* 국립국어원 「개정판 한눈에 알아보는 공공언어 바로쓰기」(2022)를 바탕으로 "
                    "공문서에서 자주 틀리는 표현(495개 규칙)을 찾습니다. \n"
                    "   예) '갯수' → '개수', '15세이상' → '15세 이상'\n"
                    "· 꼭 고칠 것: 맞춤법·띄어쓰기 오류와 문맥 확인이 필요한 말\n"
                    "· 권고까지: 어색한 표현·어려운 말 순화 권고도 함께(결과가 많아질 수 있음)"),
    "typo": ("AI 오타/맞춤법 검사",
             "AI(LLM)와 API로 연결되어 있는 경우 사용 가능합니다."
             "AI가 문서 전체를 읽고 오타와 맞춤법 오류를 찾습니다.\n"
             "문서가 길면 검사 시간이 오래 걸립니다. AI는 실수가 있을 수 있으니 결과는 꼭 직접 확인해 주세요."),
    "calc": ("간단 계산식 검사",
             "문서에 적힌 계산식이 바른지를 확인합니다. 간단한 계산식에만 적용합니다.\n"
             "· 한 줄 계산식 (예: 3 + 5 = 9)\n"
             "· 총계와 내역의 합\n"
             "· 기간 일수 (예: 11. 1. ~ 11. 10.(10일))\n"
             "· 표의 합계 칸"),
    "calc_ai": ("AI 계산식 검사",
                "AI(LLM)이 api로 연결된 경우에만 사용 가능합니다."
                "AI가 문맥을 확인하고 계산식을 추출한 후 계산식이 맞는지 확인합니다.\n"
                "AI가 세운 식을 함께 보여 주니, 식이 맞게 세워졌는지 확인해 주세요."),
    "auto": ("실시간 검사 사용 설정",
             "켜 두면 글을 쓰는 동안 아래에서 고른 검사를 자동으로 합니다.\n"
             "· 글을 쓰다 입력이 잠시 멈추면 자동으로 검사합니다.\n"
             "· 문서 전체가 아니라 작성 중인 문단과 그 앞뒤의 몇 개 문단을 함께 봅니다.\n"
             "· 찾은 내용은 검사 결과 창에 바로 표시됩니다.\n"
             "· AI 검사·계산식 검사는 하지 않습니다('지금 바로 검사'에서만).\n"
             "· '지금 바로 검사'를 누르면 잠시 꺼집니다(설정은 그대로 남음).\n"
             "끄면 왼쪽 '지금 바로 검사'를 눌렀을 때만 검사합니다."),
    "auto_term": ("용어 검사 (실시간)",
                  "작성 중인 문단과 그 앞뒤의 몇 개 문단에서 잘못 쓰인 행정용어를 찾습니다.\n"
                  "날짜와 요일이 맞는지도 함께 봅니다."),
    "auto_pl": ("공공언어 바로쓰기 검사 (실시간)",
                "작성 중인 문단과 그 앞뒤의 몇 개 문단에서 공공언어 바로쓰기 규칙에 어긋나는 표현을 찾습니다.\n"
                "· 꼭 고칠 것: 맞춤법·띄어쓰기 오류와 문맥 확인이 필요한 말\n"
                "· 권고까지: 어색한 표현·어려운 말 순화 권고도 함께 — 글을 쓰는 동안 알림이 "
                "자주 뜰 수 있습니다."),
    "auto_interval": ("검사 시점",
                      "입력을 멈추고 이 시간이 지나면 검사합니다.\n"
                      "너무 짧으면 쓰는 도중에도 자주 검사하니 3~5초를 권합니다."),
}

_open_tip = {"win": None, "icon": None}


def _close_tip(*_):
    win, icon = _open_tip["win"], _open_tip["icon"]
    _open_tip["win"] = _open_tip["icon"] = None
    if icon is not None:
        try:
            icon._set_active(False)
        except tk.TclError:
            pass
    if win is not None:
        try:
            win.destroy()
        except tk.TclError:
            pass


def _show_tip(icon, title, body):
    _close_tip()
    top = icon.winfo_toplevel()
    win = tk.Toplevel(top)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.configure(bg=TIP_BG)

    # 꼬리(위쪽 삼각형) — 캔버스 바탕은 설정 창과 같은 색이어야 해서 아이콘 부모 바탕을 쓴다
    try:
        under = icon.master.cget("bg")
    except tk.TclError:
        under = "white"
    tail = tk.Canvas(win, height=TAIL, bg=under, highlightthickness=0, bd=0)
    tail.pack(fill="x")
    body_f = tk.Frame(win, bg=TIP_BG)
    body_f.pack(fill="both")
    if title:
        tk.Label(body_f, text=title, font=(UI_FONT, 9, "bold"), fg=TIP_TITLE_FG, bg=TIP_BG,
                 anchor="w", justify="left").pack(fill="x", padx=12, pady=(9, 2))
    tk.Label(body_f, text=body, font=(UI_FONT, 9), fg=TIP_FG, bg=TIP_BG, anchor="w",
             justify="left", wraplength=TIP_WIDTH).pack(fill="x", padx=12, pady=(0 if title else 9, 10))

    win.update_idletasks()
    w = win.winfo_reqwidth()
    ix = icon.winfo_rootx() + icon.winfo_width() // 2      # 아이콘 가운데
    x = ix - 24                                            # 꼬리가 말풍선 왼쪽 근처에 오도록
    sw = win.winfo_screenwidth()
    x = max(4, min(x, sw - w - 4))
    y = icon.winfo_rooty() + icon.winfo_height() + 2
    win.geometry(f"+{x}+{y}")
    tx = ix - x
    tail.create_polygon(tx - TAIL, TAIL, tx, 0, tx + TAIL, TAIL, fill=TIP_BG, outline=TIP_BG)

    _open_tip["win"], _open_tip["icon"] = win, icon
    icon._set_active(True)

    # 바깥 클릭·Esc·창 이동으로 닫기 — 창마다 한 번만 연결한다
    if not getattr(top, "_help_tip_bound", False):
        def outside(e):
            tip, ic = _open_tip["win"], _open_tip["icon"]
            if tip is None:
                return
            try:
                if str(e.widget).startswith(str(tip)) or e.widget is ic:
                    return
            except Exception:
                pass
            _close_tip()

        top.bind("<Button-1>", outside, add="+")
        top.bind("<Escape>", _close_tip, add="+")
        top.bind("<Configure>", lambda e, t=top: _close_tip() if e.widget is t else None, add="+")
        top._help_tip_bound = True
    win.bind("<Button-1>", _close_tip)
    icon.bind("<Destroy>", _close_tip, add="+")


def help_icon(parent, help_text, bg=None, size=16):
    """parent 안에 '?' 아이콘(Canvas)을 만들어 돌려준다. pack/grid 는 호출하는 쪽에서.
    help_text: 문자열(본문만) 또는 (제목, 본문) 튜플 — HELP_TEXTS 값 그대로 넘겨도 된다."""
    if isinstance(help_text, (tuple, list)):
        title, body = help_text
    else:
        title, body = "", help_text
    bg = bg or parent.cget("bg")
    c = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0, bd=0,
                  cursor="hand2")
    oval = c.create_oval(1, 1, size - 1, size - 1, fill=ICON_BG, outline="")
    txt = c.create_text(size / 2, size / 2, text="?", font=(UI_FONT, 8, "bold"), fill=ICON_FG)
    state = {"active": False}

    def paint(on):
        c.itemconfig(oval, fill=ICON_HOVER_BG if on else ICON_BG)
        c.itemconfig(txt, fill=ICON_HOVER_FG if on else ICON_FG)

    def set_active(on):
        state["active"] = on
        paint(on)

    c._set_active = set_active

    def click(e):
        if _open_tip["icon"] is c:
            _close_tip()
        else:
            _show_tip(c, title, body)
        return "break"

    c.bind("<Button-1>", click)
    c.bind("<Enter>", lambda e: paint(True))
    c.bind("<Leave>", lambda e: paint(state["active"]))
    return c


if __name__ == "__main__":                      # 단독 실행 미리보기
    root = tk.Tk()
    root.title("도움말 아이콘 미리보기")
    root.configure(bg="white")
    for key in HELP_TEXTS:
        r = tk.Frame(root, bg="white")
        r.pack(anchor="w", padx=20, pady=6)
        tk.Checkbutton(r, text=HELP_TEXTS[key][0], bg="white", font=(UI_FONT, 10),
                       activebackground="white").pack(side="left")
        help_icon(r, HELP_TEXTS[key]).pack(side="left", padx=(2, 0))
    root.geometry("420x260")
    root.mainloop()