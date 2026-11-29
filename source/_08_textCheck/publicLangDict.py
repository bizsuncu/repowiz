# publicLangDict.py
#
# '공공언어 바로 쓰기' 사전 — 국립국어원 「개정판 한눈에 알아보는 공공언어 바로 쓰기」
# (2022, 발간등록번호 11-1371028-000900-01)에서 뽑은 오류 표현을 검사한다.
# 일반 용어 사전(termDict.py)과는 별개다.
#
# 사전 파일 (termDict.py와 같은 방식)
#   내장 사전 : 이 파일과 같은 폴더의 public_lang_rules_bundled.csv (설치 파일에 포함)
#   사용 사전 : %APPDATA%\RepoWiz\internal(또는 public)\public_lang_rules.csv
#              → 실행 중 처음 필요할 때, 이 파일이 "없을 때만" 내장 사전을 복사해 만든다.
#              이미 있으면 절대 덮어쓰지 않는다(새 버전을 설치해도 사용자가 고친
#              사전이 그대로 유지됨). 새 내장 사전을 쓰고 싶으면 이 파일을 지우면
#              다음 검사 때 다시 만들어진다.
#              사용자가 엑셀로 열어 고치거나 enabled를 N으로 바꿀 수 있다.
#
# ★ 배포 구분 (config.KIND_OF_RELEASE) — termDict.py와 같다
#   대외용(public_release)  : %APPDATA%\RepoWiz\public\public_lang_rules.csv 를 읽는다.
#                            사용자가 '사전 열기'(엑셀)로 직접 고쳐 쓴다.
#   내부용(internal_release): %APPDATA%\RepoWiz\internal\public_lang_rules.csv 를 읽는다.
#                            처음에는 내장 사전을 복사해 쓰고, '업데이트 하기'를 누르면
#                            docuCheck 서버에서 받아 이 파일을 바꾼다(update_from_server).
#
# ★ docuCheck 서버 API (내부용) — DOCUCHECK_PUBLIC_LANG_API_URL
#   GET, 헤더 Authorization: Bearer <DOCUCHECK_API_KEY>  (일반 용어 사전 API와 같은 키)
#   응답 JSON: 항목 목록 또는 {"data": [...]} / {"items": [...]} / {"rules": [...]} 등
#   항목 필드: 아래 CSV 열과 같은 이름
#     {"kind": "term", "find": "금번", "suggest": "이번", "grade": "권고(순화)",
#      "match": "contains", "exceptions": "", "memo": "...", "category": "낱말(표기 포함)",
#      "example": "금번", "enabled": "Y"}
#   find가 없거나, grade가 4가지 중 하나가 아니거나, 정규식이 잘못된 항목은 버린다.
#
# CSV 열
#   kind       : term(용어) / regex(정규식 패턴)
#   find       : 찾을 말 (regex면 Python 정규식)
#   suggest    : 제안어 (regex면 바꿀 형식, \1 \2 사용 가능. 비어 있으면 메모만)
#   grade      : 오류(수정) / 확인 필요(문맥) / 권고(표현) / 권고(순화)
#   match      : contains   — 문단 안에 들어 있으면 검출
#                word_start — 바로 앞 글자가 한글이 아닐 때만 검출(짧은 말 오탐 방지)
#                ascii_word — 앞뒤에 영문자·숫자가 붙지 않을 때만 검출
#                regex      — kind=regex
#   exceptions : 쉼표로 구분한 예외어. 검출 위치가 예외어 안에 들어 있으면 버린다
#                (예: '지리' 검사 시 '지리적', '지리산')
#   memo       : 메모로 넣을 설명
#   category   : 맞춤법 / 띄어쓰기 / 낱말(표기 포함) / 표현
#   example    : 책에 나온 원래 표현(참고용)
#   enabled    : Y / N
#
# 사용법
#   hits = publicLangDict.scan_text(문단_문자열)
#   → [{"start", "end", "found", "suggest", "grade", "memo", "category"}, ...]
#     (start 순서, 서로 겹치지 않음. 긴 말이 우선 — '글로벌 네트워크'가 '글로벌'보다 먼저)
#
# 한글 COM은 건드리지 않는다(문자열만 다룬다).

