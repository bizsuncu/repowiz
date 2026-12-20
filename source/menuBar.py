"""
menuBar.py — 모니터 우측 하단의 메뉴바 GUI
콜백 딕셔너리를 받아 메뉴를 구성하고, tkinter root 를 돌려준다.
"""

import ctypes
from ctypes import wintypes
import tkinter as tk

from _00_common.config import is_internal_release

# ── 색상 팔레트 (짙은 파랑 계열 — 정상 상태) ──
BG        = "#1F5C99"
BG_HOVER  = "#194D82"
BORDER    = "#123D6B"
TEXT      = "#F5F8FC"
TEXT_SUB  = "#9FC2E8"
MENU_BG   = "#FFFFFF"
MENU_HOVER = "#E6F0FB"
MENU_TEXT = "#1F2937"

# ── 연결 끊김 상태(붉은색) 전용 호버 컬러 ──
ALERT_BG       = "#B03030"
ALERT_BG_HOVER = "#8F2626"   # 정상 상태의 BG_HOVER 에 대응하는 '붉은 계열' 호버색

FONT_NAME = "Segoe UI"
FONT_NAME_KR = "맑은 고딕"


def _metrics():
    """화면 크기와 작업표시줄 높이를 구한다."""
    u = ctypes.windll.user32
    sw = u.GetSystemMetrics(0)
    sh = u.GetSystemMetrics(1)
    rect = wintypes.RECT()
    u.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
    taskbar_h = sh - (rect.bottom - rect.top)
    return sw, sh, rect, taskbar_h


def _open_api_key_dialog():
    """'기본 → API KEY' — 사용자별 API KEY 입력창(apiKey.py).
    내부망 AI(내부망)용이라 내부용에서만 메뉴에 나온다(_01_LLM 은 내부용 전용 폴더)."""
    try:
        from _01_LLM.apiKey import open_api_key_dialog
    except ImportError:
        from tkinter import messagebox
        messagebox.showwarning("API KEY", "AI 설정(_01_LLM)을 찾을 수 없습니다.")
        return
    open_api_key_dialog()


def _open_user_template_dialog():
    """'도구 → 사용자 템플릿 설정' — 사용법 안내 + 폴더 열기(userTemplateDialog.py)."""
    from _04_box.userTemplateDialog import open_user_template_dialog
    open_user_template_dialog()


def _open_about():
    """'기본 → RepoWiz 정보' — 버전·만든이를 보여 주는 작은 창(aboutRepoWiz.py).
    메뉴바 자체가 화면 구석의 작은 창이라, 정보 창은 화면 가운데에 띄운다."""
    from aboutRepoWiz import open_about
    open_about()


def _autostart_enabled():
    import autoStartReg
    return autoStartReg.is_enabled()


def _set_autostart(enabled):
    """'기본 → Windows 시작 시 자동 실행' 체크/해제."""
    from tkinter import messagebox
    import autoStartReg
    try:
        autoStartReg.set_enabled(enabled)
    except Exception as e:
        messagebox.showerror("자동 실행", f"설정을 바꾸지 못했습니다.\n{e}")
        return
    messagebox.showinfo(
        "자동 실행",
        "다음 Windows 시작부터 RepoWiz가 자동으로 실행됩니다." if enabled
        else "Windows 시작 시 RepoWiz가 자동으로 실행되지 않습니다.",
    )


