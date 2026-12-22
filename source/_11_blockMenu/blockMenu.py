"""
blockMenu.py — 한글에서 Ctrl+Alt 를 함께 눌렀다 떼면, 커서 자리에서 '지금 쓸 수 있는 명령'만 메뉴로 띄운다.

    from _11_blockMenu.blockMenu import open_block_menu
    open_block_menu(root, hwp)        # 메인 스레드(tkinter·한글 COM)에서 부른다

흐름
    ① 커서 자리를 먼저 분석한다(문서는 바꾸지 않음, 블록·커서는 원래대로 돌려 둔다).
         - 어절: 커서가 있는(닿아 있는) 띄어쓰기 단위 덩어리   예) '1,500,000원으로'
         - 줄  : 커서가 있는 화면의 한 줄
         - 문단: 커서가 있는 문단 전체
         - 빈 문단: 공백 같은 보이지 않는 글자 말고는 아무것도 없는 문단
         (블록이 있으면 블록 글자도 함께)
    ② 명령마다 '이 자리에서 쓸 수 있는지'(check)를 보고, 쓸 수 있는 것만 메뉴에 넣는다.
       커서가 표 칸 안이면 표 명령과 "in_table": True 인 명령(괄호 안 글자 작게·조문 보기)만 넣는다.
       쓸 수 있는 명령이 하나도 없으면 메뉴를 띄우지 않는다.
    ③ 항목을 누르면(또는 ↑↓ + Enter) 한 번 더 확인(check)한 뒤 실행(run)하고, 한글 창을 다시 앞으로.
       Esc · 메뉴 밖 클릭 · 맨 아래 [닫기] · 다른 프로그램으로 전환하면 그냥 닫힌다.

명령 추가하기 — COMMANDS 에 아래 모양의 dict 를 넣는다.
    {
      "id":    "num_to_korean",
      "scope": "word" | "line" | "para" | "empty",     # 메뉴에서 묶어 보일 구역
      "check": function(ctx) -> (True, 계획) 또는 (False, 이유),
      "label": function(ctx, 계획) -> 메뉴 글자   (또는 그냥 글자),
                # 계획에 "choices": [(글자, 하위계획), …] 가 있으면 그 아래 항목들로 펼쳐 보이고,
                # 고른 항목의 하위계획으로 run 이 불린다
      "run":   function(hwp, ctx, 계획) -> 처리했으면 True,
    }
    ctx = {
      "has_block": 블록이 있는지,  "text": 블록 글자,  "sel": get_selected_pos() 값,
      "caret": 메뉴를 열 때의 커서 자리 (list_id, para, pos) — 명령은 여기로 돌아가서 시작한다,
      "line":  커서가 있는 문단 글자,  "cur": line 안에서 커서 자리(글자 수),
      "start", "end": line 안에서 블록의 처음·끝(블록이 없으면 둘 다 cur),
      "word", "word_start", "word_end": 커서가 있는 어절과 line 안 위치(없으면 "" / None),
      "vline": 커서가 있는 화면 한 줄 글자, "vstart"·"vend": line 안에서 그 줄의 처음·끝,
      "in_table": 커서가 표 칸 안인지,
      "para_empty": 문단에 보이는 글자가 하나도 없는지,
    }
    move_from_caret(hwp, ctx, n): 처음 커서 자리로 간 뒤 n 글자(음수면 왼쪽) 움직인다.
"""

import tkinter as tk

try:
    import ctypes
    import ctypes.wintypes as wt
except Exception:                     # pragma: no cover
    ctypes = None

from . import numToKorean
from . import basicPaperCmd
from . import lawArticleCmd
from . import menuCommands as mc

