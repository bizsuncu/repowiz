# termCheckDialog.py
#
# 메뉴 '도구 → 용어 검사'를 클릭하면 뜨는 설정 대화창.
# termCheckPopup.py 가 실제 검사/팝업 로직을 담당하고,
# 이 창은 그 위에 있는 사용자용 컨트롤 패널이다.
#
# 화면 구성(가로 2단):
#
#   ┌ 왼쪽: [검사 종류] ───────────────────┐ ┌ 오른쪽 ───────────────────┐
#   │ ☑ 용어 검사 (+ 날짜·요일)             │ │ [실시간 검사 사용 설정 ? ●] │
#   │ ☑ 공공언어 바로 쓰기                  │ │   (동작 방식은 ? 말풍선)    │
#   │    └ 검사 범위 [꼭 고칠 것 | 권고까지] │ │   ☑ 용어 검사              │
#   │                                      │ │   ☑ 공공언어 바로쓰기 검사  │
#   │                                      │ │      └ [꼭 고칠 것|권고까지]│
#   │                                      │ │   입력이 멈춘 뒤 [3] 초    │
#   │ ─ 시험 중 ─────────────────────────── │ ├───────────────────────────┤
#   │ ☐ AI 오타/맞춤법 검사                 │ │ [검사 사전]                │
#   │ ☐ 계산식·표 합계 검사                 │ │   일반 용어 사전           │
#   │    └ ☐ 문장 속 계산 (AI)             │ │     내부용: 업데이트 하기   │
#   │ ─────────────────────────────────── │ │     대외용: 사전 열기       │
#   │ 결과 문구            [지금 바로 검사] │ │   공공언어 사전 (위와 같음) │
#   └────────────────────────────────────┘ └───────────────────────────┘
#
#   · 공공언어 '검사 범위'는 처리 등급 4개를 둘로 묶은 것이다.
#       꼭 고칠 것  = 오류(수정) + 확인 필요(문맥)          (기본값)
#       권고까지    = 위 + 권고(표현) + 권고(순화)
#     저장은 예전처럼 termCheckPopup의 pl_error / pl_context / pl_expr / pl_purify
#     네 값으로 한다(termCheckPopup·termScanner는 바꿀 필요 없음).
#   · AI 검사·계산식 검사는 '지금 바로 검사'로만 실행된다.
#     실시간 검사는 지금 작성 중인 문단과 그 앞뒤의 몇 개 문단만 본다. 왼쪽 검사 종류와 따로
#     ① 용어 검사(+날짜·요일) ② 공공언어 바로쓰기 검사(꼭 고칠 것 / 권고까지)를 고른다.
#     둘 다 끌 수는 없다(마지막 하나는 켜 둔다).
#     termCheckPopup 에 필요한 함수: is_auto_term / set_auto_term,
#     is_auto_public / set_auto_public, get_auto_public_scope / set_auto_public_scope
#     ("basic" | "all"). 아직 없으면 이 화면은 그대로 뜨되, 그 값만 저장되지 않는다.
#   · 날짜·요일 검사(dateCheck.py)는 따로 켜고 끄지 않는다 — 용어 검사가 돌 때
#     항상 함께 돌고, 용어 사전이 없어도 돈다.
#   · 두 사전 모두 %APPDATA%\RepoWiz\(internal|public)\ 의 CSV를 읽는다.
#     처음 실행 때 없으면 내장 사전을 복사하고, 이미 있으면 덮어쓰지 않는다.
#     대외용: '사전 열기'로 사용자가 엑셀에서 직접 고친다.
#     내부용: '업데이트 하기'로 docuCheck 서버에서 받아 바꾼다(일반 용어·공공언어 모두).
#
# repowiz.py 쪽 사용 예:
#
#     from termCheckDialog import open_term_check_dialog
#     callbacks = {..., "term_check": lambda: open_term_check_dialog(), ...}

import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox

from . import termCheckPopup as tcp
from . import termDict
from . import publicLangDict
from _00_common.helpTip import help_icon, HELP_TEXTS     # 항목 옆 '?' 도움말 말풍선
from _00_common.config import use_ai                     # 공개용이면 AI 검사 항목을 감춘다

# ── 공공언어 검사 범위(처리 등급 4개를 둘로 묶음) ──
PL_NAMES = ("pl_error", "pl_context", "pl_expr", "pl_purify")
PL_SCOPES = {
    "basic": ("꼭 고칠 것", ("pl_error", "pl_context"),
              "맞춤법·띄어쓰기 오류와 문맥 확인이 필요한 말"),
    "all":   ("권고까지", PL_NAMES,
              "어색한 표현·어려운 말 순화 권고까지 (결과가 많아질 수 있음)"),
}
# 하위 선택(그 자체로는 '검사 종류'가 아닌 것) — '하나 이상 선택' 판단에서 뺀다
SUB_CHECKS = ("calc_ai",) + PL_NAMES

# ── 색상 (settings.py 카드형 대화창과 같은 계열) ──
BG = "#F3F4F6"
CARD_BG = "#FFFFFF"
BORDER = "#E2E5EA"
ACCENT = "#0066CC"
ACCENT_DARK = "#0052A3"
ACCENT_SOFT = "#E8F1FB"
LABEL_FG = "#1F2328"
SUB_FG = "#7A808A"
OK_FG = "#2E7D32"
ERR_FG = "#C0392B"
SWITCH_OFF = "#C9CDD3"
BETA_BG = "#FFF4E0"      # '시험 중' 표시
BETA_FG = "#B26A00"

