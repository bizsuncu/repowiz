"""
aboutRepoWiz.py — 메뉴 'RepoWiz 정보'를 누르면 뜨는 작은 정보 창.

    from aboutRepoWiz import open_about
    menu.add_command(label="RepoWiz 정보", command=lambda: open_about(root))

버전·만든이는 아래 상수만 고치면 된다.
"""

import tkinter as tk

APP_NAME = "RepoWiz"
VERSION = "1.0"
AUTHOR = "SUNCU"

UI_FONT = "맑은 고딕"
ACCENT = "#2563EB"
CARD_BG = "white"
LABEL_FG = "#1F2937"
SUB_FG = "#6B7280"

_about_win = None          # 여러 번 눌러도 창이 하나만 뜨도록


def open_about(parent=None):
    """RepoWiz 정보 창을 띄운다(이미 떠 있으면 앞으로 가져온다)."""
    global _about_win
    try:
        if _about_win is not None and _about_win.winfo_exists():
            _about_win.lift()
            _about_win.focus_force()
            return _about_win
    except tk.TclError:
        pass

    win = tk.Toplevel(parent) if parent is not None else tk.Toplevel()
    _about_win = win
    win.title(f"{APP_NAME} 정보")
    win.configure(bg=CARD_BG)
    win.resizable(False, False)
    if parent is not None:
        win.transient(parent)

    body = tk.Frame(win, bg=CARD_BG)
    body.pack(padx=32, pady=(24, 12))

    tk.Label(body, text=APP_NAME, font=(UI_FONT, 15, "bold"), fg=LABEL_FG, bg=CARD_BG).pack()

    info = tk.Frame(body, bg=CARD_BG)
    info.pack(pady=(12, 0))
    for r, (k, v) in enumerate((("버전", VERSION), ("만든이", AUTHOR))):
        tk.Label(info, text=k, font=(UI_FONT, 10), fg=SUB_FG, bg=CARD_BG, anchor="e", width=6
                 ).grid(row=r, column=0, sticky="e", pady=2)
        tk.Label(info, text=":", font=(UI_FONT, 10), fg=SUB_FG, bg=CARD_BG
                 ).grid(row=r, column=1, padx=6)
        tk.Label(info, text=v, font=(UI_FONT, 10, "bold"), fg=LABEL_FG, bg=CARD_BG, anchor="w"
                 ).grid(row=r, column=2, sticky="w", pady=2)

    tk.Button(win, text="확인", command=win.destroy, font=(UI_FONT, 9, "bold"), bg=ACCENT,
              fg="white", activebackground="#1D4ED8", activeforeground="white", relief="flat",
              padx=22, pady=4, cursor="hand2").pack(pady=(4, 20))

    win.bind("<Escape>", lambda e: win.destroy())
    win.bind("<Return>", lambda e: win.destroy())

    # 화면(또는 부모 창) 가운데에 띄운다
    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    if parent is not None and parent.winfo_viewable():
        x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - h) // 3
    else:
        x = (win.winfo_screenwidth() - w) // 2
        y = (win.winfo_screenheight() - h) // 3
    win.geometry(f"+{max(0, x)}+{max(0, y)}")
    win.attributes("-topmost", True)          # 한글 창 뒤로 숨지 않게
    win.lift()
    win.focus_force()
    return win


if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    open_about().protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()