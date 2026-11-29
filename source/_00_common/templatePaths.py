"""
templatePaths.py — 한글 템플릿 폴더 위치를 한 곳에서 관리한다.  (_00_common 폴더에 둔다)

1) 기본 템플릿 (box, numberBox, titleBox 등) — 프로그램에 포함, 읽기 전용
       개발 중   : 프로젝트폴더\\templates\\<하위폴더>
       exe 실행 중: PyInstaller로 포함한 templates  (--add-data "templates;templates")
   → bundled_template_dir("box") 로 경로를 얻는다.

2) 사용자 템플릿 (userTemplates) — 사용자가 한글 파일을 넣어 추가하는 곳
       %APPDATA%\\RepoWiz\\userTemplates
   → user_templates_dir() 로 경로를 얻는다.
   - Program Files 아래는 일반 사용자 권한으로 파일을 넣을 수 없어서 여기를 쓴다.
   - 프로그램에 들어 있는 templates\\userTemplates(예시 파일)는 RepoWiz 시작 시
     ensure_user_templates()가 '없는 파일만' 복사한다. 사용자가 고치거나 넣은
     파일은 덮어쓰지 않는다.

3) 박스·표 템플릿 (numberBox, box, titleBox, table) — 사용자가 넣고 지울 수 있는 곳
       %APPDATA%\\RepoWiz\\boxes\\<종류>
   → user_box_dir("box"), find_box_file("box", "box", "03"), open_box_folder("box")
   - 파일 이름 규칙: 번호 두 자리 — numberBox01.hwpx, box01.hwpx, titleBox01.hwpx, table01.hwpx
     (예전 이름 box1.hwpx 도 찾아 준다)
   - 처음 한 번만 프로그램의 기본 박스를 복사한다(지운 기본 박스는 다시 생기지 않음).

사용:
    from _00_common.templatePaths import (ensure_user_templates,
                                          bundled_template_dir, user_templates_dir)
    ensure_user_templates()                    # repowiz.py 시작 시 한 번
    BOX_DIR = bundled_template_dir("box")       # 기본 템플릿
    USER_DIR = user_templates_dir()            # 사용자 템플릿
"""

import os
import shutil
import sys

APP_NAME = "RepoWiz"
TEMPLATES = "templates"
USER_TEMPLATES = "userTemplates"


def _bundled_base():
    """프로그램에 함께 들어 있는 파일들의 기준 폴더."""
    if getattr(sys, "frozen", False):            # PyInstaller exe
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    # 개발 중: 이 파일(_00_common\\templatePaths.py)의 상위 = 프로젝트 폴더
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def bundled_template_dir(*parts):
    """프로그램에 포함된 기본 템플릿 폴더. 예) bundled_template_dir("box")"""
    return os.path.join(_bundled_base(), TEMPLATES, *parts)


