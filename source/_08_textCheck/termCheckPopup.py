# termCheckPopup.py
#
# 한글에서 입력이 멈추면(기본 3초) 커서 근처를 termScanner.py로 검사해서,
# 결과(잘못된 용어 / 바꿀 용어 / 이유)를 화면 오른쪽 아래,
# 작업표시줄(메뉴바) 바로 위에 뜨는 작은 팝업으로 보여준다.
#
# repowiz.py 쪽에 이미 tkinter 메인 루프(root)가 돌고 있으므로,
# 별도 스레드 없이 root.after()로 0.5초마다 커서 위치만 확인하고, 커서가
# 멈춰 있을 때만 검사하는 방식이다(아래 설정 부분의 설명 참고).
# (이 프로젝트의 다른 기능들과 동일하게, hwp COM 호출은 전부
#  tkinter 메인 스레드에서만 일어난다.)
#
# 용어 검사 범위가 둘로 나뉜다(termScanner.py 참고):
#   - 자동검사(주기적으로 도는 _tick)        → scan_nearby: 커서가 있는
#     문단과 그 앞 2개 문단만 검사(문서가 길어도 가볍게 유지).
#   - "지금 바로 검사"(check_now)            → scan_document: 문서 전체.
# (오타·맞춤법 AI 검사는 원래부터 자동검사에서는 돌지 않고 check_now에서만
#  문서 전체를 본다 — 이 부분은 그대로다.)
#
# 사용 예 (repowiz.py에서):
#
#     import termCheckPopup
#
#     def get_hwp():
#         return hwp   # 현재 연결된 hwp 객체(없으면 None)를 반환
#
#     termCheckPopup.start_term_checker(root, get_hwp)
#
# 팝업의 각 결과 줄을 클릭하면 문서의 해당 위치로 커서를 이동시켜준다
# (한글 창이 다른 창에 가려져 있으면 직접 한글 창을 클릭/전환해서
#  확인해야 할 수 있다 — 창을 강제로 앞으로 가져오는 동작까지는
#  하지 않는다).
#
# termCheckDialog.py(메뉴 '도구 → 용어 검사')에서 아래 함수들로
# 자동검사 on/off, 주기 변경, 즉시 검사를 제어한다:
#
#     termCheckPopup.set_enabled(True/False)
#     termCheckPopup.is_enabled()
#     termCheckPopup.set_interval_ms(ms)
#     termCheckPopup.get_interval_ms()
#     termCheckPopup.check_now(on_done, on_progress)   # 주기와 무관하게 즉시 한 번 검사
#     termCheckPopup.set_mode("term" | "typo" | "both") # 검사 종류 선택
#     termCheckPopup.get_mode()
#     termCheckPopup.is_busy()                          # AI 검사 진행 중인지
#
# 검사 종류 — 여러 개를 함께 고를 수 있다(set_check / get_checks):
#   "term"    : 용어 검사 + 날짜·요일 (termScanner, 기본으로 켜짐)
#   "typo"    : AI 오타·맞춤법 (typoScanner — 문서 전체를 AI로 검사)
#   "calc"    : 계산식 검사 — 규칙 기반(정확)
#                 · 한 줄 계산식 / 총계와 내역 / 기간 일수 (calcCheck — termScanner 안에서)
#                 · 표 합계·소계·비율·증감 (tableSumCheck)
#   "calc_ai" : 문장 속 계산 — AI가 식으로 바꾸고 파이썬이 계산 (calcScanner, 시험 기능)
#               "calc" 가 켜져 있을 때만 돈다.
#   "rule_doc" : 규정 문서 검사 — 조·항·호·목 번호 순서, 조 제목, 인용 띄어쓰기, 없는 조 인용
#                (_02_outline_ruleDoc/ruleDocCheck.py, "지금 바로 검사"에서만)
#   "public_lang" : 공공언어 바로 쓰기 — 국립국어원 자료 기반 별도 사전
#                   (publicLangDict — termScanner 안에서, "지금 바로 검사"에서만)
#     "pl_error" / "pl_context" / "pl_expr" / "pl_purify"
#               : 공공언어 결과 중 볼 처리 등급(오류 / 확인 필요 / 권고 표현 / 권고 순화).
#                 "public_lang" 이 켜져 있을 때만 쓰인다.
# 예전 API(set_mode("term"|"typo"|"both") / get_mode())도 그대로 동작한다.
# AI 검사는 시간이 걸리고 호출 비용이 들기 때문에 주기(자동) 검사에서는 돌리지
# 않고, 사용자가 "지금 바로 검사"를 눌렀을 때만 실행한다. 이때 한글(COM) 접근은
# 메인 스레드에서 하고, AI 호출만 워커 스레드에서 한다(화면이 멈추지 않도록).
#
# 검사 종류(mode)는 "지금 바로 검사"에만 적용된다. 자동(실시간) 검사는 검사
# 종류와 상관없이 "자동검사 사용"이 켜져 있으면 항상 커서 근처의 용어와
# 날짜·요일만 검사하고, 팝업에도 그 결과만 보여준다(지난 AI 결과를 섞지 않음).
#
# 날짜·요일 검사(dateCheck.py)는 termScanner 안에서 용어 검사와 함께 돈다.
# 그래서 "용어" / "둘 다"에서는 함께 나오고, "오타·맞춤법"만 고르면 돌지 않는다.
# 설정창에서 자동검사가 켜진 채로 "지금 바로 검사"를 누르면, 자동검사를 먼저
# 끈 뒤 문서 전체 검사를 실행한다(termCheckDialog.py 참고).

import json
import ntpath
import os
import threading
import time
import tkinter as tk

try:
    import ctypes
    import ctypes.wintypes
except Exception:
    ctypes = None

from .typoScanner import get_paragraphs, scan_paragraphs
# 계산식 검사는 _10_calcCheck 폴더에 있다.
from _10_calcCheck import calcScanner                 # (시험 기능) 문장 속 계산 — AI
from _10_calcCheck.tableSumCheck import scan_tables    # 표 합계·소계·비율·증감 — 규칙
from .termScanner import scan_document, scan_nearby, jump_to_occurrence
from .termScanner import _get_pos_raw   # 커서 위치만 가볍게 읽기(입력 멈춤 감지용)

# ============================================================
# 설정
# ============================================================

