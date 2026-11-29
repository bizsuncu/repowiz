import pyhwpx
import subprocess
import tkinter as tk
from tkinter import messagebox


def _is_hwp_running():
    """작업관리자 기준으로 Hwp.exe 프로세스가 떠 있는지 확인.
    CREATE_NO_WINDOW 로 tasklist 실행 시 콘솔 창이 깜빡이지 않게 한다."""
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq Hwp.exe"],
            capture_output=True, text=True, timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return "Hwp.exe" in result.stdout
    except Exception as e:
        print(f"   [진단] tasklist 확인 실패: {e!r}")
        return False


def _show_alert(title, message):
    """tkinter 루트 없이도 알람 팝업을 띄운다."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    messagebox.showwarning(title, message)
    root.destroy()


def connect_hwp(silent=False):
    """한글에 연결을 시도한다.
    silent=True 이면 실패해도 팝업을 띄우지 않는다(프로그램 시작 시 자동 시도용)."""
    if not _is_hwp_running():
        print("❌ 한글이 실행되어 있지 않습니다.")
        if not silent:
            _show_alert(
                "한글 미실행",
                "한글(HWP)이 실행되어 있지 않습니다.\n먼저 한글을 실행해 주세요."
            )
        return None

    try:
        hwp = pyhwpx.Hwp()
        print("✅ 한글 연결 성공:", hwp)
        return hwp
    except Exception as e:
        print(f"❌ 한글 연결 실패: {e}")
        if not silent:
            _show_alert("한글 연결 실패", f"한글 연결 중 오류가 발생했습니다.\n{e}")
        return None