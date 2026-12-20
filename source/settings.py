"""
settings.py — 프로그램 설정 화면 + settings.txt 저장/불러오기
repowiz.py 의 메뉴 콜백에서 호출된다.

    from settings import open_font_settings, get_setting
    open_font_settings()            # 문단 서식 유형 창 열기
    get_setting("mieum_font")       # 다른 모듈에서 값 읽기

ㅁ·ㅇ·-·* 문단의 글꼴·글자색(그리고 크기, ㅇ 문단 기호)은 이제 '문단 서식 유형'
(paraStyle.py)에서 관리한다. get_setting("mieum_font") 처럼 예전 이름으로 읽어도
지금 고른 유형의 값을 돌려주므로, 다른 모듈은 고치지 않아도 된다.
"""

import os
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox


def _writable_settings_dir():
    """settings.txt를 저장할, 항상 쓰기 가능한 폴더를 반환한다.

    exe 옆(설치 폴더, 예: C:\\Program Files (x86)\\RepoWiz\\_internal)에 저장하면
    일반 사용자 권한으로 실행했을 때 Permission denied 가 날 수 있으므로
    (Program Files 는 관리자 권한 없이는 쓰기 불가),
    사용자별 쓰기 가능 폴더인 %APPDATA%\\RepoWiz 를 사용한다.
    """
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "RepoWiz")
    os.makedirs(d, exist_ok=True)
    return d


SETTINGS_PATH = os.path.join(_writable_settings_dir(), "settings.txt")

FONT_NAMES = ["맑은 고딕", "휴먼명조", "HY헤드라인M"]

# 문단 종류별 그룹: (화면에 보일 라벨, 글꼴 key, 색상 key)
# open_settings() 에서 이 목록을 돌면서 그룹을 하나씩 그린다.
PARAGRAPH_GROUPS = [
    ("ㅁ 문단", "mieum_font",    "mieum_color"),
    ("ㅇ 문단", "ieung_font",    "ieung_color"),
    ("- 문단",  "dash_font",     "dash_color"),
    ("* 문단",  "asterisk_font", "asterisk_color"),
]

# 설정 항목 정의: (key, 표시 라벨, 종류, 기본값, 선택지 or None)
#   종류: "select"(드롭다운), "color"(색상 선택기)
FIELDS = [
    ("mieum_font",     "'ㅁ' 문단 기본 글꼴",   "select", "휴먼명조", FONT_NAMES),
    ("mieum_color",    "'ㅁ' 문단 기본 글자색", "color",  "#000000",  None),
    ("ieung_font",     "'ㅇ' 문단 기본 글꼴",   "select", "휴먼명조", FONT_NAMES),
    ("ieung_color",    "'ㅇ' 문단 기본 글자색", "color",  "#000000",  None),
    ("dash_font",      "'-' 문단 기본 글꼴",    "select", "휴먼명조", FONT_NAMES),
    ("dash_color",     "'-' 문단 기본 글자색",  "color",  "#000000",  None),
    ("asterisk_font",  "'*' 문단 기본 글꼴",    "select", "맑은 고딕", FONT_NAMES),
    ("asterisk_color", "'*' 문단 기본 글자색",  "color",  "#000000",  None),
]

_DEFAULTS = {key: default for key, _, _, default, _ in FIELDS}
_cache = None   # 설정값 메모리 캐시
_on_change_callbacks = []   # 저장될 때 호출할 콜백들


# ─────────────────────────────────────────────
# 파일 입출력
# ─────────────────────────────────────────────

def load_settings():
    """settings.txt 를 읽어 dict 로 반환. 없으면 기본값. 캐시 사용."""
    global _cache
    if _cache is not None:
        return _cache

    values = dict(_DEFAULTS)
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    key, val = key.strip(), val.strip()
                    if key in _DEFAULTS:
                        values[key] = val
        except Exception as e:
            print(f"⚠️  설정 파일 읽기 실패: {e} → 기본값 사용")

    _cache = values
    return values


def register_on_change(callback):
    """설정이 저장될 때마다 호출될 콜백을 등록한다."""
    _on_change_callbacks.append(callback)


def notify_change():
    """등록된 콜백을 실행한다(서식 유형이 바뀌었을 때 paraStyle.py 가 부른다)."""
    for cb in _on_change_callbacks:
        try:
            cb()
        except Exception as e:
            print(f"⚠️  설정 변경 콜백 실행 실패: {e}")


def save_settings(values):
    """dict 를 settings.txt 에 저장하고 캐시 갱신 + 등록된 콜백 실행."""
    global _cache
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            f.write("# HWP 도우미 설정 파일 — 직접 수정 가능 (key=value)\n")
            for key, label, kind, default, choices in FIELDS:
                f.write(f"{key}={values.get(key, default)}\n")
        _cache = dict(values)
        print(f"✅ 설정 저장 완료: {SETTINGS_PATH}")

        notify_change()                      # ← 저장 직후 콜백 실행

        return True
    except Exception as e:
        print(f"❌ 설정 저장 실패: {e}")
        messagebox.showerror("설정 저장 실패", str(e))
        return False


def get_setting(key):
    """다른 모듈에서 설정값 하나를 읽을 때 사용.
    ㅁ·ㅇ·-·* 문단의 글꼴·글자색(mieum_font 등)은 지금 고른 문단 서식 유형의 값이다."""
    try:
        import paraStyle
        if key in paraStyle.LEGACY_KEYS:
            return paraStyle.legacy_value(key)
    except Exception as e:
        print(f"⚠️  문단 서식 유형 읽기 실패 → settings.txt 값 사용: {e}")
    return load_settings().get(key, _DEFAULTS.get(key))


# ─────────────────────────────────────────────
# 설정 창 — '문단 서식 유형'
# ─────────────────────────────────────────────

# 색 (밝은 회색 바탕 + 흰 카드 + 파랑 강조)
BG = "#F3F5F8"           # 창 바탕
CARD_BG = "#FFFFFF"      # 카드
BORDER = "#E2E6EC"       # 카드 테두리·구분선
ACCENT = "#2563EB"       # 강조(선택·주 버튼)
ACCENT_DARK = "#1D4ED8"
ACCENT_SOFT = "#EAF1FE"  # 선택된 목록 줄·칩 바탕
LABEL_FG = "#1F2937"     # 본문 글자
SUB_FG = "#6B7280"       # 보조 글자
MUTED_FG = "#9CA3AF"     # 흐린 글자
OK_FG = "#047857"        # '사용 중' 글자
OK_BG = "#D1FAE5"
WARN_FG = "#B45309"      # '저장 안 됨'·잠금 안내
WARN_BG = "#FEF3C7"
HOVER_BG = "#F5F7FA"
# 유형 목록 묶음 — (점 색, 묶음 바탕, 묶음 테두리, 마우스 올림)
GROUP_STYLES = {
    "builtin": ("#3B82F6", "#F5F8FE", "#E1EAFB", "#EAF1FD"),   # 기본 유형: 파랑
    "user":    ("#F59E0B", "#FFFBF3", "#F6E7C8", "#FDF3DF"),   # 사용자 유형: 주황
}

