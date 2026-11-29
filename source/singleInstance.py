"""
singleInstance.py — Repowiz 프로그램 중복 실행 방지
repowiz.py 맨 앞에서 호출한다.

    from singleInstance import ensure_single_instance
    if not ensure_single_instance():
        sys.exit(0)
"""

import ctypes
import sys
import tkinter as tk
from tkinter import messagebox

MUTEX_NAME = "Global\\HWP_AI_Assistant_Repowiz_Mutex"   # 프로그램 고유 이름
ERROR_ALREADY_EXISTS = 183


def ensure_single_instance():
    """이미 실행 중이면 알림을 띄우고 False 를 반환.
    처음 실행이면 뮤텍스를 잡고 True 를 반환."""
    kernel32 = ctypes.windll.kernel32
    mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    last_error = kernel32.GetLastError()

    if last_error == ERROR_ALREADY_EXISTS:
        print("❌ 프로그램이 이미 실행 중입니다.")
        _show_duplicate_alert()
        return False

    # 뮤텍스 핸들을 전역에 보관해 프로세스 종료 시까지 유지
    # (변수가 가비지 컬렉션되면 핸들이 풀려 뮤텍스가 사라질 수 있음)
    global _mutex_handle
    _mutex_handle = mutex
    return True


def _show_duplicate_alert():
    root = tk.Tk()
    root.withdraw()
    messagebox.showwarning(
        "중복 실행",
        "이 프로그램은 이미 실행 중입니다.\n"
        "작업표시줄 또는 우측 하단 메뉴바를 확인해주세요."
    )
    root.destroy()