def user_templates_dir():
    """사용자 템플릿 폴더: %APPDATA%\\RepoWiz\\userTemplates (없으면 만든다)."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_NAME, USER_TEMPLATES)
    os.makedirs(d, exist_ok=True)
    return d


def ensure_user_templates():
    """프로그램에 들어 있는 templates\\userTemplates 중 사용자 폴더에 없는 파일만
    복사한다. 반환: 복사한 파일 수. 실패해도 예외를 밖으로 내보내지 않는다."""
    try:
        dst_root = user_templates_dir()
    except OSError as e:
        print(f"⚠️ 사용자 템플릿 폴더를 만들지 못했습니다: {e}")
        return 0

    src_root = bundled_template_dir(USER_TEMPLATES)
    if not os.path.isdir(src_root):              # 예시 파일이 없으면 빈 폴더만 만든다
        return 0

    copied = 0
    for dirpath, _dirnames, filenames in os.walk(src_root):
        rel = os.path.relpath(dirpath, src_root)
        dst_dir = os.path.normpath(os.path.join(dst_root, rel))
        try:
            os.makedirs(dst_dir, exist_ok=True)
        except OSError as e:
            print(f"⚠️ 템플릿 폴더를 만들지 못했습니다: {dst_dir} ({e})")
            continue
        for name in filenames:
            dst = os.path.join(dst_dir, name)
            if os.path.exists(dst):              # 이미 있으면(사용자가 고친 파일 포함) 그대로 둔다
                continue
            try:
                shutil.copy2(os.path.join(dirpath, name), dst)
                copied += 1
            except OSError as e:
                print(f"⚠️ 템플릿 복사 실패: {name} ({e})")
    if copied:
        print(f"ℹ️ 사용자 템플릿 예시 {copied}개를 복사했습니다 → {dst_root}")
    return copied


def open_user_templates_folder():
    """탐색기로 사용자 템플릿 폴더를 연다(메뉴 '사용자 템플릿 폴더 열기'용)."""
    path = user_templates_dir()
    if sys.platform.startswith("win"):
        os.startfile(path)
    return path

# =============================================================================
# 박스 템플릿(번호박스·글박스·제목박스) — 사용자가 넣고 지울 수 있는 폴더
# =============================================================================
#   %APPDATA%\RepoWiz\boxes\numberBox   numberBox01.hwpx + numberBox01.png …
#   %APPDATA%\RepoWiz\boxes\box         box01.hwpx + box01.png …
#   %APPDATA%\RepoWiz\boxes\titleBox    titleBox01.hwpx + titleBox01.png …
#   %APPDATA%\RepoWiz\boxes\table       table01.hwpx + table01.png …  (표 선택 → 표 가져오기)
#
# 프로그램에 들어 있는 templates\{numberBox,box,titleBox} 는 '처음 한 번만' 이 폴더로
# 복사한다(.copied 표시 파일). 그래서 사용자가 기본 박스를 지우면 다시 생기지 않는다.
# 되살리고 싶으면 copy_default_boxes(kind) 로 '없는 파일만' 다시 복사한다.

BOXES_DIR = "boxes"
BOX_KINDS = ("numberBox", "box", "titleBox", "table")   # table = 표 가져오기
BOX_EXTS = (".hwpx", ".hwp")          # 같은 번호가 둘 다 있으면 .hwpx 를 먼저 쓴다
_COPIED_MARK = ".copied"
_boxes_ready = set()


def user_boxes_root():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_NAME, BOXES_DIR)
    os.makedirs(d, exist_ok=True)
    return d


def _two_digit_name(kind, name):
    """'box1.hwpx' → 'box01.hwpx' (접두어 뒤 번호를 두 자리로). 규칙에 안 맞으면 그대로."""
    stem, ext = os.path.splitext(name)
    if stem.lower().startswith(kind.lower()):
        num = stem[len(kind):]
        if num.isdigit():
            return f"{stem[:len(kind)]}{box_number(num)}{ext}"
    return name


def copy_default_boxes(kind, only_missing=True):
    """프로그램에 들어 있는 기본 박스(templates\\<kind>)를 사용자 폴더로 복사한다.
    only_missing=True 면 사용자 폴더에 없는 파일만. 반환: 복사한 파일 수."""
    src = bundled_template_dir(kind)
    dst = os.path.join(user_boxes_root(), kind)
    os.makedirs(dst, exist_ok=True)
    if not os.path.isdir(src):
        return 0
    copied = 0
    have = {f.lower() for f in os.listdir(dst)}
    for name in os.listdir(src):
        s = os.path.join(src, name)
        new = _two_digit_name(kind, name)            # box1.hwpx → box01.hwpx
        d = os.path.join(dst, new)
        if not os.path.isfile(s) or not name.lower().startswith(kind.lower()):
            continue                                 # 표 서식 미리보기(_tableStyle01.png) 등은 복사 안 함
        if only_missing and (new.lower() in have or name.lower() in have):
            continue
        try:
            shutil.copy2(s, d)
            copied += 1
        except OSError as e:
            print(f"⚠️ 기본 박스 복사 실패: {name} ({e})")
    return copied


def user_box_dir(kind):
    """박스 종류(numberBox / box / titleBox)의 사용자 폴더. 처음 부를 때 기본 박스를 한 번 복사한다."""
    d = os.path.join(user_boxes_root(), kind)
    os.makedirs(d, exist_ok=True)
    if kind not in _boxes_ready:
        _boxes_ready.add(kind)
        mark = os.path.join(d, _COPIED_MARK)
        if not os.path.exists(mark):
            n = copy_default_boxes(kind)
            try:
                with open(mark, "w", encoding="utf-8") as fp:
                    fp.write("기본 박스를 복사했습니다. 이 파일을 지우면 다음 실행 때 없는 기본 박스를 다시 복사합니다.\n")
            except OSError:
                pass
            if n:
                print(f"ℹ️ 기본 {kind} {n}개를 복사했습니다 → {d}")
    return d


def box_number(n):
    """번호를 두 자리로 맞춘다: '1' → '01', '7' → '07', '12' → '12' (숫자가 아니면 그대로)."""
    n = str(n).strip()
    return f"{int(n):02d}" if n.isdigit() else n


def find_box_file(kind, prefix, n):
    """사용자 폴더에서 <prefix><번호>.hwpx / .hwp 를 찾는다(대소문자 무시). 없으면 None.
    번호는 두 자리 규칙(box01)을 먼저 찾고, 예전 이름(box1)도 받아 준다."""
    d = user_box_dir(kind)
    n = str(n).strip()
    nums = [box_number(n), n]
    if n.isdigit():
        nums.append(str(int(n)))
    want = []
    for num in dict.fromkeys(nums):                # 순서 유지 + 중복 제거
        want += [f"{prefix}{num}{ext}".lower() for ext in BOX_EXTS]
    try:
        names = {f.lower(): f for f in os.listdir(d)}
    except OSError:
        return None
    for w in want:
        if w in names:
            return os.path.join(d, names[w])
    return None


def open_box_folder(kind):
    """탐색기로 박스 폴더를 연다."""
    path = user_box_dir(kind)
    if sys.platform.startswith("win"):
        os.startfile(path)
    return path