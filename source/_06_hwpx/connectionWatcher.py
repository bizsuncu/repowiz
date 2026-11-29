"""
connectionWatcher.py — 한글(HWP)과의 COM 연결을 5초마다 확인하고,
끊어지면 menuBar 를 붉은색으로, 복구되면 원래 색으로 되돌린다.
연결이 끊긴 상태에서는 한글 프로세스가 다시 떠 있는지도 함께 확인해서
자동으로 재연결을 시도한다.
"""

from menuBar import BG as NORMAL_BG, ALERT_BG

CHECK_INTERVAL_MS = 5000   # 한글 연결 확인 주기(5초)

_state = {"connected": True}

# 한글이 "바빠서" 요청을 잠시 거절할 때의 COM 오류 코드.
#   - 저장·인쇄·찾기 같은 대화상자가 떠 있거나, 큰 문서를 여는/저장하는 중일 때 난다.
#   이것을 "연결이 끊겼다"로 보면 안 된다 — 예전에는 이때 재연결을 시도했고,
#   그 재연결(pyhwpx.Hwp())이 한글을 새로 띄워 빈 문서·한글 2개가 생겼다.
#   (한글이 꺼져서 나는 오류 — RPC_E_DISCONNECTED, RPC_S_SERVER_UNAVAILABLE 등 — 는
#    여기에 넣지 않는다. 그런 경우는 "종료됨"으로 보고 재연결을 시도한다.)
_BUSY_HRESULTS = {
    -2147418111,   # RPC_E_CALL_REJECTED         (0x80010001) 응용 프로그램이 사용 중
    -2147417846,   # RPC_E_SERVERCALL_RETRYLATER (0x8001010A) 나중에 다시 시도
}


def _hresult(exc):
    """pywintypes.com_error 등에서 HRESULT 숫자를 꺼낸다(없으면 None)."""
    v = getattr(exc, "hresult", None)
    if isinstance(v, int):
        return v
    args = getattr(exc, "args", ())
    if args and isinstance(args[0], int):
        return args[0]
    return None


def check_hwp(hwp):
    """한글 상태: "alive"(정상) / "busy"(대화상자·작업 중이라 잠시 응답 못 함) / "dead"(종료됨)."""
    try:
        _ = hwp.XHwpWindows.Count
        return "alive"
    except Exception as e:
        if _hresult(e) in _BUSY_HRESULTS:
            return "busy"
        return "dead"


def is_hwp_alive(hwp):
    """(예전 이름 — 다른 코드 호환용) 바쁜 상태도 살아 있는 것으로 본다."""
    return check_hwp(hwp) != "dead"


def _set_bar_color(bar, color):
    """menuBar 프레임과 그 자식 위젯들의 배경색을 함께 바꾸고,
    현재 연결 상태 플래그(bar._connected)도 함께 갱신한다."""
    try:
        bar._connected = (color != ALERT_BG)
        bar.configure(bg=color)
        for child in bar.winfo_children():
            try:
                child.configure(bg=color)
            except Exception:
                pass
    except Exception as e:
        print(f"⚠️  메뉴바 색상 변경 실패: {e}")


def start_connection_watch(root, hwp_state, bar):
    """5초마다 연결을 확인하는 타이머를 시작한다.
    hwp_state : {"hwp": hwp객체 또는 None} 형태의 딕셔너리.
                repowiz.py 와 이 상태를 공유해서, 재연결 시 hwp_state['hwp'] 를
                직접 갱신할 수 있게 한다."""
    _state["connected"] = hwp_state["hwp"] is not None

    def _tick():
        hwp = hwp_state["hwp"]

        if hwp is not None:
            # 이미 연결된 상태 — 살아있는지 확인
            status = check_hwp(hwp)
            if status == "busy":
                # 한글이 대화상자를 띄웠거나 작업 중 — 연결은 그대로 두고 다음에 다시 본다.
                root.after(CHECK_INTERVAL_MS, _tick)
                return
            alive = status == "alive"
            if not alive and _state["connected"]:
                _state["connected"] = False
                print("❌ 한글과의 연결이 끊어졌습니다.")
                _set_bar_color(bar, ALERT_BG)
        else:
            alive = False

        if not alive:
            # 연결이 없는 상태 — 한글이 다시 실행됐는지 확인해서 자동 재연결 시도
            from _06_hwpx.connHWPX import connect_hwp   # 순환 import 방지 위해 함수 안에서 import
            new_hwp = connect_hwp(silent=True)
            if new_hwp is not None:
                hwp_state["hwp"] = new_hwp
                _state["connected"] = True
                print("✅ 한글과 자동으로 재연결되었습니다.")
                _set_bar_color(bar, NORMAL_BG)

        root.after(CHECK_INTERVAL_MS, _tick)

    root.after(CHECK_INTERVAL_MS, _tick)

def _set_bar_color(bar, color):
    """menuBar 프레임과 그 자식 위젯들의 배경색을 함께 바꾸고,
    현재 연결 상태 플래그(bar._connected)도 함께 갱신한다."""
    try:
        bar._connected = (color != ALERT_BG)
        bar.configure(bg=color)
        for child in bar.winfo_children():
            try:
                child.configure(bg=color)
            except Exception:
                pass
    except Exception as e:
        print(f"⚠️  메뉴바 색상 변경 실패: {e}")