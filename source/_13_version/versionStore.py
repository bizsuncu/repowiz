"""
versionStore.py — 버전기록의 '저장 규칙' 부분 (한글·tkinter 와 무관한 순수 로직)  (_13_version 폴더)

    from _13_version.versionStore import resolve_target, plan_version, record_version

━━ 저장 위치 ━━
    문서가  D:\\업무\\보고서_v3.hwpx  이면
    D:\\업무\\.(repowiz) 문서 버전 관리 폴더\\           ← 문서와 같은 폴더에 하나 (HISTORY_ROOT)
        보고서\\                              ← 문서별 폴더: 제목에서 버전 표시(_v3)를 뺀 이름
            보고서_v1.0.hwpx
            보고서_v1.1.hwpx
            버전기록.csv                      ← 버전·일시·기록 내용
        회의자료\\
            ...

    백업 폴더 안의 파일(보고서_v1.1.hwpx)을 열어서 다시 기록하면,
    그 폴더 안에 또 '보고서' 폴더를 만들지 않고 같은 폴더에 이어서 저장한다.

━━ 같은 문서 알아보기(문서 ID) ━━
    처음 기록할 때 문서 정보(파일 → 문서 정보)의 '기타' 칸에  RepoWiz-ID:xxxxxxxxxxxxxxxx  를 넣고,
    버전기록.csv 의 '문서ID' 열에도 적는다. 문서 정보는 파일 안에 저장되므로
    파일 이름 바꾸기·폴더 옮기기·HWP↔HWPX 변환 뒤에도 남는다(2026-12-19 실제 한글로 확인).

    백업 폴더 찾는 순서 (resolve_target)
      ① 문서와 같은 폴더 + 그 하위 폴더 중 버전기록.csv 에 같은 문서ID 가 있는 폴더
         → 문서 이름이나 백업 폴더 이름을 바꿔도 이어서 기록
      ② 없으면 이름으로 만든 폴더(보고서 폴더)
         - 그 폴더의 기록이 다른 문서ID 이면 '보고서 (2)' 처럼 새 폴더 (서로 다른 문서가 섞이지 않게)
         - 문서ID 가 없는 예전 기록뿐이면 그대로 이어서 쓴다
    같은 ID 인데 '원래 문서가 다른 곳에 그대로 있으면' 다른 이름으로 저장해서 만든 새 문서일 수 있으므로
    status='id_copy' 로 알려 주고, 대화상자가 사용자에게 같은 문서인지 묻는다.

━━ 버전 번호 체계 ━━
    v주.부  (예: v1.0, v1.1, v1.2, v2.0)
    - 첫 기록          : v1.0
    - 보통 기록        : 부 번호 +1     v1.2 → v1.3
    - '큰 변경' 체크   : 주 번호 +1, 부 번호 0     v1.3 → v2.0
    번호는 버전기록.csv 에 적힌 가장 높은 번호에서 이어 간다
    (CSV 를 엑셀로 정리·삭제해도 남은 행 기준으로 다시 이어진다).
"""

import csv
import os
import re
import shutil
import uuid
from datetime import datetime

HISTORY_ROOT = ".(repowiz) 문서 버전 관리 폴더"  # 문서 옆에 만드는 이력 폴더 이름(앞의 점: 탐색기 이름순 정렬 시 위쪽)
CSV_NAME = "버전기록.csv"
CSV_HEADER = ["버전", "구분", "저장일시", "기록", "백업파일", "원본파일", "문서ID"]
FIRST_VERSION = (1, 0)

# ─────────────────────────────────────────────────────────────────────────────
# 1) 제목에서 버전 표시 빼기
#    '끝에 붙은' 표시만 뗀다. 여러 개가 붙어 있으면(보고서_v2_수정) 모두 뗀다.
#    제목 중간의 숫자(2026년, AI 2.0 전략)는 건드리지 않는다.
# ─────────────────────────────────────────────────────────────────────────────
_VER_NUM = r"\d+(?:\.\d+)*"
_STATUS_WORDS = r"(?:최최종|최종본|최종|수정본|수정|초안|final|draft)"