import csv
import os
import subprocess
import sys
import re
import shutil
import time
from _00_common import config

try:
    from _00_common.config import DOCU_CHECK_SVR_IP
except Exception:
    DOCU_CHECK_SVR_IP = ""

DOCUCHECK_PUBLIC_LANG_API_URL = DOCU_CHECK_SVR_IP + "/api/public-lang-rules"   # ← 실제 주소로 변경
DOCUCHECK_AUTH_HEADER = "Authorization"
DOCUCHECK_VERIFY_SSL = True
DOCUCHECK_TIMEOUT = 10
_LIST_KEYS = ("data", "items", "rules", "results", "list", "content")

LABEL = "공공언어 바로 쓰기"
MEMO_PREFIX = "[공공언어] "

CSV_FIELDS = ("kind", "find", "suggest", "grade", "match", "exceptions",
              "memo", "category", "example", "enabled")

GRADES = ("오류(수정)", "확인 필요(문맥)", "권고(표현)", "권고(순화)")


def _data_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    sub = "internal" if config.is_internal_release() else "public"
    d = os.path.join(base, "RepoWiz", sub)
    os.makedirs(d, exist_ok=True)
    return d


CSV_PATH = os.path.join(_data_dir(), "public_lang_rules.csv")
BUNDLED_CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "public_lang_rules_bundled.csv")


def _ensure_csv():
    """APPDATA에 사전이 없을 때만 내장 사전을 복사한다.
    이미 있으면 아무것도 하지 않는다(사용자가 고친 사전을 덮어쓰지 않음)."""
    if os.path.exists(CSV_PATH) or not os.path.isfile(BUNDLED_CSV_PATH):
        return
    try:
        tmp = CSV_PATH + ".tmp"
        shutil.copyfile(BUNDLED_CSV_PATH, tmp)
        os.replace(tmp, CSV_PATH)
    except OSError:
        pass


# ============================================================
# 1) 사전 읽기 + 정규식 준비 (파일이 바뀌었을 때만 다시 한다)
# ============================================================

_cache = {"mtime": None, "rules": None, "source": None}


def _read_csv(path):
    last_err = None
    for enc in ("utf-8-sig", "cp949"):      # 엑셀에서 ANSI로 다시 저장했을 수도 있음
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError as e:
            last_err = e
    raise last_err


def _compile(row):
    """CSV 한 줄 → 검사 규칙(dict). 쓸 수 없는 줄이면 None."""
    if (row.get("enabled") or "Y").strip().upper() == "N":
        return None
    find = row.get("find") or ""
    if not find.strip():
        return None
    kind = (row.get("kind") or "term").strip()
    match = (row.get("match") or "contains").strip()
    try:
        if kind == "regex":
            rx = re.compile(find, re.MULTILINE)
        else:
            esc = re.escape(find)
            # '…하'로 끝나는 말(기반하, 득하 …)은 활용형도 잡는다:
            # 기반한·기반해·기반할·기반함·기반했·기반합니다 — 한글은 받침이 붙으면
            # 다른 글자가 되므로 '기반하'로는 '기반한'을 찾을 수 없다.
            if kind == "term" and find.endswith("하") and len(find) >= 2:
                esc = re.escape(find[:-1]) + "[하한해할함했합]"
            if match == "word_start":
                rx = re.compile(r"(?<![가-힣])" + esc)
            elif match == "ascii_word":
                rx = re.compile(r"(?<![A-Za-z0-9])" + esc + r"(?![A-Za-z0-9])")
            else:
                rx = re.compile(esc)
    except re.error:
        return None                       # 사용자가 정규식을 잘못 고친 줄은 건너뜀
    exc = [e.strip() for e in (row.get("exceptions") or "").split(",") if e.strip()]
    return {
        "kind": kind, "rx": rx, "find": find,
        "suggest": row.get("suggest") or "",
        "grade": (row.get("grade") or "").strip(),
        "memo": row.get("memo") or "",
        "category": row.get("category") or "",
        "exceptions": exc,
    }


