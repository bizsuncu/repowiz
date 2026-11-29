"""
boxPicker.py — '글박스' 입력 후 Ctrl+Alt+0 실행 시 뜨는,
박스 종류를 사진으로 보고 고르는 탭형 대화상자.

    from boxPicker import open_box_picker
    open_box_picker(hwp, list_id, para)

세 탭(번호박스 / 글박스 / 제목박스) 모두 같은 방식으로 동작한다:
사용자 박스 폴더(%APPDATA%\\RepoWiz\\boxes\\{numberBox,box,titleBox}) 안의 한글 파일을 찾아
목록으로 보여주고, 선택하면 그 파일 내용을 insert_file 로 커서 위치에 복사해 붙여넣는다.
탭 위의 [＋ 박스 추가하기]를 누르면 추가 방법 안내와 [저장 폴더 열기] 단추가 있는 창이 뜬다.
파일 이름은 번호 두 자리 규칙 — numberBox01.hwpx / box01.hwpx / titleBox01.hwpx
(키워드도 번호박스01 / 글박스01 / 제목박스01 + Ctrl+0).
(ㅁ_ · = · ㅁ= 번호박스와 '제목박스 제목' 기본형은 여기서 고르지 않는다 — 'ㅁ_ 제목',
 '제목박스 제목' 등 + Ctrl+0 으로 만들고,
 글꼴·크기·색은 '문단 서식 유형' 창에서 정한다.)

미리보기 이미지는 각 박스 파일과 같은 폴더에 같은 이름의 .png 로 두면 자동으로 표시된다
(예: numberBox01.hwpx + numberBox01.png). 없으면 회색 자리표시로 대체된다.
"""

import os
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk

from _04_box.importBox import import_box_at, TEMPLATE_DIR as BOX_DIR
from _04_box.importTitleBox import import_title_box_at, TEMPLATE_DIR as TITLE_BOX_DIR
from _04_box.importNumBox import import_num_box_at, TEMPLATE_DIR as NUMBER_BOX_DIR
from _00_common.constants import COLOR_NAMES   # "빨강|노랑|주황|초록|파랑|남색|보라"
from _00_common.templatePaths import open_box_folder, box_number

ROW_H = 100                         # 모든 행의 공통 높이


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
COLOR_LIST = COLOR_NAMES.split("|")
# COLOR_LIST = ["기본"] + COLOR_NAMES.split("|")


# ── 미리보기 이미지 ──────────────────────────────────────────────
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
    """등록된 미리보기를, 이 시점의(레이아웃이 자리잡은 뒤) photo_box 크기에 맞춰 한 번에
    채운다. 아직 화면에 안 나온 탭(크기 1)은 기본 크기(400 x ROW_H)로 맞춘다."""
    for photo_box, img, label in (pending if pending is not None else win._pending_previews):
        try:
            w, h = photo_box.winfo_width(), photo_box.winfo_height()
        except tk.TclError:
            continue                              # 새로고침으로 이미 사라진 줄
        if w <= 1 or h <= 1:
            w, h = 400, ROW_H
        tk_img = ImageTk.PhotoImage(_fit_contain(img, w, h))
        win._preview_images.append(tk_img)   # 가비지 컬렉션 방지
        label.configure(image=tk_img)


# ── 템플릿 폴더 스캔 ─────────────────────────────────────────────
def _list_templates(folder, prefix):
    """folder에서 {prefix}{번호}.hwpx / .hwp 파일을 찾아 (두 자리 번호, 파일명) 목록으로 반환한다
    (대소문자 무시). 번호는 두 자리로 맞춘다(box1 → 01). 같은 번호가 여럿이면
    두 자리 이름·.hwpx 를 먼저 쓴다. 번호 순으로 정렬."""
    if not os.path.isdir(folder):
        return []
    plen = len(prefix)
    found = {}                                     # 번호 → (우선순위, 파일명)
    for f in os.listdir(folder):
        low = f.lower()
        if not low.startswith(prefix):
            continue
        if low.endswith(".hwpx"):
            raw, ext_rank = f[plen:-5], 0
        elif low.endswith(".hwp"):
            raw, ext_rank = f[plen:-4], 1
        else:
            continue
        if not raw:
            continue
        key = box_number(raw)
        rank = (0 if raw == key else 1, ext_rank)
        if key not in found or rank < found[key][0]:
            found[key] = (rank, f)

    def order(n):
        return (0, int(n), n) if n.isdigit() else (1, 0, n)

    return [(n, found[n][1]) for n in sorted(found, key=order)]


