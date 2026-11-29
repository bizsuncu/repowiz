"""
tablePicker.py — '표' 입력 후 실행하면 뜨는, 표를 사진으로 보고 고르는
탭형 대화상자. boxPicker.py 와 같은 UI 부품(스크롤 탭, 행 그리기, 미리보기
채우기)을 그대로 쓴다.

    from tablePicker import open_table_picker
    open_table_picker(hwp, list_id, para)

탭 4개:
    "표 만들기"   — 표1/표2/표3 스타일 중 하나를 고르고 행·열 수, 색상을
                    정해서 새 표를 만든다. (makeTable.make_table_at)
    "표 가져오기" — 사용자 표 폴더(%APPDATA%\\RepoWiz\\boxes\\table)의 한글 표
                    파일을 그대로 가져와 커서 위치에 붙여넣는다. 행·열·색상 선택 없음.
                    탭 위 [＋ 표 추가하기]로 추가 방법 안내·저장 폴더 열기.
                    문서에 '표01' 처럼 쓰고 Ctrl+0 해도 바로 들어간다(runByCtrl_0.TABLE_COPY_RE).
                    파일 이름은 번호 두 자리: table01.hwpx + table01.png
                    (copyTable.make_table_copy_at)
    "서식만 적용" — 이미 있는 표(커서가 표 셀 안에 있어야 함)에 표1/표2/표3
                    서식(테두리·음영)만 새로 적용한다. 문단 텍스트는 지우지
                    않는다 — '표스타일1' 키워드로 직접 호출하는 것과 동일한
                    동작을 화면에서 고를 수 있게 한 것뿐이다.
                    (applyTableStyle.apply_table_style)
    "표 정리"     — 엑셀 등에서 붙여넣은 표(커서가 표 셀 안에 있어야 함)를
                    정리한다. '글자 배경색 지우기', '셀 앞뒤 공백 지우기'. (tableClean.py)

미리보기 이미지 — 없으면 회색 자리표시로 대체된다.
    templates/table/_tableStyle01~03.png      (표1~3 스타일 미리보기, 프로그램 폴더)
    %APPDATA%\\RepoWiz\\boxes\\table/table01.png  (가져올 표 table01.hwpx 의 미리보기)
"""

import os
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

from _03_table.makeTable import make_table_at
from _03_table.applyTableStyle import apply_table_style
from _03_table.tableStyle1 import style_table_1
from _03_table.tableStyle2 import style_table_2
from _03_table.tableStyle3 import style_table_3
from _03_table.copyTable import make_table_copy_at, TEMPLATE_DIR as TABLE_DIR
from _00_common.templatePaths import bundled_template_dir
from boxPicker import _list_templates, _open_add_window     # 박스 선택 창과 같은 목록·추가 창

STYLE_DIR = bundled_template_dir("table")      # 표1~3 스타일 미리보기(_tableStyle01.png …)
from _03_table.tableClean import clean_table_spaces, clear_table_text_background
from _00_common.constants import TABLE_FILL_COLORS

ROW_H = 150
COLOR_LIST = list(TABLE_FILL_COLORS.keys())


# 대화상자는 하나만 띄운다 — 메뉴나 Ctrl+0을 여러 번 눌러도 창이 계속
# 쌓이지 않도록, 이미 떠 있으면 그 창을 닫고 지금 커서 위치 기준으로 새로
# 연다(넣을 위치가 최신 커서로 바뀌어야 하므로 예전 창을 재사용하지 않는다).
# 창 위치는 예전 창 자리를 그대로 이어받는다.
_picker_win = None


def _replace_existing_window():
    """떠 있는 대화상자가 있으면 닫고, 그 창의 위치(+x+y)를 돌려준다(없으면 None)."""
    global _picker_win
    old, _picker_win = _picker_win, None
    if old is None:
        return None
    try:
        if old.winfo_exists():
            geo = old.geometry()          # 예: "700x620+300+120"
            old.destroy()
            return geo[geo.index("+"):] if "+" in geo else None
    except Exception:
        pass
    return None

# (표시이름, 미리보기 파일명, 스타일번호, 적용함수) — 표1/표2/표3 공용 정의.
# "표 만들기" 탭과 "서식만 적용" 탭이 이 목록을 같이 쓴다.
TABLE_STYLES = [
    ("표1 행*열 ctrl 0", "_tableStyle01.png", "1", style_table_1),
    ("표2 행*열 ctrl 0", "_tableStyle02.png", "2", style_table_2),
    ("표3 행*열 ctrl 0", "_tableStyle03.png", "3", style_table_3),
]


