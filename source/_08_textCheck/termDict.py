# termDict.py
#
# 용어 검사 사전(잘못된 용어 → 바른 용어 목록)을 관리한다.
#
#   1) docuCheck 서버의 용어 API에서 사전을 받아 CSV 파일로 저장한다
#      (설정창의 '용어 검사 사전 업데이트 → 업데이트 하기' 버튼).
#   2) termScanner.py가 검사할 때 쓸 용어 목록을 돌려준다(get_rules).
#        - 용어는 오직 이 CSV에서만 읽는다(예전 termRules.py는 없앴다).
#        - CSV가 없으면 프로그램 폴더의 내장 사전을 복사해 만든다(_ensure_csv).
#        - 내장 사전도 없거나 CSV를 읽을 수 없으면 빈 목록 → 용어 검사를
#          하지 않고, 설정창에 "용어 사전이 없습니다"를 보여 준다
#          (has_rules / get_source_info).
#
# CSV 파일 위치 (내부용·대외용 모두 APPDATA의 CSV만 읽는다. 폴더만 다르다)
#   내부용: %APPDATA%\RepoWiz\internal\term_rules.csv
#   대외용: %APPDATA%\RepoWiz\public\term_rules.csv
#   (Program Files 아래는 일반 사용자 권한으로 쓸 수 없기 때문에 사용자별
#    쓰기 가능 폴더를 쓴다. settings.txt는 지금처럼 %APPDATA%\RepoWiz에 둔다.)
#   열: wrong, correct, reason  (UTF-8 BOM으로 저장 → 엑셀에서 바로 열림)
#
# 내장 사전: 이 파일(termDict.py)과 같은 폴더의 term_rules_bundled.csv
#   (_08_textCheck\term_rules_bundled.csv — 설치본에서도 같은 상대 위치)
#   설치 파일은 이 파일을 프로그램 폴더에 넣기만 한다. 각 사용자가 RepoWiz를
#   실행해 사전이 처음 필요할 때(get_rules) 위 APPDATA 폴더로 복사된다.
#   이미 CSV가 있으면 덮어쓰지 않는다.
#
# ------------------------------------------------------------------
# ★ docuCheck 서버 설정 — 아래 값을 실제 서버에 맞게 고쳐야 한다.
#   _00_common/config.py에 같은 이름의 변수가 있으면 그 값이 우선한다.
#
#   DOCUCHECK_TERM_API_URL : 용어 목록을 돌려주는 API 주소 (GET)
#   DOCUCHECK_API_KEY      : 인증이 필요하면 키/토큰, 없으면 ""
#   DOCUCHECK_AUTH_HEADER  : 키를 실어 보낼 헤더 이름
#                            ("Authorization"이면 "Bearer <키>"로 보낸다)
#   DOCUCHECK_VERIFY_SSL   : 내부 서버가 자체 서명 인증서(https)를 쓰면 False
#   DOCUCHECK_TIMEOUT      : 응답 대기 시간(초)
#
# 서버 응답(JSON)은 아래 모양 중 어느 것이든 읽는다.
#     [ {...}, {...} ]
#     { "data": [ {...} ] }      (data / items / terms / results / rules / list)
#     { "data": { "items": [ {...} ] } }
# 각 항목의 필드 이름도 몇 가지를 알아서 맞춘다(_FIELD_ALIASES 참고).
# 서버의 필드 이름이 여기에 없으면 _FIELD_ALIASES에 추가하면 된다.
# ------------------------------------------------------------------

#
# ★ 배포 구분 (config.KIND_OF_RELEASE)
#   internal_release : %APPDATA%\RepoWiz\internal\term_rules.csv, 서버 업데이트 가능
#   public_release   : %APPDATA%\RepoWiz\public\term_rules.csv,   서버 업데이트 불가
# ------------------------------------------------------------------

import csv
import os
import shutil
import time
from _00_common import config
from _00_common.config import DOCU_CHECK_SVR_IP

DOCUCHECK_TERM_API_URL = DOCU_CHECK_SVR_IP + "/api/terms"   # ← 실제 주소로 변경
DOCUCHECK_API_KEY = ""          # 키는 config(→ internal_secret.py)에서 읽는다
DOCUCHECK_AUTH_HEADER = "Authorization"
DOCUCHECK_VERIFY_SSL = True
DOCUCHECK_TIMEOUT = 10

