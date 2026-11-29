"""
autoStartReg.py — 'Windows 시작 시 RepoWiz 자동 실행' 등록/해제

등록 위치: HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run  (값 이름 "RepoWiz")
    - 현재 Windows 사용자만 해당 → 관리자 권한 없이 프로그램이 직접 켜고 끌 수 있다.
    - 설치 파일(Inno Setup)도 같은 곳에 등록한다(repowiz.exe --set-autostart on).

작업 관리자 '시작 앱'에서 사용자가 '사용 안 함'으로 바꾸면, Windows는 Run 값은
그대로 두고 아래 키에 "꺼짐" 표시만 따로 남긴다.
    HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\Run
    (값의 첫 바이트가 짝수(0x02)면 켜짐, 홀수(0x03)면 꺼짐)
그래서 상태를 볼 때도, 켜고 끌 때도 이 표시를 함께 본다/정리한다.

사용:
    import autoStart
    autoStart.is_enabled()        # 지금 켜져 있는지
    autoStart.set_enabled(True)   # 켜기 / False: 끄기

명령줄(설치·제거 프로그램이 호출):
    repowiz.exe --set-autostart on
    repowiz.exe --set-autostart off
"""

import os
import sys

VALUE_NAME = "RepoWiz"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

try:
    import winreg
except ImportError:          # Windows가 아닌 개발 환경
    winreg = None


def _command():
    """Run 키에 적을 실행 명령."""
    if getattr(sys, "frozen", False):        # PyInstaller로 만든 repowiz.exe
        return f'"{sys.executable}"'
    # 개발 중(파이썬으로 직접 실행): 콘솔 창 없는 pythonw로 repowiz.py 실행
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
    return f'"{exe}" "{script}"'


def _read(key_path, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def _delete(key_path, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0,
                            winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
    except OSError:
        pass


def is_enabled():
    """자동 실행이 켜져 있으면 True (Run 값이 있고, 작업 관리자에서 끄지 않았음)."""
    if winreg is None:
        return False
    if not _read(RUN_KEY, VALUE_NAME):
        return False
    flag = _read(APPROVED_KEY, VALUE_NAME)
    if isinstance(flag, (bytes, bytearray)) and len(flag) > 0:
        return flag[0] % 2 == 0      # 0x02 켜짐 / 0x03 꺼짐
    return True


def set_enabled(enabled):
    """켜기(True)/끄기(False). 실패하면 OSError/RuntimeError."""
    if winreg is None:
        raise RuntimeError("Windows에서만 사용할 수 있습니다.")
    if enabled:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.SetValueEx(k, VALUE_NAME, 0, winreg.REG_SZ, _command())
        # 작업 관리자에서 꺼 둔 표시가 있으면 지워야 실제로 켜진다.
        _delete(APPROVED_KEY, VALUE_NAME)
    else:
        _delete(RUN_KEY, VALUE_NAME)
        _delete(APPROVED_KEY, VALUE_NAME)


def handle_cli(args):
    """['--set-autostart', 'on'|'off'] 처리. 반환: 종료 코드(0 성공)."""
    try:
        mode = (args[1] if len(args) > 1 else "").lower()
        if mode not in ("on", "off"):
            return 2
        set_enabled(mode == "on")
        return 0
    except Exception:
        return 1