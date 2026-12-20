"""
paraStyle.py — 문단 서식 유형(ㅁ·ㅇ·-·* 문단의 기호·글꼴·크기·글자색 묶음
                + 제목박스·_·ㅁ_·=·ㅁ= 번호박스의 만드는 방식·글꼴·크기·색)을 관리한다.
(settings.py 와 같은 폴더에 둔다)

    import paraStyle
    style = paraStyle.get_active_style()     # 지금 쓰는 유형
    style["levels"]["ieung"]["symbol"]       # "ㅇ", "◦"(작은 동그라미) 또는 "○"(큰 동그라미)
    paraStyle.set_active("AI친화 문서용")     # 유형 바꾸기 → MARKERS 가 바로 갱신된다

유형 종류
    - 기본 제공 유형(BUILTIN_STYLES): 프로그램 안에 있다. 고칠 수 없고 복제만 된다.
    - 사용자 유형: %APPDATA%\\RepoWiz\\paraStyles\\<이름>.json — 새로 만들기·복제·
      이름 바꾸기·삭제·가져오기·내보내기.
    - 지금 고른 유형 이름: %APPDATA%\\RepoWiz\\paraStyle_active.txt (다시 켜도 유지)

'규정 문서 작성' 유형은 "kind": "ruleDoc" 과 조문 서식 "rule" 을 더 가진다
(값의 뜻은 _02_outline_ruleDoc/ruleDocStyle.py). 이 유형을 쓰면 Ctrl+0 이 조문 서식을 입힌다.

처음 실행할 때, 예전 설정 창(settings.txt)에 저장된 글꼴·글자색이 기본값과 다르면
"내 설정" 유형을 만들어 그것을 고른 상태로 시작한다(쓰던 설정이 사라지지 않게).

유형 파일(JSON) 모양:
    {
      "name": "내 보고서",
      "levels": {
        "number":   {"font": "HY헤드라인M", "size": 16, "color": "#000000", "color_on": true},
        "mieum":    {"font": "휴먼명조", "size": 16, "color": "#000000"},
        "ieung":    {"font": "휴먼명조", "size": 16, "color": "#000000", "symbol": "◦"},
        "dash":     {"font": "휴먼명조", "size": 15, "color": "#000000"},
        "asterisk": {"font": "맑은 고딕", "size": 13, "color": "#000000"}
      },                               # color_on: false 면 Ctrl+0 때 글자색을 건드리지 않음(없으면 true)
                                       # indent: 기호 앞 띄어쓰기 칸 수(0~6). ㅁ 0 · ㅇ 1 · - 3 이 기본.
                                       #   * 는 '앞 문단 띄어쓰기 + indent칸'(기본 2). 1. 문단은 쓰지 않음.
      "box_mode": "table",            # "table"(표) 또는 "border"(문단 테두리 — AI 친화)
      "boxes": {
        "title":          {"font": "HY헤드라인M", "size": 18, "color": "파랑", "bg": ""},
        "underbar":       {"font": "HY헤드라인M", "size": 16, "color": "파랑", "bg": ""},
        "mieum_underbar": {"font": "HY헤드라인M", "size": 16, "color": "파랑", "bg": "#FAF3DB", "bg_on": false},
        "equal":          {"font": "HY헤드라인M", "size": 16, "color": "파랑", "bg": "#FAF3DB"},
        "mieum_equal":    {"font": "HY헤드라인M", "size": 16, "color": "파랑", "bg": "#FAF3DB"}
      }
    }
    (boxes 의 color 는 색 이름 — BOX_COLOR_NAMES 중 하나.
     표 방식에서는 박스색, 문단 테두리 방식에서는 번호·제목 글자색으로 쓰인다.
     단, 제목박스는 문단 테두리 방식에서 위·아래 선 색이다(글자는 검정).
     bg_on 은 배경 면색을 넣을지(True/False).
       표 방식: _·=·ㅁ= 의 연한 배경칸을 칠할지. (제목박스·ㅁ_ 는 표에 배경칸이 없어 쓰지 않음)
       문단 테두리 방식: 문단 배경을 bg 색("#RRGGBB")으로 칠할지.)
"""

import copy
import json
import os
import re

