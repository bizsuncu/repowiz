"""
hwpProcessWatcher.py — 한글 프로세스(Hwp.exe)가 2개 이상 떠 있는지 감시하고,
그런 상황이 되면 메뉴바 위에 안내 창을 띄운다.

왜 필요한가:
    한글은 문서 창을 여러 개 열어도 보통 프로세스(Hwp.exe)는 하나다.
    그런데 가끔(문서보안 파일, 권한이 다른 프로그램에서 연 파일 등) 한글이
    프로세스를 따로 하나 더 띄우는 경우가 있다. RepoWiz는 그중 하나에만
    연결되어 있으므로, 다른 쪽 한글 창에서는 단축키·자동검사가 동작하지
    않는다. 이 상황을 사용자에게 알려준다.

동작:
    - CHECK_INTERVAL_MS(3초)마다 Hwp.exe 프로세스 목록과 각 프로세스의 창 제목을
      확인한다(ctypes로 직접 조회 — tasklist를 띄우지 않아 가볍다. 한글 COM은
      건드리지 않는다).
    - 1개 → 2개 이상으로 바뀌는 순간 안내 창을 한 번 띄운다.
      (계속 2개인 동안 다시 띄우지 않는다. 다시 1개가 되면 안내 창을 닫고,
       나중에 또 2개가 되면 그때 다시 알린다.)
    - 창이 하나도 없는 Hwp.exe(비정상 종료 후 남은 프로세스로 추정)는 따로
      표시해서 작업 관리자에서 종료하도록 안내한다.

repowiz.py 쪽 사용 예:
    from hwpProcessWatcher import start_hwp_process_watch
    start_hwp_process_watch(root)
"""

import ctypes
import ntpath
import sys
import tkinter as tk

CHECK_INTERVAL_MS = 3000
HWP_PROCESS_NAMES = ("hwp.exe",)

FONT = "맑은 고딕"
BG = "#FFFFFF"
HEADER_BG = "#B3541E"
FG = "#333333"
SUB_FG = "#666666"
NOTICE_W = 340

_state = {
    "root": None,
    "notified": False,     # 이번 "2개 이상" 구간에서 이미 알렸는지
    "win": None,           # 안내 창
}


# ============================================================
# 1) Hwp.exe 프로세스 / 창 조회 (Windows 전용, 실패하면 빈 목록)
# ============================================================

_IS_WIN = sys.platform.startswith("win")

if _IS_WIN:
    import ctypes.wintypes as wt

    _k32 = ctypes.windll.kernel32
    _u32 = ctypes.windll.user32

    class _PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wt.DWORD),
            ("cntUsage", wt.DWORD),
            ("th32ProcessID", wt.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wt.DWORD),
            ("cntThreads", wt.DWORD),
            ("th32ParentProcessID", wt.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wt.DWORD),
            ("szExeFile", ctypes.c_wchar * 260),
        ]

    _TH32CS_SNAPPROCESS = 0x00000002
    _INVALID_HANDLE = ctypes.c_void_p(-1).value
    _k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    _EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def _hwp_pids():
    """실행 중인 Hwp.exe의 PID 목록."""
    if not _IS_WIN:
        return []
    snap = _k32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if not snap or snap == _INVALID_HANDLE:
        return []
    pids = []
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        ok = _k32.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(entry))
        while ok:
            if ntpath.basename(entry.szExeFile).lower() in HWP_PROCESS_NAMES:
                pids.append(int(entry.th32ProcessID))
            ok = _k32.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(entry))
    finally:
        _k32.CloseHandle(ctypes.c_void_p(snap))
    return pids


def _window_titles_by_pid(pids):
    """{pid: [보이는 최상위 창 제목, ...]}"""
    result = {p: [] for p in pids}
    if not _IS_WIN or not pids:
        return result

    def cb(hwnd, _lparam):
        try:
            if not _u32.IsWindowVisible(hwnd):
                return True
            pid = wt.DWORD()
            _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in result:
                n = _u32.GetWindowTextLengthW(hwnd)
                if n > 0:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    _u32.GetWindowTextW(hwnd, buf, n + 1)
                    if buf.value.strip():
                        result[pid.value].append(buf.value.strip())
        except Exception:
            pass
        return True

    _u32.EnumWindows(_EnumWindowsProc(cb), 0)
    return result


def list_hwp_processes():
    """[{"pid": int, "titles": [창 제목...]}, ...] — 테스트에서 바꿔 끼울 수 있게 함수로 둔다."""
    pids = _hwp_pids()
    titles = _window_titles_by_pid(pids)
    return [{"pid": p, "titles": titles.get(p, [])} for p in pids]


# ============================================================
# 2) 안내 창
# ============================================================

def _close_notice():
    win = _state.get("win")
    _state["win"] = None
    if win is not None:
        try:
            win.destroy()
        except Exception:
            pass


