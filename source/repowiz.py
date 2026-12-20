import sys

# 설치/제거 프로그램이 'Windows 시작 시 자동 실행'을 켜고 끌 때 호출하는 경로.
#   repowiz.exe --set-autostart on|off
# 메뉴바를 띄우지 않고 등록만 바꾼 뒤 바로 끝낸다(이미 실행 중인 RepoWiz가
# 있어도 상관없도록 단일 실행 검사보다 먼저 처리).
if len(sys.argv) >= 2 and sys.argv[1] == "--set-autostart":
    from autoStartReg import handle_cli
    sys.exit(handle_cli(sys.argv[1:]))

from singleInstance import ensure_single_instance

if not ensure_single_instance():
    sys.exit(0)

import threading
import keyboard
from tkinter import messagebox

from runByCtrl_0 import run_keyword_by_0, open_table_picker_from_menu, open_box_picker_from_menu
from runByCtrlAlt_0 import runBy_ctrl_alt_0
from menuBar import build_bar, BG as NORMAL_BG, ALERT_BG
from symbolReplace import replace_symbol_at_cursor
from _02_outline.lineTighten import tighten_line_at_cursor
from _06_hwpx.connHWPX import connect_hwp
from _00_common.config import *
from _06_hwpx.connectionWatcher import start_connection_watch, _set_bar_color
from _09_linePageFit.pullLineUp import pull_line_to_prev_page
from _09_linePageFit.pullLineAdjust import adjust_line_to_previous_page
from _09_linePageFit.pushLineDown import push_line_down
from _09_linePageFit.pushLineAdjust import adjust_line_to_bottom
from _03_table.tableBorderToggle import apply_style as apply_border_style, LINE_STYLES, ALL_KEYS as BORDER_KEYS

from _99_manual.manual import open_manual
from _13_version.versionDialog import open_version_dialog
from settings import open_font_settings

from _08_textCheck.termCheckPopup import start_term_checker, _foreground_state, _FG_OTHER, _FG_SELF
from _08_textCheck.termCheckDialog import open_term_check_dialog
from _40_callAPI.usageLog import send_start_log
# Ctrl+Alt 메뉴 — 한글에서 Ctrl+Alt 를 함께 눌렀다 떼면 커서 자리에 명령 메뉴
from _11_blockMenu.ctrlTap import CtrlTapWatcher
from _11_blockMenu.blockMenu import open_block_menu
# from _06_hwpx.hwpProcessWatcher import start_hwp_process_watch   # 한글이 2개 이상 실행되면 안내




from _00_common.templatePaths import ensure_user_templates
ensure_user_templates()

# -------------------------------------------------
# 1) 외부 모듈 로드
# -------------------------------------------------
try:
    import pyhwpx
except ImportError as e:
    print("❌ pyhwpx 로드 실패")
    print(e)
    raise

try:
    import pyperclip
except ImportError:
    print("❌ pyperclip 가 설치되지 않았습니다. pip install pyperclip")
    sys.exit(1)

# --------------------------------------------------
# DPI 인식 설정 추가하기
# --------------------------------------------------
# Windows 환경에서 파이썬이 고해상도 모니터의 DPI를 제대로 인식하지 못해 화면이 뭉개지는 경우가 많습니다. 코드 최상단에 아래 코드를 추가해 보세요.7
import ctypes

try:
    # Windows 8.1 이상에서 DPI 인식 활성화
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except:
        pass

# -------------------------------------------------
# 12) 전역 플래그·클립보드 저장소
# -------------------------------------------------
hotkey0_flag = threading.Event()
hotkey1_flag = threading.Event()
hotkey10_flag = threading.Event()
hotkey11_flag = threading.Event()
hotkey_symbol_flag = threading.Event()
hotkey_tighten_flag = threading.Event()
hotkey_up_flag = threading.Event()
hotkey_down_flag = threading.Event()
block_menu_flag = threading.Event()      # Ctrl+Alt 를 눌렀다 뗌 → 명령 메뉴
# 표 테두리 스타일 적용용: (모디파이어, 방향키) 조합마다 플래그 하나.
# 예: ("1","4") = "1 + num 4" = 왼쪽 테두리를 LINE_STYLES["1"] 스타일로.
border_style_flags = {
    (mod, key): threading.Event()
    for mod in LINE_STYLES
    for key in BORDER_KEYS
}


def on_hotkey0(): hotkey0_flag.set()


def on_hotkey1(): hotkey1_flag.set()


def on_hotkey10(): hotkey10_flag.set()


def on_hotkey11(): hotkey11_flag.set()


def on_hotkey_symbol(): hotkey_symbol_flag.set()


def on_hotkey_tighten(): hotkey_tighten_flag.set()


def on_hotkey_up(): hotkey_up_flag.set()
def on_hotkey_down(): hotkey_down_flag.set()


def _make_border_style_handler(mod, key):
    def handler(): border_style_flags[(mod, key)].set()
    return handler