# '규정 문서 작성' 유형(조·항·호·목) — 서식값은 _02_outline_ruleDoc/ruleDocStyle.py 가 정한다
from _02_outline_ruleDoc import ruleDocStyle

# 문단 종류: (key, 화면 표시)
LEVELS = (
    ("number", "1. 문단"),          # '1.', '2.' … 로 시작하는 문단(가장 큰 제목)
    ("mieum", "ㅁ 문단"),
    ("ieung", "ㅇ 문단"),
    ("dash", "- 문단"),
    ("asterisk", "* 문단"),
)

# ㅇ 문단 기호 선택지: (값, 화면 표시)
IEUNG_SYMBOLS = (
    ("ㅇ", "ㅇ (이응)"),
    ("◦", "◦ (작은 동그라미)"),
    ("○", "○ (큰 동그라미)"),
)

FONT_NAMES = ["휴먼명조", "맑은 고딕", "HY헤드라인M"]

# 번호박스(Ctrl+0 으로 만드는 번호 제목): (key, 화면 표시)
BOXES = (
    ("title", "제목박스"),                # '제목박스 제목' — 가운데 제목 + 위·아래 굵은 선
    ("underbar", "_ 번호박스"),          # '_1 제목' — 연한 배경 + 아래 선
    ("mieum_underbar", "ㅁ_ 번호박스"),
    ("equal", "= 번호박스"),
    ("mieum_equal", "ㅁ= 번호박스"),
)
# 번호박스 만드는 방식: (값, 화면 표시)
BOX_MODES = (
    ("table", "표"),
    ("border", "문단 테두리 (AI 친화 — 표를 쓰지 않음)"),
)
# 색 이름 — constants.NUMBER_BOX_COLOR 의 이름과 같다('검정'은 문단 테두리 방식 전용).
# (constants 가 이 모듈을 import 하므로 여기서 constants 를 import 하지 않는다)
BOX_COLOR_NAMES = ["파랑", "초록", "남색", "빨강", "노랑", "주황", "보라"]

# 표 방식 기본값 — 번호박스 색은 모두 파랑
_TABLE_BOXES = {
    "title": ("HY헤드라인M", 18, "파랑"),
    "underbar": ("HY헤드라인M", 16, "파랑"),
    "mieum_underbar": ("HY헤드라인M", 16, "파랑"),
    "equal": ("HY헤드라인M", 16, "파랑"),
    "mieum_equal": ("HY헤드라인M", 16, "파랑"),
}
# 문단 테두리 방식의 배경 면색 기본값("" = 배경 없음) — 예시 그림 실측
BOX_DEFAULT_BG = {"title": "", "underbar": "", "mieum_underbar": "", "equal": "#FAF3DB", "mieum_equal": "#FAF3DB"}
BG_COLOR_DEFAULT = "#FAF3DB"
# 표 방식에서 배경칸이 있는 번호박스(배경 넣기/빼기를 고를 수 있는 것)
TABLE_BG_KINDS = ("underbar", "equal", "mieum_equal")


def default_bg_on(kind, box_mode=None):
    """배경 넣기 기본값 — 표·문단 테두리 모두 _·=·ㅁ= 는 넣음."""
    return kind in TABLE_BG_KINDS


def bg_applies(kind, box_mode=None):
    """배경 넣기/빼기를 고를 수 있는 번호박스인가 — 표·문단 테두리 모두 _·=·ㅁ=.
    배경색은 표 방식처럼 박스색에 맞춘 연한 색이다."""
    return kind in TABLE_BG_KINDS

# AI친화 문서용 — 문단 테두리로 만든다. 색은 표 방식과 똑같이 '박스색'(선·번호·배경 계열),
# 글자는 늘 검정.
_BORDER_BOXES = {
    "title": ("HY헤드라인M", 18, "파랑"),
    "underbar": ("HY헤드라인M", 16, "파랑"),
    "mieum_underbar": ("HY헤드라인M", 16, "파랑"),
    "equal": ("HY헤드라인M", 16, "파랑"),
    "mieum_equal": ("HY헤드라인M", 16, "파랑"),
}


