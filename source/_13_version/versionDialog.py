"""
versionDialog.py — 메뉴바 '도구 → 버전기록' 대화상자  (_13_version 폴더)

    from _13_version.versionDialog import open_version_dialog
    open_version_dialog(hwp)

흐름
    1. 지금 한글에서 편집 중인 문서의 경로와 문서 ID(문서 정보 '기타' 칸)를 읽고,
       기록할 백업 폴더를 정한다(versionStore.resolve_target).
       한 번도 저장 안 한 새 문서면 안내 후 끝.
    2. 대화상자에 문서 이름·백업 폴더·다음 버전 번호·최근 기록을 보여 주고, 기록을 입력받는다.
    3. '기록' 을 누르면
         ⓪ 문서 ID 가 없으면 새로 만들어 문서 정보 '기타' 칸에 넣고
         ① 한글 문서를 저장(hwp.save)해서 지금 화면 내용을 파일에 반영하고
         ② 그 파일을 백업 폴더에 '이름_v1.2.hwpx' 로 복사한 뒤
         ③ 버전기록.csv 에 버전·일시·기록을 한 줄 남긴다.  (②③ 은 versionStore.py)

COM(한글) 호출은 모두 tkinter 메인 스레드(버튼 콜백)에서 한다 — 별도 스레드를 쓰지 않는다.
"""

import os
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

from _13_version.versionStore import (
    resolve_target, plan_version, record_version, VersionError, CSV_NAME,
    extract_doc_id, put_doc_id, new_doc_id,
)

FONT = "맑은 고딕"
ACCENT = "#0066CC"
RECENT_COUNT = 5            # 대화상자에 보여 줄 최근 기록 수

_dialog = None              # 창은 하나만 띄운다


# ─────────────────────────────────────────────────────────────────────────────
# 한글 쪽
# ─────────────────────────────────────────────────────────────────────────────
def _current_doc_path(hwp):
    """편집 중인 문서의 전체 경로. 저장된 적 없는 새 문서면 ''."""
    try:
        path = hwp.Path                       # pyhwpx: 현재 문서 전체 경로
        if path:
            return path
    except Exception:
        pass
    try:
        return hwp.XHwpDocuments.Active_XHwpDocument.FullName or ""
    except Exception:
        return ""


def _same_doc(a, b):
    return bool(a) and os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _is_modified(hwp):
    """문서에 저장 안 된 변경이 있는지. 읽지 못하면 True(저장을 시도하는 쪽으로)."""
    try:
        return bool(hwp.IsModified)           # pyhwpx: 저장 후 바뀐 내용이 있으면 True
    except Exception:
        return True


def _save_doc(hwp):
    """지금 화면 내용을 원래 파일에 반영한다. 파일이 화면과 같아졌으면 True.

    - 바뀐 내용이 없으면 저장하지 않는다(파일이 이미 화면과 같다).
      ※ hwp.save() 기본값(save_if_dirty=True)은 바뀐 게 없으면 저장을 건너뛰고
        False 를 돌려주므로, 그 값을 '실패'로 보면 안 된다.
    - 바뀐 내용이 있으면 무조건 저장(save_if_dirty=False)하고,
      반환값과 상관없이 저장 뒤 '바뀐 내용 없음' 상태가 되었는지로 성공을 판단한다.
    """
    if not _is_modified(hwp):
        return True
    try:
        hwp.save(False)
    except Exception:
        try:
            hwp.HAction.Run("FileSave")
        except Exception:
            return False
    return not _is_modified(hwp)


def _summary(hwp):
    com = getattr(hwp, "hwp", hwp)                # pyhwpx 면 안쪽 COM 객체
    return com.XHwpDocuments.Active_XHwpDocument.XHwpSummaryInfo


def _read_doc_id(hwp):
    """문서 정보 '기타'(Comments) 칸의 문서 ID. 없거나 못 읽으면 None."""
    try:
        return extract_doc_id(_summary(hwp).Comments)
    except Exception:
        return None


def _write_doc_id(hwp, doc_id):
    """문서 정보 '기타' 칸에 문서 ID 를 넣는다(다른 내용은 그대로). 성공하면 True."""
    try:
        si = _summary(hwp)
        si.Comments = put_doc_id(si.Comments, doc_id)
        return extract_doc_id(si.Comments) == doc_id
    except Exception as e:
        print(f"⚠️ 문서 ID 를 문서 정보에 넣지 못했습니다: {e}")
        return False