# 자동검사는 "입력이 멈췄을 때만" 검사한다:
#   - POLL_MS마다 커서 위치(get_pos)만 가볍게 확인한다(검사는 하지 않음).
#   - 커서가 움직이면 = 입력/이동 중 → 기다린다.
#   - 커서가 CHECK_INTERVAL_MS 동안 그대로면 = 입력이 멈춤 → 그 자리에서
#     근처 문단을 한 번 검사한다.
#   - 같은 자리에 계속 있으면 다시 검사하지 않는다. 단, Delete 키·되돌리기·
#     찾아 바꾸기처럼 커서는 그대로인데 내용이 바뀌는 경우를 놓치지 않도록
#     IDLE_RESCAN_MS마다 한 번씩만 다시 검사한다.
# (설정창의 "자동검사 실행 주기"는 이제 "입력이 멈춘 뒤 검사까지 기다리는
#  시간"으로 쓰인다.)
CHECK_INTERVAL_MS = 3 * 1000   # 입력이 멈춘 뒤 검사까지 기다리는 시간(기본 3초)
POLL_MS = 500                  # 커서 위치를 확인하는 간격(검사 아님, 아주 가벼움)
IDLE_RESCAN_MS = 10 * 1000     # 커서가 같은 자리에 있어도 이 간격마다 한 번은 다시 검사

# 한글이 앞(포그라운드)에 있지 않으면 쉬기.
#   - 한글이 앞에 있음           → 평소대로(커서 확인, 멈추면 검사)
#   - 이 프로그램 창이 앞에 있음  → 검사만 쉬고 팝업은 그대로
#     (팝업 결과를 클릭하거나 메뉴바·설정창을 쓰는 중이므로 팝업을 숨기면 안 됨)
#   - 다른 프로그램이 앞에 있음   → 한글에 아무 요청도 보내지 않고 쉬며, 팝업도
#     숨긴다. 한글로 돌아오면 팝업을 다시 보여주고, 입력이 멈추면 다시 검사.
# 앞 창 확인은 Windows 기본 기능(GetForegroundWindow)만 쓰고 한글(COM)에는
# 요청을 보내지 않으므로 아주 가볍다.
PAUSE_WHEN_HWP_NOT_FOREGROUND = True
HWP_PROCESS_NAMES = ("hwp.exe",)   # 한글 실행 파일 이름(소문자). 다르면 여기에 추가

# 검사 종류
MODE_TERM = "term"
MODE_TYPO = "typo"
MODE_BOTH = "both"
MODES = (MODE_TERM, MODE_TYPO, MODE_BOTH)

POPUP_WIDTH = 300
POPUP_HEIGHT = 320
POPUP_MARGIN_RIGHT = 2               # 화면 오른쪽 가장자리로 부터 여백
POPUP_MARGIN_BOTTOM = 30               # 화면 아래 작업표시줄로 부터 여백

FONT_FAMILY = "맑은 고딕"

# 검사 결과가 없을 때 팝업을 어떻게 할지.
# False(기본): 이미 떠 있던 팝업을 숨긴다 — 문제를 고쳤거나 커서가 문제
#              없는 곳으로 옮겨가면 팝업이 저절로 사라진다.
# True       : "✅ 문제가 발견되지 않았습니다" 상태로 계속 띄워둔다.
SHOW_WHEN_CLEAN = False


# ============================================================
# 모듈 상태
# ============================================================

# ------------------------------------------------------------
# '자동검사 사용' 설정 저장 — 프로그램을 다시 켜도 마지막에 고른 값이 유지되도록
#   %APPDATA%\RepoWiz\term_check.json  에 {"auto_enabled": true/false,
#   "auto_public": true/false} 로 저장한다.
#   (settings.txt 는 글꼴 설정 화면에 있는 항목만 저장하므로 따로 둔다.)
# ------------------------------------------------------------

def _prefs_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "RepoWiz")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        pass
    return os.path.join(folder, "term_check.json")