# 기호 앞 띄어쓰기 칸 수 기본값 — 예전에 코드에 고정돼 있던 값과 같다.
# asterisk(*)는 절대값이 아니라 '앞 문단의 띄어쓰기 + N칸'의 N.
INDENT_DEFAULTS = {"mieum": 0, "ieung": 1, "dash": 3, "asterisk": 2}
INDENT_MAX = 6


def level_indent(levels, key):
    """문단 수준 key 의 기호 앞 띄어쓰기 칸 수(없으면 기본값)."""
    return int((levels.get(key) or {}).get("indent", INDENT_DEFAULTS.get(key, 0)))


def _style(name, mieum, ieung, dash, asterisk, symbol="ㅇ", box_mode="table",
           number=("HY헤드라인M", 16)):
    def lv(font, size):
        return {"font": font, "size": size, "color": "#000000", "color_on": True}
    levels = {"number": lv(*number), "mieum": lv(*mieum), "ieung": lv(*ieung), "dash": lv(*dash),
              "asterisk": lv(*asterisk)}
    levels["ieung"]["symbol"] = symbol
    for k, n in INDENT_DEFAULTS.items():
        levels[k]["indent"] = n
    src = _BORDER_BOXES if box_mode == "border" else _TABLE_BOXES
    boxes = {k: {"font": f, "size": z, "color": c, "bg": BOX_DEFAULT_BG[k] or BG_COLOR_DEFAULT,
                 "bg_on": default_bg_on(k, box_mode)}
             for k, (f, z, c) in src.items()}
    return {"name": name, "levels": levels, "box_mode": box_mode, "boxes": boxes}


# 기본 제공 유형 — 첫 번째가 기본값(예전 RepoWiz 와 같은 값).
BUILTIN_STYLES = [
    _style("보고서타입1", ("휴먼명조", 15), ("휴먼명조", 15), ("휴먼명조", 15), ("맑은 고딕", 12), "ㅇ"),
    # 문단은 보고서타입1 과 같고, 번호박스만 표 대신 문단 테두리로 만든다
    # (표 안 글자는 AI·문서 변환기가 본문 흐름과 따로 읽는 경우가 많아서)
    _style("AI친화 문서용", ("휴먼명조", 15), ("휴먼명조", 15), ("휴먼명조", 15), ("맑은 고딕", 12), "ㅇ",
           box_mode="border"),
]



def _rule_doc_style():
    """'규정 문서 작성' 기본 유형 — 조문 서식(rule)을 쓰고, levels·boxes 는 보고서 기본값을 그대로 둔다
    (다른 모듈이 get_setting 으로 ㅁ 문단 글꼴 등을 읽어도 깨지지 않게)."""
    s = copy.deepcopy(BUILTIN_STYLES[0])
    s["name"] = ruleDocStyle.BUILTIN_NAME
    s["kind"] = ruleDocStyle.RULE_DOC_KIND
    s["rule"] = ruleDocStyle.default_rule()
    return s


BUILTIN_STYLES.append(_rule_doc_style())
DEFAULT_STYLE_NAME = BUILTIN_STYLES[0]["name"]


def is_rule_doc(style):
    """'규정 문서 작성' 계열 유형인지(복제한 사용자 유형 포함)."""
    return bool(style) and style.get("kind") == ruleDocStyle.RULE_DOC_KIND

# 예전 settings.txt 의 key → (구역, 종류, 항목)
LEGACY_KEYS = {
    "mieum_font": ("levels", "mieum", "font"), "mieum_color": ("levels", "mieum", "color"),
    "ieung_font": ("levels", "ieung", "font"), "ieung_color": ("levels", "ieung", "color"),
    "dash_font": ("levels", "dash", "font"), "dash_color": ("levels", "dash", "color"),
    "asterisk_font": ("levels", "asterisk", "font"),
    "asterisk_color": ("levels", "asterisk", "color"),
    # 번호박스 기본 색(runByCtrl_0.py·boxPicker.py 가 get_setting 으로 읽는다)
    "basic_title_box_color": ("boxes", "title", "color"),
    "underbar_numbox_color": ("boxes", "underbar", "color"),
    "mieum_underbar_numbox_color": ("boxes", "mieum_underbar", "color"),
    "equal_numbox_color": ("boxes", "equal", "color"),
    "mieum_equal_numbox_color": ("boxes", "mieum_equal", "color"),
}
MIGRATED_NAME = "내 설정"