UI_FONT = "맑은 고딕"

PV_W, PV_H = 270, 34   # 번호박스 미리보기 그림 크기(px)
LEFT_W = 270           # 왼쪽 유형 목록 폭(px) — 아래 버튼 글자가 길면 열 때 더 넓힌다

_settings_win = None   # 현재 열려 있는 설정 창(중복 오픈 방지용)


def _chip(parent, text, fg, bg, size=8, bold=False, padx=6, pady=1):
    """작은 둥근 느낌의 꼬리표(칩)."""
    return tk.Label(parent, text=text, font=(UI_FONT, size, "bold" if bold else "normal"),
                    fg=fg, bg=bg, padx=padx, pady=pady)


def _flat_button(parent, text, command, kind="secondary", **kw):
    """평평한 버튼. kind: primary(파랑) / secondary(회색 테두리) / ghost(글자만)."""
    styles = {
        "primary":   dict(bg=ACCENT, fg="white", activebackground=ACCENT_DARK,
                          activeforeground="white", hl=ACCENT),
        "secondary": dict(bg=CARD_BG, fg=LABEL_FG, activebackground=HOVER_BG,
                          activeforeground=LABEL_FG, hl=BORDER),
        "ghost":     dict(bg=CARD_BG, fg=SUB_FG, activebackground=HOVER_BG,
                          activeforeground=LABEL_FG, hl=CARD_BG),
    }[kind]
    hl = styles.pop("hl")
    font = kw.pop("font", (UI_FONT, 9, "bold" if kind == "primary" else "normal"))
    b = tk.Button(parent, text=text, command=command, relief="flat", bd=0, cursor="hand2",
                  highlightthickness=1, highlightbackground=hl, highlightcolor=hl,
                  padx=kw.pop("padx", 14), pady=kw.pop("pady", 6), font=font,
                  disabledforeground=MUTED_FG, **styles, **kw)
    return b


def _bring_to_front(win):
    """창을 맨 앞으로 한 번 올리고 포커스를 준다. 늘 위에 두지는 않는다.
    (잠깐 topmost 로 올렸다가 곧 풀어서, 다른 프로그램을 누르면 그 프로그램이 앞으로 온다)"""
    try:
        win.deiconify()
        win.lift()
        win.attributes("-topmost", True)
        win.focus_force()
        win.after(300, lambda: win.winfo_exists() and win.attributes("-topmost", False))
    except tk.TclError:
        pass