FONT_NAME_KR = "맑은 고딕"
H1_FONT = (FONT_NAME_KR, 14, "bold")      # 창 제목
TITLE_FONT = (FONT_NAME_KR, 11, "bold")   # 카드 제목
ITEM_FONT = (FONT_NAME_KR, 10)            # 체크박스·항목
ITEM_BOLD = (FONT_NAME_KR, 10, "bold")
HELP_FONT = (FONT_NAME_KR, 8)             # 회색 설명 글
BTN_FONT = (FONT_NAME_KR, 9)
BTN_BOLD = (FONT_NAME_KR, 9, "bold")

WIN_W = 780              # 가로 2단
LEFT_W = 420             # 왼쪽 카드 폭(나머지는 오른쪽)
PAD = 20                 # 창 바깥 여백
GAP = 14                 # 카드 사이 간격
CARD_PAD = 18            # 카드 안쪽 여백
LEFT_WRAP = LEFT_W - 2 * CARD_PAD - 30
RIGHT_W = WIN_W - 2 * PAD - GAP - LEFT_W
RIGHT_WRAP = RIGHT_W - 2 * CARD_PAD - 8

# "입력이 멈춘 뒤 검사까지 기다리는 시간"의 허용 범위(초)
MIN_INTERVAL_SEC = 3
MAX_INTERVAL_SEC = 600

_dialog_win = None   # 중복 오픈 방지

CAN_UPDATE = termDict.can_update_from_server()      # 내부용이면 True

if CAN_UPDATE:
    NO_DICT_MSG = "일반 용어 사전이 없습니다.\n'업데이트 하기'를 눌러 사전을 먼저 받아 주세요."
else:
    NO_DICT_MSG = ("일반 용어 사전이 없습니다.\n'사전 열기'로 사전 파일(term_rules.csv)을 "
                   "확인하거나 프로그램을 다시 설치해 주세요.")
NO_DICT_DATE_ONLY = "\n\n사전을 받기 전까지는 날짜·요일만 검사합니다."
RULE_DOC_HELP = (
    "규칙·훈령·예규처럼 조문으로 쓴 문서를 검사합니다(글자는 고치지 않음).\n"
    "· 번호 순서: 편·장·절·관, 조(제3조의2 포함), 항 ①②, 호 1., 목 가., 1), 가)\n"
    "· 조 번호 다음 괄호 제목이 없는 조\n"
    "· 항이 하나뿐인데 ①을 붙인 경우, 한 조의 항이 5개를 넘는 경우\n"
    "· 한 문단에 단서('다만,')와 후단('이 경우')이 함께 있는 경우\n"
    "· 인용 띄어쓰기: '제3조 제1항' → '제3조제1항'\n"
    "· 이 문서에 없는 조를 인용한 경우(「○○법」 제3조처럼 다른 법령은 제외)\n"
    "조문(제○조)이 없는 문서는 건너뜁니다.")
CSV_SAVE_HINT = "엑셀에서 고친 뒤 CSV 형식 그대로 저장하면 다음 검사부터 반영됩니다."


# ============================================================
# 작은 위젯 도우미
# ============================================================

def _open_path(path):
    """파일·폴더를 운영체제 기본 프로그램으로 연다(Windows: 탐색기·엑셀)."""
    if hasattr(os, "startfile"):
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def _bring_to_front(win):
    """창을 한 번만 맨 앞으로 올리고 포커스를 준다. 늘 위에 두지는 않는다.
    (잠깐 topmost 로 올렸다가 곧 풀어서, 한글 등 다른 창을 누르면 그 창이 앞으로 온다)"""
    try:
        win.deiconify()
        win.lift()
        win.attributes("-topmost", True)
        win.focus_force()
        win.after(300, lambda: win.winfo_exists() and win.attributes("-topmost", False))
    except tk.TclError:
        pass