# 서버 응답의 필드 이름 후보(앞쪽부터 찾는다).
_FIELD_ALIASES = {
    "wrong": ("wrong", "wrong_term", "wrongTerm", "incorrect", "term",
              "before", "from", "source", "bad", "잘못된용어", "잘못된 용어"),
    "correct": ("correct", "correct_term", "correctTerm", "right", "after",
                "to", "target", "replacement", "suggestion", "바른용어",
                "바른 용어", "올바른 표현"),
    "reason": ("reason", "description", "desc", "note", "memo", "comment",
               "사유", "이유"),
}

# 응답 JSON에서 목록이 들어 있을 만한 키
_LIST_KEYS = ("data", "items", "terms", "results", "rules", "list", "content")

CSV_FIELDS = ("wrong", "correct", "reason")


def _cfg(name, default):
    """_00_common/config.py에 값이 있으면 그것을, 없으면 이 파일의 기본값."""
    try:
        from _00_common import config as _c
        return getattr(_c, name, default)
    except Exception:
        return default


def _app_data_root():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "RepoWiz")


def _data_dir():
    """용어 사전 폴더. 내부용과 대외용을 서로 다른 폴더로 나눈다."""
    sub = "internal" if config.is_internal_release() else "public"
    d = os.path.join(_app_data_root(), sub)
    os.makedirs(d, exist_ok=True)
    return d


CSV_PATH = os.path.join(_data_dir(), "term_rules.csv")
BUNDLED_CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "term_rules_bundled.csv")
# 예전 버전이 쓰던 위치(폴더 구분 전). 내부용은 여기 있던 서버 사전을 이어받는다.
LEGACY_CSV_PATH = os.path.join(_app_data_root(), "term_rules.csv")


def can_update_from_server():
    """설정창의 '업데이트 하기' 버튼을 보여 줄지(내부용만 True)."""
    return config.is_internal_release()


def _ensure_csv():
    """APPDATA에 CSV가 없으면 만들어 둔다(이미 있으면 아무것도 하지 않는다).
      1) 내부용이고 예전 위치에 서버에서 받은 CSV가 있으면 → 그것을 복사
      2) 아니면 프로그램 폴더의 내장 사전을 복사
    복사에 실패해도 예외를 내지 않는다(그 경우 get_rules가 "none"으로 보고)."""
    if os.path.exists(CSV_PATH):
        return
    candidates = []
    if config.is_internal_release():
        candidates.append(LEGACY_CSV_PATH)
    candidates.append(BUNDLED_CSV_PATH)
    for src in candidates:
        if src and os.path.isfile(src):
            try:
                tmp = CSV_PATH + ".tmp"
                shutil.copyfile(src, tmp)
                os.replace(tmp, CSV_PATH)
                return
            except OSError:
                continue


# ============================================================
# 1) 검사에 쓸 용어 목록
# ============================================================

_cache = {"mtime": None, "rules": None, "source": None}