# 메뉴에 보이는 순서 = 구역 순서(SCOPE_ORDER) → 이 목록 순서
COMMANDS = [
    numToKorean.COMMAND,      # 어절: 숫자 → 한글 병기
    mc.SYMBOL,                # 어절: 특수기호 바꾸기
    lawArticleCmd.COMMAND,    # 어절: 조문 보기(법령 인용 위, 표 안에서도)
    mc.TIGHTEN,               # 줄:   단어 쪼개짐 정리
    mc.PARA_CTRL0,            # 문단: Ctrl+0 실행(키워드·서식 다시 맞추기·조문 서식)
    mc.PAREN_SMALL,           # 문단: 괄호 안 글자 작게(기호 문단, * 제외)
    mc.MAKE_MARKER,           # 문단: ㅁ·ㅇ·-·* 문단으로 바꾸기
    mc.TABLE,                 # 표:   표 서식·표 정리
    mc.BOX_PICKER,            # 빈 줄: 박스 넣기
    mc.TABLE_PICKER,          # 빈 줄: 표 넣기
    mc.USER_TEMPLATE,         # 빈 줄: 내 템플릿
    basicPaperCmd.COMMAND,    # 빈 줄: 기본용지
]

SCOPE_TITLES = {"word": "어절", "line": "줄", "para": "문단", "table": "표", "empty": "빈 줄"}
SCOPE_ORDER = ("word", "line", "para", "table", "empty")

MENU_FONT = ("맑은 고딕", 10)
TITLE_FONT = ("맑은 고딕", 9, "bold")
MAX_TEXT = 2000
WS_CHARS = " \t　 "

_open = {"menu": None}                # 메뉴가 떠 있는 동안 또 열지 않게


# ============================================================
# 한글 창·캐럿 위치 (Windows)
# ============================================================

def _foreground_hwnd():
    try:
        return ctypes.windll.user32.GetForegroundWindow()
    except Exception:
        return None


def _caret_screen_pos():
    """앞 창(한글)의 캐럿 아래 화면 좌표 (x, y). 못 얻으면 None."""
    if ctypes is None or not hasattr(ctypes, "windll"):
        return None

    class GUITHREADINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("flags", wt.DWORD),
                    ("hwndActive", wt.HWND), ("hwndFocus", wt.HWND),
                    ("hwndCapture", wt.HWND), ("hwndMenuOwner", wt.HWND),
                    ("hwndMoveSize", wt.HWND), ("hwndCaret", wt.HWND),
                    ("rcCaret", wt.RECT)]

    try:
        user32 = ctypes.windll.user32
        fg = user32.GetForegroundWindow()
        tid = user32.GetWindowThreadProcessId(fg, None)
        info = GUITHREADINFO()
        info.cbSize = ctypes.sizeof(GUITHREADINFO)
        if not user32.GetGUIThreadInfo(tid, ctypes.byref(info)) or not info.hwndCaret:
            return None
        rc = info.rcCaret
        if rc.right == 0 and rc.bottom == 0:
            return None
        pt = wt.POINT(rc.left, rc.bottom)
        user32.ClientToScreen(info.hwndCaret, ctypes.byref(pt))
        return pt.x, pt.y + 4
    except Exception:
        return None


def _mouse_screen_pos(root):
    return root.winfo_pointerx() + 8, root.winfo_pointery() + 12


def _restore_foreground(hwnd):
    if not hwnd:
        return
    try:
        ctypes.windll.user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


# ============================================================
# 커서 자리 분석
# ============================================================

def _sel_text(hwp):
    t = hwp.get_selected_text() or ""
    hwp.Cancel()
    return t.rstrip("\r\n")


def _read_from_caret(hwp, caret, sel_move):
    """캐럿에서 sel_move(MoveSel… 동작)로 잡은 글자. 캐럿은 원래 자리로."""
    hwp.set_pos(*caret)
    sel_move()
    t = _sel_text(hwp)
    hwp.set_pos(*caret)
    return t


def _word_around(line, cur):
    """cur 를 포함하거나 cur 에 닿아 있는 어절의 (시작, 끝). 없으면 (None, None)."""
    if not line:
        return None, None
    i = cur
    if (i >= len(line) or line[i] in WS_CHARS) and i > 0 and line[i - 1] not in WS_CHARS:
        i -= 1                                       # 어절 바로 뒤에 커서
    if i >= len(line) or line[i] in WS_CHARS:
        return None, None
    s = i
    while s > 0 and line[s - 1] not in WS_CHARS:
        s -= 1
    e = i
    while e < len(line) and line[e] not in WS_CHARS:
        e += 1
    return s, e