# ── 미리보기 이미지 (boxPicker.py 와 동일한 방식) ──────────────────
def _load_image(folder, filename):
    """folder/filename 을 PIL Image로 불러온다. 없으면 None."""
    if not filename:
        return None
    path = os.path.join(folder, filename)
    if not os.path.exists(path):
        return None
    try:
        return Image.open(path).convert("RGBA")
    except Exception as e:
        print(f"   ⚠️  미리보기 로드 실패({filename}): {e}")
        return None


def _fit_contain(img, w, h, bg=(250, 250, 250, 255)):
    """img 전체가 잘리지 않도록 비율을 유지한 채 (w, h) 안에 맞춰 축소하고
    가운데 배치한다. 남는 여백은 배경색으로 채운다."""
    scale = min(w / img.width, h / img.height)
    size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
    resized = img.resize(size, Image.LANCZOS)
    canvas = Image.new("RGBA", (w, h), bg)
    canvas.paste(resized, ((w - size[0]) // 2, (h - size[1]) // 2), resized)
    return canvas


def _fit_all_previews(win, pending=None):
    """등록된 미리보기를, 대화상자가 자리잡은 뒤 한 번에 채운다.
    pending 을 주면 그 목록만(새로고침한 탭). 아직 안 보이는 탭(크기 1)은 기본 크기로 채운다."""
    for photo_box, img, label in (win._pending_previews if pending is None else pending):
        try:
            if not label.winfo_exists():
                continue
            w, h = photo_box.winfo_width(), photo_box.winfo_height()
            if w <= 1 or h <= 1:
                w, h = 400, ROW_H
            tk_img = ImageTk.PhotoImage(_fit_contain(img, w, h))
            win._preview_images.append(tk_img)   # 가비지 컬렉션 방지
            label.configure(image=tk_img)
        except tk.TclError:
            pass


# ── 공통 UI 조각 (boxPicker.py 와 동일) ────────────────────────────
def _make_scroll_tab(notebook, title):
    """스크롤 가능한 탭을 만들고 (tab, 내용을 채울 inner프레임)을 반환한다."""
    tab = tk.Frame(notebook, bg="white")
    notebook.add(tab, text=title)
    return _make_scroll_tab_in(tab)


def _make_scroll_tab_in(tab):
    """이미 있는 프레임(tab) 안에 스크롤 목록을 만들고 (tab, inner)를 반환한다."""
    canvas = tk.Canvas(tab, bg="white", highlightthickness=0)
    scrollbar = tk.Scrollbar(tab, orient="vertical", command=canvas.yview)
    inner = tk.Frame(canvas, bg="white")

    inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))
    canvas.configure(yscrollcommand=scrollbar.set)

    def _on_mousewheel(event):
        if event.delta:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        elif event.num == 4:
            canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            canvas.yview_scroll(1, "units")

    def _bind_mouse(event):
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        canvas.bind_all("<Button-4>", _on_mousewheel)
        canvas.bind_all("<Button-5>", _on_mousewheel)

    def _unbind_mouse(event):
        canvas.unbind_all("<MouseWheel>")
        canvas.unbind_all("<Button-4>")
        canvas.unbind_all("<Button-5>")

    canvas.bind("<Enter>", _bind_mouse)
    canvas.bind("<Leave>", _unbind_mouse)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    return tab, inner