VERSION_MARK_PATTERNS = [
    # 괄호 속 버전:  (v1.2) [ver2] (rev3) (2) (2차) (최종) (수정본)
    rf"[\s_\-.]*[\(\[]\s*(?:(?:v|ver\.?|rev\.?)\s*)?{_VER_NUM}\s*(?:차)?\s*[\)\]]$",
    rf"[\s_\-.]*[\(\[]\s*{_STATUS_WORDS}\s*[\)\]]$",
    # 구분자 또는 한글 바로 뒤의 v·ver·rev:  보고서_v3  보고서 ver1.2  보고서v2
    #   (영문 바로 뒤는 떼지 않는다 — 'IPv6' 같은 낱말이 잘리지 않게)
    rf"(?:[\s_\-]+|(?<=[가-힣]))(?:v|ver\.?|rev\.?)\s*{_VER_NUM}$",
    # 구분자 뒤의 N차:  보고서_2차  보고서-3차   (띄어 쓴 '회의 2차'는 제목일 수 있어 그대로 둔다)
    r"[_\-]+\d+\s*차$",
    # 구분자 뒤의 상태 낱말:  보고서_최종  보고서 수정본  보고서-final
    rf"[\s_\-]+{_STATUS_WORDS}$",
]
_MARK_RES = [re.compile(p, re.IGNORECASE) for p in VERSION_MARK_PATTERNS]
_INVALID_CHARS = re.compile(r'[\\/:*?"<>|]')


def strip_version_mark(stem):
    """파일 이름(확장자 뺀 것)에서 끝에 붙은 버전 표시를 뗀다.
    다 떼고 나니 아무것도 안 남으면 원래 이름을 돌려준다."""
    name = stem.strip()
    while True:
        before = name
        for rx in _MARK_RES:
            name = rx.sub("", name).rstrip(" _-.")
        if name == before:
            break
    name = _INVALID_CHARS.sub("_", name).rstrip(" .")   # Windows 폴더 이름 규칙
    return name or stem.strip()


def backup_dir_for(doc_path):
    """문서 경로 → (백업 폴더 경로, 기본 이름).
    보통은  문서폴더\\.(repowiz) 문서 버전 관리 폴더\\기본이름  이다.
    문서가 이미 백업 폴더(버전 관리 폴더 아래, 버전기록.csv 가 있는 폴더) 안에 있으면
    — 백업 파일을 열어 다시 기록하는 경우 — 그 폴더를 그대로 쓴다."""
    doc_dir = os.path.dirname(os.path.abspath(doc_path))
    stem = os.path.splitext(os.path.basename(doc_path))[0]
    base = strip_version_mark(stem)
    if _is_backup_folder(doc_dir):
        return doc_dir, base
    return os.path.join(doc_dir, HISTORY_ROOT, base), base


def _is_backup_folder(folder):
    parent = os.path.basename(os.path.dirname(os.path.abspath(folder)))
    return (parent.casefold() == HISTORY_ROOT.casefold()
            and os.path.isfile(os.path.join(folder, CSV_NAME)))


# ─────────────────────────────────────────────────────────────────────────────
# 2) 버전 번호
# ─────────────────────────────────────────────────────────────────────────────
_VER_RE = re.compile(r"^\s*v?(\d+)(?:\.(\d+))?\s*$", re.IGNORECASE)


def parse_version(text):
    """'v1.2' → (1, 2).  읽을 수 없으면 None."""
    m = _VER_RE.match(text or "")
    if not m:
        return None
    return int(m.group(1)), int(m.group(2) or 0)


def format_version(ver):
    return f"v{ver[0]}.{ver[1]}"


def next_version(history, major=False):
    """기록 목록을 보고 다음 버전 번호를 정한다."""
    vers = [v for v in (parse_version(r.get("버전")) for r in history) if v]
    if not vers:
        return FIRST_VERSION
    top = max(vers)
    return (top[0] + 1, 0) if major else (top[0], top[1] + 1)


# ─────────────────────────────────────────────────────────────────────────────
# 3) 버전기록.csv
#    엑셀에서 바로 열리도록 UTF-8(BOM) 으로 쓴다.
# ─────────────────────────────────────────────────────────────────────────────
def csv_path(folder):
    return os.path.join(folder, CSV_NAME)


def read_history(folder):
    """버전기록.csv 를 읽어 [{열이름: 값}, ...] 로 돌려준다(없으면 빈 목록)."""
    path = csv_path(folder)
    if not os.path.isfile(path):
        return []
    for enc in ("utf-8-sig", "cp949"):         # 엑셀에서 다시 저장하면 cp949 가 될 수 있다
        try:
            with open(path, encoding=enc, newline="") as f:
                return [row for row in csv.DictReader(f)]
        except UnicodeDecodeError:
            continue
    return []


