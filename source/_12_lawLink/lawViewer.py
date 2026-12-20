"""
lawViewer.py — 조문 보기 창.

    from _12_lawLink.lawViewer import open_law_viewer
    open_law_viewer(root, ref)          # ref = lawRef.find_at(...) 결과. 메인 스레드에서 부른다.

· 창을 먼저 띄우고('불러오는 중…'), law.go.kr 호출은 별도 스레드에서 한다.
  tkinter·한글 COM 은 메인 스레드에서만 만지고, 스레드는 결과만 큐로 넘긴다.
· 찾는 조항(제N항)이 있으면 그 항을 노란 바탕으로 표시한다.
· API 를 쓸 수 없으면(OC 없음·IP 미등록·인터넷 차단) 'law.go.kr에서 열기'로 브라우저에서 연다.
"""

import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import simpledialog

from . import lawApi
from .lawRef import jo_code, ref_label

FONT = ("맑은 고딕", 10)
FONT_BOLD = ("맑은 고딕", 10, "bold")
FONT_HEAD = ("맑은 고딕", 12, "bold")
FG = "#1F2937"
SUB_FG = "#6B7280"
FOCUS_BG = "#FFF4C2"
ERR_FG = "#B91C1C"
ACCENT = "#2563EB"

_OC_PROMPT = ("법제처 OPEN API(open.law.go.kr)를 신청할 때 입력한 OC 값을 넣어 주세요.\n"
              "※ 신청 정보에 이 PC의 공인 IP가 등록되어 있어야 조문을 받아 올 수 있습니다.")


def ask_oc(parent=None):
    """OC 값을 물어 저장한다. 취소하면 None."""
    oc = simpledialog.askstring("법제처 OPEN API", _OC_PROMPT,
                                initialvalue=lawApi.get_oc(), parent=parent)
    if oc is None or not oc.strip():
        return None
    lawApi.set_oc(oc.strip())
    return oc.strip()


