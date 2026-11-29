"""
userTemplateDialog.py — 메뉴바 '도구 → 사용자 템플릿 설정' 대화상자  (_04_box 폴더에 둔다)

    from _04_box.userTemplateDialog import open_user_template_dialog
    open_user_template_dialog()

- 사용자 템플릿을 만드는 방법과 쓰는 방법을 안내한다.
- 사용자 템플릿 폴더(%APPDATA%\\RepoWiz\\userTemplates)를 보여주고,
  '폴더 열기' 버튼으로 탐색기에서 바로 연다.
"""

import os
import sys
import tkinter as tk
from tkinter import messagebox

from _00_common.templatePaths import user_templates_dir

FONT = "맑은 고딕"
ACCENT = "#0066CC"

_dialog = None   # 창은 하나만 띄운다(메뉴를 여러 번 눌러도 쌓이지 않게)


def _open_folder(path):
    try:
        os.makedirs(path, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(path)
        else:
            print(f"ℹ️ 폴더: {path}")
    except Exception as e:
        messagebox.showerror("사용자 템플릿", f"폴더를 열지 못했습니다.\n{path}\n\n{e}")


def open_user_template_dialog():
    global _dialog
    try:
        if _dialog is not None and _dialog.winfo_exists():
            _dialog.deiconify()
            _dialog.lift()
            _dialog.focus_force()
            return
    except Exception:
        pass

    folder = user_templates_dir()

    win = tk.Toplevel()
    _dialog = win
    win.title("사용자 템플릿 설정")
    win.configure(bg="white")
    # 높이는 고정하지 않는다 — 글꼴 크기·화면 배율(DPI)에 따라 내용 높이가 달라지므로
    # 내용이 다 들어가는 크기로 창이 자동으로 맞춰진다(맨 아래 참고).
    win.attributes("-topmost", True)

    # '닫기' 버튼 줄을 먼저 아래쪽에 붙여 둔다 → 창이 작아져도 버튼은 항상 보인다.
    bottom = tk.Frame(win, bg="white")
    bottom.pack(side="bottom", fill="x", padx=24, pady=(0, 16))
    tk.Button(bottom, text="닫기", command=win.destroy, font=(FONT, 9), relief="flat",
              bg="#EEF2F7", padx=18, pady=4, cursor="hand2").pack(side="right")

    box = tk.Frame(win, bg="white")
    box.pack(fill="both", expand=True, padx=24, pady=(20, 12))

    def heading(text, top=14):
        tk.Label(box, text=text, font=(FONT, 11, "bold"), bg="white",
                 anchor="w").pack(fill="x", pady=(top, 4))

    def para(text, fg="#333", size=9):
        tk.Label(box, text=text, font=(FONT, size), fg=fg, bg="white", anchor="w",
                 justify="left", wraplength=580).pack(fill="x")

    tk.Label(box, text="사용자 템플릿", font=(FONT, 14, "bold"), bg="white",
             anchor="w").pack(fill="x")
    para("자주 쓰는 내용(서명란, 참고문헌, 자주 쓰는 표나 문구 등)을 한글 파일로 저장해 두고, "
         "문서 작성 중에 키워드만 입력해 바로 불러오는 기능입니다.", fg="#666")

    heading("① 템플릿 만들기")
    para("1. 한글에서 불러올 내용을 작성합니다.\n"
         "2. [파일 → 다른 이름으로 저장]에서 파일 형식을 'HWPX 문서(*.hwpx)'로 고릅니다.\n"
         "3. 파일 이름이 곧 키워드입니다. 띄어쓰기 없이 짓습니다.  예) 서명란.hwpx, 참고문헌.hwpx\n"
         "4. 저장한 파일을 아래 '사용자 템플릿 폴더'에 넣습니다.")

    heading("② 문서에서 불러오기")
    para("빈 줄에  #키워드  를 입력하고 Ctrl+0 을 누르면, 그 줄이 템플릿 내용으로 바뀝니다.\n"
         "예)  #서명란  →  Ctrl+0")

    heading("③ 알아 둘 점")
    para("• .hwpx 파일만 인식합니다(.hwp 파일은 불러오지 못합니다).\n"
         "• 파일을 넣거나 지우면 RepoWiz를 다시 켜지 않아도 바로 반영됩니다.\n"
         "• 템플릿의 쪽 설정(용지 크기·여백)은 가져오지 않고, 글자·문단 모양은 그대로 가져옵니다.",
         fg="#555")

    # ── 폴더 위치 + 열기 버튼 ──
    heading("사용자 템플릿 폴더", top=18)
    row = tk.Frame(box, bg="white")
    row.pack(fill="x")
    path_var = tk.StringVar(value=folder)
    entry = tk.Entry(row, textvariable=path_var, font=(FONT, 9), state="readonly",
                     readonlybackground="#F5F7FA", relief="solid", bd=1)
    entry.pack(side="left", fill="x", expand=True, ipady=4)
    tk.Button(row, text="폴더 열기", command=lambda: _open_folder(folder),
              bg=ACCENT, fg="white", activebackground="#0055AA", activeforeground="white",
              font=(FONT, 9, "bold"), relief="flat", padx=14, pady=4, cursor="hand2"
              ).pack(side="left", padx=(8, 0))

    # 내용이 모두 보이는 크기로 창을 맞춘다(폭은 최소 640, 높이는 내용만큼).
    win.update_idletasks()
    w = max(640, win.winfo_reqwidth())
    h = win.winfo_reqheight()
    win.geometry(f"{w}x{h}")
    win.minsize(w, h)

    win.bind("<Escape>", lambda e: win.destroy())