def get_rules():
    """검사 규칙 목록. 사전 파일이 바뀌었을 때만 다시 읽는다."""
    _ensure_csv()
    try:
        mtime = os.path.getmtime(CSV_PATH)
    except OSError:
        mtime = None
    if _cache["rules"] is not None and _cache["mtime"] == mtime:
        return _cache["rules"]

    rules, source = [], "none"
    if mtime is not None:
        try:
            rules = [r for r in map(_compile, _read_csv(CSV_PATH)) if r]
            source = "csv" if rules else "empty"
        except Exception:
            rules, source = [], "broken"
    _cache.update(mtime=mtime, rules=rules, source=source)
    return rules


def has_rules():
    return bool(get_rules())


def _open_path(path):
    """파일·폴더를 운영체제 기본 프로그램으로 연다(Windows: 탐색기·엑셀)."""
    if hasattr(os, "startfile"):
        os.startfile(path)                      # Windows
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def open_in_excel():
    """사용 중인 사전 파일을 기본 프로그램(엑셀)으로 연다."""
    _ensure_csv()
    if not os.path.exists(CSV_PATH):
        raise RuntimeError("공공언어 사전 파일이 없습니다. 프로그램을 다시 설치해 주세요.")
    _open_path(CSV_PATH)


def get_source_info():
    """설정창 표시용: (상태, 규칙 수). 상태: csv / none / empty / broken"""
    rules = get_rules()
    return _cache["source"], len(rules)


def get_updated_time():
    """사용 중인 사전 파일을 마지막으로 바꾼 시각 문자열(없으면 None)."""
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(CSV_PATH)))
    except OSError:
        return None


# ============================================================
# 1-2) 내부용: docuCheck 서버에서 받아 CSV로 저장
# ============================================================

def can_update_from_server():
    """설정창에 '업데이트 하기'를 보여 줄지(내부용만 True)."""
    return config.is_internal_release()


def _cfg(name, default):
    """_00_common/config.py에 값이 있으면 그것을, 없으면 이 파일의 기본값."""
    return getattr(config, name, default)


def _extract_list(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in _LIST_KEYS:
            if key in payload:
                found = _extract_list(payload[key])
                if found is not None:
                    return found
    return None


def _normalize_items(items):
    """서버 항목 → CSV 행 목록. 쓸 수 없는 항목은 버린다."""
    out, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        row = {k: ("" if item.get(k) is None else str(item.get(k)).strip()) for k in CSV_FIELDS}
        if not row["find"]:
            continue
        row["kind"] = row["kind"] if row["kind"] in ("term", "regex") else "term"
        if row["grade"] not in GRADES:
            continue
        if row["kind"] == "regex":
            row["match"] = "regex"
        elif row["match"] not in ("contains", "word_start", "ascii_word"):
            row["match"] = "contains"
        row["enabled"] = "N" if row["enabled"].upper() == "N" else "Y"
        if _compile(dict(row, enabled="Y")) is None:      # 정규식 오류 등
            continue
        key = (row["kind"], row["find"])
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def fetch_from_server():
    """docuCheck 서버에서 공공언어 규칙을 받아 CSV 행 목록으로 돌려준다.
    실패하면 사용자에게 보여줄 수 있는 문장으로 RuntimeError."""
    if not config.is_internal_release():
        raise RuntimeError("대외용 버전에서는 서버 업데이트를 지원하지 않습니다.")
    try:
        import requests
    except Exception:
        raise RuntimeError("requests 모듈을 불러올 수 없습니다.")

    url = (_cfg("DOCUCHECK_PUBLIC_LANG_API_URL", DOCUCHECK_PUBLIC_LANG_API_URL) or "").strip()
    if not url:
        raise RuntimeError("docuCheck 공공언어 API 주소가 설정되어 있지 않습니다.")

    headers = {"Accept": "application/json"}
    key = _cfg("DOCUCHECK_API_KEY", "")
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
        raise RuntimeError("서버 응답에서 공공언어 규칙 목록을 찾지 못했습니다.")
    rows = _normalize_items(items)
    if not rows:
        raise RuntimeError("서버에서 받은 공공언어 규칙이 없습니다(필드 이름 확인 필요).")
    return rows


def save_csv(rows, path=None):
    """임시 파일에 다 쓴 뒤 바꿔치기 — 저장 도중 실패해도 기존 CSV가 깨지지 않는다."""
    path = path or CSV_PATH
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CSV_FIELDS})
    os.replace(tmp, path)
    _cache["rules"] = None          # 다음 검사부터 새 CSV를 읽도록


