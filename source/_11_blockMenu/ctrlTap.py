"""
ctrlTap.py — 'Ctrl + Alt 를 함께 눌렀다 떼기'(다른 키·마우스 없이)를 알아챈다.

    from _11_blockMenu.ctrlTap import CtrlTapWatcher
    watcher = CtrlTapWatcher(on_tap=lambda: block_menu_flag.set())
    watcher.start()

판단 규칙
    - 왼쪽 Ctrl 과 왼쪽 Alt 를 둘 다 눌렀다가(누르는 순서는 상관없음) 둘 다 뗐다.
    - 처음 누른 때부터 둘 다 뗄 때까지 TAP_MAX_SEC(0.8초) 안이다.
    - 누르고 있는 동안 다른 키(Ctrl+Alt+0, Ctrl+Alt+← …)를 누르지 않았다.
    - 누르고 있는 동안 마우스 단추를 누르지 않았다.
    오른쪽 Ctrl·Alt 는 쓰지 않는다 — 한글 자판에서 한자·한/영 키로 쓰는 경우가 많아서.
    (Ctrl·Alt 를 함께 누르면 한글의 메뉴 단축키(Alt)도 켜지지 않는다)

on_tap 은 키보드 감시 스레드에서 불린다 — 여기서는 깃발(flag)만 세우고,
한글(COM)·화면 작업은 메인 스레드(repowiz 의 process_flags)에서 한다.
(클래스 이름은 repowiz.py 를 고치지 않아도 되도록 예전 이름 CtrlTapWatcher 를 그대로 쓴다)
"""

import threading
import time

try:
    import ctypes
except Exception:                     # pragma: no cover
    ctypes = None

import keyboard

TAP_MAX_SEC = 0.8
CTRL_NAMES = ("ctrl", "left ctrl")    # keyboard 가 왼쪽 Ctrl 에 붙이는 이름
ALT_NAMES = ("alt", "left alt")       # 왼쪽 Alt
VK_MOUSE = (0x01, 0x02, 0x04)         # 왼쪽·오른쪽·가운데 마우스 단추
MOUSE_POLL_SEC = 0.015


def _mouse_down():
    if ctypes is None or not hasattr(ctypes, "windll"):
        return False
    try:
        gks = ctypes.windll.user32.GetAsyncKeyState
        return any(gks(vk) & 0x8000 for vk in VK_MOUSE)
    except Exception:
        return False


def _which(name):
    if name in CTRL_NAMES:
        return "ctrl"
    if name in ALT_NAMES:
        return "alt"
    return None


class CtrlTapWatcher:
    """Ctrl + Alt 를 함께 눌렀다 떼면 on_tap 을 부른다."""

    def __init__(self, on_tap, max_sec=TAP_MAX_SEC):
        self.on_tap = on_tap
        self.max_sec = max_sec
        self._held = set()            # 지금 누르고 있는 것: {"ctrl", "alt"}
        self._start = None            # 둘 중 처음 누른 시각(누르고 있지 않으면 None)
        self._both = False            # 둘이 함께 눌린 적이 있는지
        self._armed = False           # 아직 'Ctrl + Alt 만'인지
        self._hook = None
        self._lock = threading.Lock()

    def start(self):
        if self._hook is None:
            self._hook = keyboard.hook(self._on_event)

    def stop(self):
        if self._hook is not None:
            try:
                keyboard.unhook(self._hook)
            except Exception:
                pass
            self._hook = None

    def _reset(self):
        self._held.clear()
        self._start = None
        self._both = False
        self._armed = False

    # ── 마우스: 누르고 있는 동안만 짧게 확인한다 ──
    def _watch_mouse(self, started):
        while True:
            with self._lock:
                if self._start != started or not self._armed:
                    return
            if _mouse_down():
                with self._lock:
                    if self._start == started:
                        self._armed = False
                return
            time.sleep(MOUSE_POLL_SEC)

    def _on_event(self, e):
        try:
            key = _which((e.name or "").lower())
            fire = False
            with self._lock:
                if e.event_type == keyboard.KEY_DOWN:
                    if key:
                        if self._start is None:              # 둘 중 처음 누름
                            self._start = time.monotonic()
                            self._armed = not _mouse_down()
                            threading.Thread(target=self._watch_mouse, args=(self._start,),
                                             daemon=True).start()
                        self._held.add(key)                  # 누르고 있으면 반복해서 들어와도 그대로
                        if self._held == {"ctrl", "alt"}:
                            self._both = True
                    elif self._start is not None:
                        self._armed = False                  # Ctrl/Alt + 다른 키
                elif e.event_type == keyboard.KEY_UP and key and self._start is not None:
                    self._held.discard(key)
                    if not self._held:                       # 둘 다 뗌
                        held = time.monotonic() - self._start
                        fire = (self._armed and self._both and held <= self.max_sec
                                and not _mouse_down())
                        self._reset()
            if fire:
                self.on_tap()
        except Exception as ex:
            print(f"⚠️ Ctrl+Alt 감지 중 오류(무시): {ex}")


ChordTapWatcher = CtrlTapWatcher