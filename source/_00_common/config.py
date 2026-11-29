#---------------------------------------------------------------------------------------------------------------------
# 버전관리
#---------------------------------------------------------------------------------------------------------------------
APP_VERSION = 'v1.0'

# ---------------------------------------------------------------------------------------------------------------------
# 단축키 설정
# ---------------------------------------------------------------------------------------------------------------------
HOTKEY0      = "ctrl+ num 0"            # 개요번호, 박스, 표 등 서식 자동화
HOTKEY1      = "ctrl+num 1"            # AI 탈고
HOTKEY10      = "ctrl+alt+ num 0"            # 미사용(사용하면 안됨 - )
HOTKEY11      = "ctrl+alt+ num 1"            # AI요약
HOTKEY4      = "ctrl+alt+ num 4"

HOTKEY_SYMBOL = "ctrl+."
HOTKEY_TIGHTEN = "ctrl+alt+left"               #
HOTKEY_UP = "ctrl+alt+up"
HOTKEY_DOWN = "ctrl+alt+down"

# 표 셀 블록 선택 상태에서 "모디파이어 + 숫자패드(4/6/8/2/5)"로 테두리/안쪽선을
# 지정한 스타일로 설정한다 (토글 아님 — 누를 때마다 항상 이 값으로 덮어씀).
# 모디파이어 키 → (HwpLineType 이름, 굵기). "None"일 땐 굵기를 안 쓴다.
LINE_STYLES = {
    "q": ("None", None),            # 투명선
    "w": ("Solid", "0.12mm"),       # 얇은 실선
    "e": ("Solid", "0.4mm"),        # 굵은 실선
    "r": ("DoubleSlim", "0.5mm"),   # 이중선 (tableStyle2/3과 동일 조합)
    "t": ("Dot", "0.12mm"),         # 점선 — 실제 렌더링 확인 필요(모듈 docstring 참고)
}


# ---------------------------------------------------------------------------------------------------------------------
# 마커
# ---------------------------------------------------------------------------------------------------------------------


WS = " \t　 "          # 공백류(고정폭 빈칸이   등으로 읽힐 경우 대비)
MARKER_CHARS = "ㅁ□ㅇ○-*•①②③④⑤⑥⑦⑧⑨󰊱󰊲󰊳󰊴󰊵󰊶󰊷󰊸󰊹❶❷❸❹❺❻❼❽❾󰋎󰋏󰋐󰋑󰋒󰋓󰋔󰋕󰋖"     # 기호 마커
#WS = " \t　"                       # 반각 공백, 탭, 전각 공백
#MARKERS_ = ("ㅁ", "□", "ㅇ", "○", "-", "*", "•")   # 인식할 마커


# =====================================================================================================================
# 배포·환경 설정 — 여기 값은 "공개용 안전 기본값"이다. 실제 값은 소스 폴더 밖에서 덮어쓴다.
#
#   ① 빌드한 프로그램(exe) : repowiz\build.py 가 빌드 직전에 만든 _build_info.py 의 값
#                            (repowiz\private\profiles\public.toml / internal.toml 에서 읽음,
#                             빌드가 끝나면 _build_info.py 는 지워진다)
#   ② 소스로 바로 실행(개발): repowiz\private\local_dev.toml 의 값 (있을 때만)
#   ③ 둘 다 없으면          : 아래 기본값 — 공개용, 서버 주소·키 없음
#
# 무엇을 켤지는 KIND_OF_RELEASE 하나로 정한다.
#   public_release   : 공개용 — AI 기능 없음, docuCheck 연동 없음,   사전: %APPDATA%\RepoWiz\public\
#   internal_release : 내부용 — AI(내부망) 사용, docuCheck 서버 연동, 사전: %APPDATA%\RepoWiz\internal\
# =====================================================================================================================
PUBLIC_RELEASE   = 'public_release'
INTERNAL_RELEASE = 'internal_release'
KIND_OF_RELEASE = PUBLIC_RELEASE

# 내부망 LLM — 내부용에서만 쓴다. 주소·모델 이름은 내부용 프로필에서만 넣는다.
# API 키는 사용자마다 달라서 여기 두지 않는다(메뉴 '기본 → API KEY' → apiKey.py).
INTERNAL_LLM_URL = ""
MODEL_NAME   = ""
TIMEOUT      = 60                  # LLM 응답 대기(초)