def _existing_encoding(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            f.read()
        return "utf-8"
    except UnicodeDecodeError:
        return "cp949"


def _append_row(folder, row):
    path = csv_path(folder)
    if os.path.isfile(path) and os.path.getsize(path) > 0:
        enc = _existing_encoding(path)
        with open(path, encoding="utf-8-sig" if enc == "utf-8" else enc, newline="") as f:
            header = next(csv.reader(f), [])
        if header == CSV_HEADER:
            with open(path, "a", encoding=enc, newline="") as f:
                csv.DictWriter(f, fieldnames=CSV_HEADER, extrasaction="ignore").writerow(row)
            return
        # 열이 다르면(예전 버전의 CSV, 엑셀에서 열 순서를 바꾼 경우) 기존 행을 보존해 새 헤더로 다시 쓴다
        rows = read_history(folder) + [row]
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CSV_HEADER, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        os.replace(tmp, path)
    else:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CSV_HEADER, extrasaction="ignore")
            w.writeheader()
            w.writerow(row)


# ─────────────────────────────────────────────────────────────────────────────
# 문서 ID — 문서 정보 '기타' 칸에 들어가는 표식
# ─────────────────────────────────────────────────────────────────────────────
ID_PREFIX = "RepoWiz-ID:"
_ID_RE = re.compile(re.escape(ID_PREFIX) + r"\s*([0-9a-fA-F]{8,32})")


def new_doc_id():
    return uuid.uuid4().hex[:16]


def extract_doc_id(text):
    """문서 정보 '기타' 글에서 문서 ID 를 꺼낸다(없으면 None)."""
    m = _ID_RE.search(text or "")
    return m.group(1).lower() if m else None


def put_doc_id(text, doc_id):
    """'기타' 글에 문서 ID 를 넣는다. 다른 내용은 그대로 두고, 예전 ID 가 있으면 바꾼다."""
    text = text or ""
    tag = f"{ID_PREFIX}{doc_id}"
    if _ID_RE.search(text):
        return _ID_RE.sub(tag, text, count=1)
    return f"{text.rstrip()} {tag}".strip()


def _ids_in(history):
    return {(r.get("문서ID") or "").strip().lower() for r in history} - {""}