def _add_row(inner, win, photo_folder, photo_file, title, subtitle, on_select,
             extra=None, button_text="선택"):
    """사진 구역(70%) | 제목·부제·버튼(30%) 한 행을 그린다.
    extra(side) 콜백으로 색상 선택, 행·열 입력 같은 추가 위젯을 끼워 넣을 수 있다."""
    row = tk.Frame(inner, bg="white", highlightbackground="#DADCE0", highlightthickness=1)
    row.pack(fill="x", padx=10, pady=6, ipady=4)
    row.columnconfigure(0, weight=7, minsize=400)
    row.columnconfigure(1, weight=3, minsize=200)
    row.rowconfigure(0, minsize=ROW_H)

    photo = tk.Frame(row, bg="#FAFAFA", width=400, height=ROW_H,
                     highlightbackground="#DADCE0", highlightthickness=1)
    photo.grid(row=0, column=0, sticky="nsew", padx=10, pady=8)
    photo.grid_propagate(False)
    photo.pack_propagate(False)   # 안의 Label을 pack으로 넣으므로 이것도 필요

    label = tk.Label(photo, bg="#FAFAFA", bd=0)
    label.pack(fill="both", expand=True)
    img = _load_image(photo_folder, photo_file)
    if img:
        win._pending_previews.append((photo, img, label))
    else:
        label.configure(text="미리보기\n없음", font=("맑은 고딕", 8),
                        fg="#AAA", justify="center")

    side = tk.Frame(row, bg="white", width=200, height=ROW_H)
    side.grid(row=0, column=1, sticky="nsew", padx=(0, 10), pady=8)
    side.grid_propagate(False)
    side.pack_propagate(False)

    tk.Label(side, text=title, font=("맑은 고딕", 10, "bold"),
             bg="white", anchor="w").pack(fill="x", pady=(0, 4))
    if subtitle:
        tk.Label(side, text=subtitle, font=("맑은 고딕", 8),
                 fg="#888", bg="white", anchor="w").pack(fill="x", pady=(0, 8))
    if extra:
        extra(side)

    tk.Button(side, text=button_text, command=on_select, bg="#0066CC", fg="white",
              font=("맑은 고딕", 9, "bold"), padx=14, pady=6, cursor="hand2"
              ).pack(side="bottom", fill="x")


def _target_para(hwp, list_id, para, from_menu):
    """표를 넣을 문단 번호를 정한다.

    '표' + Ctrl+0 으로 열었으면(from_menu=False) 그 '표' 문단 그대로 — 표를
    만드는 함수가 그 문단을 지우고 그 자리에 넣는다.

    메뉴바 '도구 → 표'로 열었으면(from_menu=True) 지울 '표' 문단이 없다.
      - 커서 문단이 비어 있으면 → 그 문단에 넣는다.
      - 글자(또는 표·그림)가 있으면 → 바로 아래에 빈 문단을 만들어 거기에
        넣는다(기존 내용이 지워지지 않도록).
    실제로 표를 넣는 순간에만 호출되므로, 창을 닫거나 취소하면 문서는
    바뀌지 않는다. 실패하면 None.
    """
    if not from_menu:
        return para
    try:
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        line = hwp.get_selected_text() or ""
        hwp.Cancel()
        if line == "":
            return para
        hwp.set_pos(list_id, para, 0)
        hwp.MoveParaEnd()
        hwp.BreakPara()
        return para + 1
    except Exception as e:
        print(f"❌ 표를 넣을 빈 문단을 만들지 못했습니다: {e}")
        return None


def _run_and_close(win, func, *args):
    """func(*args)가 True를 반환하면 대화상자를 닫는 버튼 핸들러를 만든다."""
    def handler():
        if func(*args):
            win.destroy()
    return handler


def _color_dropdown(side, color_var):
    """'색상' 라벨 + 콤보박스를 side 안에 한 줄로 넣는다."""
    row = tk.Frame(side, bg="white")
    row.pack(fill="x", pady=(0, 8))
    tk.Label(row, text="색상", font=("맑은 고딕", 9), bg="white",
             width=5, anchor="w").grid(row=0, column=0)
    ttk.Combobox(row, textvariable=color_var, values=COLOR_LIST,
                 state="readonly", width=8, font=("맑은 고딕", 9)
                 ).grid(row=0, column=1, sticky="w")


def _rowcol_entries(side, rows_var, cols_var):
    """'행 x 열' 입력 두 칸을 side 안에 한 줄로 넣는다."""
    row = tk.Frame(side, bg="white")
    row.pack(fill="x", pady=(0, 8))
    tk.Label(row, text="행", font=("맑은 고딕", 9), bg="white").grid(row=0, column=0)
    tk.Entry(row, textvariable=rows_var, width=4, font=("맑은 고딕", 9)
             ).grid(row=0, column=1, padx=(4, 10))
    tk.Label(row, text="열", font=("맑은 고딕", 9), bg="white").grid(row=0, column=2)
    tk.Entry(row, textvariable=cols_var, width=4, font=("맑은 고딕", 9)
             ).grid(row=0, column=3, padx=(4, 0))


def _parse_positive_int(var, label, win):
    """Entry 값을 1 이상 정수로 파싱한다. 잘못됐으면 경고창을 띄우고 None 반환."""
    try:
        v = int(var.get())
        if v < 1:
            raise ValueError
        return v
    except ValueError:
        messagebox.showwarning("입력 오류", f"{label}은(는) 1 이상의 숫자로 입력해주세요.",
                                parent=win)
        return None