def build_bar(cb):
    """cb: 각 메뉴 항목에 연결할 콜백 딕셔너리. root, bar 를 반환."""
    root = tk.Tk()
    root.title("HWP 도우미")

    sw, sh, wa, taskbar_h = _metrics()
    w = max(sw // 7, 230)
    h = 30
    x = wa.right - w
    y = wa.bottom - h
    root.geometry(f"{w}x{h}+{x}+{y}")

    root.overrideredirect(True)
    root.attributes("-topmost", True)

    outer = tk.Frame(root, bg=BORDER)
    outer.pack(fill="both", expand=True)

    bar = tk.Frame(outer, bg=BG)
    bar.pack(fill="both", expand=True, padx=1, pady=1)

    # 이 바에 속한 모든 hover 가능 위젯을 등록해두고,
    # 상태(정상/끊김)가 바뀔 때 일괄적으로 색을 다시 입힐 수 있게 한다.
    bar._hover_widgets = []   # [(widget, is_menubutton), ...]
    bar._connected = True     # ← 이 줄이 없었던 것입니다. 추가해주세요.

    # ── 메뉴바 끌어서 옮기기 ──
    # 마우스를 누른 순간 "창 왼쪽 위 모서리에서 마우스까지의 거리"를 화면
    # 좌표로 기억해 두고, 끄는 동안 창을 (마우스 화면 위치 - 그 거리)로
    # 옮긴다. 화면 좌표(x_root/y_root)를 쓰므로 바 배경을 잡든 'Repowiz'
    # 글자를 잡든 똑같이 동작한다.
    def start(e):
        root._dx = e.x_root - root.winfo_x()
        root._dy = e.y_root - root.winfo_y()

    def move(e):
        root.geometry(f"+{e.x_root - root._dx}+{e.y_root - root._dy}")

    bar.bind("<Button-1>", start)
    bar.bind("<B1-Motion>", move)

    def _current_colors():
        """현재 메뉴바가 정상 상태인지 끊김 상태인지 보고, (기본색, 호버색) 쌍을 돌려준다."""
        if not bar._connected:
            return ALERT_BG, ALERT_BG_HOVER
        return BG, BG_HOVER

    def add_menu(title, items):
        mb = tk.Menubutton(
            bar, text=title, bg=BG, fg=TEXT,
            activebackground=BG_HOVER, activeforeground=TEXT,
            padx=16, pady=8, relief="flat", bd=0,
            font=(FONT_NAME_KR, 10, "bold"), cursor="hand2",
        )
        menu = tk.Menu(
            mb, tearoff=0, font=(FONT_NAME_KR, 10),
            bg=MENU_BG, fg=MENU_TEXT,
            activebackground=MENU_HOVER, activeforeground=MENU_TEXT,
            bd=0, relief="flat",
        )
        # 체크 항목: (label, ("check", 현재상태_함수, 바꾸기_함수))
        # 하위 메뉴: (label, ("sub", [(하위label, 함수), ...]))  → 옆으로 펼쳐짐
        check_items = []   # [(BooleanVar, 현재상태_함수)]
        for label, func in items:
            if label == "-":
                menu.add_separator()
            elif isinstance(func, tuple) and func and func[0] == "sub":
                submenu = tk.Menu(
                    menu, tearoff=0, font=(FONT_NAME_KR, 10),
                    bg=MENU_BG, fg=MENU_TEXT,
                    activebackground=MENU_HOVER, activeforeground=MENU_TEXT,
                    bd=0, relief="flat",
                )
                for sub_label, sub_func in func[1]:
                    if sub_label == "-":
                        submenu.add_separator()
                    else:
                        submenu.add_command(label=sub_label, command=sub_func)
                menu.add_cascade(label=label, menu=submenu)
            elif isinstance(func, tuple) and func and func[0] == "check":
                _, getter, setter = func
                var = tk.BooleanVar(master=mb, value=False)
                menu.add_checkbutton(
                    label=label, variable=var, onvalue=True, offvalue=False,
                    command=lambda v=var, s=setter: s(v.get()),
                )
                check_items.append((var, getter))
            else:
                menu.add_command(label=label, command=func)

        if check_items:
            # 메뉴를 열 때마다 실제 상태를 다시 읽어 체크 표시를 맞춘다
            # (작업 관리자 등 프로그램 밖에서 바꿨을 수도 있으므로).
            def _refresh_checks():
                for var, getter in check_items:
                    try:
                        var.set(bool(getter()))
                    except Exception:
                        var.set(False)
            menu.configure(postcommand=_refresh_checks)
        mb["menu"] = menu
        mb.pack(side="left", fill="y")

        # 메뉴를 메뉴바 '위쪽'으로 펼친다(아래로 펼치면 화면 밖이라 Windows가
        # 메뉴를 끌어올리면서 메뉴바 글자를 가렸다). 메뉴바를 화면 위쪽으로
        # 옮겨서 위에 공간이 없으면 그때는 아래로 펼친다.
        mb.configure(direction="above")

        def choose_direction(e, mb=mb, menu=menu):
            menu.update_idletasks()
            room_above = mb.winfo_rooty()          # 메뉴바 위쪽 남은 높이(px)
            need = menu.winfo_reqheight()          # 메뉴 높이(px)
            mb.configure(direction="above" if room_above >= need else "below")

        mb.bind("<ButtonPress-1>", choose_direction, add="+")

        def on_enter(e):
            base, hover = _current_colors()
            mb.config(bg=hover, activebackground=hover,
                      fg=TEXT, activeforeground=TEXT)

        def on_leave(e):
            base, hover = _current_colors()
            mb.config(bg=base, activebackground=hover,
                      fg=TEXT, activeforeground=TEXT)

        mb.bind("<Enter>", on_enter)
        mb.bind("<Leave>", on_leave)

        bar._hover_widgets.append(mb)

    def add_button(title, command):
        btn = tk.Label(
            bar, text=title, bg=BG, fg=TEXT,
            font=(FONT_NAME_KR, 10, "bold"), padx=16, pady=8, cursor="hand2",
        )
        btn.pack(side="left", fill="y")
        btn.bind("<Button-1>", lambda e: command())

        def on_enter(e):
            _, hover = _current_colors()
            btn.config(bg=hover)

        def on_leave(e):
            base, _ = _current_colors()
            btn.config(bg=base)

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        bar._hover_widgets.append(btn)
        return btn

    basic_items = [
        ("한글 연결", cb["connect_hwp"]),
        ("사용법", cb["manual"]),
    ]
    if is_internal_release():                    # 'API KEY'(내부망 AI용)는 내부용에서만
        basic_items.append(("API KEY", cb.get("api_key") or _open_api_key_dialog))
    add_menu("기본", basic_items + [
        ("-", None),
        ("Windows 시작 시 자동 실행", ("check", _autostart_enabled, _set_autostart)),
        ("-", None),
        ("RepoWiz 정보", cb.get("about") or _open_about),
        ("-", None),
        ("끝내기", cb["quit"]),
    ])
    add_menu("도구", [
        ("용어‧오타 검사", cb["term_check"]),
        ("표", cb["table"]),
        # '박스'에 마우스를 올리면 옆으로 번호박스 / 글박스 / 제목박스가 펼쳐진다
        # (글박스 = 박스 선택 창의 '박스' 탭).
        ("박스", ("sub", [
            ("번호박스", cb["number_box"]),
            ("글박스", cb["box"]),
            ("제목박스", cb["title_box"]),
        ])),
        ("-", None),
        ("버전기록", cb["version_log"]),
        ("-", None),
        ("사용자 템플릿 설정", cb.get("user_templates") or _open_user_template_dialog),
    ])
    add_button("폰트", cb["font_settings"])



    # 'Repowiz' 글자 = 메뉴바 손잡이. 글자를 눌러 끌면 메뉴바 전체가 옮겨진다.
    # (Tk에서는 클릭이 그 아래 바 배경이 아니라 글자 위젯으로 가기 때문에,
    #  바 배경과 같은 끌기 동작을 글자에도 따로 연결해야 한다.)
    title = tk.Label(
        bar, text="Repowiz", bg=BG, fg=TEXT_SUB,
        font=(FONT_NAME, 8, "bold"), padx=14,
        cursor="fleur",   # 마우스를 올리면 '이동' 모양 커서
    )
    title.pack(side="right")
    title.bind("<Button-1>", start)
    title.bind("<B1-Motion>", move)
    bar._title_label = title

    return root, bar
