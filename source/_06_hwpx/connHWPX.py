"""
connHWPX.py — 이미 실행 중인 한글(HWP)에 연결한다. 한글을 새로 띄우지 않는다.

왜 바꿨나 (빈 문서·한글 프로세스 2개 문제):
    예전에는 pyhwpx.Hwp()로 연결했다. 그런데 pyhwpx.Hwp()는
      1) 실행 중인 한글을 COM 목록(ROT)에서 찾고,
      2) 못 찾으면 → 한글을 "새로" 띄운다(빈 문서가 있는 새 Hwp.exe).
      3) 찾았더라도 창 확인이 실패하면(한글이 대화상자를 띄웠거나 파일을 여는 중이라
         바쁨) → 역시 새로 띄운다.
    한글이 막 켜지는 중이거나 바쁜 순간에 자동 재연결(5초마다)이 이것을 부르면
    "빈 문서가 같이 열리고, Hwp.exe가 2개"가 된다.

지금 방식:
    - COM 목록(ROT)에서 실행 중인 한글을 직접 찾는다(위 1번만).
    - 못 찾거나, 찾았는데 아직 응답하지 않으면 → 연결하지 않고 None
      (자동 재연결이 5초 뒤 다시 시도한다. 한글을 새로 띄우는 일은 없다).
    - 찾으면 pyhwpx.Hwp 객체로 감싸서 돌려준다(다른 코드는 예전과 똑같이 쓴다).
    - 연결 전후로 한글 창 배치(최대화 등)를 비교해서 바뀐 창은 되돌린다(예전 기능 유지).
"""

import subprocess
import tkinter as tk
from tkinter import messagebox

import pythoncom
import win32com.client as win32

try:
    import win32gui
    import win32process
except ImportError:          # pywin32 가 없는 극히 예외적인 환경 대비
    win32gui = None
    win32process = None


import ctypes
import ntpath
import sys

if sys.platform.startswith("win"):
    import ctypes.wintypes as _wt

    class _PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", _wt.DWORD), ("cntUsage", _wt.DWORD),
            ("th32ProcessID", _wt.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", _wt.DWORD), ("cntThreads", _wt.DWORD),
            ("th32ParentProcessID", _wt.DWORD), ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", _wt.DWORD), ("szExeFile", ctypes.c_wchar * 260),
        ]


def _hwp_pids_fast():
    """Windows 프로세스 목록을 직접 읽어 Hwp.exe 의 PID 목록을 돌려준다.
    tasklist 프로그램을 띄우지 않아 가볍다(연결 확인 주기마다 불리므로).
    실패하면 None → tasklist 방식으로 다시 확인한다."""
    if not sys.platform.startswith("win"):
        return None
    try:
        k32 = ctypes.windll.kernel32
        k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)   # TH32CS_SNAPPROCESS
        if not snap or snap == ctypes.c_void_p(-1).value:
            return None
        pids = []
        try:
            entry = _PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
            ok = k32.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(entry))
            while ok:
                if ntpath.basename(entry.szExeFile).lower() == "hwp.exe":
                    pids.append(int(entry.th32ProcessID))
                ok = k32.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(entry))
        finally:
            k32.CloseHandle(ctypes.c_void_p(snap))
        return pids
    except Exception as e:
        print(f"   [진단] 프로세스 목록 직접 조회 실패(tasklist로 대신 확인): {e!r}")
        return None


def _hwp_pids():
    """현재 실행 중인 Hwp.exe 프로세스들의 PID 목록을 반환한다."""
    fast = _hwp_pids_fast()
    if fast is not None:
        return fast
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq Hwp.exe", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        pids = []
        for line in result.stdout.splitlines():
            parts = [p.strip('"') for p in line.split('","')]
            if len(parts) >= 2 and parts[0].lower() == "hwp.exe":
                try:
                    pids.append(int(parts[1]))
                except ValueError:
                    pass
        return pids
    except Exception as e:
        print(f"   [진단] PID 조회 실패: {e!r}")
        return []


def _is_hwp_running():
    return len(_hwp_pids()) > 0