def _norm(p):
    return os.path.normcase(os.path.abspath(p or ""))


def _find_doc_by_path(docs, path):
    """한글에 열린 문서 중 경로가 path 인 문서 객체(없으면 None)."""
    try:
        n = docs.Count
    except Exception:
        return None
    for i in range(n):
        try:
            d = docs.Item(i)
            if _norm(d.FullName) == _norm(path):
                return d
        except Exception:
            continue
    return None


def _open_backup_readonly(hwp, path, on_done=None):
    """백업 파일을 읽기 전용으로 연다.

    ※ 편집 중인 문서를 절대 건드리지 않도록 RepoWiz 는 한글 문서에 파일을 '불러오지' 않는다.
      (hwp.open, 새 탭 문서 객체의 Open 모두 실제 한글에서 편집 중인 문서 자리에 열리는 문제가 있었다 — 2026-12-20)
      대신
        ① 백업 파일에 Windows '읽기 전용' 속성을 건다(한글에서 고쳐도 덮어쓸 수 없게 하는 안전장치)
        ② 탐색기에서 더블클릭한 것과 같이 os.startfile 로 연다 → 한글이 새 탭/새 창에 직접 연다
        ③ 열릴 때까지 기다렸다가(최대 약 8초), 경로가 백업 파일과 같은 문서만 골라 EditMode = 0
    on_done(메시지) : ③이 끝나면 호출(문제가 있을 때만 메시지, 정상이면 '').
    """
    import stat
    try:
        os.chmod(path, stat.S_IREAD)                                    # ①
    except OSError as e:
        print(f"⚠️ 읽기 전용 속성을 걸지 못했습니다: {e}")
    try:
        os.startfile(path)                                              # ②
    except Exception as e:
        return False, f"백업 파일을 열지 못했습니다: {e}"

    com = getattr(hwp, "hwp", hwp)
    tk_root = tk._default_root
    tries = {"n": 0}

    def make_readonly():                                                # ③
        tries["n"] += 1
        try:
            docs = com.XHwpDocuments
            d = _find_doc_by_path(docs, path)
        except Exception:
            d = None
        if d is None:
            if tries["n"] < 32 and tk_root is not None:
                tk_root.after(250, make_readonly)
            elif on_done:
                on_done("백업본은 열었지만 RepoWiz 가 연결된 한글 창에서 찾지 못해 읽기 전용으로 바꾸지 못했습니다.\n"
                        "(파일 자체에 읽기 전용 속성을 걸어 두어 원본 백업은 덮어써지지 않습니다.)")
            return
        try:
            if _norm(docs.Active_XHwpDocument.FullName) != _norm(path):
                d.SetActive_XHwpDocument()
            if _norm(docs.Active_XHwpDocument.FullName) == _norm(path):  # 활성 문서가 백업본일 때만
                com.EditMode = 0
                if on_done:
                    on_done("")
                return
        except Exception as e:
            print(f"⚠️ 읽기 전용 전환 중 오류: {e}")
        if on_done:
            on_done("백업본은 열었지만 편집 모드를 읽기 전용으로 바꾸지 못했습니다.\n"
                    "(파일 자체에 읽기 전용 속성을 걸어 두어 원본 백업은 덮어써지지 않습니다.)")

    if tk_root is not None:
        tk_root.after(500, make_readonly)
    return True, ""