def _load_prefs():
    try:
        with open(_prefs_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_prefs(**values):
    data = _load_prefs()
    data.update(values)
    try:
        with open(_prefs_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f"⚠️ 자동검사 설정을 저장하지 못했습니다: {e}")


# 팝업 창은 하나만 유지(중복 생성 방지).
_popup_win = None
_content_frame = None
_header_label = None
_content_id = None      # canvas 안에 content 프레임을 넣은 항목 id

# start_term_checker() 가 호출된 뒤의 실행 상태.
# root/get_hwp 는 termCheckDialog.py 의 "지금 바로 검사"(check_now)가
# 주기와 무관하게 똑같은 검사·렌더링 루틴을 쓸 수 있도록 보관해둔다.
_state = {
    "started": False,      # start_term_checker() 중복 호출 방지
    # 자동(주기) 검사 on/off — 마지막에 고른 값을 불러온다(처음 실행이면 꺼짐).
    "enabled": bool(_load_prefs().get("auto_enabled", False)),
    # 자동검사에 공공언어 바로 쓰기(꼭 고칠 것만)를 넣을지 — 설정창의 별도 스위치.
    # 마지막에 고른 값을 불러온다(처음 실행이면 켜짐).
    "auto_public": bool(_load_prefs().get("auto_public", True)),
    "interval_ms": CHECK_INTERVAL_MS,
    "root": None,
    "get_hwp": None,
    "mode": MODE_TERM,      # (예전 API 호환용) 검사 종류
    "checks": {"term": True, "typo": False, "calc": False, "calc_ai": False, "rule_doc": False,
               # 공공언어 바로 쓰기 — 기본으로 켬. 검사 범위는 '꼭 고칠 것'
               # (오류·확인 필요만, 권고 2가지는 끔)이 기본.
               "public_lang": True, "pl_error": True, "pl_context": True,
               "pl_expr": False, "pl_purify": False},
    "busy": False,          # AI 검사 진행 중(중복 실행 방지)
    "last_typo": [],        # 마지막 AI 검사 결과(자동검사 때 팝업에서 사라지지 않게 보관)

    # 입력 멈춤 감지용
    "last_pos": None,       # 직전에 확인한 커서 위치 (List, Para, Pos)
    "last_move_time": 0.0,  # 커서 위치가 마지막으로 바뀐 시각
    "last_scan_pos": None,  # 마지막으로 검사한 위치
    "last_scan_time": 0.0,  # 마지막으로 검사한 시각

    # 앞 창 감지용
    "fg": None,                 # 직전 앞 창 상태(_FG_HWP / _FG_SELF / _FG_OTHER / _FG_UNKNOWN)
    "hidden_by_focus": False,   # 다른 프로그램으로 넘어가서 팝업을 숨겼는지(돌아오면 다시 보여줌)
    "away": False,              # 다른 프로그램에 다녀왔는지(돌아오면 같은 자리라도 한 번 다시 검사)
}


# ============================================================
# 화면 작업영역(작업표시줄을 제외한 영역) 계산
# ============================================================

def _get_work_area(win):
    """
    작업표시줄을 제외한 '작업 영역'의 (left, top, right, bottom)을 구한다.

    Windows에서는 SystemParametersInfo(SPI_GETWORKAREA)로 정확한 값을
    가져온다. 이 API를 쓸 수 없는 환경(예: 개발 중 리눅스 테스트)에서는
    화면 전체 크기에서 작업표시줄 높이를 대략 60px로 추정해서 대체한다.
    """

    if ctypes is not None and hasattr(ctypes, "windll"):

        try:
            rect = ctypes.wintypes.RECT()
            SPI_GETWORKAREA = 0x0030
            ctypes.windll.user32.SystemParametersInfoW(
                SPI_GETWORKAREA, 0, ctypes.byref(rect), 0
            )
            if rect.right > rect.left and rect.bottom > rect.top:
                return rect.left, rect.top, rect.right, rect.bottom
        except Exception as e:
            print(f"⚠️ 작업영역(SPI_GETWORKAREA) 확인 실패, 추정값 사용: {e}")

    # Windows가 아니거나 실패한 경우의 대체값
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    estimated_taskbar_h = 60
    return 0, 0, screen_w, screen_h - estimated_taskbar_h


def _position_bottom_right(win, width, height):
    """작업표시줄 바로 위, 화면 오른쪽 아래에 팝업을 배치한다."""

    left, top, right, bottom = _get_work_area(win)

    x = right - width - POPUP_MARGIN_RIGHT
    y = bottom - height - POPUP_MARGIN_BOTTOM

    # 혹시라도 화면 밖으로 나가지 않도록 보정
    x = max(left, x)
    y = max(top, y)

    win.geometry(f"{width}x{height}+{x}+{y}")


# ============================================================
# 팝업 창 생성/재사용
# ============================================================

def _ensure_popup(root):
    """팝업 창이 없으면 새로 만들고, 있으면 그대로 재사용한다
    (설정 창 중복 방지와 같은 패턴 — 창을 여러 개 띄우지 않는다)."""

    global _popup_win, _content_frame, _header_label, _content_id

    if _popup_win is not None:
        try:
            if _popup_win.winfo_exists():
                return _popup_win, _content_frame, _header_label
        except Exception:
            pass

    win = tk.Toplevel(root)
    win.title("검사 결과")

    # 제목표시줄 없는 작은 알림창처럼 보이게
    try:
        win.overrideredirect(True)
    except Exception:
        pass

    try:
        win.attributes("-topmost", True)
    except Exception:
        pass

    win.configure(bg="#ffffff", highlightthickness=1, highlightbackground="#bbbbbb")

    # ------------------------------------------------------------
    # 헤더(제목 + 닫기 버튼)
    # ------------------------------------------------------------

    header = tk.Frame(win, bg="#2d2d30")
    header.pack(fill="x", side="top")

    header_label = tk.Label(
        header,
        text="⚠ 검사 결과",
        bg="#2d2d30",
        fg="white",
        font=(FONT_FAMILY, 10, "bold"),
        anchor="w",
    )
    header_label.pack(side="left", padx=8, pady=6)

    close_btn = tk.Label(
        header,
        text="✕",
        bg="#2d2d30",
        fg="white",
        cursor="hand2",
        font=(FONT_FAMILY, 10, "bold"),
    )
    close_btn.pack(side="right", padx=8)
    close_btn.bind("<Button-1>", lambda e: win.withdraw())

    # ------------------------------------------------------------
    # 스크롤 가능한 본문 영역
    # ------------------------------------------------------------

    body = tk.Frame(win, bg="white")
    body.pack(fill="both", expand=True)

    canvas = tk.Canvas(body, bg="white", highlightthickness=0)
    scrollbar = tk.Scrollbar(body, orient="vertical", command=canvas.yview)
    content = tk.Frame(canvas, bg="white")

    content.bind(
        "<Configure>",
        lambda e: canvas.configure(
            scrollregion=(0, 0, e.width, max(e.height, 1))),
    )

    content_id = canvas.create_window((0, 0), window=content, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    # 결과 상자들이 담긴 content 프레임을 스크롤 영역(canvas) 폭에 맞춰
    # 늘린다. 이게 없으면 content가 글자 폭만큼만 차지해서 상자 오른쪽에
    # 큰 빈칸이 생겼다(왼쪽 여백 8px, 오른쪽 여백 약 100px). 폭이 바뀌면
    # 글자 줄바꿈 폭도 같이 맞춘다.
    def _on_canvas_configure(event):
        if event.width <= 1:      # 아직 화면에 안 나온 상태의 임시 크기는 무시
            return
        canvas.itemconfigure(content_id, width=event.width)
        _apply_wraplength(content, event.width)

    canvas.bind("<Configure>", _on_canvas_configure)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    # 마우스 휠 스크롤 (윈도우 기준 <MouseWheel>)
    def _on_mousewheel(event):
        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
    canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

    _position_bottom_right(win, POPUP_WIDTH, POPUP_HEIGHT)

    _popup_win = win
    _content_frame = content
    _header_label = header_label
    _content_id = content_id

    return win, content, header_label


# ============================================================
# 결과 렌더링
# ============================================================

def _refresh_body():
    """새 결과를 그린 뒤 본문 스크롤 상태를 바로잡는다.

    가끔 '검사 결과 (2건)'인데 본문이 비어 보이던 원인: 이전 결과가 길어서
    사용자가 아래로 스크롤해 둔 상태에서 다음 결과가 짧게 오면, 스크롤
    위치와 스크롤 영역이 예전(긴) 상태 그대로 남아 새 결과가 화면 위쪽
    밖에 그려졌다. 그래서 그릴 때마다
      1) 실제 내용 높이로 스크롤 영역을 다시 정하고
      2) 맨 위로 스크롤한다(가까운 결과가 맨 위에 있으므로)."""

    content = _content_frame
    if content is None:
        return
    try:
        canvas = content.master
        content.update_idletasks()

        w = canvas.winfo_width()
        if w > 1 and _content_id is not None:
            canvas.itemconfigure(_content_id, width=w)
            _apply_wraplength(content, w)
            content.update_idletasks()

        h = max(content.winfo_reqheight(), 1)
        if _content_id is not None:
            canvas.itemconfigure(_content_id, height=h)   # 남아 있던 예전 높이 제거
            canvas.coords(_content_id, 0, 0)
        canvas.configure(scrollregion=(0, 0, max(w, 1), h))
        canvas.yview_moveto(0)
    except Exception:
        pass


def _clear_content(content):
    for widget in content.winfo_children():
        widget.destroy()


# 결과 상자 바깥 좌우 여백(px)과 상자 안쪽 글자 좌우 여백(px).
# 상자 바깥 여백은 왼쪽·오른쪽이 같다.
ROW_PADX = 4
LABEL_PADX = 4


def _apply_wraplength(content, canvas_width):
    """결과 상자 안 글자들의 줄바꿈 폭을 실제 상자 폭에 맞춘다
    (상자 바깥 좌우 여백 + 글자 좌우 여백 + 테두리를 뺀 폭)."""

    if canvas_width <= 1:
        return

    wrap = max(80, canvas_width - 2 * ROW_PADX - 2 * LABEL_PADX - 4)

    for child in content.winfo_children():
        if isinstance(child, tk.Label):
            child.configure(wraplength=wrap)
        for w in child.winfo_children():
            if isinstance(w, tk.Label):
                w.configure(wraplength=wrap)


_KIND_LABEL = {"term": "용어", "typo": "오타·맞춤법", "date": "날짜·요일",
               "calc": "계산", "table": "표 합계", "calc_ai": "계산·확인 필요",
               "public_lang": "공공언어", "rule_doc": "규정"}


def _render_findings(content, findings, on_jump=None):
    """검사 결과를 팝업 본문에 그린다."""

    _clear_content(content)

    if not findings:

        tk.Label(
            content,
            text="✅ 문제가 발견되지 않았습니다.",
            bg="white",
            fg="#2e7d32",
            font=(FONT_FAMILY, 9),
            anchor="w",
            justify="left",
            wraplength=POPUP_WIDTH - 30,
        ).pack(fill="x", padx=10, pady=12)

        return

    for i, f in enumerate(findings, 1):

        row = tk.Frame(
            content,
            bg="#fff8f6",
            highlightbackground="#e0b4a8",
            highlightthickness=1,
            cursor="hand2" if on_jump else "",
        )
        row.pack(fill="x", padx=ROW_PADX, pady=4)

        # 첫 줄: [번호] (종류) 사유 — 예전에는 여기에 문맥(앞뒤 글자)을
        # 보여주고 사유는 맨 아래 따로 줄을 두었는데, 문맥 대신 사유를
        # 이 자리에 보여주고 아래 사유 줄은 없앴다.
        kind = _KIND_LABEL.get(f.get("kind"), "용어")
        reason = (f.get("reason") or "").strip()

        loc_label = tk.Label(
            row,
            text=f"[{i}] ({kind}) {reason}" if reason else f"[{i}] ({kind})",
            bg="#fff8f6",
            fg="#555555",
            font=(FONT_FAMILY, 8),
            anchor="w",
            justify="left",
            wraplength=POPUP_WIDTH - 40,
        )
        loc_label.pack(fill="x", padx=LABEL_PADX, pady=(6, 0))

        change_label = tk.Label(
            row,
            text=f"‘{f['wrong']}’  →  ‘{f['correct']}’",
            bg="#fff8f6",
            fg="#c0392b",
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
            justify="left",
            wraplength=POPUP_WIDTH - 40,
        )
        change_label.pack(fill="x", padx=LABEL_PADX, pady=(0, 6))

        widgets = [row, loc_label, change_label]

        if on_jump:

            def _handler(event, finding=f):
                on_jump(finding)

            for w in widgets:
                w.bind("<Button-1>", _handler)

    # 팝업이 이미 떠 있으면 폭 변경 이벤트가 다시 오지 않으므로, 새로 그린
    # 글자들의 줄바꿈 폭을 지금 상자 폭에 바로 맞춘다.
    try:
        _apply_wraplength(content, content.master.winfo_width())
    except Exception:
        pass


# ============================================================
# 실제 검사 + 팝업 갱신 (주기 검사·즉시 검사가 공유하는 핵심 로직)
# ============================================================

def _jump_to(finding):
    """배경 검사(주기 검사)는 완전 읽기전용이라 커서를 전혀 안 건드리지만,
    사용자가 결과를 직접 클릭한 "지금 이 순간"만큼은 요청한 그대로
    커서를 그 위치로 이동시킨다. (용어/오타 결과 모두 같은 방식)"""

    get_hwp = _state.get("get_hwp")
    hwp = get_hwp() if get_hwp else None

    if hwp is None:
        return

    jump_to_occurrence(hwp, finding)


def _scan_terms(hwp, scan_fn=scan_document, **kwargs):
    """용어 검사(읽기전용). 결과에 kind='term' 표시를 붙인다.
    (termScanner가 함께 찾은 날짜·요일 결과는 이미 kind='date'라 그대로 둔다.)

    scan_fn: 실제 검사 함수 — 기본은 scan_document(문서 전체).
             주기(자동) 검사는 scan_nearby(커서 근처 문단만)를 넘겨서
             호출한다(아래 _run_scan_and_update 참고). "지금 바로
             검사"(check_now)는 항상 scan_document로 문서 전체를
             검사한다.

    scan_fn이 None을 돌려주면("이번 회차는 건너뜀" — scan_nearby가
    커서가 표 안 등에 있어 근처를 정할 수 없을 때) None을 그대로
    돌려준다."""

    findings = scan_fn(hwp, **kwargs)

    if findings is None:
        return None

    for f in findings:
        f.setdefault("kind", "term")   # 날짜·요일 결과는 이미 kind="date"

    return findings


def _hide_popup():
    """팝업이 떠 있으면 숨긴다(창은 없애지 않고 다음에 재사용)."""

    if _popup_win is None:
        return

    try:
        if _popup_win.winfo_exists():
            _popup_win.withdraw()
    except Exception:
        pass


def _show_findings(root, findings):
    """팝업 내용을 갱신한다.

    결과가 있으면 그 내용으로 다시 그려서 띄운다. 결과가 없으면 —
    SHOW_WHEN_CLEAN이 False(기본)일 때 — 떠 있던 팝업을 숨긴다(문제를
    고쳤거나 커서가 문제 없는 곳으로 옮겨가면 팝업이 저절로 사라지도록).
    팝업이 아직 한 번도 만들어지지 않았다면 빈 팝업을 새로 만들지 않는다.

    ※ 커서가 표 안 등에 있어 자동검사를 "건너뛴" 회차는 이 함수까지 오지
      않으므로(_run_scan_and_update에서 바로 돌아감) 팝업이 그대로 남는다
      — "결과 없음"과 "검사 안 함"은 다르기 때문이다.
    """

    # 새 결과로 팝업 상태를 정하므로, "다른 프로그램으로 넘어가서 숨김"
    # 기억은 더 이상 의미가 없다.
    _state["hidden_by_focus"] = False

    if not findings:

        if SHOW_WHEN_CLEAN:
            win, content, header_label = _ensure_popup(root)
            header_label.config(text="⚠ 검사 결과")
            _render_findings(content, [], on_jump=None)
            try:
                win.deiconify()
            except Exception:
                pass
            _position_bottom_right(win, POPUP_WIDTH, POPUP_HEIGHT)
        else:
            _hide_popup()

        return

    win, content, header_label = _ensure_popup(root)

    header_label.config(text=f"⚠ 검사 결과 ({len(findings)}건)")
    _render_findings(content, findings, on_jump=_jump_to)

    try:
        win.deiconify()
    except Exception:
        pass

    _position_bottom_right(win, POPUP_WIDTH, POPUP_HEIGHT)
    _refresh_body()
    # 창이 막 다시 나타난 직후에는 크기 계산이 한 박자 늦을 수 있어 한 번 더.
    try:
        win.after(50, _refresh_body)
    except Exception:
        pass


def _run_scan_and_update(root, hwp):
    """용어 검사를 하고 팝업을 갱신한다(자동검사용 — 빠르고 읽기전용).
    설정창에서 '공공언어 자동 검사'를 켜 두었으면(is_auto_public) 같은 문단으로
    공공언어 바로 쓰기의 '꼭 고칠 것'(오류·확인 필요)도 함께 검사한다.

    자동검사는 문서 전체가 아니라 커서가 있는 문단과 그 앞 2개 문단
    (termScanner.scan_nearby)만 본다 — "지금 바로 검사"(check_now)
    만 문서 전체(scan_document)를 본다(아래 check_now 참고).

    검사 결과가 없으면 떠 있던 팝업을 숨긴다(_show_findings 참고).

    hwp가 None이면(한글 연결이 잠깐 끊긴 상태) 이번 턴은 그냥 검사를
    건너뛴다 — 검사를 안 했으므로 떠 있는 팝업도 그대로 둔다.

    검사 종류(mode)와 무관하다 — 자동검사 팝업에는 이번에 찾은 근처 용어
    결과만 보여준다("지금 바로 검사"의 AI 오타 결과를 섞지 않는다)."""

    if hwp is None:
        return []

    if _state["auto_public"]:
        findings = _scan_terms(hwp, scan_fn=scan_nearby, public_lang=True,
                               public_grades=AUTO_PUBLIC_GRADES)
    else:
        findings = _scan_terms(hwp, scan_fn=scan_nearby)

    # 커서가 표·글상자·머리말 등 본문이 아닌 곳에 있으면 scan_nearby가
    # None("이번 회차 건너뜀")을 돌려준다 — 문서 전체를 대신 검사하지
    # 않고, 팝업도 이전 결과 그대로 둔다. 본문으로 돌아오면 다음
    # 회차부터 다시 근처 문단을 검사한다.
    if findings is None:
        return []

    _show_findings(root, findings)

    return findings


# ============================================================
# 한글이 앞(포그라운드)에 있는지 확인
# ============================================================

_FG_HWP = "hwp"          # 한글이 앞에 있음
_FG_SELF = "self"        # 이 프로그램(팝업·메뉴바·설정창)이 앞에 있음
_FG_OTHER = "other"      # 다른 프로그램이 앞에 있음
_FG_UNKNOWN = "unknown"  # 확인할 수 없음(Windows가 아니거나 창 전환 중 등) → 평소대로

_process_name_cache = {}


def _process_name(pid):
    """프로세스 번호로 실행 파일 이름(소문자, 예: 'hwp.exe')을 구한다.
    실패하면 None. 같은 번호는 다시 묻지 않도록 기억해 둔다."""

    if pid in _process_name_cache:
        return _process_name_cache[pid]

    name = None
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if handle:
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = ctypes.wintypes.DWORD(len(buf))
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                name = ntpath.basename(buf.value).lower()   # Windows 경로(\) 기준으로 파일 이름만
        finally:
            kernel32.CloseHandle(handle)

    if len(_process_name_cache) > 256:   # 오래 켜 둬도 계속 쌓이지 않게
        _process_name_cache.clear()
    _process_name_cache[pid] = name
    return name


def _foreground_name():
    """앞 창의 (상태, 실행 파일 이름)을 돌려준다."""

    if ctypes is None or not hasattr(ctypes, "windll"):
        return _FG_UNKNOWN, None

    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return _FG_UNKNOWN, None   # 창 전환 중·잠금 화면 등

        pid = ctypes.wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

        if pid.value == os.getpid():
            return _FG_SELF, None

        name = _process_name(pid.value)
        if name is None:
            return _FG_UNKNOWN, None

        return (_FG_HWP if name in HWP_PROCESS_NAMES else _FG_OTHER), name

    except Exception:
        return _FG_UNKNOWN, None


def _foreground_state():
    """앞 창 상태만 돌려준다(_FG_HWP / _FG_SELF / _FG_OTHER / _FG_UNKNOWN)."""
    return _foreground_name()[0]


def _popup_visible():
    try:
        return (_popup_win is not None and _popup_win.winfo_exists()
                and _popup_win.state() == "normal")
    except Exception:
        return False


def _handle_foreground_change(fg, fg_name=None):
    """앞 창 상태가 바뀔 때 팝업을 숨기거나 다시 보여준다.

    - 다른 프로그램으로 넘어가면: 팝업이 떠 있었으면 숨기고 기억해 둔다.
    - 한글로 돌아오면: 숨겨 두었던 팝업을 다시 보여준다. 그리고 같은
      자리라도 한 번은 다시 검사하도록 표시하되, 돌아오자마자가 아니라
      입력 멈춤 규칙대로(커서가 interval_ms 동안 멈추면) 검사한다.
    - 이 프로그램 창(팝업·메뉴바·설정창)으로 넘어가는 것은 아무것도 바꾸지
      않는다(팝업 결과를 클릭하는 중일 수 있으므로).
    """

    prev = _state["fg"]
    _state["fg"] = fg

    if fg == _FG_OTHER:
        if prev != _FG_OTHER:
            print(f"ℹ️ 한글이 앞에 있지 않아 자동검사를 쉽니다(앞 창: {fg_name or '알 수 없음'}).")
            if _popup_visible():
                _hide_popup()
                _state["hidden_by_focus"] = True
        _state["away"] = True
        return

    if fg in (_FG_HWP, _FG_UNKNOWN):

        if _state["hidden_by_focus"]:
            _state["hidden_by_focus"] = False
            try:
                if _popup_win is not None and _popup_win.winfo_exists():
                    _popup_win.deiconify()
                    _position_bottom_right(_popup_win, POPUP_WIDTH, POPUP_HEIGHT)
            except Exception:
                pass

        # 다른 프로그램에 다녀왔으면(중간에 이 프로그램 창을 거쳤어도)
        if _state.get("away"):
            _state["away"] = False
            _state["last_scan_pos"] = None
            _state["last_move_time"] = time.monotonic()


# ============================================================
# 주기적 검사 드라이버
# ============================================================

def _reset_idle_tracking():
    """입력 멈춤 감지 상태를 처음으로 되돌린다(자동검사를 다시 켤 때 등)."""

    _state["last_pos"] = None
    _state["last_move_time"] = 0.0
    _state["last_scan_pos"] = None
    _state["last_scan_time"] = 0.0


def _should_scan_now(pos, now):
    """이번 확인에서 검사를 할지 정한다(입력이 멈췄을 때만 검사).

    pos: 지금 커서 위치, now: 지금 시각(time.monotonic()).

    - 커서가 직전 확인 때와 다르면: 입력/이동 중 → 시각만 기록하고 기다림.
    - 커서가 interval_ms 이상 그대로면: 입력이 멈춤 →
        · 아직 이 자리를 검사하지 않았으면 검사.
        · 이미 검사한 자리면, 마지막 검사 뒤 IDLE_RESCAN_MS가 지났을 때만
          다시 검사(커서는 그대로인데 내용이 바뀌는 Delete 키·되돌리기·
          찾아 바꾸기 등을 놓치지 않으려고).
    """

    if pos != _state["last_pos"]:
        _state["last_pos"] = pos
        _state["last_move_time"] = now
        return False

    if (now - _state["last_move_time"]) * 1000 < _state["interval_ms"]:
        return False

    if pos != _state["last_scan_pos"]:
        return True

    return (now - _state["last_scan_time"]) * 1000 >= IDLE_RESCAN_MS


def _mark_scanned(pos, now):
    _state["last_scan_pos"] = pos
    _state["last_scan_time"] = now


def start_term_checker(root, get_hwp, interval_ms=CHECK_INTERVAL_MS):
    """
    자동검사 루프를 시작한다. 결과는 화면 오른쪽 아래(작업표시줄 바로 위)
    팝업으로 보여준다.

    "입력이 멈췄을 때만" 검사한다 — POLL_MS(0.5초)마다 커서 위치만
    가볍게 확인하고, 커서가 interval_ms(기본 3초) 동안 움직이지 않았을
    때 그 자리에서 근처 문단을 한 번 검사한다(자세한 규칙은
    _should_scan_now 참고). 입력하는 도중에는 검사(스캔)하지 않으므로
    한글에 주는 부담이 적고, 입력 중에 문서를 읽다가 생길 수 있는 문제도
    피한다.

    자동검사는 용어·날짜요일(+ 켜 두었으면 공공언어 꼭 고칠 것)만, 그것도 커서 근처 문단만(scan_nearby) 본다.
    검사 종류(mode)와는 상관없이 동작한다 — 검사 종류는 check_now()
    ("지금 바로 검사")에만 적용되고, AI 검사도 check_now()로만 실행.

    get_hwp: 호출하면 현재 연결된 hwp 객체(없으면 None)를 반환하는 함수.
             (한글이 아직 연결 안 됐을 때는 None을 반환하면 이번 턴은
             건너뛰고 다음 턴에 다시 시도한다)

    termCheckDialog.py 에서 set_enabled()/set_interval_ms()/check_now()로
    실행 중에도 켜고 끄거나 주기를 바꾸거나 즉시 검사를 시킬 수 있다.
    여러 번 호출돼도(예: repowiz 재연결 등) 두 번째부터는 설정만 반영하고
    새 타이머를 중복으로 만들지 않는다.
    """

    _state["root"] = root
    _state["get_hwp"] = get_hwp
    _state["interval_ms"] = interval_ms

    if _state["started"]:
        # 이미 _tick() 루프가 돌고 있으므로 상태만 갱신하고 끝낸다.
        return

    _state["started"] = True

    def _tick():

        try:
            # 앞 창 확인(한글 COM 요청 없음). 자동검사를 꺼 둔 상태에서도
            # 확인한다 — '지금 바로 검사'로 띄운 팝업도 다른 프로그램으로
            # 넘어가면 숨기고, 돌아오면 다시 보여주기 위해서.
            if PAUSE_WHEN_HWP_NOT_FOREGROUND:
                fg, fg_name = _foreground_name()
                _handle_foreground_change(fg, fg_name)

                # 다른 프로그램이 앞에 있으면 쉰다(한글에 아무 요청도 안 함).
                # 이 프로그램 창(팝업·메뉴바·설정창)이 앞에 있을 때도 검사는
                # 쉰다 — 팝업은 그대로 둔다.
                if fg in (_FG_OTHER, _FG_SELF):
                    return

            # 검사 종류(mode)와 상관없이, 자동검사가 켜져 있으면 용어 검사를 한다
            # (예전에는 "오타/맞춤법"을 고르면 자동검사가 멈췄다).
            # AI 검사가 진행 중이면 그 결과로 팝업이 갱신되므로 이번 턴은 건너뛴다.
            if _state["enabled"] and not _state["busy"]:

                hwp = _state["get_hwp"]() if _state["get_hwp"] else None

                if hwp is not None:
                    pos = _get_pos_raw(hwp)     # 커서 위치만 확인(가벼움)

                    # 위치를 못 읽으면 판단할 수 없으니 이번 확인은 넘긴다
                    # (검사해 봐야 scan_nearby도 어차피 건너뛴다).
                    if pos is not None:
                        now = time.monotonic()
                        if _should_scan_now(pos, now):
                            _run_scan_and_update(_state["root"], hwp)
                            _mark_scanned(pos, now)

            # 자동검사가 꺼져 있을 때는 검사만 건너뛴다. 팝업을 숨기는 것은
            # set_enabled(False)가 호출되는 그 순간(사용자가 직접 끈 경우)
            # 단 한 번만 하고, 매 틱마다 반복해서 숨기지 않는다.

        except Exception as e:

            print(f"⚠️ 검사 중 오류(무시하고 계속 진행): {e}")

        finally:

            # 다음 위치 확인 예약. 실제 검사는 위 규칙대로 입력이 멈췄을
            # 때만 하므로, 여기서 자주 깨어나도 검사 횟수는 늘지 않는다.
            _state["root"].after(POLL_MS, _tick)

    root.after(POLL_MS, _tick)


# ============================================================
# termCheckDialog.py 에서 쓰는 제어 API
# ============================================================

def set_enabled(enabled, remember=True):
    """자동(주기) 검사를 켜거나 끈다. 꺼지면 팝업도 숨긴다.

    remember=True(기본) : 이 값을 저장해서 프로그램을 다시 켜도 유지한다
                          (설정창에서 사용자가 체크/해제한 경우).
    remember=False      : 이번 실행 동안만 바꾼다 — '지금 바로 검사' 때 잠시
                          자동검사를 멈추는 경우처럼, 사용자가 고른 설정은 그대로 둔다."""

    was_enabled = _state["enabled"]
    _state["enabled"] = bool(enabled)
    if remember:
        _save_prefs(auto_enabled=_state["enabled"])

    if not _state["enabled"]:
        _hide_popup()
        _state["hidden_by_focus"] = False   # 한글로 돌아와도 다시 띄우지 않음
    elif not was_enabled:
        # 다시 켤 때는 처음부터: 커서가 interval_ms 동안 멈춰 있으면 첫 검사.
        _reset_idle_tracking()


def is_enabled():
    """자동(주기) 검사가 켜져 있는지 반환."""

    return _state["enabled"]


# 자동검사의 공공언어 검사는 '꼭 고칠 것'만 본다 — 권고(표현·순화)는 글을 쓰는
# 동안 팝업에 너무 자주 떠서 빼고, '지금 바로 검사'에서만 본다.
AUTO_PUBLIC_GRADES = ("오류(수정)", "확인 필요(문맥)")


def set_auto_public(on):
    """자동검사에 공공언어 바로 쓰기(꼭 고칠 것)를 넣을지. 값은 저장해 둔다."""

    _state["auto_public"] = bool(on)
    _save_prefs(auto_public=_state["auto_public"])


def is_auto_public():
    """자동검사에 공공언어 바로 쓰기를 넣는지 반환."""

    return _state["auto_public"]


def set_interval_ms(ms):
    """입력이 멈춘 뒤 검사까지 기다리는 시간을 바꾼다(바로 반영된다).
    (설정창의 "자동검사 실행 주기" 값이 여기로 들어온다.)"""

    ms = max(1000, int(ms))   # 최소 1초
    _state["interval_ms"] = ms


def get_interval_ms():
    """현재 자동검사 실행 주기(밀리초)를 반환."""

    return _state["interval_ms"]


CHECK_NAMES = ("term", "typo", "calc", "calc_ai", "rule_doc",
               "public_lang", "pl_error", "pl_context", "pl_expr", "pl_purify")

# 공공언어 처리 등급 체크 이름 → publicLangDict 사전의 grade 값
PUBLIC_GRADES = {
    "pl_error":   "오류(수정)",
    "pl_context": "확인 필요(문맥)",
    "pl_expr":    "권고(표현)",
    "pl_purify":  "권고(순화)",
}


def _public_grades(checks):
    """켜져 있는 공공언어 처리 등급 목록(튜플)."""
    return tuple(g for name, g in PUBLIC_GRADES.items() if checks.get(name))


def set_check(name, on):
    """검사 종류 하나를 켜거나 끈다: "term" / "typo" / "calc" / "calc_ai" / "rule_doc" /
    "public_lang" / "pl_error" / "pl_context" / "pl_expr" / "pl_purify"."""

    if name not in CHECK_NAMES:
        return
    _state["checks"][name] = bool(on)
    if not _state["checks"]["typo"]:
        _state["last_typo"] = []
    c = _state["checks"]
    _state["mode"] = (MODE_BOTH if c["term"] and c["typo"]
                      else MODE_TYPO if c["typo"] else MODE_TERM)


def get_checks():
    """켜져 있는 검사 종류 {"term": bool, "typo": bool, "calc": bool, "calc_ai": bool,
    "public_lang": bool, "pl_error": bool, ...}."""

    return dict(_state["checks"])


def set_mode(mode):
    """(예전 API) "term"(용어) / "typo"(오타·맞춤법) / "both"(둘 다).
    계산식 검사 설정은 건드리지 않는다."""

    if mode not in MODES:
        return
    set_check("term", mode in (MODE_TERM, MODE_BOTH))
    set_check("typo", mode in (MODE_TYPO, MODE_BOTH))


def get_mode():
    """(예전 API) 현재 검사 종류를 "term"/"typo"/"both" 로 반환."""

    return _state["mode"]


def is_busy():
    """AI 검사가 진행 중인지 반환."""

    return _state["busy"]


def check_now(on_done=None, on_progress=None):
    """자동검사 주기와 무관하게 "지금 바로" 즉시 한 번 검사하고 팝업을
    갱신한다. 용어 검사는 (주기 자동검사와 달리) 항상 문서 전체를
    scan_document로 검사한다 — 사용자가 직접 누른 것이므로 범위를
    좁히지 않는다.

    용어 검사는 바로 끝나지만 AI(오타·맞춤법) 검사는 오래 걸릴 수 있어서,
    그동안 화면이 멈추지 않도록 AI 호출만 워커 스레드에서 하고 결과는 메인
    스레드에서 받는다. 그래서 결과는 반환값이 아니라 콜백으로 전달한다.

        on_done(connected, findings, error)
            connected : 한글에 연결돼 있었는지
            findings  : 발견된 항목(용어 + 오타·맞춤법, 각 항목의 "kind"로 구분)
            error     : AI 검사 오류 메시지(없으면 None). 오류가 있어도 그 전까지
                        찾은 결과(findings)는 함께 전달된다.
        on_progress(done, total)
            AI 검사 진행 상황(문단 단위). 메인 스레드에서 호출된다.

    start_term_checker()가 아직 호출되지 않았거나(= repowiz 쪽 연결 전)
    root/get_hwp가 없으면 on_done(False, [], None)만 부른다.
    AI 검사가 이미 진행 중이면 아무 일도 하지 않는다(is_busy()로 확인).
    """

    def finish(connected, findings, error=None):
        if on_done:
            on_done(connected, findings, error)

    root = _state.get("root")
    get_hwp = _state.get("get_hwp")

    if root is None or get_hwp is None:
        finish(False, [])
        return

    if _state["busy"]:
        return

    hwp = get_hwp()

    if hwp is None:
        _run_scan_and_update(root, None)
        finish(False, [])
        return

    checks = dict(_state["checks"])
    use_ai_calc = checks["calc"] and checks["calc_ai"]

    def _mark_manual_scan():
        # "지금 바로 검사"도 지금 커서 자리를 검사한 것으로 친다 — 그래야
        # 커서가 가만히 있을 때 다음 자동 확인(0.5초 뒤)이 문서 전체 결과를
        # 곧바로 근처 결과로 덮어쓰지 않는다. 커서를 옮겼다가 멈추거나
        # IDLE_RESCAN_MS가 지나면 그때 자동검사가 다시 갱신한다.
        try:
            pos = _get_pos_raw(hwp)
        except Exception:
            pos = None
        if pos is not None:
            now = time.monotonic()
            _state["last_pos"] = pos
            _state["last_move_time"] = now
            _mark_scanned(pos, now)

    # 규칙 기반 검사 — 빠르고 읽기전용이라 메인 스레드에서 바로 한다.
    # "지금 바로 검사"이므로 scan_nearby가 아니라 문서 전체(scan_document).
    #   용어 검사를 켜면 용어 + 날짜·요일, 계산식 검사를 켜면 한 줄 계산식 등,
    #   공공언어를 켜면 고른 처리 등급의 공공언어 결과.
    term_findings = []
    use_public = checks["public_lang"] and bool(_public_grades(checks))
    if checks["term"] or checks["calc"] or use_public:
        term_findings = _scan_terms(
            hwp, scan_fn=scan_document,
            terms=checks["term"], dates=checks["term"], calc=checks["calc"],
            public_lang=use_public, public_grades=_public_grades(checks),
        ) or []

    # 규정 문서 — 조·항·호·목 번호와 형식(글자는 고치지 않음)
    if checks.get("rule_doc"):
        try:
            from _02_outline_ruleDoc import ruleDocCheck
            term_findings += ruleDocCheck.scan(hwp)
        except Exception as e:
            print(f"⚠️ 규정 문서 검사 중 오류(무시하고 계속): {e}")

    # 표 합계 — 표를 하나씩 읽는다(커서는 원래 자리로 돌아온다).
    if checks["calc"]:
        try:
            term_findings += scan_tables(hwp)
        except Exception as e:
            print(f"⚠️ 표 합계 검사 중 오류(무시하고 계속): {e}")

    if not checks["typo"] and not use_ai_calc:
        _state["last_typo"] = []
        _show_findings(root, term_findings)
        _mark_manual_scan()
        finish(True, term_findings)
        return

    # AI 검사(오타·맞춤법, 문장 속 계산) — 한글(COM) 읽기는 여기(메인 스레드)에서,
    # AI 호출은 워커에서.
    paragraphs = get_paragraphs(hwp)

    box = {"progress": (0, 0), "result": None}
    _state["busy"] = True

    def worker():
        found, errors = [], []
        jobs = []
        if checks["typo"]:
            jobs.append(("오타·맞춤법", scan_paragraphs))
        if use_ai_calc:
            jobs.append(("계산 검증", calcScanner.scan_paragraphs))
        for i, (name, fn) in enumerate(jobs):
            try:
                f, err = fn(
                    paragraphs,
                    on_progress=lambda n, t, i=i: box.__setitem__(
                        "progress", (i * max(t, 1) + n, len(jobs) * max(t, 1))),
                )
                found += f
                if err:
                    errors.append(f"{name}: {err}")
            except Exception as e:
                errors.append(f"{name} 검사 중 오류: {e}")
        box["result"] = (found, " / ".join(errors) or None)

    threading.Thread(target=worker, daemon=True).start()

    def poll():

        result = box["result"]

        if result is None:
            if on_progress:
                on_progress(*box["progress"])
            root.after(200, poll)
            return

        _state["busy"] = False

        typo_findings, error = result
        # AI 계산 결과가 규칙 기반 계산 결과와 같은 곳이면 하나만 남긴다.
        rule_spots = [f["wrong"] for f in term_findings if f.get("kind") == "calc"]
        typo_findings = [
            f for f in typo_findings
            if f.get("kind") != "calc_ai"
            or not any(w in f["wrong"] or f["wrong"] in w for w in rule_spots)
        ]
        _state["last_typo"] = typo_findings
        _mark_manual_scan()

        findings = term_findings + typo_findings
        _show_findings(root, findings)
        finish(True, findings, error)

    root.after(200, poll)