def analyze(hwp):
    """커서 자리(어절·줄·문단·블록)를 분석한다. 문서는 바꾸지 않는다."""
    ctx = {"has_block": False, "text": "", "sel": None, "caret": None,
           "line": "", "cur": None, "start": None, "end": None, "before": "",
           "word": "", "word_start": None, "word_end": None,
           "vline": "", "vstart": None, "vend": None, "para_empty": False, "in_table": False}
    try:
        sel = hwp.get_selected_pos()
    except Exception:
        sel = None
    has_block = bool(sel and sel[0] and tuple(sel[1:4]) != tuple(sel[4:7]))

    try:
        ctx["caret"] = tuple(hwp.get_pos())
    except Exception as e:
        print(f"⚠️ 커서 위치를 읽지 못했습니다: {e}")
        return ctx

    if has_block:
        ctx["has_block"] = True
        ctx["sel"] = tuple(sel)
        try:
            text = hwp.get_selected_text() or ""
        except Exception:
            text = ""
        ctx["text"] = text.rstrip("\r\n") if len(text) <= MAX_TEXT else ""

    caret = ctx["caret"]
    try:
        # 문단: 캐럿 앞(문단 처음까지) + 뒤(문단 끝까지)
        before = _read_from_caret(hwp, caret, hwp.MoveSelParaBegin)
        after = _read_from_caret(hwp, caret, hwp.MoveSelParaEnd)
        line, cur = before + after, len(before)
        ctx.update(line=line, cur=cur, start=cur, end=cur, before=before,
                   para_empty=not line.strip(WS_CHARS))

        # 줄: 캐럿 앞(줄 처음까지) + 뒤(줄 끝까지)
        try:
            vb = _read_from_caret(hwp, caret, hwp.MoveSelLineBegin)
            va = _read_from_caret(hwp, caret, hwp.MoveSelLineEnd)
            ctx.update(vline=vb + va, vstart=cur - len(vb), vend=cur + len(va))
        except Exception:
            ctx["vline"] = ""

        # 표 칸 안인지
        try:
            ctx["in_table"] = bool(hwp.is_cell())
        except Exception:
            ctx["in_table"] = False

        # 어절
        ws, we = _word_around(line, cur)
        if ws is not None:
            ctx.update(word=line[ws:we], word_start=ws, word_end=we)

        # 블록: 캐럿 앞(→ 방향으로 잡음)이나 뒤(← 방향)에 있다
        if has_block:
            t = ctx["text"]
            if t and line[cur - len(t):cur] == t:
                ctx.update(start=cur - len(t), end=cur)
            elif t and line[cur:cur + len(t)] == t:
                ctx.update(start=cur, end=cur + len(t))
            else:                                     # 여러 문단에 걸친 블록 등
                ctx.update(start=None, end=None)
    except Exception as e:
        print(f"⚠️ 커서 둘레 글자를 읽지 못했습니다: {e}")
    finally:
        try:
            if has_block:
                hwp.select_text(ctx["sel"])           # 블록을 원래대로
            else:
                hwp.set_pos(*caret)
        except Exception:
            pass
    return ctx


def move_from_caret(hwp, ctx, n):
    """처음 커서 자리로 돌아간 뒤 오른쪽(n>0)·왼쪽(n<0)으로 n 글자 움직인다."""
    hwp.Cancel()
    hwp.set_pos(*ctx["caret"])
    step = hwp.MoveRight if n > 0 else hwp.MoveLeft
    for _ in range(abs(n)):
        step()