# ── 탭 1: 표 만들기(새 표 생성) ─────────────────────────────────
def _build_make_table_tab(notebook, hwp, list_id, para, win, from_menu=False):
    tab, inner = _make_scroll_tab(notebook, "표 만들기")

    for label, preview, n, _func in TABLE_STYLES:
        rows_var = tk.StringVar(value="")   # 기본값 공란 — 사용자가 직접 입력
        cols_var = tk.StringVar(value="")
        color_var = tk.StringVar(value=COLOR_LIST[0] if COLOR_LIST else "")

        def extra(side, rows_var=rows_var, cols_var=cols_var, color_var=color_var):
            _rowcol_entries(side, rows_var, cols_var)
            _color_dropdown(side, color_var)

        def on_select(n=n, rows_var=rows_var, cols_var=cols_var, color_var=color_var):
            # 행부터 확인하고, 잘못됐으면 경고를 한 번만 띄우고 멈춘다.
            rows = _parse_positive_int(rows_var, "행", win)
            if rows is None:
                return
            cols = _parse_positive_int(cols_var, "열", win)
            if cols is None:
                return
            target = _target_para(hwp, list_id, para, from_menu)
            if target is None:
                return
            if make_table_at(hwp, list_id, target, n, color_var.get(), rows, cols):
                win.destroy()

        _add_row(inner, win, STYLE_DIR, preview, label, None, on_select, extra=extra)

    return tab


# ── 탭 2: 표 가져오기(한글 표 파일 그대로 삽입) ─────────────────
TABLE_ADD_SPEC = ("표", "table", "table", None, TABLE_DIR, None)   # boxPicker 추가 창용

TABLE_GUIDE_TEXT = """① 한글에서 표를 만듭니다.
     새 문서에 표를 만들고 서식(테두리·음영·글꼴)을 꾸민 뒤, 표만 남깁니다.
     (문서 내용 전체가 그대로 들어가므로 다른 글자는 지워 주세요.
      표 제목 줄이 필요하면 표 위에 함께 두어도 됩니다)

② 번호 두 자리 이름으로 저장합니다.  (.hwpx 또는 .hwp)
     table01, table02 … 처럼 이름을 짓습니다.
     예) table07.hwpx
     ※ 이미 있는 번호와 같으면 그 표를 바꿔 넣는 것이 됩니다.

③ 미리보기 그림을 같은 이름으로 만듭니다. (선택)
     표 부분을 캡처(Windows + Shift + S)해서 table07.png 로 저장합니다.
     그림이 없으면 '미리보기 없음'으로 나옵니다.

④ 아래 [저장 폴더 열기]를 눌러 열린 폴더에 두 파일을 넣습니다.

⑤ 이 창을 닫으면 목록이 새로 읽힙니다.
     이 창에서 [선택]하거나, 문서에 '표07'이라고 쓰고 Ctrl+0 을 누르면 들어갑니다.

■ 지우기: 폴더에서 표 파일과 그림을 함께 지웁니다."""