def _same_path(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _inside(path, folder):
    return _same_path(os.path.dirname(os.path.abspath(path)), folder)


def _candidate_folders(doc_path, name_folder):
    """문서 ID 로 찾아볼 폴더 (버전기록.csv 가 있는 것만)
       이름 폴더 → 문서가 있는 폴더 → 버전 관리 폴더의 하위 폴더들
       → 문서 폴더의 하위 폴더들(버전 관리 폴더 밖으로 옮긴 백업 폴더, 예전 방식 폴더)"""
    doc_dir = os.path.dirname(os.path.abspath(doc_path))
    seen, out = set(), []

    def add(p):
        key = os.path.normcase(os.path.abspath(p))
        if key not in seen and os.path.isfile(csv_path(p)):
            seen.add(key)
            out.append(p)

    add(name_folder)
    add(doc_dir)
    for parent in (os.path.join(doc_dir, HISTORY_ROOT), doc_dir):
        try:
            for e in os.scandir(parent):
                if e.is_dir():
                    add(e.path)
        except OSError:
            pass
    return out


def resolve_target(doc_path, doc_id=None):
    """이 문서의 기록을 남길 백업 폴더를 정한다.

    돌려주는 dict
        folder : 백업 폴더 경로
        base   : 백업 파일 이름 앞부분(지금 문서 이름에서 버전 표시를 뺀 것)
        status : 'id'          같은 문서ID 의 기록을 찾아 이어 감
                 'id_copy'     같은 ID 이지만 원래 문서가 다른 곳에 그대로 있음 → 사용자에게 확인
                 'name'        이름 폴더에 이어서 기록(ID 없는 예전 기록 포함)
                 'new'         새 폴더
                 'new_conflict' 이름 폴더가 다른 문서의 기록이라 '이름 (2)' 같은 새 폴더
        other  : 'id_copy' 일 때 원래 문서 경로
    """
    name_folder, base = backup_dir_for(doc_path)
    doc_id = (doc_id or "").lower() or None

    if doc_id:
        for folder in _candidate_folders(doc_path, name_folder):
            hist = read_history(folder)
            if doc_id not in _ids_in(hist):
                continue
            originals = [r.get("원본파일") or "" for r in hist
                         if (r.get("문서ID") or "").strip().lower() == doc_id]
            originals = [p for p in originals if p and not _inside(p, folder)]
            here = _inside(doc_path, folder) or any(_same_path(p, doc_path) for p in originals)
            alive = [p for p in originals if os.path.isfile(p) and not _same_path(p, doc_path)]
            if not here and alive:
                return {"folder": folder, "base": base, "status": "id_copy", "other": alive[-1]}
            return {"folder": folder, "base": base, "status": "id"}

    hist = read_history(name_folder)
    ids = _ids_in(hist)
    if not hist or not ids or (doc_id and ids == {doc_id}):
        return {"folder": name_folder, "base": base,
                "status": "name" if os.path.isdir(name_folder) else "new"}

    # 이름 폴더는 다른 문서의 기록 → 비어 있는 '이름 (n)' 폴더를 쓴다
    n = 2
    while True:
        folder = f"{name_folder} ({n})"
        h = read_history(folder)
        if not h or (doc_id and _ids_in(h) <= {doc_id}):
            return {"folder": folder, "base": base, "status": "new_conflict"}
        n += 1


# ─────────────────────────────────────────────────────────────────────────────
# 4) 계획 세우기 / 기록하기
# ─────────────────────────────────────────────────────────────────────────────
def plan_version(doc_path, target, major=False):
    """기록하기 전에 대화상자에 보여 줄 정보를 만든다(파일은 건드리지 않는다).
    target 은 resolve_target() 의 결과."""
    folder, base = target["folder"], target["base"]
    history = read_history(folder)
    ver = next_version(history, major)
    ext = os.path.splitext(doc_path)[1] or ".hwpx"
    return {
        "folder": folder,
        "base": base,
        "version": format_version(ver),
        "file_name": f"{base}_{format_version(ver)}{ext}",
        "history": history,
        "is_first": not history,
    }


class VersionError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 오류."""


def record_version(doc_path, note, target, major=False, doc_id="", now=None):
    """저장된 문서 파일을 백업 폴더에 복사하고 버전기록.csv 에 한 줄 남긴다.
    한글 문서 저장(hwp.save)은 이 함수를 부르기 전에 끝나 있어야 한다.
    성공하면 기록한 행(dict) 과 백업 파일 경로를 돌려준다."""
    if not doc_path or not os.path.isfile(doc_path):
        raise VersionError("문서 파일을 찾을 수 없습니다. 먼저 문서를 저장해 주세요.")

    plan = plan_version(doc_path, target, major)
    folder = plan["folder"]
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as e:
        raise VersionError(f"백업 폴더를 만들지 못했습니다.\n{folder}\n\n{e}")

    dest = os.path.join(folder, plan["file_name"])
    if os.path.exists(dest):                    # CSV 를 손으로 지운 경우 등 — 덮어쓰지 않는다
        stem, ext = os.path.splitext(dest)
        n = 2
        while os.path.exists(f"{stem}({n}){ext}"):
            n += 1
        dest = f"{stem}({n}){ext}"

    try:
        shutil.copy2(doc_path, dest)
    except OSError as e:
        raise VersionError(f"문서를 백업 폴더로 복사하지 못했습니다.\n{dest}\n\n{e}")

    row = {
        "버전": plan["version"],
        "구분": "최초" if not plan["history"] else ("큰 변경" if major else "수정"),
        "저장일시": (now or datetime.now()).strftime("%Y-%m-%d %H:%M:%S"),
        "기록": (note or "").strip(),
        "백업파일": os.path.basename(dest),
        "원본파일": os.path.abspath(doc_path),
        "문서ID": (doc_id or "").lower(),
    }
    try:
        _append_row(folder, row)
    except PermissionError:
        _remove_quietly(dest)                   # 기록 없는 백업 파일이 남지 않게 되돌린다
        raise VersionError(f"{CSV_NAME} 파일이 다른 프로그램(엑셀 등)에서 열려 있습니다.\n"
                           f"그 파일을 닫은 뒤 다시 기록해 주세요.")
    except OSError as e:
        _remove_quietly(dest)
        raise VersionError(f"{CSV_NAME} 에 기록하지 못했습니다.\n\n{e}")
    return row, dest


def _remove_quietly(path):
    try:
        os.remove(path)
    except OSError:
        pass