# ── 공통 UI 조각 ─────────────────────────────────────────────────
def _make_scroll_tab(notebook, title):
    """스크롤 가능한 탭을 만들고 (tab, 내용을 채울 inner프레임)을 반환한다."""
    tab = tk.Frame(notebook, bg="white")
    notebook.add(tab, text=title)
    return _make_scroll_tab_in(tab)


def _make_scroll_tab_in(tab):
    """tab(프레임) 안에 스크롤 영역을 만들고 (tab, inner) 를 반환한다."""
    canvas = tk.Canvas(tab, bg="white", highlightthickness=0)
    scrollbar = tk.Scrollbar(tab, orient="vertical", command=canvas.yview)
    inner = tk.Frame(canvas, bg="white")

    # inner 프레임의 크기가 바뀔 때 스크롤영역 재설정
    inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

    # 캔버스 안에 inner 프레임 배치
    win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

    # 캔버스 크기가 변할 때 inner 프레임의 폭도 함께 조절
    canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))

    canvas.configure(yscrollcommand=scrollbar.set)

    # 마우스 휠 이벤트 핸들러 (윈도우 및 크로스플랫폼 대응)
    def _on_mousewheel(event):
        # 윈도우는 event.delta 사용 (보통 120 단위), 리눅스 등은 Button-4/5 사용 가능
        if event.delta:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        else:
            if event.num == 4:
                canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                canvas.yview_scroll(1, "units")

    # 마우스가 해당 캔버스 위에 올라왔을 때만 휠 이벤트가 바인딩되도록 설정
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


def _add_row(inner, win, photo_folder, photo_file, title, subtitle, on_select, extra=None):
    """사진 구역(70%) | 제목·부제·버튼(30%) 한 행을 그린다.
    extra(side) 콜백으로 색상 선택 같은 추가 위젯을 끼워 넣을 수 있다."""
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
                 fg="#888", bg="white", anchor="w").pack(fill="x", pady=(0, 12))
    if extra:
        extra(side)

    tk.Button(side, text="선택", command=on_select, bg="#0066CC", fg="white",
              font=("맑은 고딕", 9, "bold"), padx=14, pady=6, cursor="hand2"
              ).pack(side="bottom", fill="x")


def _target_para(hwp, list_id, para, from_menu):
    """박스를 넣을 문단 번호를 정한다.

    '박스' + Ctrl+0 으로 열었으면(from_menu=False) open_box_picker가 이미 그
    키워드 문단을 비워 두었으므로 그 문단 그대로 쓴다.

    메뉴바 '도구'에서 열었으면(from_menu=True) 비워 둔 문단이 없다.
      - 커서 문단이 비어 있으면 → 그 문단에 넣는다.
      - 글자(또는 표·그림)가 있으면 → 바로 아래에 빈 문단을 만들어 거기에
        넣는다(기존 내용이 지워지지 않도록).
    실제로 박스를 넣는 순간에만 호출되므로, 창을 닫거나 취소하면 문서는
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
        print(f"❌ 박스를 넣을 빈 문단을 만들지 못했습니다: {e}")
        return None


def _run_at_target(win, hwp, list_id, para, from_menu, func, *args):
    """넣을 문단을 정한 뒤(_target_para) func(hwp, list_id, 문단, *args)를
    실행하고, True를 반환하면 대화상자를 닫는 버튼 핸들러를 만든다."""
    def handler():
        target = _target_para(hwp, list_id, para, from_menu)
        if target is None:
            return
        if func(hwp, list_id, target, *args):
            win.destroy()
    return handler


def _run_and_close(win, func, *args):
    """func(*args)가 True를 반환하면 대화상자를 닫는 버튼 핸들러를 만든다."""
    def handler():
        if func(*args):
            win.destroy()
    return handler


# ── 탭 3개 ───────────────────────────────────────────────────────
# (탭 이름, 폴더 종류, 파일 접두어, 키워드, 폴더, 넣는 함수)
TAB_SPECS = [
    ("번호박스", "numberBox", "numberBox", "번호박스", NUMBER_BOX_DIR, import_num_box_at),
    ("글박스",   "box",       "box",       "글박스",   BOX_DIR,        import_box_at),
    ("제목박스", "titleBox",  "titleBox",  "제목박스", TITLE_BOX_DIR,  import_title_box_at),
]

def _guide_text(title, prefix, keyword):
    ex = f"{prefix}07"
    return f"""① 한글에서 {title}를 만듭니다.
     새 문서에 표·글상자·문단 테두리 등으로 박스를 만들고, 박스만 남깁니다.
     (문서 내용 전체가 그대로 들어가므로 다른 글자는 지워 주세요)

