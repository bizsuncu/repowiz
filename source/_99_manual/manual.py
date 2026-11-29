"""
manual.py — 사용자 매뉴얼(manual.hwpx)을 바탕화면으로 복사한다.
(별도로 열지 않고, 복사 완료 알림만 띄운다)
repowiz.py 의 메뉴 콜백에서 호출된다.

    from manual import open_manual
    open_manual(hwp)   # hwp 는 사용하지 않지만 콜백 호환을 위해 인자는 유지
"""

import os
import shutil
from tkinter import messagebox

MANUAL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "보고서 마법사 매뉴얼.hwpx"
)
DEST_FILENAME = "보고서 마법사 매뉴얼.hwpx"   # 바탕화면에 저장될 파일명


def _desktop_dir():
    """윈도우 사용자의 바탕화면 경로."""
    return os.path.join(os.path.expanduser("~"), "Desktop")


def open_manual(hwp=None):
    """manual.hwpx 를 바탕화면으로 복사한다. 파일은 열지 않는다."""
    if not os.path.exists(MANUAL_PATH):
        print(f"❌ 매뉴얼 파일 없음: {MANUAL_PATH}")
        messagebox.showerror("매뉴얼 없음", f"파일을 찾을 수 없습니다:\n{MANUAL_PATH}")
        return

    desktop_dir = _desktop_dir()
    dest = os.path.join(desktop_dir, DEST_FILENAME)

    try:
        os.makedirs(desktop_dir, exist_ok=True)
        shutil.copyfile(MANUAL_PATH, dest)
        print(f"✅ 매뉴얼 복사 완료: {dest}")
    except Exception as e:
        print(f"❌ 매뉴얼 복사 실패: {e}")
        messagebox.showerror("다운로드 실패", f"바탕화면으로 복사하지 못했습니다:\n{e}")
        return

    messagebox.showinfo("매뉴얼 다운로드", f"바탕화면에 {DEST_FILENAME}을 다운로드 하였습니다.")