# ============================================================
# 저장 위치
# ============================================================

def _base_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "RepoWiz")
    os.makedirs(d, exist_ok=True)
    return d


def _styles_dir():
    d = os.path.join(_base_dir(), "paraStyles")
    os.makedirs(d, exist_ok=True)
    return d


def _active_path():
    return os.path.join(_base_dir(), "paraStyle_active.txt")


def _safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "유형"


def _user_path(name):
    return os.path.join(_styles_dir(), _safe_filename(name) + ".json")


# ============================================================
# 값 정리(깨진 파일·빠진 항목 보정)
# ============================================================

def _normalize(data, name=None):
    """빠진 항목은 기본 유형 값으로 채우고, 잘못된 값은 고친다."""
    base = copy.deepcopy(BUILTIN_STYLES[0])
    out = {"name": (name or (data or {}).get("name") or "유형").strip(), "levels": base["levels"]}
    levels = (data or {}).get("levels") or {}
    for key, _ in LEVELS:
        src = levels.get(key) or {}
        dst = out["levels"][key]
        if isinstance(src.get("font"), str) and src["font"].strip():
            dst["font"] = src["font"].strip()
        try:
            size = float(src.get("size", dst["size"]))
            if 5 <= size <= 72:
                dst["size"] = int(size) if size == int(size) else size
        except (TypeError, ValueError):
            pass
        color = src.get("color")
        if isinstance(color, str) and re.fullmatch(r"#?[0-9A-Fa-f]{6}", color.strip()):
            dst["color"] = "#" + color.strip().lstrip("#").upper()
        if "color_on" in src:                          # 없으면 기본(적용)
            dst["color_on"] = bool(src["color_on"])
        if key in INDENT_DEFAULTS:                     # 기호 앞 띄어쓰기 칸 수
            try:
                dst["indent"] = max(0, min(INDENT_MAX, int(src.get("indent", dst["indent"]))))
            except (TypeError, ValueError):
                pass
    sym = (levels.get("ieung") or {}).get("symbol")
    out["levels"]["ieung"]["symbol"] = sym if sym in dict(IEUNG_SYMBOLS) else "ㅇ"

    mode = (data or {}).get("box_mode")
    out["box_mode"] = mode if mode in dict(BOX_MODES) else "table"
    out["boxes"] = base["boxes"]
    boxes = (data or {}).get("boxes") or {}
    for key, _ in BOXES:
        src = boxes.get(key) or {}
        dst = out["boxes"][key]
        if isinstance(src.get("font"), str) and src["font"].strip():
            dst["font"] = src["font"].strip()
        try:
            size = float(src.get("size", dst["size"]))
            if 5 <= size <= 72:
                dst["size"] = int(size) if size == int(size) else size
        except (TypeError, ValueError):
            pass
        if src.get("color") in BOX_COLOR_NAMES:
            dst["color"] = src["color"]
        raw_bg = src.get("bg")
        if "bg_on" in src:
            dst["bg_on"] = bool(src["bg_on"]) and bg_applies(key)
        elif raw_bg is not None and out["box_mode"] == "border":
            dst["bg_on"] = bool(raw_bg) and bg_applies(key)   # 예전 파일: "" 이 '배경 없음'
        else:
            dst["bg_on"] = default_bg_on(key)
        if isinstance(raw_bg, str) and re.fullmatch(r"#?[0-9A-Fa-f]{6}", raw_bg.strip()):
            dst["bg"] = "#" + raw_bg.strip().lstrip("#").upper()
        elif not dst.get("bg"):
            dst["bg"] = BG_COLOR_DEFAULT

    # 규정 문서 유형이면 조문 서식(rule)을 함께 둔다
    if (data or {}).get("kind") == ruleDocStyle.RULE_DOC_KIND:
        out["kind"] = ruleDocStyle.RULE_DOC_KIND
        out["rule"] = ruleDocStyle.normalize_rule((data or {}).get("rule"))
    return out


# ============================================================
# 목록·읽기·쓰기
# ============================================================

def _builtin(name):
    for s in BUILTIN_STYLES:
        if s["name"] == name:
            return copy.deepcopy(s)
    return None