def _find_hwp_windows(pids):
    """주어진 PID들에 속하면서 화면에 보이는(제목이 있는) 최상위 창 핸들을
    전부 찾는다. 한글 창을 여러 개 띄워놓고 쓰는 경우를 위한 것."""
    if not win32gui or not pids:
        return []
    found = []

    def _cb(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid in pids and win32gui.GetWindowText(hwnd):
            found.append(hwnd)

    win32gui.EnumWindows(_cb, None)
    return found


def _snapshot_placements(hwnds):
    """각 창 핸들의 현재 배치(위치/크기/최대화 여부)를 딕셔너리로 저장."""
    snap = {}
    for hwnd in hwnds:
        try:
            snap[hwnd] = win32gui.GetWindowPlacement(hwnd)
        except Exception as e:
            print(f"   [진단] 창 배치 조회 실패(무시, hwnd={hwnd}): {e!r}")
    return snap


def _restore_changed_windows(before):
    """연결 전(before)에 저장해둔 배치와 지금 배치를 창별로 비교해서,
    연결 과정에서 실제로 바뀐 창만 원래대로 되돌린다.
    (여러 한글 창 중 어느 것을 건드렸는지 몰라도, 달라진 것만 골라 고치면 된다.)"""
    for hwnd, placement_before in before.items():
        try:
            placement_now = win32gui.GetWindowPlacement(hwnd)
        except Exception:
            continue   # 그 사이 창이 닫혔거나 접근 불가 — 건너뜀
        if placement_now != placement_before:
            try:
                win32gui.SetWindowPlacement(hwnd, placement_before)
            except Exception as e:
                print(f"   [진단] 창 배치 복원 실패(무시, hwnd={hwnd}): {e!r}")


def _find_running_hwp():
    """COM 목록(ROT)에서 실행 중인 한글을 찾아 COM 객체를 돌려준다. 없으면 None.
    (pyhwpx.Hwp()가 하는 1)번만 하고, 새로 띄우는 2)·3)번은 하지 않는다.)"""
    pythoncom.CoInitialize()
    ctx = pythoncom.CreateBindCtx(0)
    rot = pythoncom.GetRunningObjectTable()
    for moniker in rot.EnumRunning():
        try:
            name = moniker.GetDisplayName(ctx, moniker)
        except Exception:
            continue
        if name.startswith("!HwpObject."):
            obj = rot.GetObject(moniker)
            return win32.gencache.EnsureDispatch(obj.QueryInterface(pythoncom.IID_IDispatch))
    return None


def _is_ready(disp):
    """한글이 요청에 응답하는지(대화상자·파일 여는 중이면 실패할 수 있다)."""
    try:
        return disp.XHwpWindows.Count >= 1
    except Exception:
        return False


def _wrap_as_pyhwpx(disp):
    """이미 얻은 COM 객체를 pyhwpx.Hwp 객체로 감싼다(pyhwpx.Hwp()를 부르지 않으므로
    한글을 새로 띄우지 않는다). pyhwpx.Hwp.__init__ 이 하는 설정을 똑같이 해 준다."""
    from pyhwpx import core
    hwp = core.Hwp.__new__(core.Hwp)
    hwp.hwp = disp
    hwp.on_quit = False                       # 프로그램이 끝나도 한글을 닫지 않음
    hwp.htf_fonts = getattr(core, "fonts", None)
    try:
        hwp.register_module()                 # 파일 접근 보안 모듈 등록(pyhwpx와 동일)
    except Exception as e:
        print(f"⚠️ RegisterModule 실패(계속 진행): {e}")
    return hwp


def _show_alert(title, message):
    """tkinter 루트 없이도 알람 팝업을 띄운다."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    messagebox.showwarning(title, message)
    root.destroy()


def connect_hwp(silent=False):
    """한글에 연결을 시도한다.
    silent=True 이면 실패해도 팝업을 띄우지 않는다(프로그램 시작 시 자동 시도용).

    실행 중인 한글을 찾기만 하고 새로 띄우지 않는다. 못 찾거나 바쁘면 None.

    한글 창을 여러 개 띄워놓고 쓰는 경우, 연결 과정에서 그중 어느 창의
    배치(최대화 등)가 바뀔 수 있어서, 연결 전 모든 한글 창의 배치를
    저장해두고 연결 후 실제로 바뀐 창만 원래 배치로 되돌린다."""
    pids = _hwp_pids()
    if not pids:
        print("❌ 한글이 실행되어 있지 않습니다.")
        if not silent:
            _show_alert(
                "한글 미실행",
                "한글(HWP)이 실행되어 있지 않습니다.\n먼저 한글을 실행해 주세요."
            )
        return None

    try:
        disp = _find_running_hwp()
    except Exception as e:
        disp = None
        print(f"❌ 실행 중인 한글을 찾는 중 오류: {e}")

    if disp is None:
        # Hwp.exe는 떠 있는데 COM 목록에 없음 — 막 켜지는 중이거나(파일 여는 중),
        # 관리자 권한으로 실행된 한글이라 보이지 않는 경우. 새로 띄우지 않고 기다린다.
        print("⏳ 한글이 아직 연결할 준비가 안 됐습니다(켜지는 중일 수 있음). 잠시 뒤 다시 시도합니다.")
        if not silent:
            _show_alert(
                "한글 연결 대기",
                "한글이 아직 연결할 준비가 되지 않았습니다.\n"
                "문서가 다 열린 뒤 다시 '한글 연결'을 눌러 주세요.\n\n"
                "계속 연결되지 않으면, 한글을 '관리자 권한'으로 실행하지 않았는지 확인해 주세요."
            )
        return None

    if not _is_ready(disp):
        print("⏳ 한글이 바쁩니다(대화상자·문서를 여는 중일 수 있음). 잠시 뒤 다시 시도합니다.")
        if not silent:
            _show_alert("한글 연결 대기",
                        "한글이 작업 중입니다(대화상자가 열려 있거나 문서를 여는 중).\n"
                        "잠시 뒤 다시 '한글 연결'을 눌러 주세요.")
        return None

    hwnds = _find_hwp_windows(pids)
    before = _snapshot_placements(hwnds) if hwnds else {}

    try:
        hwp = _wrap_as_pyhwpx(disp)

        if before:
            _restore_changed_windows(before)

        print("✅ 한글 연결 성공:", hwp)
        return hwp
    except Exception as e:
        print(f"❌ 한글 연결 실패: {e}")
        if not silent:
            _show_alert("한글 연결 실패", f"한글 연결 중 오류가 발생했습니다.\n{e}")
        return None