# docuCheck 서버 (내부용만 사용) — 주소·키는 프로필에서 넣는다
DOCU_CHECK_SVR_IP = ""             # 예: https://서버주소  (http:// 또는 https:// 포함)
DOCUCHECK_API_KEY = ""

# 밖에서 덮어쓸 수 있는 이름들(이 밖의 이름은 무시한다 — 오타로 엉뚱한 값이 들어가지 않게)
OVERRIDABLE = (
    "APP_VERSION", "KIND_OF_RELEASE",
    "INTERNAL_LLM_URL", "MODEL_NAME", "TIMEOUT",
    "DOCU_CHECK_SVR_IP", "DOCUCHECK_API_KEY",
)


def _read_simple_toml(path):
    """key = 값 한 줄씩 적힌 간단한 TOML 을 읽는다(문자열·숫자·true/false, # 주석).
    tomllib 이 없는 파이썬에서도 돌도록 직접 읽는다."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith(("#", "[")) or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip()
            if val[:1] in ('"', "'"):
                q = val[0]
                end = val.find(q, 1)
                val = val[1:end] if end > 0 else val[1:]
            else:
                val = val.split("#", 1)[0].strip()
                if val.lower() in ("true", "false"):
                    val = (val.lower() == "true")
                else:
                    try:
                        val = int(val)
                    except ValueError:
                        try:
                            val = float(val)
                        except ValueError:
                            pass
            out[key] = val
    return out


def _apply_overrides():
    import os
    import sys
    g = globals()
    # ① 빌드할 때 넣은 값
    try:
        from _00_common import _build_info
        for k in OVERRIDABLE:
            if hasattr(_build_info, k):
                g[k] = getattr(_build_info, k)
        return "build"
    except ImportError:
        pass
    # ② 소스로 실행할 때만: repowiz\private\local_dev.toml
    if getattr(sys, "frozen", False):
        return "default"
    here = os.path.dirname(os.path.abspath(__file__))            # repowiz\source\_00_common
    path = os.path.join(here, "..", "..", "private", "local_dev.toml")
    if os.path.isfile(path):
        try:
            vals = _read_simple_toml(path)
            for k in OVERRIDABLE:
                if k in vals:
                    g[k] = vals[k]
            return "local_dev"
        except Exception as e:
            print(f"⚠️  local_dev.toml 을 읽지 못했습니다(기본값 사용): {e}")
    return "default"


CONFIG_SOURCE = _apply_overrides()      # "build" / "local_dev" / "default"

def _print_config_source():
    """소스로 실행할 때(개발)만, 어떤 설정이 적용됐는지 콘솔에 한 줄 보여 준다."""
    import sys
    if getattr(sys, "frozen", False):
        return
    where = {"build": "_build_info.py(빌드용 — 남아 있으면 지울 것)",
             "local_dev": "private\\local_dev.toml",
             "default": "config.py 기본값"}.get(CONFIG_SOURCE, CONFIG_SOURCE)
    ai = "AI(내부망) 사용" if KIND_OF_RELEASE == INTERNAL_RELEASE else "AI 없음"
    print(f"[설정] {where} → {KIND_OF_RELEASE} ({ai})")


_print_config_source()

if KIND_OF_RELEASE not in (PUBLIC_RELEASE, INTERNAL_RELEASE):
    raise ValueError(f"config.KIND_OF_RELEASE 값이 잘못되었습니다: {KIND_OF_RELEASE!r}")


def is_internal_release():
    """기관 내부용이면 True. AI(내부망)·docuCheck 등 내부망 기능은 모두 이것으로 막는다."""
    return KIND_OF_RELEASE == INTERNAL_RELEASE


def use_ai():
    """AI 기능을 쓰는지. 내부용이면 내부망 AI 로 쓰고, 공개용에는 AI 기능이 아예 없다."""
    return is_internal_release()


# 공개용에는 내부망 AI·docuCheck 주소·키를 쓰지 않는다(프로필에 잘못 들어가 있어도 비운다)
if not is_internal_release():
    DOCUCHECK_API_KEY = ""
    INTERNAL_LLM_URL = ""
    MODEL_NAME = ""