def is_builtin(name):
    return _builtin(name) is not None


def _user_styles():
    out = {}
    try:
        files = sorted(os.listdir(_styles_dir()))
    except OSError:
        files = []
    for f in files:
        if not f.lower().endswith(".json"):
            continue
        try:
            with open(os.path.join(_styles_dir(), f), encoding="utf-8-sig") as fp:
                data = json.load(fp)
            s = _normalize(data, data.get("name") or os.path.splitext(f)[0])
            if not is_builtin(s["name"]):
                out[s["name"]] = s
        except (OSError, ValueError, AttributeError) as e:
            print(f"⚠️ 서식 유형 파일을 읽지 못했습니다({f}): {e}")
    return out


def list_styles():
    """[(이름, 기본 제공 여부), ...] — 기본 제공 유형이 먼저."""
    _migrate_once()
    return ([(s["name"], True) for s in BUILTIN_STYLES]
            + [(n, False) for n in _user_styles()])


def get_style(name):
    """이름으로 유형을 읽는다. 없으면 None."""
    s = _builtin(name)
    if s is not None:
        return s
    return copy.deepcopy(_user_styles().get(name))


def save_style(style):
    """사용자 유형을 저장한다(같은 이름이면 덮어씀). 기본 제공 유형 이름은 쓸 수 없다."""
    s = _normalize(style)
    if is_builtin(s["name"]):
        raise ValueError(f"'{s['name']}'은(는) 기본 제공 유형 이름이라 쓸 수 없습니다.")
    with open(_user_path(s["name"]), "w", encoding="utf-8") as fp:
        json.dump(s, fp, ensure_ascii=False, indent=2)
    if get_active_name() == s["name"]:
        _notify()
    return s


def unique_name(base):
    names = {n for n, _ in list_styles()}
    if base not in names:
        return base
    i = 2
    while f"{base} {i}" in names:
        i += 1
    return f"{base} {i}"


def duplicate_style(name, new_name=None):
    src = get_style(name) or copy.deepcopy(BUILTIN_STYLES[0])
    src["name"] = new_name or unique_name(f"{name} 복사본")
    return save_style(src)


def rename_style(old, new):
    new = (new or "").strip()
    if not new:
        raise ValueError("이름이 비어 있습니다.")
    if is_builtin(old):
        raise ValueError("기본 제공 유형은 이름을 바꿀 수 없습니다.")
    if new != old and new in {n for n, _ in list_styles()}:
        raise ValueError(f"'{new}' 유형이 이미 있습니다.")
    s = get_style(old)
    if s is None:
        raise ValueError(f"'{old}' 유형을 찾지 못했습니다.")
    s["name"] = new
    was_active = get_active_name() == old
    save_style(s)
    if _user_path(old) != _user_path(new):
        try:
            os.remove(_user_path(old))
        except OSError:
            pass
    if was_active:
        set_active(new)
    return s


def delete_style(name):
    if is_builtin(name):
        raise ValueError("기본 제공 유형은 지울 수 없습니다.")
    try:
        os.remove(_user_path(name))
    except OSError:
        pass
    if get_active_name() == name:
        set_active(DEFAULT_STYLE_NAME)


def import_style(path):
    """JSON 파일에서 유형을 가져온다. 이름이 겹치면 뒤에 번호를 붙인다."""
    with open(path, encoding="utf-8-sig") as fp:
        data = json.load(fp)
    s = _normalize(data, data.get("name") or os.path.splitext(os.path.basename(path))[0])
    s["name"] = unique_name(s["name"])
    return save_style(s)


def export_style(name, path):
    s = get_style(name)
    if s is None:
        raise ValueError(f"'{name}' 유형을 찾지 못했습니다.")
    with open(path, "w", encoding="utf-8") as fp:
        json.dump(s, fp, ensure_ascii=False, indent=2)


# ============================================================
# 지금 쓰는 유형
# ============================================================

def get_active_name():
    try:
        with open(_active_path(), encoding="utf-8") as fp:
            name = fp.read().strip()
    except OSError:
        name = ""
    # 없어진 유형(예: 예전 기본 제공 '보고서타입2'·'간부 보고용')을 고른 채였으면 기본 유형으로
    if not name or get_style(name) is None:
        return DEFAULT_STYLE_NAME
    return name