def _build_table_template_tab(notebook, hwp, list_id, para, win, from_menu=False):
    """'표 가져오기' 탭: 위쪽 막대([＋ 표 추가하기] · [↻ 새로고침]) + 스크롤 목록."""
    tab = tk.Frame(notebook, bg="white")
    notebook.add(tab, text="표 가져오기")

    bar = tk.Frame(tab, bg="#F5F7FA", highlightbackground="#DADCE0", highlightthickness=1)
    bar.pack(fill="x", padx=10, pady=(8, 0))
    info = tk.Label(bar, text="", font=("맑은 고딕", 8), fg="#666", bg="#F5F7FA", anchor="w",
                    justify="left")             # 두 줄 안내도 왼쪽 정렬
    info.pack(side="left", padx=10, pady=6)

    body = tk.Frame(tab, bg="white")
    body.pack(fill="both", expand=True)

    def small(text, cmd, primary=False):
        b = tk.Button(bar, text=text, command=cmd, font=("맑은 고딕", 9, "bold" if primary else "normal"),
                      relief="flat", cursor="hand2", padx=8, pady=2,
                      bg="#0066CC" if primary else "white", fg="white" if primary else "#333",
                      activebackground="#0052A3" if primary else "#EEF1F5")
        b.pack(side="right", padx=(0, 6), pady=4)
        return b

    def fill():
        for w in body.winfo_children():
            w.destroy()
        saved, win._pending_previews = win._pending_previews, []
        _, inner = _make_scroll_tab_in(body)
        templates = _list_templates(TABLE_DIR, "table")
        info.config(text=f"{len(templates)}개  ·  문서에서 표01 처럼 입력하고 Ctrl+0 을 누르면\n"
                         "해당 표가 바로 생성됩니다.")
        if not templates:
            tk.Label(inner, text="등록된 표가 없습니다.\n"
                                 "위의 [＋ 표 추가하기]를 눌러 추가 방법을 확인하세요.",
                     font=("맑은 고딕", 9), fg="#888", bg="white", justify="left"
                     ).pack(anchor="w", padx=14, pady=14)

        for n, fname in templates:

            def on_select(n=n):
                target = _target_para(hwp, list_id, para, from_menu)
                if target is None:
                    return
                if make_table_copy_at(hwp, list_id, target, n):
                    win.destroy()

            stem = os.path.splitext(fname)[0]
            _add_row(inner, win, TABLE_DIR, f"{stem}.png", f"표{n} ctrl 0", fname, on_select)

        pending = win._pending_previews
        win._pending_previews = saved + pending      # 처음 열 때 한 번에 채우는 목록에도 포함
        win.after(150, lambda: _fit_all_previews(win, pending))

    small("↻ 새로고침", fill)
    small("＋  표 추가하기", lambda: _open_add_window(
        win, TABLE_ADD_SPEC, fill, guide=TABLE_GUIDE_TEXT,
        subtitle="내가 만든 한글 표를 '표 가져오기' 목록에 넣는 방법입니다."), primary=True)

    fill()
    return tab


# ── 탭 3: 서식만 적용(기존 표에 테두리·음영만) ──────────────────
def _build_style_only_tab(notebook, hwp, list_id, para, win):
    tab, inner = _make_scroll_tab(notebook, "서식만 적용")

    tk.Label(inner, text="커서가 표 셀 안에 있어야 적용됩니다. (문단 텍스트는 지우지 않습니다)",
             font=("맑은 고딕", 9), fg="#888", bg="white").pack(anchor="w", padx=14, pady=(14, 0))

    for label, preview, n, _func in TABLE_STYLES:
        color_var = tk.StringVar(value=COLOR_LIST[0] if COLOR_LIST else "")

        def extra(side, color_var=color_var):
            _color_dropdown(side, color_var)

        def on_select(n=n, color_var=color_var):
            if apply_table_style(hwp, n, color_var.get()):
                win.destroy()
            else:
                messagebox.showwarning("적용 실패", "표 셀 안에 커서를 두고 다시 시도해주세요.",
                                        parent=win)

        _add_row(inner, win, STYLE_DIR, preview, label, None, on_select,
                 extra=extra, button_text="적용")

    return tab