def _card(parent, title, subtitle=None):
    """제목이 있는 흰 카드. (바깥 프레임, 내용을 넣을 프레임)을 돌려준다."""
    outer = tk.Frame(parent, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
    head = tk.Frame(outer, bg=CARD_BG)
    head.pack(fill="x", padx=CARD_PAD, pady=(CARD_PAD - 4, 8))
    tk.Label(head, text=title, font=TITLE_FONT, bg=CARD_BG, fg=LABEL_FG,
             anchor="w").pack(side="left")
    if subtitle:
        tk.Label(head, text=subtitle, font=HELP_FONT, bg=CARD_BG, fg=SUB_FG,
                 anchor="e").pack(side="right")
    body = tk.Frame(outer, bg=CARD_BG)
    body.pack(fill="both", expand=True, padx=CARD_PAD, pady=(0, CARD_PAD))
    return outer, body


def _help(parent, text, wrap, pady=(0, 0), padx=0):
    lbl = tk.Label(parent, text=text, font=HELP_FONT, bg=CARD_BG, fg=SUB_FG,
                   anchor="w", justify="left", wraplength=wrap)
    lbl.pack(fill="x", padx=padx, pady=pady)
    return lbl


def _divider(parent, pady=(10, 10)):
    tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", pady=pady)


def _primary_btn(parent, text, command):
    return tk.Button(
        parent, text=text, command=command, font=BTN_BOLD,
        bg=ACCENT, fg="white", relief="flat", bd=0, padx=16, pady=7,
        cursor="hand2", activebackground=ACCENT_DARK, activeforeground="white",
    )


def _ghost_btn(parent, text, command):
    return tk.Button(
        parent, text=text, command=command, font=BTN_FONT,
        bg=CARD_BG, fg=LABEL_FG, relief="flat", bd=0, padx=10, pady=4,
        cursor="hand2", activebackground=ACCENT_SOFT, activeforeground=ACCENT,
        highlightbackground=BORDER, highlightcolor=BORDER, highlightthickness=1,
    )


class _Switch(tk.Canvas):
    """켜고 끄는 스위치(체크박스 대신). variable은 tk.BooleanVar."""

    W, H = 38, 20

    def __init__(self, parent, variable, command=None):
        super().__init__(parent, width=self.W, height=self.H, bg=CARD_BG,
                         highlightthickness=0, cursor="hand2")
        self.var = variable
        self.command = command
        self.bind("<Button-1>", self._toggle)
        self.var.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _toggle(self, _e=None):
        self.var.set(not self.var.get())
        if self.command:
            self.command()

    def _draw(self):
        self.delete("all")
        on = bool(self.var.get())
        w, h, r = self.W, self.H, self.H // 2
        color = ACCENT if on else SWITCH_OFF
        self.create_oval(0, 0, h, h, fill=color, outline=color)
        self.create_oval(w - h, 0, w, h, fill=color, outline=color)
        self.create_rectangle(r, 0, w - r, h, fill=color, outline=color)
        k = 3
        x = (w - h + k) if on else k
        self.create_oval(x, k, x + h - 2 * k, h - k, fill="white", outline="white")


class _Segmented(tk.Frame):
    """둘 이상 중 하나를 고르는 버튼 묶음. options: [(값, 글자), ...]"""

    def __init__(self, parent, options, value, command=None):
        super().__init__(parent, bg=BORDER, padx=1, pady=1)
        self.value = value
        self.command = command
        self.enabled = True
        self.btns = {}
        for i, (val, text) in enumerate(options):
            b = tk.Label(self, text=text, font=BTN_FONT, padx=12, pady=3, cursor="hand2")
            b.pack(side="left", padx=(0 if i == 0 else 1, 0))
            b.bind("<Button-1>", lambda _e, v=val: self._pick(v))
            self.btns[val] = b
        self._draw()

    def _pick(self, val):
        if not self.enabled or val == self.value:
            return
        self.value = val
        self._draw()
        if self.command:
            self.command(val)

    def set_enabled(self, on):
        self.enabled = on
        self._draw()

    def _draw(self):
        for val, b in self.btns.items():
            sel = (val == self.value)
            if not self.enabled:
                b.config(bg="#F0F1F3", fg="#B0B5BC", cursor="arrow",
                         font=BTN_BOLD if sel else BTN_FONT)
            elif sel:
                b.config(bg=ACCENT, fg="white", cursor="hand2", font=BTN_BOLD)
            else:
                b.config(bg=CARD_BG, fg=LABEL_FG, cursor="hand2", font=BTN_FONT)


# ============================================================
# 대화창
# ============================================================

def open_term_check_dialog():
    """용어 검사 설정 대화창을 연다. 이미 열려 있으면 그 창을 앞으로."""

    global _dialog_win

    if _dialog_win is not None and _dialog_win.winfo_exists():
        _bring_to_front(_dialog_win)
        return

    win = tk.Toplevel()
    _dialog_win = win
    win.title("용어/오타 검사 설정")
    win.configure(bg=BG)
    win.resizable(False, False)

    # ── 머리글 ──
    header = tk.Frame(win, bg=BG)
    header.pack(fill="x", padx=PAD, pady=(PAD - 2, 12))
    tk.Label(header, text="용어 · 오타 검사", font=H1_FONT, bg=BG, fg=LABEL_FG,
             anchor="w").pack(side="left")
    tk.Label(header, text="검사할 항목을 고르고 '지금 바로 검사'를 누르세요.",
             font=HELP_FONT, bg=BG, fg=SUB_FG, anchor="e").pack(side="right", pady=(6, 0))

    cols = tk.Frame(win, bg=BG)
    cols.pack(fill="both", expand=True, padx=PAD)

    # 두 단의 폭을 고정한다(내용 글자 길이에 따라 단 폭이 흔들리지 않게).
    cols.grid_columnconfigure(0, minsize=LEFT_W, weight=0)
    cols.grid_columnconfigure(1, minsize=RIGHT_W, weight=1)
    cols.grid_rowconfigure(0, weight=1)
    left = tk.Frame(cols, bg=BG)
    left.grid(row=0, column=0, sticky="nsew")
    right = tk.Frame(cols, bg=BG)
    right.grid(row=0, column=1, sticky="nsew", padx=(GAP, 0))

    # ============================================================
    # 1) 검사 종류 (왼쪽)
    # ============================================================
    kinds_card, kinds = _card(left, "검사 종류", "여러 개 선택 가능")
    kinds_card.pack(fill="both", expand=True)

    if not use_ai():                     # 공개용에는 AI 검사가 없다 — 예전에 켜 둔 값이 있어도 끈다
        for n in ("typo", "calc_ai"):
            if tcp.get_checks().get(n):
                tcp.set_check(n, False)
    saved = tcp.get_checks()
    check_vars = {name: tk.BooleanVar(value=saved.get(name, False)) for name in tcp.CHECK_NAMES}

    def _checkbox(parent, name, label, desc=None, indent=0, bold=False, help_key=None, beta=False,
                  help_text=None):
        row = tk.Frame(parent, bg=CARD_BG)
        row.pack(fill="x", padx=(indent, 0), pady=(0, 6))
        line = tk.Frame(row, bg=CARD_BG)            # 체크박스 + '?' 아이콘 한 줄
        line.pack(anchor="w")
        cb = tk.Checkbutton(
            line, text=label, variable=check_vars[name],
            command=lambda n=name: on_check_change(n),
            font=ITEM_BOLD if bold else ITEM_FONT,
            bg=CARD_BG, fg=LABEL_FG, activebackground=CARD_BG,
            selectcolor=CARD_BG, cursor="hand2", anchor="w", bd=0,
            highlightthickness=0,
        )
        cb.pack(side="left")
        if help_key or help_text:
            help_icon(line, help_text or HELP_TEXTS[help_key], bg=CARD_BG).pack(side="left", padx=(4, 0))
        if beta:                                     # 시험 중인 검사 — 항목 옆에 작게 표시
            tk.Label(line, text="시험 중", font=(FONT_NAME_KR, 8, "bold"), bg=BETA_BG, fg=BETA_FG,
                     padx=6, pady=0).pack(side="left", padx=(6, 0))
        d = None
        if desc:
            d = _help(row, desc, LEFT_WRAP - indent, padx=(24, 0))
        return cb, d

    _checkbox(kinds, "term", "용어 검사", "잘못 쓰여진 행정용어 등을 검사합니다. ", bold=True,
              help_key="term")
    _checkbox(kinds, "public_lang", "공공언어 바로 쓰기",
              "국립국어원 「개정판 한눈에 알아보는 공공언어 바로 쓰기」(2022)에 명시된 개선할 사용 검사", bold=True,
              help_key="public_lang")

    # 공공언어 검사 범위 — 등급 4개 대신 두 단계로
    scope_row = tk.Frame(kinds, bg=CARD_BG)
    scope_row.pack(fill="x", padx=(48, 0), pady=(0, 2))
    scope_lbl = tk.Label(scope_row, text="검사 범위", font=BTN_FONT, bg=CARD_BG, fg=LABEL_FG)
    scope_lbl.pack(side="left", padx=(0, 8))

    def _current_scope():
        return "all" if (check_vars["pl_expr"].get() or check_vars["pl_purify"].get()) else "basic"

    def on_scope(val):
        on_names = PL_SCOPES[val][1]
        for n in PL_NAMES:
            check_vars[n].set(n in on_names)
            tcp.set_check(n, n in on_names)
        scope_help.config(text=PL_SCOPES[val][2])

    scope_seg = _Segmented(scope_row, [(k, v[0]) for k, v in PL_SCOPES.items()],
                           _current_scope(), command=on_scope)
    scope_seg.pack(side="left")
    scope_help = _help(kinds, PL_SCOPES[_current_scope()][2], LEFT_WRAP - 48, padx=(48, 0))

    tk.Frame(kinds, bg=CARD_BG, height=8).pack(fill="x")      # 공공언어 묶음과 간격

    if use_ai():                         # AI 검사는 내부용에만 있다
        _checkbox(kinds, "typo", "AI 오타/맞춤법 검사", "AI가 문서를 읽고 오타를 찾습니다", bold=True,
                  help_key="typo", beta=True)
    _checkbox(kinds, "calc", "간단 계산식 검사", "한 줄 계산식 · 총계와 내역 · 기간 일수 · 표 합계", bold=True,
              help_key="calc")
    calc_ai_cb = None
    if use_ai():
        calc_ai_cb, calc_ai_desc = _checkbox(
            kinds, "calc_ai", "AI 계산식 검사",
            "AI가 문맥을 통해 계산식을 확인합니다.", indent=24, help_key="calc_ai", beta=True)
    _checkbox(kinds, "rule_doc", "규정 문서 검사",
              "조·항·호·목 번호 순서 · 조 제목 · 인용 띄어쓰기 · 없는 조 인용", bold=True,
              help_text=RULE_DOC_HELP)
    on_scope(_current_scope())          # 저장값이 섞여 있으면(예: 등급 하나만) 정리해 둔다

    def _sync_sub_checks():
        calc_on = check_vars["calc"].get()
        if calc_ai_cb is not None:
            calc_ai_cb.config(state="normal" if calc_on else "disabled")
        pl_on = check_vars["public_lang"].get()
        scope_seg.set_enabled(pl_on)
        scope_lbl.config(fg=LABEL_FG if pl_on else "#B0B5BC")

    def on_check_change(name):
        # 하나도 안 고르면 검사할 것이 없으므로, 마지막 하나는 끄지 못하게 한다.
        if not any(v.get() for k, v in check_vars.items() if k not in SUB_CHECKS):
            check_vars[name].set(True)
            status_label.config(text="검사 종류를 하나 이상 골라 주세요.", fg=SUB_FG)
            return
        tcp.set_check(name, check_vars[name].get())
        _sync_sub_checks()
        status_label.config(text="")

    _divider(kinds, pady=(12, 12))

    # ── 지금 바로 검사 ──
    now_row = tk.Frame(kinds, bg=CARD_BG)
    now_row.pack(fill="x")

    status_label = tk.Label(
        now_row, text="", font=(FONT_NAME_KR, 9), bg=CARD_BG, fg=SUB_FG,
        anchor="w", justify="left", wraplength=LEFT_WRAP - 130,
    )

    def _alive():
        # AI 검사 중에 창을 닫았을 수 있다 — 닫힌 창의 위젯을 건드리면 오류가 난다.
        try:
            return win.winfo_exists() and status_label.winfo_exists()
        except Exception:
            return False

    def on_progress(done, total):
        if _alive():
            more = f" ({done + 1}/{total} 구간)" if total > 1 and done < total else ""
            status_label.config(text=f"🔍 AI 검사 중…{more}", fg=SUB_FG)

    def on_done(connected, findings, error):
        if not _alive():
            return

        check_btn.config(state="normal")

        def count(*kinds_):
            return sum(1 for f in findings if f.get("kind") in kinds_)

        n_term, n_date, n_typo = count("term"), count("date"), count("typo")
        n_calc = count("calc", "table", "calc_ai")
        n_pl = count("public_lang")
        n_rule = count("rule_doc")

        if not connected:
            status_label.config(text="⚠ 한글에 연결되어 있지 않습니다.", fg=ERR_FG)
        elif error:
            found = f" (그 전까지 {len(findings)}건 발견)" if findings else ""
            status_label.config(text=f"⚠ AI 검사 실패{found}: {error}", fg=ERR_FG)
        elif findings:
            detail = " · ".join(
                part for part in (
                    f"용어 {n_term}" if n_term else "",
                    f"날짜·요일 {n_date}" if n_date else "",
                    f"계산 {n_calc}" if n_calc else "",
                    f"오타 {n_typo}" if n_typo else "",
                    f"공공언어 {n_pl}" if n_pl else "",
                    f"규정 {n_rule}" if n_rule else "",
                ) if part
            )
            status_label.config(
                text=f"⚠ {len(findings)}건 발견 ({detail})\n팝업을 확인하세요.", fg=ERR_FG)
        else:
            status_label.config(text="✅ 문제가 없습니다.", fg=OK_FG)

    def on_check_now():
        if tcp.is_busy():
            status_label.config(text="이미 AI 검사가 진행 중입니다.", fg=SUB_FG)
            return

        checks = tcp.get_checks()
        uses_ai = use_ai() and (checks.get("typo") or (checks.get("calc") and checks.get("calc_ai")))

        # 용어 사전(CSV)이 없으면 용어 검사는 할 수 없다 — 알리고, 나머지만 검사한다.
        if checks["term"] and not termDict.has_rules():
            messagebox.showwarning(
                "알림", NO_DICT_MSG + "\n\n이번에는 용어를 빼고 날짜·요일 등 나머지만 검사합니다.",
                parent=win)
            if not _alive():
                return

        if checks.get("public_lang") and not publicLangDict.has_rules():
            if publicLangDict.can_update_from_server():
                fix = "'업데이트 하기'로 사전을 다시 받아 주세요."
            else:
                fix = ("'사전 열기'로 사전 파일(public_lang_rules.csv)을 확인해 주세요. "
                       "파일을 지우면 다음 검사 때 기본 사전으로 다시 만들어집니다.")
            messagebox.showwarning(
                "알림", "공공언어 사전을 읽지 못했습니다.\n" + fix +
                "\n\n이번에는 공공언어 검사를 빼고 검사합니다.",
                parent=win)
            if not _alive():
                return

        # 자동검사가 켜져 있으면: 알림 → 자동검사 끔 → 문서 전체 검사.
        # (자동검사를 켜 둔 채로 두면, 다음 회차의 자동검사가 문서 전체 검사
        #  결과를 커서 근처 용어 결과로 덮어쓰기 때문이다.)
        if tcp.is_enabled():
            messagebox.showinfo("알림", "실시간 검사가 잠시 중지됩니다.", parent=win)
            enabled_var.set(False)
            # 이번 실행 동안만 멈춘다 — 저장된 '자동검사 사용' 설정은 그대로 둔다.
            tcp.set_enabled(False, remember=False)
            if not _alive():
                return

        check_btn.config(state="disabled")
        status_label.config(text="🔍 AI 검사 중…" if uses_ai else "검사 중…", fg=SUB_FG)

        try:
            tcp.check_now(on_done=on_done, on_progress=on_progress)
        except Exception as e:
            check_btn.config(state="normal")
            status_label.config(text=f"⚠ 검사 중 오류: {e}", fg=ERR_FG)

    check_btn = _primary_btn(now_row, "지금 바로 검사", on_check_now)
    check_btn.pack(side="right", anchor="n")
    status_label.pack(side="left", fill="x", expand=True, anchor="w")

    _sync_sub_checks()

    # ============================================================
    # 2) 실시간 검사 (오른쪽 위)
    # ============================================================
    # 제목 줄 = '실시간 검사 사용 설정' + '?' + 스위치(오른쪽). 동작 방식 설명은 '?' 말풍선에.
    auto_card = tk.Frame(right, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
    auto_card.pack(fill="x")
    sw_row = tk.Frame(auto_card, bg=CARD_BG)
    sw_row.pack(fill="x", padx=CARD_PAD, pady=(CARD_PAD - 4, 8))
    tk.Label(sw_row, text="실시간 검사 사용 설정", font=TITLE_FONT, bg=CARD_BG,
             fg=LABEL_FG).pack(side="left")
    auto = tk.Frame(auto_card, bg=CARD_BG)
    auto.pack(fill="both", expand=True, padx=CARD_PAD, pady=(0, CARD_PAD))

    enabled_var = tk.BooleanVar(value=tcp.is_enabled())

    # termCheckPopup 에 아직 없을 수도 있는 함수는 조용히 넘어간다(화면은 뜨게)
    def _tcp_get(name, default):
        f = getattr(tcp, name, None)
        try:
            return f() if f else default
        except Exception:
            return default

    def _tcp_set(name, value):
        f = getattr(tcp, name, None)
        if f is None:
            print(f"⚠️ termCheckPopup.{name} 이 없어 실시간 검사 설정을 저장하지 못했습니다.")
            return
        f(value)

    auto_term_var = tk.BooleanVar(value=_tcp_get("is_auto_term", True))
    auto_pl_var = tk.BooleanVar(value=tcp.is_auto_public())
    auto_scope = _tcp_get("get_auto_public_scope", "basic")
    if auto_scope not in PL_SCOPES:
        auto_scope = "basic"

    help_icon(sw_row, HELP_TEXTS["auto"], bg=CARD_BG).pack(side="left", padx=(4, 0))

    # ── 실시간 검사 항목 (스위치가 꺼져 있으면 흐리게) ──
    opts = tk.Frame(auto, bg=CARD_BG)
    opts.pack(fill="x", padx=(6, 0), pady=(2, 0))

    def _auto_check(text, var, help_key, command):
        line = tk.Frame(opts, bg=CARD_BG)
        line.pack(fill="x", pady=(0, 4))
        cb = tk.Checkbutton(line, text=text, variable=var, command=command, font=ITEM_FONT,
                            bg=CARD_BG, fg=LABEL_FG, activebackground=CARD_BG,
                            selectcolor=CARD_BG, cursor="hand2", anchor="w", bd=0,
                            highlightthickness=0)
        cb.pack(side="left")
        help_icon(line, HELP_TEXTS[help_key], bg=CARD_BG).pack(side="left", padx=(4, 0))
        return cb

    def _keep_one(var):
        """용어·공공언어 둘 다 끄지는 못하게 — 마지막 하나는 다시 켠다."""
        if not auto_term_var.get() and not auto_pl_var.get():
            var.set(True)
            messagebox.showinfo("알림", "실시간 검사 항목을 하나 이상 골라 주세요.\n"
                                "실시간 검사를 쓰지 않으려면 위 스위치를 꺼 주세요.", parent=win)
            return False
        return True

    def on_auto_term():
        if _keep_one(auto_term_var):
            _tcp_set("set_auto_term", auto_term_var.get())

    def on_auto_pl():
        if _keep_one(auto_pl_var):
            tcp.set_auto_public(auto_pl_var.get())
        _sync_auto()

    def on_auto_scope(val):
        _tcp_set("set_auto_public_scope", val)

    auto_term_cb = _auto_check("용어 검사 (+ 날짜·요일)", auto_term_var, "auto_term", on_auto_term)
    auto_pl_cb = _auto_check("공공언어 바로쓰기 검사", auto_pl_var, "auto_pl", on_auto_pl)

    ascope_row = tk.Frame(opts, bg=CARD_BG)
    ascope_row.pack(fill="x", padx=(24, 0), pady=(0, 2))
    ascope_lbl = tk.Label(ascope_row, text="검사 범위", font=BTN_FONT, bg=CARD_BG, fg=LABEL_FG)
    ascope_lbl.pack(side="left", padx=(0, 8))
    auto_scope_seg = _Segmented(ascope_row, [(k, v[0]) for k, v in PL_SCOPES.items()],
                                auto_scope, command=on_auto_scope)
    auto_scope_seg.pack(side="left")
    tk.Frame(opts, bg=CARD_BG, height=8).pack(fill="x")

    def _sync_auto():
        """스위치가 꺼져 있으면 항목을 흐리게, 공공언어를 끄면 검사 범위를 흐리게."""
        on = enabled_var.get()
        for cb in (auto_term_cb, auto_pl_cb):
            cb.config(state="normal" if on else "disabled")
        pl_on = on and auto_pl_var.get()
        auto_scope_seg.set_enabled(pl_on)
        ascope_lbl.config(fg=LABEL_FG if pl_on else "#B0B5BC")
        spin.config(state="normal" if on else "disabled")
        for w in (interval_lbl1, interval_lbl2):
            w.config(fg=LABEL_FG if on else "#B0B5BC")

    def on_toggle_enabled():
        # 용어 사전이 없어도 실시간 검사는 켠다(날짜·요일 검사는 하므로) — 알리기만 한다.
        if enabled_var.get() and auto_term_var.get() and not termDict.has_rules():
            messagebox.showwarning("알림", NO_DICT_MSG + NO_DICT_DATE_ONLY, parent=win)
            if not _alive():
                return
        tcp.set_enabled(enabled_var.get())
        _sync_auto()

    _Switch(sw_row, enabled_var, command=on_toggle_enabled).pack(side="right")
    enabled_var.trace_add("write", lambda *_: _sync_auto())   # '지금 바로 검사'로 꺼질 때도

    interval_row = tk.Frame(opts, bg=CARD_BG)
    interval_row.pack(fill="x")
    interval_lbl1 = tk.Label(interval_row, text="입력이 멈춘 뒤", font=ITEM_FONT, bg=CARD_BG,
                             fg=LABEL_FG)
    interval_lbl1.pack(side="left")
    help_icon(interval_row, HELP_TEXTS["auto_interval"], bg=CARD_BG).pack(side="left", padx=(4, 0))
    interval_lbl2 = tk.Label(interval_row, text="초 후 검사", font=ITEM_FONT, bg=CARD_BG,
                             fg=LABEL_FG)
    interval_lbl2.pack(side="right", padx=(6, 0))

    initial_sec = max(MIN_INTERVAL_SEC, round(tcp.get_interval_ms() / 1000))
    interval_var = tk.StringVar(value=str(initial_sec))
    spin = tk.Spinbox(
        interval_row, from_=MIN_INTERVAL_SEC, to=MAX_INTERVAL_SEC,
        textvariable=interval_var, width=4, font=ITEM_FONT, justify="center",
        relief="flat", highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=ACCENT, buttonbackground=CARD_BG,
    )
    spin.pack(side="right")

    def apply_interval(*_args):
        try:
            sec = int(interval_var.get())
        except (TypeError, ValueError):
            sec = initial_sec
        sec = max(MIN_INTERVAL_SEC, min(MAX_INTERVAL_SEC, sec))
        interval_var.set(str(sec))
        tcp.set_interval_ms(sec * 1000)

    spin.bind("<FocusOut>", apply_interval)
    spin.bind("<Return>", apply_interval)
    spin.config(command=apply_interval)
    _sync_auto()

    # ============================================================
    # 3) 검사 사전 (오른쪽 아래)
    # ============================================================
    dict_card, dicts = _card(right, "검사 사전")
    dict_card.pack(fill="both", expand=True, pady=(GAP, 0))

    def _dict_block(title):
        """사전 한 줄: 제목 + 상태(왼쪽) / 버튼(오른쪽)."""
        blk = tk.Frame(dicts, bg=CARD_BG)
        blk.pack(fill="x")
        top = tk.Frame(blk, bg=CARD_BG)
        top.pack(fill="x")
        tk.Label(top, text=title, font=ITEM_BOLD, bg=CARD_BG, fg=LABEL_FG,
                 anchor="w").pack(side="left")
        btns = tk.Frame(top, bg=CARD_BG)
        btns.pack(side="right")
        info = _help(blk, "", RIGHT_WRAP, pady=(3, 0))
        return info, btns

    # ── 일반 용어 사전 ──
    dict_info, dict_btns = _dict_block("일반 용어 사전")

    def refresh_dict_info():
        try:
            source, count, updated = termDict.get_source_info()
        except Exception as e:
            dict_info.config(text=f"사전 정보를 읽지 못했습니다: {e}", fg=ERR_FG)
            return
        if source == "csv":
            if CAN_UPDATE:
                dict_info.config(text=f"용어 {count}개 사용 중 · {updated} 업데이트", fg=SUB_FG)
            else:
                dict_info.config(text=f"용어 {count}개 사용 중 · 엑셀에서 "
                                      f"직접 고쳐 쓸 수 있습니다.", fg=SUB_FG)
        elif source == "none":
            hint = "'업데이트 하기'를 눌러 주세요." if CAN_UPDATE else "프로그램을 다시 설치해 주세요."
            dict_info.config(text="⚠ 용어 사전이 없습니다. " + hint, fg=ERR_FG)
        else:   # empty / broken
            hint = "다시 업데이트해 주세요." if CAN_UPDATE else "사전을 열어 파일을 확인해 주세요."
            dict_info.config(text="⚠ 용어 사전 파일을 읽지 못했습니다. " + hint, fg=ERR_FG)

    def _dict_widgets_alive():
        try:
            return win.winfo_exists() and dict_info.winfo_exists()
        except Exception:
            return False

    def on_update_dict():
        update_btn.config(state="disabled")
        dict_info.config(text="⏳ docuCheck 서버에서 받는 중…", fg=SUB_FG)
        result = {}

        # 네트워크 대기 동안 창이 멈추지 않도록 작업 스레드에서 받는다.
        # (한글 COM은 건드리지 않으므로 스레드에서 해도 안전하다.)
        def worker():
            try:
                result["count"] = termDict.update_from_server()
            except Exception as e:
                result["error"] = str(e)

        t = threading.Thread(target=worker, daemon=True)
        t.start()

        # tkinter 위젯은 메인 스레드에서만 만져야 하므로, 끝났는지 주기적으로 확인.
        def poll():
            if not _dict_widgets_alive():
                return
            if t.is_alive():
                win.after(150, poll)
                return
            update_btn.config(state="normal")
            if "error" in result:
                dict_info.config(text=f"⚠ 업데이트 실패: {result['error']}", fg=ERR_FG)
            else:
                refresh_dict_info()
                dict_info.config(fg=OK_FG)
                messagebox.showinfo(
                    "알림", f"용어 검사 사전을 업데이트했습니다. ({result['count']}개)",
                    parent=win)

        win.after(150, poll)

    def on_open_term():
        try:
            termDict.get_rules()                       # 파일이 없으면 내장 사전으로 만든다
            if not os.path.exists(termDict.CSV_PATH):
                raise RuntimeError("용어 사전 파일이 없습니다. 프로그램을 다시 설치해 주세요.")
            _open_path(termDict.CSV_PATH)
            dict_info.config(text=CSV_SAVE_HINT, fg=SUB_FG)
        except Exception as e:
            messagebox.showwarning("알림", f"사전을 열지 못했습니다: {e}", parent=win)

    if CAN_UPDATE:
        update_btn = _primary_btn(dict_btns, "업데이트 하기", on_update_dict)
        update_btn.config(padx=10, pady=4)
        update_btn.pack(side="right")
    else:
        _ghost_btn(dict_btns, "사전 열기", on_open_term).pack(side="right")

    refresh_dict_info()

    _divider(dicts, pady=(12, 12))

    # ── 공공언어 사전 ──
    #   대외용: APPDATA의 public_lang_rules.csv를 '사전 열기'(엑셀)로 고쳐 쓴다.
    #   내부용: '업데이트 하기'로 docuCheck 서버에서 받아 같은 파일을 바꾼다.
    pl_info, pl_btns = _dict_block("공공언어 사전")
    PL_CAN_UPDATE = publicLangDict.can_update_from_server()

    def refresh_pl_info():
        try:
            source, count = publicLangDict.get_source_info()
        except Exception as e:
            pl_info.config(text=f"사전 정보를 읽지 못했습니다: {e}", fg=ERR_FG)
            return
        if source == "csv":
            if PL_CAN_UPDATE:
                updated = publicLangDict.get_updated_time() or "-"
                pl_info.config(text=f"규칙 {count}개 사용 중 · {updated} 업데이트", fg=SUB_FG)
            else:
                pl_info.config(text=f"규칙 {count}개 사용 중 · 엑셀에서 고쳐 쓸 수 있습니다 "
                                    f"(enabled를 N으로 바꾸면 그 항목은 검사하지 않음).", fg=SUB_FG)
        else:
            hint = ("다시 업데이트해 주세요." if PL_CAN_UPDATE else
                    "사전을 열어 파일을 확인해 주세요. 파일을 지우면 다음 검사 때 "
                    "기본 사전으로 다시 만들어집니다.")
            pl_info.config(text="⚠ 공공언어 사전을 읽지 못했습니다. " + hint, fg=ERR_FG)

    def _pl_alive():
        try:
            return win.winfo_exists() and pl_info.winfo_exists()
        except Exception:
            return False

    def on_update_pl():
        pl_update_btn.config(state="disabled")
        pl_info.config(text="⏳ docuCheck 서버에서 받는 중…", fg=SUB_FG)
        result = {}

        def worker():
            try:
                result["count"] = publicLangDict.update_from_server()
            except Exception as e:
                result["error"] = str(e)

        t = threading.Thread(target=worker, daemon=True)
        t.start()

        def poll():
            if not _pl_alive():
                return
            if t.is_alive():
                win.after(150, poll)
                return
            pl_update_btn.config(state="normal")
            if "error" in result:
                pl_info.config(text=f"⚠ 업데이트 실패: {result['error']}", fg=ERR_FG)
            else:
                refresh_pl_info()
                pl_info.config(fg=OK_FG)
                messagebox.showinfo(
                    "알림", f"공공언어 사전을 업데이트했습니다. (규칙 {result['count']}개)",
                    parent=win)

        win.after(150, poll)

    def on_open_pl():
        try:
            publicLangDict.open_in_excel()
            pl_info.config(text=CSV_SAVE_HINT, fg=SUB_FG)
        except Exception as e:
            messagebox.showwarning("알림", f"사전을 열지 못했습니다: {e}", parent=win)

    if PL_CAN_UPDATE:
        pl_update_btn = _primary_btn(pl_btns, "업데이트 하기", on_update_pl)
        pl_update_btn.config(padx=10, pady=4)
        pl_update_btn.pack(side="right")
    else:
        _ghost_btn(pl_btns, "사전 열기", on_open_pl).pack(side="right")

    refresh_pl_info()


    # ── 하단 ──
    bar = tk.Frame(win, bg=BG)
    bar.pack(fill="x", padx=PAD, pady=(12, PAD - 4))

    def on_close():
        global _dialog_win
        _dialog_win = None
        win.destroy()

    _ghost_btn(bar, "닫기", on_close).pack(side="right")

    win.protocol("WM_DELETE_WINDOW", on_close)
    win.bind("<Escape>", lambda e: on_close())

    # ── 내용에 맞춰 높이를 정하고 화면 가운데에 놓는다 ──
    win.update_idletasks()
    h = win.winfo_reqheight()
    x = (win.winfo_screenwidth() - WIN_W) // 2
    y = max(0, (win.winfo_screenheight() - h) // 2)
    win.geometry(f"{WIN_W}x{h}+{x}+{y}")
    _bring_to_front(win)          # 처음 열 때만 맨 앞으로 — 늘 위에 두지는 않는다(다른 창을 누르면 뒤로)