② 번호 두 자리 이름으로 저장합니다.  (.hwpx 또는 .hwp)
     {prefix}01, {prefix}02 … 처럼 이름을 짓습니다.
     예) {ex}.hwpx
     ※ 이미 있는 번호와 같으면 그 박스를 바꿔 넣는 것이 됩니다.

③ 미리보기 그림을 같은 이름으로 만듭니다. (선택)
     박스 부분을 캡처(Windows + Shift + S)해서 {ex}.png 로 저장합니다.
     그림이 없으면 '미리보기 없음'으로 나옵니다.

④ 아래 [저장 폴더 열기]를 눌러 열린 폴더에 두 파일을 넣습니다.

⑤ 이 창을 닫으면 목록이 새로 읽힙니다.
     이 창에서 [선택]하거나, 문서에 '{keyword}07'이라고 쓰고 Ctrl+0 을 누르면 들어갑니다.

■ 지우기: 폴더에서 박스 파일과 그림을 함께 지웁니다."""


_STEP_MARKS = "①②③④⑤⑥⑦⑧⑨■"


def _render_guide(txt, guide):
    """안내문을 단계별로 보기 좋게 넣는다.
    - '①…' '■…' 줄 = 단계 제목(굵게, 번호는 파랑). 줄이 넘어가면 제목 글자 첫머리에 맞춰 내어쓰기.
    - 앞에 공백이 있는 줄 = 그 단계의 설명(제목 글자 위치에 맞춰 들여쓰기, 넘어가도 같은 위치).
    - '※' 로 시작하는 설명 = 회색 주의 문구(※ 다음 글자에 맞춰 내어쓰기).
    빈 줄은 단계 사이 간격으로만 쓴다. 넣은 뒤 줄 수에 맞춰 높이를 맞춘다."""
    import tkinter.font as tkfont
    base = tkfont.Font(root=txt, family="맑은 고딕", size=10)
    bold = tkfont.Font(root=txt, family="맑은 고딕", size=10, weight="bold")
    indent = bold.measure("① ")                     # 설명이 시작하는 위치 = 제목 글자 위치
    note_in = indent + base.measure("※ ")

    txt.tag_configure("num", font=bold, foreground="#2563EB")
    txt.tag_configure("title", font=bold, lmargin1=0, lmargin2=indent, spacing1=12, spacing3=3)
    txt.tag_configure("first", spacing1=0)
    txt.tag_configure("body", font=base, lmargin1=indent, lmargin2=indent, spacing3=2,
                      foreground="#374151")
    txt.tag_configure("note", font=(base.actual("family"), 9), lmargin1=indent, lmargin2=note_in,
                      spacing3=2, foreground="#6B7280")

    txt.config(state="normal")
    txt.delete("1.0", "end")
    first = True
    for line in guide.split("\n"):
        text = line.strip()
        if not text:
            continue
        if text[0] in _STEP_MARKS:
            tags = ("title", "first") if first else ("title",)
            mark, rest = text[0], text[1:].lstrip()
            txt.insert("end", mark + " ", tags + ("num",))
            txt.insert("end", rest + "\n", tags)
            first = False
        elif text.startswith("※"):
            txt.insert("end", text + "\n", ("note",))
        else:
            txt.insert("end", text + "\n", ("body",))
    txt.delete("end-1c", "end")                       # 마지막 빈 줄 제거
    txt.config(state="disabled")

    # 줄바꿈·단계 간격까지 넣은 실제 높이(px)에 맞춰 줄 수를 정한다(마지막 줄이 안 잘리게)
    # — 넉넉한 높이로 한 번 그린 뒤 마지막 줄의 아래 끝 위치를 재서 줄인다
    lines = guide.count("\n") + 6
    try:
        txt.config(height=60)
        txt.update_idletasks()
        info = txt.dlineinfo("end-1c")
        if info:
            bottom = info[1] + info[3]                 # 마지막 줄 아래 끝(px, 안쪽 여백 포함)
            lines = -(-bottom // base.metrics("linespace"))
    except Exception:
        pass
    txt.config(height=lines)


def _open_add_window(win, spec, on_done, guide=None, subtitle=None):
    """'박스 추가하기' 창 — 추가 방법 안내 + [저장 폴더 열기].
    tablePicker('표 가져오기' 탭)도 guide·subtitle 을 넘겨 같은 창을 쓴다."""
    title, kind, prefix, keyword, folder, _func = spec
    if guide is None:
        guide = _guide_text(title, prefix, keyword)
    if subtitle is None:
        subtitle = f"내가 만든 한글 박스를 {title} 목록에 넣는 방법입니다."
    g = tk.Toplevel(win)
    g.title(f"{title} 추가하기")
    g.configure(bg="white")
    g.transient(win)
    g.resizable(False, False)
    g.attributes("-topmost", True)                  # 선택 창(맨 위)보다 앞에

    head = tk.Frame(g, bg="white")
    head.pack(fill="x", padx=22, pady=(18, 6))
    tk.Label(head, text=f"＋ {title} 추가하기", font=("맑은 고딕", 13, "bold"), bg="white",
             fg="#1F2937").pack(anchor="w")
    tk.Label(head, text=subtitle,
             font=("맑은 고딕", 9), bg="white", fg="#6B7280").pack(anchor="w", pady=(2, 0))

    txt = tk.Text(g, width=64, height=10, font=("맑은 고딕", 10), bg="#F8FAFC", fg="#1F2937",
                  relief="flat", wrap="word", padx=18, pady=14, highlightthickness=1,
                  highlightbackground="#E2E6EC", cursor="arrow")
    txt.pack(fill="both", expand=True, padx=22, pady=(6, 12))
    _render_guide(txt, guide)
    btns = tk.Frame(g, bg="white")
    btns.pack(fill="x", padx=22, pady=(10, 16))

    def open_folder():
        try:
            win.attributes("-topmost", False)        # 탐색기가 창 뒤로 숨지 않게
            g.attributes("-topmost", False)
            open_box_folder(kind)
        except Exception as e:
            print(f"⚠️ 폴더를 열지 못했습니다: {e}")

    def close():
        g.destroy()
        on_done()                                     # 닫으면 목록 새로 읽기

    tk.Button(btns, text="📁  저장 폴더 열기", command=open_folder, font=("맑은 고딕", 10, "bold"),
              bg="#0066CC", fg="white", activebackground="#0052A3", activeforeground="white",
              relief="flat", padx=16, pady=6, cursor="hand2").pack(side="left")
    tk.Button(btns, text="닫기", command=close, font=("맑은 고딕", 9), bg="white", fg="#333",
              relief="flat", padx=14, pady=5, cursor="hand2").pack(side="right")

    g.protocol("WM_DELETE_WINDOW", close)
    g.bind("<Escape>", lambda e: close())
    g.update_idletasks()                              # 박스 선택 창 가운데에 띄운다
    x = win.winfo_rootx() + (win.winfo_width() - g.winfo_reqwidth()) // 2
    y = win.winfo_rooty() + 20
    g.geometry(f"+{max(0, x)}+{max(0, y)}")
    g.lift()
    g.focus_force()


def _build_template_tab(notebook, spec, hwp, list_id, para, win, from_menu=False):
    """템플릿 탭 하나: 위쪽 막대([＋ 박스 추가하기] · [↻ 새로고침]) + 스크롤 목록."""
    title, kind, prefix, keyword, folder, func = spec
    tab = tk.Frame(notebook, bg="white")
    notebook.add(tab, text=title)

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
        win._pending_previews = []
        _, inner = _make_scroll_tab_in(body)
        templates = _list_templates(folder, prefix.lower())
        info.config(text=f"{len(templates)}개  ·  문서에서 {keyword}01 처럼 입력하고 Ctrl+0 을 누르면\n"
                         f"해당 {keyword}가 바로 생성됩니다.")
        if not templates:
            tk.Label(inner, text=f"등록된 {title}가 없습니다.\n"
                                 "위의 [＋ 박스 추가하기]를 눌러 추가 방법을 확인하세요.",
                     font=("맑은 고딕", 9), fg="#888", bg="white", justify="left"
                     ).pack(anchor="w", padx=14, pady=14)
        for n, fname in templates:
            stem = os.path.splitext(fname)[0]
            _add_row(inner, win, folder, f"{stem}.png", f"{keyword}{n} ctrl 0", fname,
                     _run_at_target(win, hwp, list_id, para, from_menu, func, n))
        pending = win._pending_previews
        win.after(150, lambda: _fit_all_previews(win, pending))

    small("↻ 새로고침", fill)
    small("＋  박스 추가하기", lambda: _open_add_window(win, spec, fill), primary=True)

    fill()
    return tab


def open_box_picker(hwp, list_id, para, tab=None, from_menu=False):
    """'박스' 문단을 지우고, 종류를 고르는 탭형 대화상자를 연다.

    tab : 처음에 보여줄 탭. "번호박스"/"글박스"/"제목박스" 중 하나(이름),
          또는 0/1/2 (인덱스, 순서는 번호박스·글박스·제목박스). 생략하면
          기존과 동일하게 첫 번째 탭(번호박스)이 보인다.

    from_menu : 메뉴바 '도구'에서 연 경우 True. 지울 '박스' 키워드 문단이
          없으므로 여기서 아무것도 지우지 않고, 박스를 실제로 넣는 순간
          커서 문단에 내용이 있으면 아래에 빈 문단을 만들어 거기에 넣는다
          (_target_para 참고). 창을 닫으면 문서는 그대로다."""
    if not from_menu:
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

    global _picker_win
    old_pos = _replace_existing_window()

    win = tk.Toplevel()
    _picker_win = win
    win.title("박스 선택")
    win.geometry("700x620" + (old_pos or ""))
    win.attributes("-topmost", True)
    win._pending_previews = []   # (photo_box, PIL이미지, Label) — 나중에 한 번에 채움
    win._preview_images = []     # 채운 뒤의 PhotoImage 참조 유지(가비지 컬렉션 방지)

    notebook = ttk.Notebook(win)
    notebook.pack(fill="both", expand=True, padx=10, pady=10)

    tab_number, tab_box, tab_title = [
        _build_template_tab(notebook, spec, hwp, list_id, para, win, from_menu)
        for spec in TAB_SPECS]

    # "박스"는 예전 이름 — 혹시 그 이름으로 부르는 코드가 있어도 동작하도록 남겨 둔다.
    tabs_by_name = {"번호박스": tab_number, "글박스": tab_box, "박스": tab_box,
                    "제목박스": tab_title}
    tabs_by_index = [tab_number, tab_box, tab_title]

    if tab is not None:
        target = tabs_by_name.get(tab)
        if target is None and isinstance(tab, int) and 0 <= tab < len(tabs_by_index):
            target = tabs_by_index[tab]
        if target is not None:
            notebook.select(target)
        else:
            print(f"   ⚠️  알 수 없는 tab 지정: {tab!r} (기본 탭으로 엽니다)")

    # 미리보기는 탭마다 목록을 채운 뒤(_build_template_tab.fill) 한 번에 맞춘다

    win.bind("<Escape>", lambda e: win.destroy())