def _read_csv(path):
    """CSV를 읽어 [{wrong, correct, reason}, ...]. 사용자가 엑셀에서 고쳐
    ANSI(cp949)로 저장했을 수도 있으므로 두 인코딩을 차례로 시도한다."""
    last_err = None
    for enc in ("utf-8-sig", "cp949"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                rows = list(csv.DictReader(f))
            return _normalize_items(rows)
        except UnicodeDecodeError as e:
            last_err = e
    raise last_err


def get_rules():
    """termScanner가 검사할 때 쓰는 용어 목록.

    CSV 파일이 바뀌었을 때만 다시 읽는다(자동검사가 3초마다 불러도
    파일 시각만 확인하므로 가볍다)."""
    _ensure_csv()                     # 없을 때만 복사 — 있으면 존재 확인 한 번
    try:
        mtime = os.path.getmtime(CSV_PATH)
    except OSError:
        mtime = None

    if _cache["rules"] is not None and _cache["mtime"] == mtime:
        return _cache["rules"]

    rules, source = [], "none"        # CSV 없음
    if mtime is not None:
        try:
            rules = _read_csv(CSV_PATH)
            source = "csv" if rules else "empty"   # 읽었지만 용어가 없음
        except Exception:
            rules, source = [], "broken"           # 깨진 CSV

    _cache.update(mtime=mtime, rules=rules, source=source)
    return rules


def has_rules():
    """검사할 용어가 하나라도 있으면 True."""
    return bool(get_rules())


def get_source_info():
    """설정창 표시용: (상태, 용어 수, 마지막 업데이트 시각 문자열 or None)
    상태: "csv"(정상) / "none"(CSV 없음) / "empty"(용어 0개) / "broken"(읽기 실패)"""
    rules = get_rules()
    updated = None
    if _cache["source"] == "csv" and _cache["mtime"]:
        updated = time.strftime("%Y-%m-%d %H:%M", time.localtime(_cache["mtime"]))
    return _cache["source"], len(rules), updated


# ============================================================
# 2) 서버에서 받아 CSV로 저장
# ============================================================

def _pick(item, field):
    for key in _FIELD_ALIASES[field]:
        if key in item and item[key] is not None:
            return str(item[key]).strip()
    return ""


def _normalize_items(items):
    """서버/CSV 항목들을 {wrong, correct, reason} 목록으로 맞춘다.
    wrong이 비어 있는 항목은 버리고, 같은 wrong이 여러 번 오면 앞의 것만 쓴다."""
    out, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        wrong = _pick(item, "wrong")
        if not wrong or wrong in seen:
            continue
        seen.add(wrong)
        out.append({
            "wrong": wrong,
            "correct": _pick(item, "correct"),
            "reason": _pick(item, "reason"),
        })
    return out


def _extract_list(payload):
    """응답 JSON에서 용어 항목 목록을 찾아낸다."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in _LIST_KEYS:
            if key in payload:
                found = _extract_list(payload[key])
                if found is not None:
                    return found
    return None


def fetch_from_server():
    """docuCheck 서버에서 용어 목록을 받아 정리된 목록으로 돌려준다.
    실패하면 사용자에게 보여줄 수 있는 문장으로 RuntimeError를 낸다."""
    if not config.is_internal_release():
        raise RuntimeError("대외용 버전에서는 서버 업데이트를 지원하지 않습니다.")
    try:
        import requests
    except Exception:
        raise RuntimeError("requests 모듈을 불러올 수 없습니다.")

    url = (_cfg("DOCUCHECK_TERM_API_URL", DOCUCHECK_TERM_API_URL) or "").strip()
    if not url:
        raise RuntimeError("docuCheck 용어 API 주소가 설정되어 있지 않습니다.")

    headers = {"Accept": "application/json"}
    key = _cfg("DOCUCHECK_API_KEY", DOCUCHECK_API_KEY)
    if key:
        header = _cfg("DOCUCHECK_AUTH_HEADER", DOCUCHECK_AUTH_HEADER) or "Authorization"
        headers[header] = f"Bearer {key}" if header.lower() == "authorization" else key

    try:
        resp = requests.get(
            url, headers=headers,
            timeout=_cfg("DOCUCHECK_TIMEOUT", DOCUCHECK_TIMEOUT),
            verify=_cfg("DOCUCHECK_VERIFY_SSL", DOCUCHECK_VERIFY_SSL),
        )
    except requests.exceptions.Timeout:
        raise RuntimeError("서버 응답이 없습니다(시간 초과).")
    except requests.exceptions.ConnectionError:
        raise RuntimeError("docuCheck 서버에 연결할 수 없습니다.")
    except Exception as e:
        raise RuntimeError(f"요청 실패: {e}")

    if resp.status_code != 200:
        raise RuntimeError(f"서버 오류 (HTTP {resp.status_code})")

    try:
        payload = resp.json()
    except ValueError:
        raise RuntimeError("서버 응답이 JSON 형식이 아닙니다.")

    items = _extract_list(payload)
    if items is None:
        raise RuntimeError("서버 응답에서 용어 목록을 찾지 못했습니다.")

    rules = _normalize_items(items)
    if not rules:
        raise RuntimeError("서버에서 받은 용어가 없습니다(필드 이름 확인 필요).")
    return rules


def save_csv(rules, path=CSV_PATH):
    """임시 파일에 다 쓴 뒤 바꿔치기 — 저장 도중 실패해도 기존 CSV가 깨지지 않는다."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in rules:
            w.writerow({k: r.get(k, "") for k in CSV_FIELDS})
    os.replace(tmp, path)
    _cache["rules"] = None   # 다음 검사부터 새 CSV를 읽도록


def update_from_server():
    """서버에서 받아 CSV로 저장. 반환: 저장한 용어 수.
    (네트워크 대기가 있으므로 UI 스레드가 아닌 작업 스레드에서 부를 것.
     한글 COM은 건드리지 않는다.)"""
    rules = fetch_from_server()
    save_csv(rules)
    return len(rules)