"""
ruleDocPanel.py — '문단 서식 유형' 창(settings.py)의 오른쪽에 들어가는
'규정 문서 작성' 편집 화면.

    panel = RuleDocPanel(right, mark_dirty=mark_dirty)
    panel.load(style["rule"])          # 값 채우기
    panel.set_editable(False)          # 기본 제공 유형은 잠금
    rule = panel.collect()             # 저장할 값(잘못된 값이면 ValueError)

화면
    ┌ 규정 문서 작성 ───────────────────────────────────────────┐
    │ (사용법) …                                                 │
    │ 줄 간격 [230]%  장평 [100]%  자간 [0]%  1칸 [한 글자 폭▼]  ☐ 조 제목만 굵게 │
    │ 대상 | 첫머리 예 | 글꼴 | 크기 | 굵게 | 정렬 | 첫 줄 | 둘째 줄 │
    │ …                                                          │
    └───────────────────────────────────────────────────────────┘
"""

import tkinter as tk
from tkinter import ttk

from . import ruleDocStyle as rds

# settings.py 와 같은 색
BG = "#F3F5F8"
CARD_BG = "#FFFFFF"
BORDER = "#E2E6EC"
ACCENT = "#2563EB"
ACCENT_DARK = "#1D4ED8"
ACCENT_SOFT = "#EAF1FE"
LABEL_FG = "#1F2937"
SUB_FG = "#6B7280"
MUTED_FG = "#9CA3AF"
UI_FONT = "맑은 고딕"

USAGE = ("(사용법) 조문 작성 규칙대로 문단 첫머리를 쓰고 내용을 입력한 뒤 Ctrl+0 — 첫머리 모양을 보고 "
         "단계를 판단해 서식을 입힙니다. 항 번호는 'ㅇ1', 'ㅇ2'로 쓰면 ①, ②로 바꿉니다.\n"
         "(기준) 국가인권위원회 규정문서 작성 지침 — 칸 수는 좌측 기준선에서 띄우는 거리입니다.")


def _spin(parent, var, lo, hi, width=4):
    return tk.Spinbox(parent, from_=lo, to=hi, increment=1, textvariable=var, width=width,
                      font=(UI_FONT, 9), justify="center", relief="flat",
                      highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT,
                      buttonbackground=CARD_BG, disabledbackground="#F9FAFB",
                      disabledforeground=MUTED_FG)