def open_font_settings():
    """'문단 서식 유형' 창을 연다(메뉴의 예전 '설정' 자리). 이미 열려 있으면 앞으로.

    왼쪽: 유형 목록(기본 제공 / 사용 중 꼬리표)
    오른쪽: 고른 유형의 제목박스·번호박스와 ㅁ·ㅇ·-·* 문단의 글꼴·크기·색 (+ 미리보기)
            — '규정 문서 작성' 계열이면 조·항·호·목 서식 화면(ruleDocPanel)으로 바뀐다
    기본 제공 유형은 고칠 수 없고, [복제]해서 내 유형으로 고쳐 쓴다."""
    global _settings_win
    import paraStyle as ps
    from tkinter import simpledialog
    from _02_outline_ruleDoc.ruleDocPanel import RuleDocPanel   # '규정 문서 작성' 편집 화면

    try:
        from _00_common.constants import NUMBER_BOX_COLOR
    except Exception:
        NUMBER_BOX_COLOR = {}

    if _settings_win is not None and _settings_win.winfo_exists():
        _bring_to_front(_settings_win)
        return

    win = tk.Toplevel()
    _settings_win = win
    win.title("문단 서식 유형")
    win.configure(bg=BG)
    win.resizable(False, False)

    state = {"name": ps.get_active_name(), "dirty": False, "loading": False, "names": [],
             "rule_doc": False}      # rule_doc: 지금 고른 유형이 '규정 문서 작성' 계열인지

    sym_labels = [label for _, label in ps.IEUNG_SYMBOLS]
    sym_by_label = {label: value for value, label in ps.IEUNG_SYMBOLS}
    label_by_sym = {value: label for value, label in ps.IEUNG_SYMBOLS}
    rows = {}            # 문단(ㅁ·ㅇ·-·*)
    box_rows = {}        # 제목박스·번호박스
    editables = []       # (위젯, 고칠 수 있을 때 state)
    mode_var = tk.StringVar(value="table")

    def can_edit():
        return not ps.is_builtin(state["name"])

    # ════════════════ 헤더 ════════════════
    header = tk.Frame(win, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
    header.pack(fill="x")
    hin = tk.Frame(header, bg=CARD_BG)
    hin.pack(fill="x", padx=24, pady=(16, 14))
    tk.Label(hin, text="ㅁㅇ-", font=(UI_FONT, 14, "bold"), fg="white", bg=ACCENT,
             padx=8, pady=4).pack(side="left", padx=(0, 12))
    htxt = tk.Frame(hin, bg=CARD_BG)
    htxt.pack(side="left")
    tk.Label(htxt, text="문단 서식 유형", font=(UI_FONT, 14, "bold"), fg=LABEL_FG,
             bg=CARD_BG).pack(anchor="w")
    header_sub = tk.Label(htxt, text="", font=(UI_FONT, 9), fg=SUB_FG, bg=CARD_BG)
    header_sub.pack(anchor="w", pady=(2, 0))
    HEADER_REPORT = "제목박스·번호박스와 1., ㅁ, ㅇ, -, * 문단에 쓸 글꼴·크기·색 설정"
    HEADER_RULE = "규정 문서(편·장·절, 조·항·호·목, 부칙)의 글꼴·크기·정렬·들여쓰기 설정"
    active_box = tk.Frame(hin, bg=CARD_BG)
    active_box.pack(side="right")
    tk.Label(active_box, text="지금 사용 중", font=(UI_FONT, 8), fg=SUB_FG,
             bg=CARD_BG).pack(anchor="e")
    active_chip = _chip(active_box, "", OK_FG, OK_BG, size=10, bold=True, padx=10, pady=3)
    active_chip.pack(anchor="e", pady=(2, 0))

    body = tk.Frame(win, bg=BG)
    body.pack(fill="both", expand=True, padx=20, pady=16)

    # ════════════════ 왼쪽: 유형 목록 ════════════════
    left = tk.Frame(body, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1, width=LEFT_W)
    left.pack(side="left", fill="y")
    left.pack_propagate(False)
    list_frame = tk.Frame(left, bg=CARD_BG)       # 기본 유형 / 사용자 유형 묶음이 들어간다
    list_frame.pack(fill="both", expand=True, pady=(16, 0))

    tk.Frame(left, bg=BORDER, height=1).pack(fill="x", padx=12, pady=(6, 8))
    list_btns = tk.Frame(left, bg=CARD_BG)
    list_btns.pack(fill="x", padx=12, pady=(0, 14))

    # ════════════════ 오른쪽 ════════════════
    right = tk.Frame(body, bg=BG)
    right.pack(side="left", fill="both", expand=True, padx=(16, 0))

    title_row = tk.Frame(right, bg=BG)
    title_row.pack(fill="x", pady=(0, 10))
    title_label = tk.Label(title_row, text="", font=(UI_FONT, 15, "bold"), fg=LABEL_FG, bg=BG)
    title_label.pack(side="left")
    lock_chip = _chip(title_row, "", WARN_FG, WARN_BG, size=9, padx=10, pady=3)

    # 보고서 유형(제목박스·번호박스 + 문단) 화면과 규정 문서 화면 — 고른 유형에 따라 하나만 보인다
    report_frame = tk.Frame(right, bg=BG)
    report_frame.pack(fill="x")

    def card(parent, title, caption):
        c = tk.Frame(parent, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
        c.pack(fill="x", pady=(0, 12))
        head = tk.Frame(c, bg=CARD_BG)
        head.pack(fill="x", padx=18, pady=(14, 2))
        tk.Label(head, text=title, font=(UI_FONT, 11, "bold"), fg=LABEL_FG, bg=CARD_BG
                 ).pack(side="left")
        cap = tk.Label(c, text=caption, font=(UI_FONT, 8), fg=SUB_FG, bg=CARD_BG,
                       justify="left", anchor="w", wraplength=660)
        cap.pack(fill="x", padx=18, pady=(0, 8))
        grid = tk.Frame(c, bg=CARD_BG)
        grid.pack(fill="x", padx=18, pady=(0, 14))
        return c, head, cap, grid

    def mark_dirty(*_):
        if not state["loading"]:
            state["dirty"] = True
            show_dirty()

    def col_header(grid, texts):
        for col, text in enumerate(texts):
            tk.Label(grid, text=text, font=(UI_FONT, 8), fg=MUTED_FG, bg=CARD_BG
                     ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0),
                            pady=(0, 6))
        tk.Frame(grid, bg=BORDER, height=1).grid(row=1, column=0, columnspan=len(texts),
                                                sticky="ew", pady=(0, 4))

    def font_size_widgets(grid, r, row):
        row["font"] = tk.StringVar()
        fcb = ttk.Combobox(grid, textvariable=row["font"], values=ps.FONT_NAMES, width=13,
                           font=(UI_FONT, 9))
        fcb.grid(row=r, column=2, sticky="w", padx=(8, 0), pady=5)
        row["size"] = tk.StringVar()
        sp = tk.Spinbox(grid, from_=8, to=40, increment=1, textvariable=row["size"], width=5,
                        font=(UI_FONT, 9), justify="center", relief="flat",
                        highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
                        buttonbackground=CARD_BG, disabledbackground="#F9FAFB",
                        disabledforeground=MUTED_FG)
        sp.grid(row=r, column=3, sticky="w", padx=(8, 0), pady=5)
        row["font"].trace_add("write", mark_dirty)
        row["size"].trace_add("write", mark_dirty)
        editables.extend([(fcb, "normal"), (sp, "normal")])

    def symbol_chip(grid, r, text):
        _chip(grid, text, ACCENT_DARK, ACCENT_SOFT, size=10, bold=True, padx=8, pady=2
              ).grid(row=r, column=0, sticky="w", pady=5)

    def preview_label(grid, r):
        lb = tk.Label(grid, text="", bg=CARD_BG, anchor="w", width=16)
        lb.grid(row=r, column=6, sticky="w", padx=(14, 0), pady=5)
        return lb

    def swatch(parent, command, width=3):
        """누르면 색을 고르는 색 견본."""
        sw = tk.Label(parent, text="", width=width, bg="#000000", cursor="hand2",
                      highlightbackground=BORDER, highlightthickness=1)
        sw.bind("<Button-1>", lambda e: command() if can_edit() else None)
        return sw

    # ── 카드 ①: 제목박스·번호박스 ──
    box_card, box_head, box_cap, box_grid = card(report_frame, "제목박스 · 번호박스", "")

    # 방식 고르기(세그먼트 버튼)
    seg = tk.Frame(box_head, bg=BORDER, padx=1, pady=1)
    seg.pack(side="right")
    seg_btns = {}

    def set_mode(value):
        if can_edit() and mode_var.get() != value:
            mode_var.set(value)

    for value, label in ps.BOX_MODES:
        short = "표" if value == "table" else "문단 테두리 · AI 친화(시범)"
        b = tk.Label(seg, text=short, font=(UI_FONT, 9), padx=12, pady=4, cursor="hand2")
        b.pack(side="left", padx=(0 if value == "table" else 1, 0))
        b.bind("<Button-1>", lambda e, v=value: set_mode(v))
        seg_btns[value] = b
    tk.Label(box_head, text="만드는 방식", font=(UI_FONT, 8), fg=SUB_FG, bg=CARD_BG
             ).pack(side="right", padx=(0, 8))

    box_color_header = tk.StringVar(value="박스색")
    col_header(box_grid, ("키워드", "입력", "글꼴", "크기", "", "배경 면색", "미리보기"))
    tk.Label(box_grid, textvariable=box_color_header, font=(UI_FONT, 8), fg=MUTED_FG,
             bg=CARD_BG).grid(row=0, column=4, sticky="w", padx=(8, 0), pady=(0, 6))

    box_symbols = {"title": "제목박스", "underbar": "_", "mieum_underbar": "ㅁ_",
                   "equal": "=", "mieum_equal": "ㅁ="}
    box_names = {"title": "+ 제목", "underbar": "+ 숫자 + 내용", "mieum_underbar": "+ 숫자 + 내용",
                 "equal": "+ 숫자 + 내용", "mieum_equal": "+ 숫자 + 내용"}
    def bg_applies(key):
        return ps.bg_applies(key, mode_var.get())

    def table_bg_hex(key, name):
        """표 방식에서 실제로 칠해지는 연한 배경색(미리보기·견본용)."""
        if key == "mieum_equal":
            return _hex((0xF0, 0xE6, 0xF4) if name == "보라" else _light(_dark(name)))
        return _hex(EQUAL_BOX_BG.get(name) or _light(_dark(name)))

    def show_bg(key):
        """배경 면색 칸 — [넣음/뺌] 꼬리표 + 색 견본."""
        row = box_rows[key]
        applies = bg_applies(key)
        on = row["bg_on"].get()
        edit = can_edit() and applies
        if not applies:
            row["bg_toggle"].config(text="—", bg=CARD_BG, fg=MUTED_FG, cursor="arrow")
            row["bg_swatch"].config(bg=CARD_BG, highlightthickness=0, cursor="arrow")
            return
        row["bg_toggle"].config(text="넣음" if on else "뺌",
                                bg=ACCENT_SOFT if on else "#F3F4F6",
                                fg=ACCENT_DARK if on else SUB_FG,
                                cursor="hand2" if edit else "arrow")
        # 배경색은 표·문단 테두리 모두 박스색에 맞춘 연한 색(고르지 않음 — 견본은 보기용)
        row["bg_swatch"].config(bg=table_bg_hex(key, row["color"].get()) if on else CARD_BG,
                                highlightthickness=1 if on else 0, cursor="arrow")

    for r, (key, label) in enumerate(ps.BOXES, start=2):
        symbol_chip(box_grid, r, box_symbols.get(key, key))
        tk.Label(box_grid, text=box_names.get(key, label), font=(UI_FONT, 9), fg=LABEL_FG,
                 bg=CARD_BG).grid(row=r, column=1, sticky="w", padx=(8, 0))
        row = {}
        font_size_widgets(box_grid, r, row)
        row["color"] = tk.StringVar()
        cf = tk.Frame(box_grid, bg=CARD_BG)
        cf.grid(row=r, column=4, sticky="w", padx=(8, 0))
        row["color_dot"] = tk.Label(cf, text="●", font=(UI_FONT, 11), bg=CARD_BG)
        row["color_dot"].pack(side="left", padx=(0, 2))
        ccb = ttk.Combobox(cf, textvariable=row["color"], values=ps.BOX_COLOR_NAMES,
                           state="readonly", width=5, font=(UI_FONT, 9))
        ccb.pack(side="left")
        row["color"].trace_add("write", mark_dirty)
        editables.append((ccb, "readonly"))

        bf = tk.Frame(box_grid, bg=CARD_BG)
        bf.grid(row=r, column=5, sticky="w", padx=(8, 0))
        row["bg"] = tk.StringVar(value=ps.BG_COLOR_DEFAULT)
        row["bg_on"] = tk.BooleanVar(value=False)

        def toggle_bg(key=key, row=row):
            if can_edit() and bg_applies(key):
                row["bg_on"].set(not row["bg_on"].get())

        row["bg_toggle"] = tk.Label(bf, text="뺌", width=4, font=(UI_FONT, 8, "bold"), pady=2)
        row["bg_toggle"].pack(side="left")
        row["bg_toggle"].bind("<Button-1>", lambda e, f=toggle_bg: f())
        row["bg_swatch"] = tk.Label(bf, text="", width=3, bg=CARD_BG,
                                    highlightbackground=BORDER, highlightthickness=0)
        row["bg_swatch"].pack(side="left", padx=(6, 0), ipady=2)
        for v in ("bg", "bg_on"):
            row[v].trace_add("write", lambda *_, k=key: (show_bg(k), mark_dirty(),
                                                         update_previews()))
        row["color"].trace_add("write", lambda *_, k=key: show_bg(k))
        row["preview"] = tk.Canvas(box_grid, width=PV_W, height=PV_H, bg=CARD_BG,
                                   highlightthickness=0, bd=0)
        row["preview"].grid(row=r, column=6, sticky="w", padx=(14, 0), pady=3)
        for v in ("font", "size", "color"):
            row[v].trace_add("write", lambda *_: update_previews())
        box_rows[key] = row

    def refresh_bg_state():
        for key in box_rows:
            show_bg(key)

    def on_mode_change(*_):
        border = mode_var.get() == "border"
        for value, b in seg_btns.items():
            on = value == mode_var.get()
            b.config(bg=ACCENT if on else CARD_BG, fg="white" if on else SUB_FG,
                     font=(UI_FONT, 9, "bold" if on else "normal"),
                     cursor="hand2" if can_edit() else "arrow")
        box_cap.config(text=(
            "(사용법) 키워드 입력 + 번호입력 + 내용을 입력 후  ctrl+0\n"
            "(문단 테두리 방식) 표 방식이 아닌 문단 테두리 방식으로 AI가 문서 이해하는데 문제 없음"
            if border else
            "(사용법) 키워드 입력 + 번호입력 + 내용을 입력 후  ctrl+0\n"
            "(표 방식) 표를 이용하여 제목박스 및 번호박스 생성"))
        refresh_bg_state()
        update_previews()
        mark_dirty()

    mode_var.trace_add("write", on_mode_change)

    # ── 카드 ②: 문단 ──
    _, _, _, para_grid = card(report_frame, "문단", "(사용법) 키워드 입력 + 내용 입력 + Ctrl+0")
    col_header(para_grid, ("키워드", "기호", "글꼴", "크기", "글자색", "앞 칸", "미리보기"))
    level_chips = {"number": "1. / 2. …", "mieum": "ㅁ / ㅁ1 / ㅁ1.", "ieung": "ㅇ / ㅇ1 / ㅇ1.", "dash": "-", "asterisk": "*"}
    fixed_symbols = {"number": "1.", "mieum": "□", "dash": "-", "asterisk": "*"}
    para_samples = {"number": "추진계획", "mieum": "추진 배경", "ieung": "세부 내용", "dash": "하위 항목",
                    "asterisk": "참고 사항"}

    for r, (key, label) in enumerate(ps.LEVELS, start=2):
        symbol_chip(para_grid, r, level_chips[key])
        row = {}
        if key == "ieung":
            row["symbol"] = tk.StringVar()
            cb = ttk.Combobox(para_grid, textvariable=row["symbol"], values=sym_labels,
                              state="readonly", width=15, font=(UI_FONT, 9))
            cb.grid(row=r, column=1, sticky="w", padx=(8, 0))
            row["symbol"].trace_add("write", mark_dirty)
            row["symbol"].trace_add("write", lambda *_: update_previews())
            editables.append((cb, "readonly"))
        else:
            tk.Label(para_grid, text=fixed_symbols[key], font=(UI_FONT, 10), fg=LABEL_FG,
                     bg=CARD_BG).grid(row=r, column=1, sticky="w", padx=(12, 0))
        font_size_widgets(para_grid, r, row)

        # 기호 앞 띄어쓰기 칸 수 — * 는 '앞 문단 + N칸', 1. 은 입력한 그대로(설정 없음)
        inf = tk.Frame(para_grid, bg=CARD_BG)
        inf.grid(row=r, column=5, sticky="w", padx=(8, 0))
        if key in ps.INDENT_DEFAULTS:
            if key == "asterisk":
                tk.Label(inf, text="앞문단+", font=(UI_FONT, 8), fg=SUB_FG, bg=CARD_BG
                         ).pack(side="left", padx=(0, 2))
            row["indent"] = tk.StringVar(value=str(ps.INDENT_DEFAULTS[key]))
            isp = tk.Spinbox(inf, from_=0, to=ps.INDENT_MAX, increment=1, textvariable=row["indent"],
                             width=3, font=(UI_FONT, 9), justify="center", relief="flat",
                             highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
                             buttonbackground=CARD_BG, disabledbackground="#F9FAFB",
                             disabledforeground=MUTED_FG)
            isp.pack(side="left")
            row["indent"].trace_add("write", mark_dirty)
            row["indent"].trace_add("write", lambda *_: update_previews())
            editables.append((isp, "normal"))
        else:
            tk.Label(inf, text="—", font=(UI_FONT, 9), fg=MUTED_FG, bg=CARD_BG).pack(side="left")

        cf = tk.Frame(para_grid, bg=CARD_BG)
        cf.grid(row=r, column=4, sticky="w", padx=(8, 0))
        row["color"] = tk.StringVar(value="#000000")
        row["color_on"] = tk.BooleanVar(value=True)    # False = Ctrl+0 때 글자색을 바꾸지 않음

        def toggle_color(row=row):
            if can_edit():
                row["color_on"].set(not row["color_on"].get())

        row["color_toggle"] = tk.Label(cf, text="적용", width=8, font=(UI_FONT, 8, "bold"), pady=2)
        row["color_toggle"].pack(side="left", padx=(0, 6))
        row["color_toggle"].bind("<Button-1>", lambda e, f=toggle_color: f())

        def pick(row=row):
            if not row["color_on"].get():
                return
            picked = colorchooser.askcolor(color=row["color"].get(), title="글자색 선택", parent=win)
            if picked[1]:
                row["color"].set(picked[1].upper())

        row["swatch"] = swatch(cf, pick)
        row["swatch"].pack(side="left", ipady=3)
        row["hex"] = tk.Label(cf, text="", font=("Consolas", 8), fg=SUB_FG, bg=CARD_BG)
        # (색 코드 글자는 '앞 칸' 열 자리를 위해 화면에 두지 않는다 — 색은 견본으로 보인다)

        def on_color(*_, row=row):
            on = row["color_on"].get()
            edit = can_edit()
            row["color_toggle"].config(text="적용" if on else "적용 안 함",
                                       bg=ACCENT_SOFT if on else "#F3F4F6",
                                       fg=ACCENT_DARK if on else SUB_FG,
                                       cursor="hand2" if edit else "arrow")
            row["swatch"].config(bg=row["color"].get() if on else "#F3F4F6",
                                 cursor="hand2" if (edit and on) else "arrow")
            row["hex"].config(text=row["color"].get() if on else "색 유지",
                              fg=SUB_FG if on else MUTED_FG)
            mark_dirty()
            update_previews()

        row["color"].trace_add("write", on_color)
        row["color_on"].trace_add("write", on_color)
        row["preview"] = preview_label(para_grid, r)
        for v in ("font", "size"):
            row[v].trace_add("write", lambda *_: update_previews())
        rows[key] = row

    # ── 규정 문서 작성 화면(처음에는 숨겨 둠) ──
    rule_panel = RuleDocPanel(right, mark_dirty=lambda: mark_dirty())

    def show_kind(rule_doc):
        """고른 유형에 맞는 화면만 보이게 한다."""
        state["rule_doc"] = rule_doc
        header_sub.config(text=HEADER_RULE if rule_doc else HEADER_REPORT)
        if rule_doc:
            report_frame.pack_forget()
            rule_panel.pack(fill="x")
        else:
            rule_panel.pack_forget()
            report_frame.pack(fill="x")
        keep_on_screen()

    def keep_on_screen():
        """화면 종류가 바뀌어 창 높이가 달라져도 창 아래가 모니터 밖으로 나가지 않게 올린다."""
        try:
            win.update_idletasks()
            h = win.winfo_reqheight()
            x, y = win.winfo_x(), win.winfo_y()
            bottom_limit = win.winfo_screenheight() - 48          # 작업표시줄 정도 남김
            if y + h > bottom_limit:
                win.geometry(f"+{x}+{max(0, bottom_limit - h)}")
        except tk.TclError:
            pass

    # ── 미리보기 ──
    def _pv_font(row, cap=13):
        try:
            size = float(row["size"].get())
        except ValueError:
            size = 10
        return (row["font"].get() or UI_FONT, max(8, min(int(round(size)), cap)))

    # ── 번호박스 미리보기: 실제 만드는 코드와 같은 규칙으로 칸·배경·선·글자를 그린다 ──
    try:
        from _02_outline.numberBoxEqual import EQUAL_BOX_BG
    except Exception:
        EQUAL_BOX_BG = {}

    def _hex(rgb):
        return "#%02X%02X%02X" % tuple(rgb)

    def _dark(name):
        return NUMBER_BOX_COLOR.get(name) or NUMBER_BOX_COLOR.get("파랑") or (0x1F, 0x5E, 0x99)

    def _light(rgb, factor=0.88):
        return tuple(int(c + (255 - c) * factor) for c in rgb)

    def _draw_box(cv, key, border, row, name):
        cv.delete("all")
        W, H = PV_W, PV_H
        try:
            pt = float(row["size"].get())
        except ValueError:
            pt = 16
        family = row["font"].get() or UI_FONT
        font = (family, max(8, min(int(round(pt * 0.72)), 15)))
        bold_font = (family, font[1], "bold")
        number, title = "1", "추진계획"
        bg_on = row["bg_on"].get() and ps.bg_applies(key)
        dark = _hex(_dark(name))
        bg = table_bg_hex(key, name) if bg_on else ""
        mid = H // 2

        def text(x, t, color, f=font, anchor="w"):
            cv.create_text(x, mid, text=t, font=f, fill=color, anchor=anchor)

        def hline(y, color, w):
            cv.create_line(0, y, W, y, fill=color, width=w)

        if border:              # ── 문단 테두리 방식: 색은 표와 같고(선·번호=박스색, 배경=연한 색) 글자는 검정 ──
            if key == "title":
                hline(2, dark, 3)
                hline(H - 3, dark, 3)
                text(W // 2, "제목박스", "#000000", anchor="center")
                return
            if bg:
                cv.create_rectangle(0, 3, W, H - 3, fill=bg, width=0)
            if key in ("equal", "mieum_equal"):
                hline(3, dark, 2)
            hline(H - 3, dark, 2)
            if key in ("underbar", "equal"):
                text(6, f"{number}. {title}", "#000000")
            else:                                       # 네모 숫자(박스색) + 제목(검정)
                s = font[1] + 6
                cv.create_rectangle(6, mid - s // 2, 6 + s, mid + s // 2, outline=dark, width=1)
                cv.create_text(6 + s / 2, mid, text=number, font=font, fill=dark)
                text(6 + s + 8, title, "#000000")
            return

        # ── 표 방식 ──
        if key == "title":
            hline(3, dark, 4)
            hline(H - 3, dark, 4)
            text(W // 2, "제목박스", "#000000", anchor="center")
        elif key == "underbar":
            if bg_on:
                cv.create_rectangle(0, 2, W, H - 3, fill=table_bg_hex(key, name), width=0)
            hline(H - 3, dark, 2)
            text(8, f"{number}. {title}", "#000000")
        elif key == "equal":
            if bg_on:
                cv.create_rectangle(0, 3, W, H - 3, fill=table_bg_hex(key, name), width=0)
            hline(3, dark, 2)
            hline(H - 3, dark, 2)
            text(8, f"{number}. {title}", "#000000")
        else:                                           # ㅁ_ · ㅁ= : 번호칸 + 여백 + 제목칸
            nw = 30
            cv.create_rectangle(0, 3, nw, H - 3, fill=dark, width=0)
            cv.create_text(nw / 2, mid, text=number, font=bold_font, fill="white")
            tx = nw + 6
            if key == "mieum_equal":
                if bg_on:
                    cv.create_rectangle(tx, 3, W, H - 3, fill=table_bg_hex(key, name), width=0)
                cv.create_line(tx, 3, W, 3, fill=dark, width=2)
                cv.create_line(tx, H - 3, W, H - 3, fill=dark, width=2)
            else:
                cv.create_line(tx, H - 3, W, H - 3, fill=dark, width=1)
            text(tx + 6, title, "#000000")

    def _indent_of(row):
        try:
            return max(0, min(ps.INDENT_MAX, int(row["indent"].get())))
        except (TypeError, ValueError):
            return 0

    def update_previews():
        border = mode_var.get() == "border"
        for key, row in box_rows.items():
            name = row["color"].get()
            dot = _hex(_dark(name))
            row["color_dot"].config(fg=dot)
            _draw_box(row["preview"], key, border, row, name)
        for key, row in rows.items():
            sym = fixed_symbols.get(key) or sym_by_label.get(row["symbol"].get(), "ㅇ")
            fg = (row["color"].get() or "#000000") if row["color_on"].get() else "#000000"
            lead = " " * _indent_of(row) if "indent" in row else ""
            row["preview"].config(text=f"{lead}{sym} {para_samples[key]}", font=_pv_font(row), fg=fg)

    # ════════════════ 아래 막대 ════════════════
    footer = tk.Frame(win, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
    footer.pack(fill="x", side="bottom")
    fin = tk.Frame(footer, bg=CARD_BG)
    fin.pack(fill="x", padx=20, pady=12)
    dirty_label = tk.Label(fin, text="", font=(UI_FONT, 9), fg=WARN_FG, bg=CARD_BG)
    dirty_label.pack(side="left")

    def show_dirty():
        dirty_label.config(text="● 저장하지 않은 변경이 있습니다" if state["dirty"] and can_edit()
                           else "")

    # ════════════════ 목록 ════════════════
    import tkinter.font as tkfont

    def _ellipsis(text, font, room):
        """글자가 room(px)보다 길면 뒤를 줄이고 '…'를 붙인다(꼬리표를 가리지 않게)."""
        f = tkfont.Font(root=win, font=font)
        if room <= 0 or f.measure(text) <= room:
            return text
        while text and f.measure(text + "…") > room:
            text = text[:-1]
        return text + "…"

    def _tooltip(widget, text):
        """줄인 이름 위에 마우스를 올리면 전체 이름을 작게 보여 준다."""
        tip = {}

        def show(e):
            t = tk.Toplevel(widget)
            t.overrideredirect(True)
            t.geometry(f"+{e.x_root + 12}+{e.y_root + 12}")
            tk.Label(t, text=text, font=(UI_FONT, 9), bg="#111827", fg="white",
                     padx=8, pady=3).pack()
            tip["w"] = t

        def hide(e):
            if tip.get("w"):
                tip.pop("w").destroy()

        widget.bind("<Enter>", show, add="+")
        widget.bind("<Leave>", hide, add="+")

    def refresh_list(select=None):
        for w in list_frame.winfo_children():
            w.destroy()
        active = ps.get_active_name()
        active_chip.config(text=active)
        names = []
        target = select or state["name"]
        styles = ps.list_styles()

        def group(title, kind, count):
            """제목 줄(색 점 · 제목 · 개수) + 연한 바탕 칸. (칸 프레임, 바탕, 마우스색) 반환."""
            dot, gbg, gline, ghover = GROUP_STYLES[kind]
            head = tk.Frame(list_frame, bg=CARD_BG)
            head.pack(fill="x", padx=14, pady=(2, 6))
            tk.Label(head, text="●", font=(UI_FONT, 7), fg=dot, bg=CARD_BG).pack(side="left")
            tk.Label(head, text=title, font=(UI_FONT, 9, "bold"), fg=LABEL_FG, bg=CARD_BG
                     ).pack(side="left", padx=(5, 0))
            tk.Label(head, text=str(count), font=(UI_FONT, 8), fg=SUB_FG, bg=CARD_BG
                     ).pack(side="left", padx=(6, 0))
            box = tk.Frame(list_frame, bg=gbg, highlightthickness=1, highlightbackground=gline)
            box.pack(fill="x", padx=12, pady=(0, 14))
            tk.Frame(box, bg=gbg, height=3).pack(fill="x")
            return box, gbg, ghover

        def add_item(g, name, gbg, ghover):
            names.append(name)
            selected = name == target
            bgc = CARD_BG if selected else gbg      # 고른 줄은 흰 바탕 + 왼쪽 파란 줄
            item = tk.Frame(g, bg=bgc, cursor="hand2",
                            highlightthickness=1 if selected else 0, highlightbackground=BORDER)
            item.pack(fill="x", padx=4, pady=1)
            bar_ = tk.Frame(item, bg=ACCENT if selected else bgc, width=3)
            bar_.pack(side="left", fill="y")
            tags = []
            if name == active:
                tags.append(_chip(item, "사용 중", OK_FG, OK_BG))
            if ps.is_rule_doc(ps.get_style(name)):
                tags.append(_chip(item, "규정", ACCENT_DARK, ACCENT_SOFT))
            for t in reversed(tags):              # 꼬리표를 먼저 오른쪽에 — 이름이 길어도 안 가려짐
                t.pack(side="right", padx=(0, 8))
            lfont = (UI_FONT, 10, "bold" if selected else "normal")
            tag_w = sum(t.winfo_reqwidth() + 8 for t in tags)
            room = left.winfo_width() if left.winfo_width() > 1 else left["width"]
            room = int(room) - 34 - 3 - 20 - tag_w     # 묶음 여백·왼쪽 막대·글자 안쪽 여백
            lbl = tk.Label(item, text=_ellipsis(name, lfont, room), font=lfont,
                           fg=ACCENT_DARK if selected else LABEL_FG, bg=bgc, anchor="w",
                           padx=10, pady=6)
            lbl.pack(side="left", fill="x", expand=True)
            if lbl["text"] != name:
                _tooltip(lbl, name)
            widgets = [item, lbl] + tags

            def enter(e, ws=(item, lbl, bar_), sel=selected, h=ghover):
                if not sel:
                    for w in ws:
                        w.config(bg=h)

            def leave(e, ws=(item, lbl, bar_), sel=selected, b=bgc):
                if not sel:
                    for w in ws:
                        w.config(bg=b)

            for w in widgets:
                w.bind("<Button-1>", lambda e, n=name: on_select(n))
                w.bind("<Enter>", enter, add="+")
                w.bind("<Leave>", leave, add="+")

        builtins = [name for name, builtin in styles if builtin]
        users = [name for name, builtin in styles if not builtin]

        g1, bg1, hv1 = group("기본 유형", "builtin", len(builtins))
        for name in builtins:
            add_item(g1, name, bg1, hv1)
        tk.Frame(g1, bg=bg1, height=3).pack(fill="x")

        g2, bg2, hv2 = group("사용자 유형", "user", len(users))
        for name in users:
            add_item(g2, name, bg2, hv2)
        if not users:
            tk.Label(g2, text="아직 없습니다.\n아래 [복제해서 나만의 유형 만들기]로 만들어 보세요.",
                     font=(UI_FONT, 8), fg=MUTED_FG, bg=bg2, justify="left", anchor="w",
                     wraplength=200).pack(fill="x", padx=12, pady=(4, 6))
        tk.Frame(g2, bg=bg2, height=3).pack(fill="x")
        state["names"] = names

    def load_style(name):
        style = ps.get_style(name) or ps.get_active_style()
        state["loading"] = True
        state["name"] = style["name"]
        builtin = ps.is_builtin(style["name"])
        title_label.config(text=style["name"])
        if builtin:
            lock_chip.config(text="🔒 기본 제공 — [복제]해서 고쳐 쓰세요")
            lock_chip.pack(side="left", padx=(12, 0))
        else:
            lock_chip.pack_forget()
        for key, _ in ps.LEVELS:
            lv, row = style["levels"][key], rows[key]
            row["font"].set(lv["font"])
            row["size"].set(str(int(round(float(lv["size"])))))
            row["color"].set(lv["color"])
            row["color_on"].set(bool(lv.get("color_on", True)))
            if "indent" in row:
                row["indent"].set(str(ps.level_indent(style["levels"], key)))
            if "symbol" in row:
                row["symbol"].set(label_by_sym.get(lv.get("symbol", "ㅇ"), sym_labels[0]))
        mode_var.set(style.get("box_mode", "table"))
        for key, _ in ps.BOXES:
            b, row = style["boxes"][key], box_rows[key]
            row["font"].set(b["font"])
            row["size"].set(str(int(round(float(b["size"])))))
            row["color"].set(b["color"])
            row["bg"].set(b.get("bg") or ps.BG_COLOR_DEFAULT)
            row["bg_on"].set(bool(b.get("bg_on", ps.default_bg_on(key, style.get("box_mode", "table")))))
        for w, normal in editables:
            w.config(state="disabled" if builtin else normal)
        for row in rows.values():
            row["color_on"].set(row["color_on"].get())   # 꼬리표·견본·커서 다시 그리기
        for b in (rename_btn, delete_btn):
            b.config(state="disabled" if builtin else "normal")
        rule_doc = ps.is_rule_doc(style)
        if rule_doc:
            rule_panel.load(style.get("rule"))
            rule_panel.set_editable(not builtin)
        show_kind(rule_doc)
        state["loading"] = False
        state["dirty"] = False
        on_mode_change()          # 세그먼트·안내문·배경 버튼 상태 맞추기
        state["dirty"] = False
        show_dirty()
        update_previews()

    def read_font_size(row, label):
        try:
            size = float(row["size"].get())
        except ValueError:
            raise ValueError(f"{label}의 크기가 숫자가 아닙니다.")
        if not 5 <= size <= 72:
            raise ValueError(f"{label}의 크기는 5~72 사이로 적어 주세요.")
        size = int(round(size))          # 글자 크기는 1pt 단위
        font = row["font"].get().strip()
        if not font:
            raise ValueError(f"{label}의 글꼴이 비어 있습니다.")
        return font, size

    def collect():
        style = {"name": state["name"], "levels": {}, "boxes": {}, "box_mode": mode_var.get()}
        for key, label in ps.LEVELS:
            row = rows[key]
            font, size = read_font_size(row, label)
            lv = {"font": font, "size": size, "color": row["color"].get(),
                  "color_on": bool(row["color_on"].get())}
            if "indent" in row:
                try:
                    n = int(row["indent"].get())
                except ValueError:
                    raise ValueError(f"{label}의 앞 칸은 0~{ps.INDENT_MAX} 사이 숫자로 적어 주세요.")
                if not 0 <= n <= ps.INDENT_MAX:
                    raise ValueError(f"{label}의 앞 칸은 0~{ps.INDENT_MAX} 사이로 적어 주세요.")
                lv["indent"] = n
            if "symbol" in row:
                lv["symbol"] = sym_by_label.get(row["symbol"].get(), "ㅇ")
            style["levels"][key] = lv
        for key, label in ps.BOXES:
            row = box_rows[key]
            font, size = read_font_size(row, label)
            style["boxes"][key] = {"font": font, "size": size, "color": row["color"].get(),
                                   "bg": row["bg"].get() or ps.BG_COLOR_DEFAULT,
                                   "bg_on": bool(row["bg_on"].get())}
        if state["rule_doc"]:                       # 규정 문서 유형은 조문 서식도 함께 저장
            style["kind"] = "ruleDoc"
            style["rule"] = rule_panel.collect()
        return style

    def save_current(quiet=False):
        """고친 내용을 저장. 기본 제공 유형이거나 고친 게 없으면 그냥 True."""
        if ps.is_builtin(state["name"]) or not state["dirty"]:
            return True
        try:
            ps.save_style(collect())
        except (ValueError, OSError) as e:
            messagebox.showerror("저장 실패", str(e), parent=win)
            return False
        state["dirty"] = False
        show_dirty()
        if not quiet:
            print(f"✅ 서식 유형 저장: {state['name']}")
        return True

    def confirm_leave():
        """고친 내용이 있으면 저장할지 묻는다. 계속 진행해도 되면 True."""
        if not state["dirty"] or ps.is_builtin(state["name"]):
            return True
        ans = messagebox.askyesnocancel("저장", f"'{state['name']}'에서 고친 내용을 저장할까요?",
                                        parent=win)
        if ans is None:
            return False
        if ans:
            return save_current()
        state["dirty"] = False
        return True

    def on_select(name):
        if name == state["name"]:
            return
        if not confirm_leave():
            return
        refresh_list(name)
        load_style(name)

    # ── 목록 버튼 ──
    def on_duplicate():
        if not confirm_leave():
            return
        name = simpledialog.askstring("복제", "새 유형 이름:", parent=win,
                                      initialvalue=ps.unique_name(f"{state['name']} 복사본"))
        if not name or not name.strip():
            return
        name = name.strip()
        if name in state["names"]:
            messagebox.showwarning("복제", f"'{name}' 유형이 이미 있습니다.", parent=win)
            return
        try:
            ps.duplicate_style(state["name"], name)
        except (ValueError, OSError) as e:
            messagebox.showerror("복제 실패", str(e), parent=win)
            return
        refresh_list(name)
        load_style(name)

    def on_rename():
        if not confirm_leave():
            return
        new = simpledialog.askstring("이름 바꾸기", "새 이름:", parent=win, initialvalue=state["name"])
        if not new or new.strip() == state["name"]:
            return
        try:
            ps.rename_style(state["name"], new.strip())
        except (ValueError, OSError) as e:
            messagebox.showerror("이름 바꾸기 실패", str(e), parent=win)
            return
        refresh_list(new.strip())
        load_style(new.strip())

    def on_delete():
        if not messagebox.askyesno("삭제", f"'{state['name']}' 유형을 지울까요?", parent=win):
            return
        try:
            ps.delete_style(state["name"])
        except (ValueError, OSError) as e:
            messagebox.showerror("삭제 실패", str(e), parent=win)
            return
        state["dirty"] = False
        name = ps.get_active_name()
        refresh_list(name)
        load_style(name)

    def list_btn(text, cmd):
        return _flat_button(list_btns, text, cmd, kind="ghost", padx=6, pady=4,
                            font=(UI_FONT, 9), anchor="w")

    # 눈에 띄는 파란 버튼(누르는 곳임이 바로 보이게)
    dup_btn = _flat_button(list_btns, "＋  복제해서 나만의 유형 만들기", on_duplicate, kind="primary",
                           pady=8, font=(UI_FONT, 9, "bold"))
    dup_btn.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
    # 버튼 글자가 목록 폭보다 길면(글꼴·화면 배율에 따라) 목록을 그만큼 넓힌다
    win.update_idletasks()
    left.config(width=max(LEFT_W, dup_btn.winfo_reqwidth() + 2 * 12 + 4))
    rename_btn = list_btn("✎  이름 바꾸기", on_rename)
    rename_btn.grid(row=1, column=0, sticky="ew")
    delete_btn = list_btn("🗑  삭제", on_delete)
    delete_btn.grid(row=1, column=1, sticky="ew")
    for c in range(2):
        list_btns.columnconfigure(c, weight=1)

    # ── 아래 버튼 ──
    def on_use():
        if not save_current():
            return
        try:
            ps.set_active(state["name"])
        except (ValueError, OSError) as e:
            messagebox.showerror("적용 실패", str(e), parent=win)
            return
        refresh_list(state["name"])
        print(f"✅ 문단 서식 유형 사용: {state['name']}")
        if state["rule_doc"]:
            messagebox.showinfo(
                "규정 문서 작성",
                "이제 Ctrl+0 은 규정 문서 서식을 입힙니다.\n"
                "(제3조, ①, 1., 가. 등 문단 첫머리를 보고 판단)\n\n"
                "보고서(ㅁ·ㅇ·- 문단)로 돌아가려면 보고서 유형을 '이 유형 사용'으로 고르세요.",
                parent=win)

    def on_save():
        if ps.is_builtin(state["name"]) or not state["dirty"]:
            return
        if save_current():
            refresh_list(state["name"])

    def on_close():
        if not confirm_leave():
            return
        global _settings_win
        _settings_win = None
        win.destroy()

    _flat_button(fin, "이 유형 사용", on_use, kind="primary", padx=18).pack(side="right")
    _flat_button(fin, "저장", on_save, kind="secondary").pack(side="right", padx=(0, 8))
    _flat_button(fin, "닫기", on_close, kind="ghost").pack(side="right", padx=(0, 8))

    win.protocol("WM_DELETE_WINDOW", on_close)
    win.bind("<Escape>", lambda e: on_close())

    refresh_list(state["name"])
    load_style(state["name"])

    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    x = (win.winfo_screenwidth() - w) // 2
    y = max(0, (win.winfo_screenheight() - h) // 2)
    win.geometry(f"+{x}+{y}")      # 위치만 정한다 — 크기는 내용에 맞춰 저절로(안내문이 두 줄이 되어도 안 잘림)
    _bring_to_front(win)          # 처음 열 때만 맨 앞으로 — 늘 위에 두지는 않는다