def _build_message(procs):
    with_win = [p for p in procs if p["titles"]]
    ghosts = [p for p in procs if not p["titles"]]

    lines = []
    if len(with_win) >= 2:
        lines.append(
            f"한글 프로그램이 {len(with_win)}개 따로 실행되어 있습니다.\n"
            "RepoWiz는 그중 하나에만 연결되므로, 다른 쪽 한글 창에서는 "
            "단축키·자동검사가 동작하지 않을 수 있습니다."
        )
        lines.append("")
        for i, p in enumerate(with_win, 1):
            title = p["titles"][0]
            more = f" 외 {len(p['titles']) - 1}개 창" if len(p["titles"]) > 1 else ""
            lines.append(f"  {i}) {title}{more}")
        lines.append("")
        lines.append(
            "👉 빈문서가 열려 있다면 빈문서를 닫아주시고 10초 동안 대기해 주세요." 
            "빈문서가 없다면 나중에 열린 쪽 문서를 저장하고 닫은 뒤 다시 열어 주세요."
        )
    if ghosts:
        if lines:
            lines.append("")
        lines.append(
            f"창 없이 남아 있는 한글 프로세스가 {len(ghosts)}개 있습니다"
            "(이전에 비정상 종료된 한글로 보입니다). 열린 문서를 모두 저장한 뒤 "
            "작업 관리자에서 Hwp.exe를 종료하면 정상으로 돌아옵니다."
        )
    return "\n".join(lines)


def _show_notice(procs):
    root = _state["root"] or tk._default_root
    _close_notice()

    win = tk.Toplevel(root)
    _state["win"] = win
    win.title("RepoWiz 안내")
    try:
        win.overrideredirect(True)
        win.attributes("-topmost", True)
    except Exception:
        pass
    win.configure(bg=BG, highlightthickness=1, highlightbackground="#bbbbbb")

    header = tk.Frame(win, bg=HEADER_BG)
    header.pack(fill="x")
    tk.Label(header, text="⚠ 한글이 여러 개 실행 중", bg=HEADER_BG, fg="white",
             font=(FONT, 10, "bold"), anchor="w").pack(side="left", padx=8, pady=6)
    close = tk.Label(header, text="✕", bg=HEADER_BG, fg="white",
                     font=(FONT, 10, "bold"), cursor="hand2")
    close.pack(side="right", padx=8)
    close.bind("<Button-1>", lambda e: _close_notice())

    tk.Label(win, text=_build_message(procs), bg=BG, fg=FG, font=(FONT, 9),
             anchor="w", justify="left", wraplength=NOTICE_W - 24,
             ).pack(fill="x", padx=12, pady=(10, 6))

    bar = tk.Frame(win, bg=BG)
    bar.pack(fill="x", padx=12, pady=(0, 10))
    tk.Button(bar, text="확인", command=_close_notice, font=(FONT, 9),
              relief="flat", bg="#0066CC", fg="white", padx=14, pady=4,
              activebackground="#0052A3", activeforeground="white",
              cursor="hand2").pack(side="right")

    # 메뉴바(root) 바로 위, 오른쪽 끝을 맞춰서 띄운다.
    win.update_idletasks()
    h = win.winfo_reqheight()
    ry = 0
    try:
        rx, ry, rw = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width()
        x = rx + rw - NOTICE_W
        y = ry - h - 8
    except Exception:
        x, y = 100, 100
    x = max(0, min(x, win.winfo_screenwidth() - NOTICE_W))
    if y < 0:   # 메뉴바가 화면 위쪽에 있으면 아래에 띄운다
        y = ry + root.winfo_height() + 8
    win.geometry(f"{NOTICE_W}x{h}+{x}+{y}")


# ============================================================
# 3) 주기적 감시
# ============================================================

def _needs_notice(procs):
    """안내가 필요한 상황인지: Hwp.exe가 2개 이상(창 없는 프로세스 포함)."""
    return len(procs) >= 2


def check_once():
    """한 번 확인하고 필요하면 안내 창을 띄우거나 닫는다."""
    try:
        procs = list_hwp_processes()
    except Exception as e:
        print(f"⚠️ 한글 프로세스 확인 실패: {e}")
        return

    if _needs_notice(procs):
        if not _state["notified"]:
            _state["notified"] = True
            print(f"⚠️ 한글 프로세스가 {len(procs)}개 실행 중입니다: "
                  + ", ".join(f"PID {p['pid']}" for p in procs))
            _show_notice(procs)
    else:
        if _state["notified"]:
            print("ℹ️ 한글 프로세스가 다시 하나가 되었습니다.")
        _state["notified"] = False
        _close_notice()


def start_hwp_process_watch(root, interval_ms=CHECK_INTERVAL_MS):
    _state["root"] = root

    def _tick():
        check_once()
        try:
            root.after(interval_ms, _tick)
        except Exception:
            pass

    root.after(interval_ms, _tick)