def available_commands(ctx):
    """[(명령, 계획, 메뉴 글자), …] — 이 자리에서 쓸 수 있는 명령만, 구역 순서대로."""
    out = []
    in_table = ctx.get("in_table")
    for scope in SCOPE_ORDER:
        for cmd in COMMANDS:
            if cmd.get("scope") != scope:
                continue
            # 표 칸 안에서는 표 명령과, 표 안에서도 쓰도록 표시한 명령("in_table": True)만 보인다
            if in_table and scope != "table" and not cmd.get("in_table"):
                continue
            try:
                ok, plan = cmd["check"](ctx)
            except Exception as e:
                print(f"⚠️ 명령 '{cmd.get('id')}' 검토 실패: {e}")
                ok, plan = False, None
            if not ok:
                continue
            label = cmd["label"]
            try:
                label = label(ctx, plan) if callable(label) else label
            except Exception:
                label = cmd.get("id")
            out.append((cmd, plan, label))
    return out


# ============================================================
# 메뉴(직접 그린 드롭다운)
#   - Esc · 메뉴 밖 클릭 · [닫기] · 다른 프로그램으로 전환 → 닫힘
#   - ↑ ↓ 로 고르고 Enter, 또는 마우스로 클릭
#   (Windows 기본 팝업 메뉴는 다른 프로그램이 앞에 있을 때 밖을 눌러도 안 닫히는 문제가 있어
#    직접 만든 창을 쓴다. Esc·밖 클릭은 창에 포커스가 없어도 알아채도록 0.04초마다 확인한다.)
# ============================================================

BG = "#FFFFFF"
BORDER = "#C9CED6"
HOVER = "#EAF1FE"
FG = "#1F2937"
SUB_FG = "#6B7280"
DISABLED_FG = "#9CA3AF"          # 누를 수 없는 항목 글자
NOTE_FG = "#B45309"              # 그 옆 안내 글자
SCOPE_FG = "#1D4ED8"             # 구역 제목(어절·줄·문단·표·빈 줄)
SCOPE_BG = "#EEF3FC"
SCOPE_BAR = "#2563EB"
GROUP_FG = "#111827"             # 묶음 제목(박스 넣기·내 템플릿 넣기 …)
GUIDE = "#D6DEEA"                # 묶음 아래 항목 왼쪽 안내선
POLL_MS = 40
MAX_CHOICES = 15                  # 하위 항목(템플릿 목록 등)은 이만큼만 보인다

VK_ESCAPE, VK_LBUTTON, VK_RBUTTON, VK_MBUTTON = 0x1B, 0x01, 0x02, 0x04


def _key_down(vk):
    try:
        return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return False


def _force_foreground(hwnd):
    """다른 프로그램(한글)이 앞에 있어도 이 창을 앞으로 가져와 키 입력(Esc·↑↓)을 받게 한다."""
    try:
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        fg = user32.GetForegroundWindow()
        fg_tid = user32.GetWindowThreadProcessId(fg, None)
        my_tid = kernel32.GetCurrentThreadId()
        if fg_tid and fg_tid != my_tid:
            user32.AttachThreadInput(my_tid, fg_tid, True)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        if fg_tid and fg_tid != my_tid:
            user32.AttachThreadInput(my_tid, fg_tid, False)
    except Exception:
        pass