def update_from_server():
    """서버에서 받아 CSV로 저장. 반환: 저장한 규칙 수.
    (네트워크 대기가 있으므로 작업 스레드에서 부를 것. 한글 COM은 건드리지 않는다.)"""
    rows = fetch_from_server()
    try:
        save_csv(rows)
    except OSError as e:
        raise RuntimeError(f"사전 파일을 저장하지 못했습니다(엑셀에서 열려 있으면 닫아 주세요): {e}")
    return len(rows)


# ============================================================
# 2) 문단 검사
# ============================================================

def _in_exception(text, start, end, exceptions):
    """검출 구간 [start, end)가 예외어가 나타난 자리 안에 걸쳐 있으면 True."""
    for word in exceptions:
        lo = max(0, start - len(word))
        hi = min(len(text), end + len(word))
        for m in re.finditer(re.escape(word), text[lo:hi]):
            s, e = lo + m.start(), lo + m.end()
            if s < end and start < e:
                return True
    return False


def _suggestion(rule, m):
    if rule["kind"] == "regex":
        if not rule["suggest"]:
            return ""
        try:
            return m.expand(rule["suggest"]).strip()
        except (re.error, IndexError):
            return rule["suggest"]
    return rule["suggest"]


def scan_text(text, grades=None):
    """문단 문자열을 검사해 검출 목록을 돌려준다.
    grades: 검사할 처리 등급만 골라 쓸 때 (예: ("오류(수정)", "확인 필요(문맥)")).
            None이면 전부."""
    if not text:
        return []
    cands = []
    for rule in get_rules():
        if grades and rule["grade"] not in grades:
            continue
        for m in rule["rx"].finditer(text):
            s, e = m.start(), m.end()
            # 정규식이 앞쪽 공백까지 잡은 경우(예: '(^|\s)년도') 공백은 표시에서 뺀다
            while s < e and text[s].isspace():
                s += 1
            if s >= e:
                continue
            if rule["exceptions"] and _in_exception(text, s, e, rule["exceptions"]):
                continue
            # 정규식으로 고친 결과가 원문과 같으면 이미 바르게 쓴 것 → 검출하지 않음
            if rule["kind"] == "regex" and rule["suggest"] and \
                    m.expand(rule["suggest"]) == m.group(0):
                continue
            cands.append((s, e, rule, m))

    # 긴 것 우선으로 겹치지 않게 고른다
    cands.sort(key=lambda c: (-(c[1] - c[0]), c[0]))
    taken, hits = [], []
    for s, e, rule, m in cands:
        if any(s < te and ts < e for ts, te in taken):
            continue
        taken.append((s, e))
        hits.append({
            "start": s, "end": e, "found": text[s:e],
            "suggest": _suggestion(rule, m),
            "grade": rule["grade"], "memo": rule["memo"],
            "category": rule["category"],
        })
    hits.sort(key=lambda h: h["start"])
    return hits


def memo_text(hit):
    """문서에 넣을 메모 문장."""
    s = f"{MEMO_PREFIX}{hit['grade']} · {hit['category']}"
    if hit["suggest"]:
        s += f"\n‘{hit['found']}’ → ‘{hit['suggest']}’"
    if hit["memo"]:
        s += f"\n{hit['memo']}"
    return s