# ── 탭 4: 표 정리(붙여넣은 표 다듬기) ───────────────────────────
def _build_clean_tab(notebook, hwp, win):
    tab = tk.Frame(notebook, bg="white")
    notebook.add(tab, text="표 정리")

    box = tk.Frame(tab, bg="white")
    box.pack(fill="both", expand=True, padx=24, pady=20)

    tk.Label(box, text="엑셀에서 붙여넣은 표 정리", font=("맑은 고딕", 12, "bold"),
             bg="white", anchor="w").pack(fill="x")
    tk.Label(box, text="정리할 표의 셀 안에 커서를 두고 실행하세요. "
                       "엑셀에서 복사한 표의 글자 배경색과 문장(문구) 앞뒤 공백을 지웁니다.",
             font=("맑은 고딕", 9), fg="#888", bg="white", anchor="w",
             justify="left", wraplength=600).pack(fill="x", pady=(4, 16))

    def option(text, help_text):
        """체크 항목 한 줄 + 그 아래 회색 설명(긴 설명이 잘리지 않도록 줄을 나눔)."""
        var = tk.BooleanVar(value=True)
        tk.Checkbutton(box, text=text, variable=var, font=("맑은 고딕", 10),
                       bg="white", activebackground="white", anchor="w"
                       ).pack(fill="x")
        tk.Label(box, text=help_text, font=("맑은 고딕", 8), fg="#888", bg="white",
                 anchor="w", justify="left", wraplength=600
                 ).pack(fill="x", padx=(26, 0), pady=(0, 8))
        return var

    spaces_var = option("문장(문구) 앞뒤 공백 지우기",
                        "글자 사이의 공백은 그대로 둡니다.")
    bg_var = option("글자 배경색 지우기",
                    "엑셀의 셀 색이 한글에서 글자(문단) 배경으로 들어온 경우 지웁니다. "
                    "한글의 셀 배경은 그대로 둡니다.")

    status = tk.Label(box, text="", font=("맑은 고딕", 9), bg="white",
                      anchor="w", justify="left")
    status.pack(fill="x", pady=(16, 0))

    def on_run():
        if not spaces_var.get() and not bg_var.get():
            messagebox.showinfo("표 정리", "정리할 항목을 하나 이상 선택해주세요.", parent=win)
            return
        if not hwp.is_cell():
            messagebox.showwarning("표 정리", "정리할 표의 셀 안에 커서를 두고 다시 시도해주세요.",
                                   parent=win)
            return

        lines = []
        if bg_var.get():
            r = clear_table_text_background(hwp)
            if r is None or not r["para"]:
                lines.append("⚠ 글자 배경색이 일부 남았습니다. (콘솔 메시지를 확인해 주세요)")
            else:
                lines.append("✅ 글자 배경색을 지웠습니다.")
        if spaces_var.get():
            r = clean_table_spaces(hwp)
            if r is None:
                lines.append("⚠ 공백을 정리하지 못했습니다.")
            else:
                changed, total = r
                lines.append(f"✅ 셀 {total}개 중 {changed}개의 앞뒤 공백을 지웠습니다.")

        ok = all(l.startswith("✅") for l in lines)
        status.config(text="\n".join(lines), fg="#2e7d32" if ok else "#c0392b")

    tk.Button(box, text="정리하기", command=on_run, bg="#0066CC", fg="white",
              font=("맑은 고딕", 10, "bold"), padx=18, pady=6, cursor="hand2"
              ).pack(anchor="e", pady=(20, 0))

    return tab


def open_table_picker(hwp, list_id, para, from_menu=False, tab=None):
    """표를 고르는 탭형 대화상자를 연다.
    문단 텍스트 삭제 여부는 각 탭의 실제 동작 함수가 알아서 처리한다 —
    "표 만들기"/"표 템플릿"은 자체적으로 문단을 지우고 그 자리에 넣고,
    "서식만 적용"은 '표스타일1' 키워드처럼 문단 텍스트를 그대로 둔다.
    그래서 여기서는 미리 아무것도 지우지 않는다.

    from_menu=True: 메뉴바 '도구 → 표'에서 연 경우. 지울 '표' 문단이 없으므로
    표를 실제로 넣는 순간 커서 문단에 내용이 있으면 아래에 빈 문단을 만들어
    거기에 넣는다(_target_para 참고). "서식만 적용"은 그대로(커서가 있는 표).

    tab: 처음에 보여줄 탭. "표 만들기"/"표 가져오기"/"서식만 적용"/"표 정리"
    중 하나(이름) 또는 0~3(순서). 생략하면 첫 번째 탭."""
    global _picker_win
    old_pos = _replace_existing_window()

    win = tk.Toplevel()
    _picker_win = win
    win.title("표 선택")
    win.geometry("700x620" + (old_pos or ""))
    win.attributes("-topmost", True)
    win._pending_previews = []   # (photo_box, PIL이미지, Label) — 나중에 한 번에 채움
    win._preview_images = []     # 채운 뒤의 PhotoImage 참조 유지(가비지 컬렉션 방지)

    notebook = ttk.Notebook(win)
    notebook.pack(fill="both", expand=True, padx=10, pady=10)

    tabs = [
        _build_make_table_tab(notebook, hwp, list_id, para, win, from_menu),
        _build_table_template_tab(notebook, hwp, list_id, para, win, from_menu),
        _build_style_only_tab(notebook, hwp, list_id, para, win),
        _build_clean_tab(notebook, hwp, win),
    ]

    if tab is not None:
        names = [notebook.tab(t, "text") for t in notebook.tabs()]
        if isinstance(tab, str) and tab in names:
            notebook.select(names.index(tab))
        elif isinstance(tab, int) and 0 <= tab < len(tabs):
            notebook.select(tab)

    # 대화상자 전체가 자리잡은 뒤 모든 미리보기를 한 번에 채운다
    win.after(150, lambda: _fit_all_previews(win))

    win.bind("<Escape>", lambda e: win.destroy())