class _Dropdown:
    """entries: [("scope", 글자) | ("group", 글자) | ("item", 글자, 값, 들여쓰기)
                | ("note", 글자, 안내) | ("sep",)]
       note: 흐린 글씨 + 작은 회색 안내. 누를 수 없고 ↑↓ 로도 고르지 않는다."""

    def __init__(self, root, pos, entries, on_pick, on_close, hwp_hwnd=None):
        self.root, self.on_pick, self.on_close = root, on_pick, on_close
        self.hwp_hwnd = hwp_hwnd
        self.closed = False
        self.items = []            # [(라벨 위젯, 값)]
        self.index = -1
        self.prev_mouse = True     # 메뉴를 연 클릭이 '밖 클릭'으로 잡히지 않게 처음엔 눌림으로 본다

        win = self.win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.configure(bg=BORDER)
        try:
            win.attributes("-topmost", True)
        except tk.TclError:
            pass
        body = tk.Frame(win, bg=BG)
        body.pack(padx=1, pady=1)

        for e in entries:
            kind = e[0]
            if kind == "sep":
                tk.Frame(body, bg="#E5E7EB", height=1).pack(fill="x", padx=8, pady=4)
            elif kind == "scope":                       # 구역 제목: 색 띠 + 왼쪽 막대 + 굵게
                band = tk.Frame(body, bg=SCOPE_BG)
                band.pack(fill="x", pady=(2, 2))
                tk.Frame(band, bg=SCOPE_BAR, width=4).pack(side="left", fill="y")
                tk.Label(band, text=e[1], font=("맑은 고딕", 10, "bold"), fg=SCOPE_FG, bg=SCOPE_BG,
                         anchor="w", padx=10, pady=4).pack(side="left", fill="x", expand=True)
            elif kind == "note":                        # 누를 수 없는 안내 줄
                row = tk.Frame(body, bg=BG)
                row.pack(fill="x")
                tk.Label(row, text=e[1], font=("맑은 고딕", 10), fg=DISABLED_FG, bg=BG,
                         anchor="w", padx=16, pady=4).pack(side="left")
                tk.Label(row, text=e[2], font=("맑은 고딕", 9), fg=NOTE_FG, bg=BG,
                         anchor="w").pack(side="left", padx=(0, 12))
            elif kind == "group":                       # 묶음 제목: 굵게 + ▾
                tk.Label(body, text="▾ " + e[1], font=("맑은 고딕", 10, "bold"), fg=GROUP_FG, bg=BG,
                         anchor="w", padx=16, pady=3).pack(fill="x", pady=(2, 0))
            else:
                _, text, value, indent = e
                row = tk.Frame(body, bg=BG)
                row.pack(fill="x")
                if indent:                              # 묶음 아래 항목: 왼쪽 안내선 + 들여쓰기
                    tk.Frame(row, bg=BG, width=24).pack(side="left", fill="y")
                    tk.Frame(row, bg=GUIDE, width=2).pack(side="left", fill="y")
                lbl = tk.Label(row, text=text, font=("맑은 고딕", 10), fg=FG, bg=BG,
                               anchor="w", padx=12 if indent else 16, pady=4, cursor="hand2")
                lbl.pack(side="left", fill="x", expand=True)
                n = len(self.items)
                lbl.bind("<Enter>", lambda ev, i=n: self._highlight(i))
                lbl.bind("<Button-1>", lambda ev, v=value: self.pick(v))
                self.items.append((lbl, value))

        win.bind("<Escape>", lambda e: self.close())
        win.bind("<Up>", lambda e: self._move(-1))
        win.bind("<Down>", lambda e: self._move(1))
        win.bind("<Return>", lambda e: self._enter())
        win.bind("<KP_Enter>", lambda e: self._enter())

        # 위치: 커서 아래, 화면 밖으로 나가면 위로
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        x, y = pos
        if x + w > sw:
            x = max(0, sw - w - 4)
        if y + h > sh - 40:
            y = max(0, y - h - 28)
        win.geometry(f"+{x}+{y}")
        win.deiconify()
        win.update_idletasks()
        try:
            self.hwnd = int(win.wm_frame(), 16)
        except Exception:
            self.hwnd = None
        if self.hwnd:
            _force_foreground(self.hwnd)
        win.focus_force()
        win.after(POLL_MS, self._poll)

    # ── 고르기 ──
    def _highlight(self, i):
        for k, (lbl, _) in enumerate(self.items):
            lbl.config(bg=HOVER if k == i else BG)
        self.index = i

    def _move(self, d):
        if self.items:
            self._highlight((self.index + d) % len(self.items))

    def _enter(self):
        if 0 <= self.index < len(self.items):
            self.pick(self.items[self.index][1])

    def pick(self, value):
        self.close(picked=value)

    # ── 닫기 ──
    def close(self, picked=None):
        if self.closed:
            return
        self.closed = True
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        self.on_close(picked)

    def _poll(self):
        if self.closed:
            return
        try:
            if _key_down(VK_ESCAPE):                       # 포커스가 없어도 Esc 로 닫힘
                return self.close()
            down = any(_key_down(vk) for vk in (VK_LBUTTON, VK_RBUTTON, VK_MBUTTON))
            if down and not self.prev_mouse:               # 방금 누른 클릭이 메뉴 밖이면 닫힘
                x, y = self.win.winfo_pointerxy()
                wx, wy = self.win.winfo_rootx(), self.win.winfo_rooty()
                if not (wx <= x < wx + self.win.winfo_width() and wy <= y < wy + self.win.winfo_height()):
                    return self.close()
            self.prev_mouse = down
            fg = _foreground_hwnd()                        # 다른 프로그램으로 넘어가면 닫힘
            if fg and self.hwnd and fg not in (self.hwnd, self.hwp_hwnd):
                return self.close()
        except tk.TclError:
            return self.close()
        self.win.after(POLL_MS, self._poll)