def get_active_style():
    """지금 쓰는 유형(없거나 깨졌으면 기본)."""
    _migrate_once()
    return get_style(get_active_name()) or copy.deepcopy(BUILTIN_STYLES[0])


def set_active(name):
    if get_style(name) is None:
        raise ValueError(f"'{name}' 유형을 찾지 못했습니다.")
    with open(_active_path(), "w", encoding="utf-8") as fp:
        fp.write(name)
    _notify()


def legacy_value(key):
    """예전 settings 의 key(mieum_font 등) → 지금 유형의 값 (settings.get_setting 호환용)."""
    section, kind, item = LEGACY_KEYS[key]
    return get_active_style()[section][kind][item]


def box_setting(kind):
    """번호박스 설정 → (만드는 방식, 글꼴, 크기, 박스색 이름, 배경 넣기).
    박스색: 선·번호·연한 배경의 색 계열(표·문단 테두리 같음). 글자는 늘 검정.
    배경 넣기: True/False — _·=·ㅁ= 의 연한 배경을 칠할지.
    kind: "title" / "underbar" / "mieum_underbar" / "equal" / "mieum_equal"."""
    try:
        s = get_active_style()
        mode = s.get("box_mode", "table")
        b = s["boxes"][kind]
        on = bool(b.get("bg_on", default_bg_on(kind))) and bg_applies(kind)
        color = b["color"] if b["color"] in BOX_COLOR_NAMES else "파랑"
        return mode, b["font"], b["size"], color, on
    except Exception as e:
        print(f"⚠️ 번호박스 서식을 읽지 못했습니다({kind}): {e}")
        f, z, c = _TABLE_BOXES[kind]
        return "table", f, z, c, default_bg_on(kind)


# ============================================================
# 바뀌었다고 알리기 — constants.py 의 MARKERS 를 다시 만들게 한다
# ============================================================

def _notify():
    try:
        import settings
        settings.notify_change()
    except Exception as e:
        print(f"⚠️ 서식 유형 변경 알림 실패: {e}")


# ============================================================
# 예전 settings.txt 값 옮기기(한 번만)
# ============================================================

_migrated = False


def _migrate_once():
    global _migrated
    if _migrated:
        return
    _migrated = True
    marker = os.path.join(_base_dir(), "paraStyle_migrated.txt")
    if os.path.exists(marker):
        return
    try:
        open(marker, "w").close()
    except OSError:
        pass

    try:
        import settings
        path = settings.SETTINGS_PATH
    except Exception:
        return
    if not os.path.exists(path):
        return

    values = {}
    try:
        with open(path, encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    if k.strip() in LEGACY_KEYS:
                        values[k.strip()] = v.strip()
    except OSError:
        return

    style = copy.deepcopy(BUILTIN_STYLES[0])
    changed = False
    for key, value in values.items():
        section, kind, item = LEGACY_KEYS[key]
        if value and str(style[section][kind][item]).upper() != value.upper():
            style[section][kind][item] = value
            changed = True
    if not changed:
        return            # 기본값 그대로 쓰던 사용자는 '기본' 유형으로 시작

    style["name"] = MIGRATED_NAME if not os.path.exists(_user_path(MIGRATED_NAME)) else unique_name(MIGRATED_NAME)
    try:
        s = _normalize(style)
        with open(_user_path(s["name"]), "w", encoding="utf-8") as fp:
            json.dump(s, fp, ensure_ascii=False, indent=2)
        with open(_active_path(), "w", encoding="utf-8") as fp:
            fp.write(s["name"])
        print(f"ℹ️ 예전 글꼴·색 설정을 '{s['name']}' 서식 유형으로 옮겼습니다.")
    except OSError as e:
        print(f"⚠️ 예전 설정을 서식 유형으로 옮기지 못했습니다: {e}")

def level_color(lv):
    """문단 수준(levels[...]) 의 글자색. '적용 안 함'(color_on False)이면 None —
    Ctrl+0 때 글자색은 건드리지 않고 문단에 이미 있는 색을 그대로 둔다."""
    return lv.get("color") if lv.get("color_on", True) else None