def only_when_hwp_front(handler):
    """한글이 앞에 있을 때만 단축키 처리를 실행한다(용어 자동검사와 같은 기준).

    - 다른 프로그램(엑셀, 브라우저 등)이 앞에 있으면 무시
    - RepoWiz 자신의 창(설정창, 팝업)이 앞에 있어도 무시
    - 앞 창을 확인할 수 없으면(창 전환 중 등) 평소대로 실행
      → 확인이 안 된다는 이유로 단축키가 안 먹는 일이 없도록

    판단은 단축키를 누른 순간에 한다. 키를 가로채지 않으므로(suppress 없음)
    다른 프로그램은 자기 단축키를 그대로 받는다.
    """
    def wrapper(*args, **kwargs):
        if _foreground_state() in (_FG_OTHER, _FG_SELF):
            return
        return handler(*args, **kwargs)
    return wrapper


# -------------------------------------------------
# 13) 메인 실행
# -------------------------------------------------
def main():
    print("=" * 50)
    print("  HWP AI 탈고 도우미  v6.0 (메뉴바 GUI)")
    print("=" * 50)

    # 한글이 실행 중이 아니어도 프로그램 자체는 계속 뜬다.
    # (실패해도 팝업 없이 조용히 넘어감 — silent=True)
    hwp_state = {"hwp": connect_hwp(silent=True)}

    def get_hwp():
        """항상 최신 hwp 객체를 돌려준다 (연결 전이면 None)."""
        return hwp_state["hwp"]

    def require_hwp(action):
        """hwp 가 연결된 상태에서만 action(hwp) 을 실행. 없으면 안내."""
        hwp = get_hwp()
        if hwp is None:
            messagebox.showwarning(
                "한글 미연결",
                "한글에 연결되어 있지 않습니다.\n"
                "메뉴 → 기본 → '한글 연결'을 먼저 실행해주세요."
            )
            return
        action(hwp)

    # ③ 단축키 등록 — 한글이 앞에 있을 때만 동작(only_when_hwp_front)
    keyboard.add_hotkey(HOTKEY0, only_when_hwp_front(on_hotkey0))
    keyboard.add_hotkey(HOTKEY1, only_when_hwp_front(on_hotkey1))
    keyboard.add_hotkey(HOTKEY10, only_when_hwp_front(on_hotkey10))
    keyboard.add_hotkey(HOTKEY11, only_when_hwp_front(on_hotkey11))
    keyboard.add_hotkey(HOTKEY_SYMBOL, only_when_hwp_front(on_hotkey_symbol))
    keyboard.add_hotkey(HOTKEY_TIGHTEN, only_when_hwp_front(on_hotkey_tighten))
    keyboard.add_hotkey(HOTKEY_UP, only_when_hwp_front(on_hotkey_up))
    keyboard.add_hotkey(HOTKEY_DOWN, only_when_hwp_front(on_hotkey_down))
    for (mod, key) in border_style_flags:
        keyboard.add_hotkey(f"{mod} + num {key}",
                            only_when_hwp_front(_make_border_style_handler(mod, key)))

    # Ctrl+Alt 를 함께 눌렀다 떼면(다른 키·마우스 없이) 명령 메뉴 — 한글이 앞에 있을 때만
    ctrl_tap = CtrlTapWatcher(on_tap=only_when_hwp_front(block_menu_flag.set))
    ctrl_tap.start()

    def act_connect_hwp():
        """메뉴 '한글 연결' 클릭 시 — 이번엔 실패하면 팝업으로 알려준다."""
        hwp = connect_hwp(silent=False)
        if hwp is not None:
            hwp_state["hwp"] = hwp
            messagebox.showinfo("한글 연결", "한글에 성공적으로 연결되었습니다.")
            _set_bar_color(bar, NORMAL_BG)

    def act_quit():
        print("\n메뉴에서 종료를 선택했습니다.")
        try:
            keyboard.unhook_all()
        finally:
            root.destroy()

    def not_ready(name):
        messagebox.showinfo("준비 중", f"'{name}' 기능은 아직 연결되지 않았습니다.")

    callbacks = {
        "font_settings": lambda: open_font_settings(),
        "manual": lambda: require_hwp(open_manual),
        "connect_hwp": act_connect_hwp,
        "quit": act_quit,
        "term_check": lambda: open_term_check_dialog(),
        "table": lambda: require_hwp(open_table_picker_from_menu),   # 도구 → 표
        # 도구 → 번호박스 / 박스 / 제목박스 (박스 선택 창을 해당 탭으로 연다)
        "number_box": lambda: require_hwp(lambda h: open_box_picker_from_menu(h, tab=0)),
        "box": lambda: require_hwp(lambda h: open_box_picker_from_menu(h, tab=1)),
        "title_box": lambda: require_hwp(lambda h: open_box_picker_from_menu(h, tab=2)),
        "version_log": lambda: require_hwp(open_version_dialog),     # 도구 → 버전기록
        "typo_check": lambda: not_ready("미지정"),
    }

    # ⑤ 메뉴바 GUI 생성
    root, bar = build_bar(callbacks)

    # 실행 기록을 docuCheck 서버에 남긴다(사용자 수 집계용).
    # 백그라운드로 보내므로 서버가 꺼져 있어도 시작이 늦어지지 않는다.
    send_start_log()

    # ⑤ 시작 시 미연결 상태면 즉시 붉은색으로 표시
    if hwp_state["hwp"] is None:
        _set_bar_color(bar, ALERT_BG)
        print("⚠️  한글이 연결되지 않은 상태로 시작합니다. 자동으로 재연결을 시도합니다.")
    else:
        print("✅ 한글 연결됨.")

    # ⑤ 한글프로그램 연결 감시 — 연결 여부와 무관하게 항상 시작.
    #    (연결 안 된 상태에서도 계속 확인하며, 한글이 켜지면 자동 재연결)
    start_connection_watch(root, hwp_state, bar)

    # 자동으로 잘못된 용어를 찾아 내어 팝업으로 알려주는 코드
    start_term_checker(root, get_hwp)

    # ⑥ 플래그 처리
    def process_flags():
        try:
            hwp = get_hwp()
            if hwp is not None:
                if hotkey0_flag.is_set():
                    hotkey0_flag.clear();
                    run_keyword_by_0(hwp)
                if not use_ai():                       # 공개용: AI 단축키는 눌러도 아무 일 없음
                    hotkey1_flag.clear(); hotkey10_flag.clear(); hotkey11_flag.clear()
                else:
                    # AI(_01_AI)는 내부용에만 있다 — 공개용 빌드에는 이 폴더가 들어가지 않는다.
                    from _01_AI.summarize import summarizer
                    from _01_AI.proofreadMemo import proofread_memo

                    if hotkey1_flag.is_set():
                        hotkey1_flag.clear();
                        proofread_memo(hwp)
                    if hotkey10_flag.is_set():
                        hotkey10_flag.clear();
                        runBy_ctrl_alt_0(hwp)
                    if hotkey11_flag.is_set():
                        hotkey11_flag.clear();
                        summarizer(hwp)
                if hotkey_symbol_flag.is_set():
                    hotkey_symbol_flag.clear()
                    replace_symbol_at_cursor(hwp)
                if hotkey_tighten_flag.is_set():  # 단어 쪼개짐
                    hotkey_tighten_flag.clear()
                    try:
                        tighten_line_at_cursor(hwp)
                    except Exception:
                        import traceback;
                        traceback.print_exc()
                if hotkey_up_flag.is_set():
                    hotkey_up_flag.clear()
                    # 1단계:
                    # 이전 페이지 시작부터 현재 커서까지
                    # 기본 문단 서식 적용
                    base = pull_line_to_prev_page(hwp)

                    # 2단계:
                    # 현재 커서 줄을 이전 페이지로 당기기 위해
                    # 줄간격을 단계적으로 감소
                    # (1단계의 기준 페이지·시작 문단을 그대로 넘긴다)
                    if base:
                        adjust_line_to_previous_page(hwp, base)
                if hotkey_down_flag.is_set():
                    hotkey_down_flag.clear()
                    # 1단계:
                    # 현재 페이지 시작부터 현재 커서까지
                    # 기본 문단 서식 적용
                    base = push_line_down(hwp)

                    # 2단계:
                    # 현재 커서 줄을 현재 페이지 맨 아래로 밀기 위해
                    # 줄간격을 단계적으로 증가
                    # (1단계의 기준 페이지·시작 문단을 그대로 넘긴다)
                    if base:
                        adjust_line_to_bottom(hwp, base)
                for (mod, key), flag in border_style_flags.items():
                    if flag.is_set():
                        flag.clear()
                        apply_border_style(hwp, mod, key)
                if block_menu_flag.is_set():      # Ctrl+Alt 를 눌렀다 뗌 → 커서 자리에 명령 메뉴
                    block_menu_flag.clear()
                    open_block_menu(root, hwp)

            else:
                # 한글이 연결 안 된 상태에서 핫키를 누르면 플래그만 비우고 안내
                fired = False
                for flag in list(border_style_flags.values()) + [
                    hotkey0_flag, hotkey1_flag, hotkey10_flag, hotkey11_flag,
                    hotkey_symbol_flag, hotkey_tighten_flag,
                    hotkey_up_flag, hotkey_down_flag, block_menu_flag,
                ]:
                    if flag.is_set():
                        flag.clear()
                        fired = True

                if fired:
                    messagebox.showwarning(
                        "한글 미연결",
                        "한글에 연결되어 있지 않습니다.\n"
                        "메뉴 → 기본 → '한글 연결'을 먼저 실행해주세요."
                    )
        except Exception:
            import traceback;
            traceback.print_exc()
        root.after(50, process_flags)

    print("\n✅ 준비 완료! 우측 하단 메뉴바 또는 단축키를 사용하세요.")
    print("   (종료: 메뉴 → 기본 → 끝내기, 또는 콘솔에서 Ctrl+C)\n")

    root.after(50, process_flags)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        keyboard.unhook_all()
        print("✅ 모든 hotkey·후킹을 해제했습니다.")


if __name__ == "__main__":
    main()