def _entries(items):
    """available_commands 결과 → 드롭다운 줄 목록."""
    out, last_scope = [], None
    for cmd, plan, label in items:
        if cmd["scope"] != last_scope:
            if last_scope is not None:
                out.append(("sep",))
            out.append(("scope", SCOPE_TITLES.get(cmd["scope"], "")))
            last_scope = cmd["scope"]
        choices = plan.get("choices") if isinstance(plan, dict) else None
        if isinstance(plan, dict) and plan.get("disabled"):
            out.append(("note", label, plan.get("note", "")))
        elif choices:
            out.append(("group", label))
            for sub_label, sub_plan in choices[:MAX_CHOICES]:
                out.append(("item", sub_label, (cmd, sub_plan), 1))
            if len(choices) > MAX_CHOICES:
                out.append(("group", f"   … 외 {len(choices) - MAX_CHOICES}개"))
        else:
            out.append(("item", label, (cmd, None), 0))
    out.append(("sep",))
    out.append(("item", "닫기   (Esc)", None, 0))
    return out


def _notify(parent, message):
    from tkinter import messagebox
    try:
        messagebox.showinfo("명령", message, parent=parent)
    except tk.TclError:
        print(f"ℹ️ {message}")


def open_block_menu(root, hwp):
    """쓸 수 있는 명령이 있으면 드롭다운을 띄운다. 띄웠으면 True."""
    if hwp is None or _open["menu"] is not None:
        return False

    hwp_hwnd = _foreground_hwnd()
    pos = _caret_screen_pos() or _mouse_screen_pos(root)
    ctx = analyze(hwp)
    items = available_commands(ctx)
    if not items:
        print("ℹ️ (Ctrl+Alt 메뉴) 이 자리에서 쓸 수 있는 명령이 없습니다.")
        return False

    def on_close(picked):
        _open["menu"] = None
        _restore_foreground(hwp_hwnd)
        if picked is not None:                     # 창이 닫힌 뒤 명령 실행
            root.after(30, lambda: _run(picked))

    def _run(picked):
        cmd, sub_plan = picked
        try:
            ok, plan = cmd["check"](ctx)           # 실행 직전에 한 번 더 확인
        except Exception as e:
            ok, plan = False, f"검토 중 오류: {e}"
        if not ok:
            _notify(root, plan)
            _restore_foreground(hwp_hwnd)
            return
        try:
            cmd["run"](hwp, ctx, sub_plan if sub_plan is not None else plan)
        except Exception as e:
            print(f"❌ 명령 '{cmd.get('id')}' 실행 실패: {e}")
            _notify(root, f"실행하지 못했습니다: {e}")
        _restore_foreground(hwp_hwnd)

    _open["menu"] = _Dropdown(root, pos, _entries(items), on_pick=None, on_close=on_close,
                              hwp_hwnd=hwp_hwnd)
    return True