def _open_folder(path):
    try:
        os.makedirs(path, exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(path)
        else:
            print(f"ℹ️ 폴더: {path}")
    except Exception as e:
        messagebox.showerror("버전기록", f"폴더를 열지 못했습니다.\n{path}\n\n{e}")


# ─────────────────────────────────────────────────────────────────────────────
# 대화상자
# ─────────────────────────────────────────────────────────────────────────────
def open_version_dialog(hwp):
    global _dialog
    try:
        if _dialog is not None and _dialog.winfo_exists():
            _dialog.destroy()                 # 다른 문서일 수 있으므로 새로 연다
    except Exception:
        pass

    doc_path = _current_doc_path(hwp)
    if not doc_path:
        messagebox.showwarning(
            "버전기록",
            "아직 저장하지 않은 새 문서입니다.\n"
            "먼저 [파일 → 저장하기]로 문서를 저장한 뒤 버전기록을 해 주세요.")
        return

    # ── 기록할 폴더 정하기(문서 ID 기준) ──
    state = {"doc_id": _read_doc_id(hwp)}
    target = resolve_target(doc_path, state["doc_id"])
    if target["status"] == "id_copy":
        same = messagebox.askyesno(
            "버전기록",
            "이 문서는 아래 문서와 같은 문서 ID 를 가지고 있습니다.\n\n"
            f"  {target['other']}\n\n"
            "같은 문서의 이어지는 버전입니까?\n\n"
            "· 예      : 그 문서의 기록에 이어서 저장\n"
            "· 아니요 : 다른 이름으로 저장해 만든 별개 문서로 보고 새로 기록")
        if same:
            target["status"] = "id"
        else:
            state["doc_id"] = None              # 기록할 때 새 ID 를 넣는다
            target = resolve_target(doc_path, None)
    state["target"] = target

    win = tk.Toplevel()
    _dialog = win
    win.title("버전기록")
    win.configure(bg="white")
    win.attributes("-topmost", True)

    # 버튼 줄을 먼저 아래에 붙인다 → 창이 작아져도 버튼은 항상 보인다
    bottom = tk.Frame(win, bg="white")
    bottom.pack(side="bottom", fill="x", padx=24, pady=(0, 16))

    box = tk.Frame(win, bg="white")
    box.pack(fill="both", expand=True, padx=24, pady=(20, 12))

    def label(text, size=9, fg="#333", bold=False, top=0):
        w = tk.Label(box, text=text, font=(FONT, size, "bold" if bold else "normal"),
                     fg=fg, bg="white", anchor="w", justify="left", wraplength=560)
        w.pack(fill="x", pady=(top, 0))
        return w

    label("버전기록", size=14, bold=True)
    label("지금 편집 중인 문서를 저장하고, 그 상태를 기록과 함께 백업 폴더에 따로 보관합니다.",
          fg="#666")

    label("문서", bold=True, top=14)
    label(os.path.basename(doc_path))
    if state["doc_id"]:
        label(f"문서 ID  {state['doc_id']}", size=8, fg="#666")
    else:
        label("문서 ID  없음 — 이번에 기록할 때 새로 부여합니다(파일 → 문서 정보 '기타' 칸)",
              size=8, fg="#666")

    label("백업 폴더", bold=True, top=10)
    folder_row = tk.Frame(box, bg="white")
    folder_row.pack(fill="x")
    folder_lbl = tk.Label(folder_row, font=(FONT, 9), fg="#333", bg="#F5F7FA", anchor="w",
                          justify="left", wraplength=470, padx=6, pady=4)
    folder_lbl.pack(side="left", fill="x", expand=True)
    tk.Button(folder_row, text="폴더 열기", font=(FONT, 9), relief="flat", bg="#EEF2F7",
              padx=10, cursor="hand2",
              command=lambda: _open_folder(state["target"]["folder"])
              ).pack(side="left", padx=(8, 0))

    status_lbl = tk.Label(box, font=(FONT, 8), fg="#B06000", bg="white", anchor="w",
                          justify="left", wraplength=560)
    status_lbl.pack(fill="x")

    # ── 버전 번호 ──
    ver_head = label("버전", bold=True, top=10)
    ver_row = tk.Frame(box, bg="white")
    ver_row.pack(fill="x")
    ver_lbl = tk.Label(ver_row, font=(FONT, 12, "bold"), fg=ACCENT, bg="white", anchor="w")
    ver_lbl.pack(side="left")
    major_var = tk.BooleanVar(master=win, value=False)
    major_chk = tk.Checkbutton(ver_row, text="큰 변경 (앞 번호 올리기)",
                               variable=major_var, font=(FONT, 9), bg="white",
                               activebackground="white", cursor="hand2")
    major_chk.pack(side="left", padx=(16, 0))

    # ── 기록 입력 ──
    label("기록 내용", bold=True, top=10)
    note = tk.Text(box, height=4, font=(FONT, 10), relief="solid", bd=1, wrap="word")
    note.pack(fill="x")
    label("예) 국장님 검토 의견 반영, 2장 통계 수정     (Ctrl+Enter: 기록)", fg="#888", size=8)

    # ── 최근 기록 ──
    label("최근 기록", bold=True, top=12)
    recent = tk.Text(box, height=RECENT_COUNT + 1, font=(FONT, 9), relief="flat", bd=0,
                     bg="#F5F7FA", fg="#444", wrap="none", cursor="arrow",
                     padx=6, pady=3, spacing1=2, spacing3=2)
    recent.pack(fill="x")
    recent_scroll = tk.Scrollbar(box, orient="horizontal", command=recent.xview)
    recent.config(xscrollcommand=recent_scroll.set)
    recent_scroll.pack(fill="x")        # 파일 이름이 길면 옆으로 넘겨 볼 수 있게

    # 최근 기록 표의 글꼴·태그
    body_font = tkfont.Font(family=FONT, size=9)
    head_font = tkfont.Font(family=FONT, size=9, weight="bold")
    recent.tag_configure("head", font=head_font, foreground="#333", background="#E6EBF2")
    recent.tag_configure("link", foreground=ACCENT, underline=True)
    recent.tag_configure("missing", foreground="#AAAAAA", overstrike=True)
    recent.tag_bind("link", "<Enter>", lambda e: recent.config(cursor="hand2"))
    recent.tag_bind("link", "<Leave>", lambda e: recent.config(cursor="arrow"))

    def open_backup(path):
        if not os.path.isfile(path):
            messagebox.showwarning("버전기록", f"백업 파일이 없습니다.\n{path}", parent=win)
            return

        # 열기 전에 편집 중인 문서를 저장한다(바뀐 내용이 없으면 저장하지 않는다)
        if not _same_doc(_current_doc_path(hwp), doc_path):
            messagebox.showwarning(
                "버전기록",
                "대화상자를 연 뒤 한글의 현재 문서가 바뀌었습니다.\n"
                "편집 중인 문서 탭으로 돌아가 버전기록을 다시 열어 주세요.", parent=win)
            win.destroy()
            return
        if not _save_doc(hwp):
            go = messagebox.askyesno(
                "버전기록",
                "편집 중인 문서를 저장하지 못했습니다.\n"
                "(읽기 전용 문서이거나 한글에 다른 창이 열려 있을 수 있습니다)\n\n"
                "저장하지 않은 채로 백업 파일을 열까요?\n"
                "편집 중인 문서는 닫히지 않고 그대로 남습니다.",
                default="no", parent=win)
            if not go:
                return

        def done(msg):
            if msg:
                messagebox.showwarning("버전기록", msg)
            else:
                print(f"📖 읽기 전용으로 열림: {path}")

        ok, why = _open_backup_readonly(hwp, path, on_done=done)
        if ok:
            win.destroy()          # 한글 화면이 가려지지 않게 닫는다(다시 기록하려면 원래 문서 탭에서 다시 열기)
        else:
            messagebox.showerror("버전기록", f"{why}\n\n{path}", parent=win)

    def refresh():
        """버전 번호·폴더·최근 기록을 다시 그린다(체크박스를 바꿀 때마다)."""
        t = state["target"]
        plan = plan_version(doc_path, t, major_var.get())
        folder_lbl.config(text=plan["folder"])
        folder_name = os.path.basename(t["folder"])
        in_backup = os.path.normcase(os.path.dirname(os.path.abspath(doc_path))) == \
            os.path.normcase(os.path.abspath(t["folder"]))
        if in_backup:
            msg = "백업 폴더 안의 파일입니다. 이 폴더의 기록에 이어서 저장합니다."
        elif t["status"] == "id" and folder_name != t["base"]:
            msg = f"문서 이름이나 위치가 바뀌었지만, 같은 문서의 기존 기록('{folder_name}' 폴더)에 이어서 저장합니다."
        elif t["status"] == "new_conflict":
            msg = f"'{t['base']}' 폴더는 다른 문서의 기록이라 '{folder_name}' 폴더를 새로 만듭니다."
        else:
            msg = ""
        status_lbl.config(text=msg)
        if msg:                                  # 안내할 게 없으면 빈 줄도 남기지 않는다
            status_lbl.pack(fill="x", pady=(4, 0), before=ver_head)
        else:
            status_lbl.pack_forget()
        ver_lbl.config(text=f"{plan['version']}   →  {plan['file_name']}")
        major_chk.config(state="disabled" if plan["is_first"] else "normal")

        recent.config(state="normal")
        recent.delete("1.0", "end")
        rows = plan["history"][-RECENT_COUNT:][::-1]
        if not rows:
            recent.insert("end", "아직 기록이 없습니다. 이번 기록이 v1.0 이 됩니다.")
        else:
            heads = ["버전", "저장일시", "백업파일 (누르면 읽기 전용으로 열기)", "기록"]
            cells = []
            for r in rows:
                lines = (r.get("기록") or "").splitlines()
                cells.append([r.get("버전", ""), (r.get("저장일시") or "")[:16],   # 초는 빼고
                              r.get("백업파일", ""), lines[0] if lines else ""])
            # 열 너비 = 그 열에서 가장 긴 글자 폭 + 여백 → 탭 위치
            gap, x, tabs = 18, 0, []
            for i in range(3):
                w = max([head_font.measure(heads[i])] + [body_font.measure(c[i]) for c in cells])
                x += w + gap
                tabs.append(x)
            recent.config(tabs=tabs)
            recent.insert("end", "\t".join(heads) + "\n", "head")
            for n, c in enumerate(cells):
                path = os.path.join(t["folder"], c[2])
                recent.insert("end", f"{c[0]}\t{c[1]}\t")
                if c[2] and os.path.isfile(path):
                    tag = f"file{n}"
                    recent.insert("end", c[2], ("link", tag))
                    recent.tag_bind(tag, "<Button-1>", lambda e, p=path: open_backup(p))
                else:
                    recent.insert("end", c[2] or "-", "missing")
                recent.insert("end", f"\t{c[3]}\n")
        recent.config(state="disabled")

    major_var.trace_add("write", lambda *_: refresh())
    refresh()

    # ── 기록 실행 ──
    def do_record(event=None):
        text = note.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("버전기록", "기록 내용을 입력해 주세요.", parent=win)
            note.focus_set()
            return "break"

        # 대화상자를 연 뒤 다른 문서로 바꿨으면 엉뚱한 문서를 백업하지 않도록 막는다
        now_path = _current_doc_path(hwp)
        if os.path.normcase(os.path.abspath(now_path or "")) != \
                os.path.normcase(os.path.abspath(doc_path)):
            messagebox.showwarning(
                "버전기록",
                "대화상자를 연 뒤 한글의 현재 문서가 바뀌었습니다.\n"
                "버전기록을 다시 열어 주세요.", parent=win)
            win.destroy()
            return "break"

        record_btn.config(state="disabled")
        try:
            doc_id = state["doc_id"]
            if not doc_id:                     # 처음 기록 → 문서 정보에 ID 를 넣는다(저장은 아래에서)
                doc_id = new_doc_id()
                if not _write_doc_id(hwp, doc_id):
                    doc_id = ""                # 못 넣어도 기록은 한다(이름으로만 찾게 됨)
            if not _save_doc(hwp):
                messagebox.showerror(
                    "버전기록",
                    "한글 문서를 저장하지 못했습니다.\n"
                    "읽기 전용 문서인지, 다른 창(대화상자)이 열려 있는지 확인해 주세요.",
                    parent=win)
                return "break"
            row, dest = record_version(doc_path, text, state["target"],
                                       major_var.get(), doc_id)
            state["doc_id"] = doc_id or None
        except VersionError as e:
            messagebox.showerror("버전기록", str(e), parent=win)
            return "break"
        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("버전기록", f"기록하지 못했습니다.\n\n{e}", parent=win)
            return "break"
        finally:
            try:
                record_btn.config(state="normal")
            except tk.TclError:
                pass

        print(f"✅ 버전기록 {row['버전']}: {dest}")
        win.destroy()
        messagebox.showinfo(
            "버전기록",
            f"{row['버전']} 으로 기록했습니다.\n\n"
            f"{os.path.basename(dest)}\n{CSV_NAME} 에 기록 추가")
        return "break"

    tk.Button(bottom, text="취소", command=win.destroy, font=(FONT, 9), relief="flat",
              bg="#EEF2F7", padx=18, pady=4, cursor="hand2").pack(side="right")
    record_btn = tk.Button(bottom, text="기록", command=do_record,
                           bg=ACCENT, fg="white", activebackground="#0055AA",
                           activeforeground="white", font=(FONT, 9, "bold"),
                           relief="flat", padx=18, pady=4, cursor="hand2")
    record_btn.pack(side="right", padx=(0, 8))

    note.bind("<Control-Return>", do_record)
    win.bind("<Escape>", lambda e: win.destroy())

    win.update_idletasks()
    w = max(620, win.winfo_reqwidth())
    h = win.winfo_reqheight()
    x = (win.winfo_screenwidth() - w) // 2
    y = (win.winfo_screenheight() - h) // 3
    win.geometry(f"{w}x{h}+{x}+{y}")
    win.minsize(w, h)
    win.focus_force()
    note.focus_set()