class RuleDocPanel(tk.Frame):

    def __init__(self, parent, mark_dirty=None):
        super().__init__(parent, bg=BG)
        self._mark_dirty = mark_dirty or (lambda *a: None)
        self._editables = []       # (위젯, 고칠 수 있을 때 state)
        self._rows = {}
        self._editable = True

        card = tk.Frame(self, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", pady=(0, 12))
        head = tk.Frame(card, bg=CARD_BG)
        head.pack(fill="x", padx=18, pady=(14, 2))
        tk.Label(head, text="규정 문서 작성", font=(UI_FONT, 11, "bold"), fg=LABEL_FG,
                 bg=CARD_BG).pack(side="left")
        tk.Label(head, text="규정", font=(UI_FONT, 8, "bold"), fg=ACCENT_DARK, bg=ACCENT_SOFT,
                 padx=6, pady=1).pack(side="left", padx=(8, 0))
        tk.Label(card, text=USAGE, font=(UI_FONT, 8), fg=SUB_FG, bg=CARD_BG, justify="left",
                 anchor="w", wraplength=660).pack(fill="x", padx=18, pady=(0, 8))

        # ── 공통 값 ──
        common = tk.Frame(card, bg=CARD_BG)
        common.pack(fill="x", padx=18, pady=(0, 8))
        self.v_line = tk.StringVar()
        self.v_ratio = tk.StringVar()
        self.v_spacing = tk.StringVar()
        self.v_unit = tk.StringVar()
        self.v_bold_title = tk.BooleanVar()

        def lab(text):
            tk.Label(common, text=text, font=(UI_FONT, 9), fg=LABEL_FG, bg=CARD_BG).pack(side="left")

        lab("줄 간격")
        s = _spin(common, self.v_line, 50, 500, 4); s.pack(side="left", padx=(4, 2))
        lab("%")
        self._editables.append((s, "normal"))
        tk.Frame(common, bg=CARD_BG, width=12).pack(side="left")
        lab("장평")
        s = _spin(common, self.v_ratio, 50, 200, 4); s.pack(side="left", padx=(4, 2))
        lab("%")
        self._editables.append((s, "normal"))
        tk.Frame(common, bg=CARD_BG, width=12).pack(side="left")
        lab("자간")
        s = _spin(common, self.v_spacing, -50, 50, 4); s.pack(side="left", padx=(4, 2))
        lab("%")
        self._editables.append((s, "normal"))
        tk.Frame(common, bg=CARD_BG, width=12).pack(side="left")
        lab("1칸")
        unit_labels = [lbl for _, lbl in rds.CELL_UNITS]
        cb = ttk.Combobox(common, textvariable=self.v_unit, values=unit_labels, state="readonly",
                          width=27, font=(UI_FONT, 9))
        cb.pack(side="left", padx=(4, 0))
        self._editables.append((cb, "readonly"))

        common2 = tk.Frame(card, bg=CARD_BG)
        common2.pack(fill="x", padx=18, pady=(0, 6))
        chk = tk.Checkbutton(common2, text="조 번호·제목만 굵게  (예: 제3조(목적))",
                             variable=self.v_bold_title, font=(UI_FONT, 9), bg=CARD_BG,
                             fg=LABEL_FG, activebackground=CARD_BG, selectcolor=CARD_BG,
                             highlightthickness=0, bd=0, cursor="hand2")
        chk.pack(side="left")
        self._editables.append((chk, "normal"))

        for v in (self.v_line, self.v_ratio, self.v_spacing, self.v_unit, self.v_bold_title):
            v.trace_add("write", self._changed)

        # ── 대상별 표 ──
        grid = tk.Frame(card, bg=CARD_BG)
        grid.pack(fill="x", padx=18, pady=(4, 14))
        heads = ("대상", "첫머리 예", "글꼴", "크기", "굵게", "정렬", "첫 줄(칸)", "둘째 줄(칸)")
        for col, text in enumerate(heads):
            tk.Label(grid, text=text, font=(UI_FONT, 8), fg=MUTED_FG, bg=CARD_BG
                     ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0), pady=(0, 6))
        tk.Frame(grid, bg=BORDER, height=1).grid(row=1, column=0, columnspan=len(heads),
                                                sticky="ew", pady=(0, 4))

        for r, (key, label, example) in enumerate(rds.ELEMENTS, start=2):
            row = {}
            tk.Label(grid, text=label, font=(UI_FONT, 9, "bold"), fg=ACCENT_DARK, bg=ACCENT_SOFT,
                     padx=8, pady=1).grid(row=r, column=0, sticky="w", pady=2)
            tk.Label(grid, text=example, font=(UI_FONT, 9), fg=SUB_FG, bg=CARD_BG
                     ).grid(row=r, column=1, sticky="w", padx=(8, 0))
            row["font"] = tk.StringVar()
            fcb = ttk.Combobox(grid, textvariable=row["font"], values=rds.FONT_NAMES, width=11,
                               font=(UI_FONT, 9))
            fcb.grid(row=r, column=2, sticky="w", padx=(8, 0))
            row["size"] = tk.StringVar()
            ssp = _spin(grid, row["size"], 5, 72, 4)
            ssp.grid(row=r, column=3, sticky="w", padx=(8, 0))
            row["bold"] = tk.BooleanVar()
            bchk = tk.Checkbutton(grid, variable=row["bold"], bg=CARD_BG, activebackground=CARD_BG,
                                  selectcolor=CARD_BG, highlightthickness=0, bd=0, cursor="hand2")
            bchk.grid(row=r, column=4, sticky="w", padx=(8, 0))
            row["align"] = tk.StringVar()
            acb = ttk.Combobox(grid, textvariable=row["align"], values=rds.ALIGNS, state="readonly",
                               width=6, font=(UI_FONT, 9))
            acb.grid(row=r, column=5, sticky="w", padx=(8, 0))
            row["first"] = tk.StringVar()
            fsp = _spin(grid, row["first"], 0, rds.CELL_MAX, 4)
            fsp.grid(row=r, column=6, sticky="w", padx=(8, 0))
            row["second"] = tk.StringVar()
            sesp = _spin(grid, row["second"], 0, rds.CELL_MAX, 4)
            sesp.grid(row=r, column=7, sticky="w", padx=(8, 0))
            row["indent_widgets"] = (fsp, sesp)
            self._editables += [(fcb, "normal"), (ssp, "normal"), (bchk, "normal"),
                                (acb, "readonly"), (fsp, "normal"), (sesp, "normal")]
            for name in ("font", "size", "bold", "align", "first", "second"):
                row[name].trace_add("write", self._changed)
            row["align"].trace_add("write", lambda *_, k=key: self._sync_indent(k))
            self._rows[key] = row

    # ── 상태 ──
    def _changed(self, *_):
        self._mark_dirty()

    def _sync_indent(self, key):
        row = self._rows[key]
        center = row["align"].get() == "가운데"
        for w in row["indent_widgets"]:
            w.config(state="disabled" if (center or not self._editable) else "normal")

    def set_editable(self, on):
        self._editable = bool(on)
        for w, normal in self._editables:
            try:
                w.config(state=normal if on else "disabled")
            except tk.TclError:
                pass
        for key in self._rows:
            self._sync_indent(key)

    def load(self, rule):
        rule = rds.normalize_rule(rule)
        self.v_line.set(str(rule["line_spacing"]))
        self.v_ratio.set(str(rule["ratio"]))
        self.v_spacing.set(str(rule["spacing"]))
        self.v_unit.set(dict(rds.CELL_UNITS)[rule["cell_unit"]])
        self.v_bold_title.set(bool(rule["bold_article_title"]))
        for key, row in self._rows.items():
            el = rule["elements"][key]
            row["font"].set(el["font"])
            row["size"].set(str(el["size"]))
            row["bold"].set(bool(el["bold"]))
            row["align"].set(el["align"])
            row["first"].set(str(el["first"]))
            row["second"].set(str(el["second"]))

    def collect(self):
        """화면 값을 rule 로 모은다. 잘못된 값이면 ValueError."""
        def num(var, label, lo, hi):
            try:
                n = int(float(var.get()))
            except ValueError:
                raise ValueError(f"{label}은(는) 숫자로 적어 주세요.")
            if not lo <= n <= hi:
                raise ValueError(f"{label}은(는) {lo}~{hi} 사이로 적어 주세요.")
            return n

        unit_by_label = {lbl: v for v, lbl in rds.CELL_UNITS}
        rule = {
            "line_spacing": num(self.v_line, "줄 간격", 50, 500),
            "ratio": num(self.v_ratio, "장평", 50, 200),
            "spacing": num(self.v_spacing, "자간", -50, 50),
            "cell_unit": unit_by_label.get(self.v_unit.get(), "space"),
            "bold_article_title": bool(self.v_bold_title.get()),
            "elements": {},
        }
        for key, label, _ in rds.ELEMENTS:
            row = self._rows[key]
            font = row["font"].get().strip()
            if not font:
                raise ValueError(f"'{label}'의 글꼴이 비어 있습니다.")
            rule["elements"][key] = {
                "font": font,
                "size": num(row["size"], f"'{label}'의 크기", 5, 72),
                "bold": bool(row["bold"].get()),
                "align": row["align"].get() if row["align"].get() in rds.ALIGNS else "양쪽",
                "first": num(row["first"], f"'{label}'의 첫 줄 칸", 0, rds.CELL_MAX),
                "second": num(row["second"], f"'{label}'의 둘째 줄 칸", 0, rds.CELL_MAX),
            }
        return rds.normalize_rule(rule)