class LawViewer:
    def __init__(self, root, ref):
        self.root = root
        self.ref = ref
        self.q = queue.Queue()
        self.copy_text = ""

        w = self.win = tk.Toplevel(root)
        w.title(f"조문 보기 — {ref['label']}")
        w.geometry(self._geometry(w, 660, 520))
        w.minsize(420, 280)
        w.configure(bg="white")
        w.attributes("-topmost", True)       # 문서를 고치는 동안 옆에 띄워 두고 보도록
        w.bind("<Escape>", lambda e: self.close())
        w.protocol("WM_DELETE_WINDOW", self.close)

        top = tk.Frame(w, bg="white")
        top.pack(fill="x", padx=14, pady=(12, 4))
        self.head = tk.Label(top, text=ref["label"], font=FONT_HEAD, fg=FG, bg="white", anchor="w")
        self.head.pack(fill="x")
        self.sub = tk.Label(top, text="law.go.kr 에서 불러오는 중…", font=FONT, fg=SUB_FG,
                            bg="white", anchor="w")
        self.sub.pack(fill="x")

        # 버튼 줄을 먼저 아래에 붙여 둬야 창을 줄여도 버튼이 가려지지 않는다
        self.bottom = tk.Frame(w, bg="white")
        self.bottom.pack(side="bottom", fill="x", padx=14, pady=(4, 12))

        mid = tk.Frame(w, bg="white")
        mid.pack(fill="both", expand=True, padx=14, pady=4)
        sb = tk.Scrollbar(mid)
        sb.pack(side="right", fill="y")
        self.text = tk.Text(mid, wrap="word", font=FONT, fg=FG, bg="white", relief="flat",
                            padx=6, pady=6, spacing1=2, spacing3=4, yscrollcommand=sb.set,
                            highlightthickness=1, highlightbackground="#D6DEEA")
        self.text.pack(side="left", fill="both", expand=True)
        sb.config(command=self.text.yview)
        self.text.tag_configure("title", font=FONT_BOLD, spacing3=6)
        self.text.tag_configure("hang", lmargin1=0, lmargin2=18)
        self.text.tag_configure("ho", lmargin1=18, lmargin2=36)
        self.text.tag_configure("mok", lmargin1=36, lmargin2=54)
        self.text.tag_configure("text", lmargin1=0, lmargin2=0)
        self.text.tag_configure("focus", background=FOCUS_BG)
        self.text.tag_configure("err", foreground=ERR_FG)
        self.text.tag_configure("note", foreground=SUB_FG, font=("맑은 고딕", 9), spacing3=6)
        self.text.config(state="disabled")

        self._buttons([("law.go.kr에서 열기", self.open_web), ("닫기", self.close)])

        # 메뉴가 닫히며 한글 창이 앞으로 오므로, 잠시 뒤에 이 창을 앞으로
        w.after(250, self._front)
        w.after(260, self.start)

    # ── 모양 ────────────────────────────────
    @staticmethod
    def _geometry(w, width, height):
        try:
            sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
            px, py = w.winfo_pointerx(), w.winfo_pointery()
            x = min(max(px + 20, 0), sw - width - 10)
            y = min(max(py - 40, 0), sh - height - 60)
            return f"{width}x{height}+{x}+{y}"
        except Exception:
            return f"{width}x{height}"

    def _buttons(self, items):
        for c in self.bottom.winfo_children():
            c.destroy()
        for i, (label, cmd) in enumerate(reversed(items)):
            primary = (i == len(items) - 1) and len(items) > 1
            b = tk.Button(self.bottom, text=label, command=cmd, font=FONT, relief="flat",
                          padx=12, pady=3, cursor="hand2",
                          bg=ACCENT if primary else "#F3F4F6",
                          fg="white" if primary else FG,
                          activebackground="#1D4ED8" if primary else "#E5E7EB",
                          activeforeground="white" if primary else FG)
            b.pack(side="right", padx=(6, 0))

    def _front(self):
        try:
            self.win.deiconify()
            self.win.lift()
            self.win.focus_force()
        except Exception:
            pass

    def _set_text(self, chunks):
        t = self.text
        t.config(state="normal")
        t.delete("1.0", "end")
        for s, tags in chunks:
            t.insert("end", s, tags)
        t.config(state="disabled")

    # ── 동작 ────────────────────────────────
    def start(self):
        if not lawApi.get_oc():
            if ask_oc(self.win) is None:
                self.show_error(lawApi.LawApiError(
                    "OC 값이 없어 조문을 받아 올 수 없습니다.\n"
                    "'law.go.kr에서 열기'로 브라우저에서 볼 수 있습니다.", "auth"))
                return
            self._front()
        self.sub.config(text="law.go.kr 에서 불러오는 중…", fg=SUB_FG)
        self._run_worker(self._work_search)

    def _run_worker(self, fn, *args):
        threading.Thread(target=self._guard, args=(fn,) + args, daemon=True).start()
        self.win.after(100, self._poll)

    def _guard(self, fn, *args):
        try:
            fn(*args)
        except lawApi.LawApiError as e:
            self.q.put(("error", e))
        except Exception as e:                       # 예상 못 한 오류
            self.q.put(("error", lawApi.LawApiError(f"조문을 불러오지 못했습니다: {e}")))

    # 아래 두 함수는 스레드에서 돈다 — tkinter 를 만지지 않는다
    def _work_search(self):
        results = lawApi.search_law(self.ref["name"])
        law = lawApi.pick_law(self.ref["name"], results)
        if law is None:
            if not results:
                raise lawApi.LawApiError(f"'{self.ref['name']}' 법령을 찾지 못했습니다.", "notfound")
            self.q.put(("choose", results))
            return
        self._work_fetch(law)

    def _work_fetch(self, law):
        data = lawApi.fetch_article(law["mst"], jo_code(self.ref))
        self.q.put(("done", (law, data)))

    def _poll(self):
        try:
            kind, payload = self.q.get_nowait()
        except queue.Empty:
            if self.win.winfo_exists():
                self.win.after(100, self._poll)
            return
        if kind == "done":
            self.show_article(*payload)
        elif kind == "choose":
            self.show_choices(payload)
        else:
            self.show_error(payload)

    def show_article(self, law, data):
        ref = self.ref
        name = data.get("law") or law["name"]
        # 실제로 보여 주는 법령 이름으로 제목을 다시 만든다 (목록에서 고른 경우 포함)
        ref = self.ref = dict(ref, name=name)
        ref["label"] = ref_label(ref)
        self.head.config(text=ref["label"])
        self.win.title(f"조문 보기 — {ref['label']}")
        ef = _fmt_date(data.get("ef_date") or law.get("ef_date") or "")
        # 법제처 검색 결과의 현행연혁코드를 그대로 보여 준다 (lawApi 가 '현행'만 남긴다)
        self.sub.config(text=" · ".join(x for x in (
            law.get("kind"), law.get("status"), f"시행 {ef}" if ef else "") if x), fg=SUB_FG)

        chunks, plain = [], []
        for kind, s, hn in data["lines"]:
            is_note = kind.startswith("note:")
            if is_note:                              # 항·호·목 시행일: 그 줄 들여쓰기에 맞춰 회색 작은 글씨
                kind = kind[5:]
                s = s.split(": ", 1)[0] + ": " + _fmt_date(s.split(": ", 1)[-1])
            tags = (kind, "note") if is_note else (kind,)
            if ref.get("hang") and hn == ref["hang"]:
                tags = tags + ("focus",)
            chunks.append((s + "\n", tags))
            indent = {"ho": "    ", "mok": "        "}.get(kind, "")
            plain.append(indent + (f"[{s}]" if is_note else s))
        self.copy_text = "\n".join(plain)
        self._set_text(chunks)
        if ref.get("hang"):                          # 찾는 항이 보이게
            rng = self.text.tag_ranges("focus")
            if rng:
                self.text.see(rng[0])
        self._buttons([("복사", self.copy), ("law.go.kr에서 열기", self.open_web),
                       ("닫기", self.close)])

    def show_choices(self, results):
        self.sub.config(text="같은 이름의 법령이 없어 비슷한 법령을 보여 줍니다. 골라 주세요.", fg=SUB_FG)
        self._set_text([])
        lb = tk.Listbox(self.text, font=FONT, activestyle="none", relief="flat",
                        highlightthickness=0, selectbackground="#EAF1FE", selectforeground=FG)
        for r in results[:30]:
            lb.insert("end", f"{r['name']}   ({r['kind']})")
        self.text.config(state="normal")
        self.text.window_create("end", window=lb, stretch=1)
        self.text.config(state="disabled")
        lb.configure(width=70, height=min(12, len(results)))

        def pick(_e=None):
            sel = lb.curselection()
            if not sel:
                return
            law = results[sel[0]]
            self.ref = dict(self.ref, name=law["name"])
            self.ref["label"] = ref_label(self.ref)
            self.head.config(text=self.ref["label"])        # 고른 법령 이름으로 바로 바꾼다
            self.win.title(f"조문 보기 — {self.ref['label']}")
            self.sub.config(text="law.go.kr 에서 불러오는 중…", fg=SUB_FG)
            self._set_text([])
            self._run_worker(self._work_fetch, law)

        lb.bind("<Double-Button-1>", pick)
        lb.bind("<Return>", pick)
        lb.focus_set()
        self._buttons([("선택", pick), ("law.go.kr에서 열기", self.open_web), ("닫기", self.close)])

    def show_error(self, err):
        self.sub.config(text="조문을 불러오지 못했습니다.", fg=ERR_FG)
        self._set_text([(str(err) + "\n", ("text", "err"))])
        items = [("law.go.kr에서 열기", self.open_web)]
        if getattr(err, "kind", "") == "auth":
            items.append(("OC 다시 입력", self.retry_with_oc))
        items.append(("닫기", self.close))
        self._buttons(items)

    def retry_with_oc(self):
        if ask_oc(self.win) is not None:
            self._front()
            self._set_text([])
            self.start()

    def open_web(self):
        try:
            webbrowser.open(lawApi.web_url(self.ref))
        except Exception as e:
            print(f"⚠️ 브라우저를 열지 못했습니다: {e}")

    def copy(self):
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(self.copy_text)
            self.sub.config(text="조문을 복사했습니다.", fg=SUB_FG)
        except Exception:
            pass

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass


def _fmt_date(s):
    """'20261210' → '2026. 12. 10.' (모양이 다르면 그대로)."""
    s = (s or "").strip()
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}. {int(s[4:6])}. {int(s[6:8])}."
    return s


def open_law_viewer(root, ref):
    return LawViewer(root, ref)