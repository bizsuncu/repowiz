"""
tableBorderToggle.py — 표에서 셀 블록을 선택한 상태로
"모디파이어 + 숫자패드 4/6/8/2/5" 를 누르면 그 방향의 테두리(또는 안쪽 선)를
지정한 선 스타일로 '설정'한다. (이전처럼 켜짐/꺼짐을 토글하는 게 아니라,
누를 때마다 항상 그 스타일로 덮어쓴다.)

    숫자패드 방향:
        4(←) 왼쪽 테두리        6(→) 오른쪽 테두리
        8(↑) 위쪽 테두리        2(↓) 아래쪽 테두리
        5(●) 안쪽 가로·세로선

    모디파이어 → 선 스타일 (config.py 의 LINE_STYLES 에서 정의):
        1  → 실선 0.12mm (얇게)
        2  → 실선 0.4mm  (굵게)
        3  → 이중선 0.5mm
        4  → 점선 0.12mm
        `  → 없음(투명)

    from tableBorderToggle import set_border, set_inner_border, register_hotkeys

    set_border(hwp, "Left", "Solid", "0.12mm")
    set_inner_border(hwp, "DoubleSlim", "0.5mm")

    # keyboard 라이브러리로 25개 조합(모디파이어 5 × 방향 5)을 한 번에 걸고 싶을 때
    register_hotkeys(lambda: hwp)     # 프로그램 시작 시 한 번 호출

확인 필요 (실제 한글에서 테스트 전이라 짚어드립니다):
    - '점선'에 어떤 HwpLineType 이름을 써야 하는지가 애매하다. 한글 내부
      선 종류 열거값은 이름과 실제 렌더링이 어긋난다는 보고가 있다
      (예: 내부 이름 "Dot" 이 실제로는 긴 점선/파선처럼 보이고, "Dash" 가
      오히려 촘촘한 점선처럼 보인다는 사례가 있음). 일단 이름 그대로
      "Dot" 을 썼는데, 실제로 눌러봐서 원하는 점선 모양이 아니면
      config.py 의 LINE_STYLES["4"] 를 "Dot" → "Dash" 로 바꾸면 된다.
    - '이중선'(DoubleSlim, 0.5mm)은 이 프로젝트의 tableStyle2.py/3.py 에서
      이미 쓰고 있는 조합을 그대로 가져왔다.
    - '블록이 선택된 상태'인지는 hwp.SelectionMode 가 3(단일 셀 블록) 또는
      19(여러 셀 블록)일 때로 판단한다. 이전 대화에서 실측으로 확인됨.
"""

import keyboard

from _00_common.config import LINE_STYLES

_SIDE_MAP = {
    "4": "Left",
    "6": "Right",
    "8": "Top",
    "2": "Bottom",
}
ALL_KEYS = list(_SIDE_MAP.keys()) + ["5"]


def _has_cell_block(hwp):
    """표 셀 '블록'이 실제로 선택된 상태인지 확인한다.
    실측: 커서만 있을 때(블록 없음) 0, 단일 셀 블록 3, 여러 셀 블록 19."""
    return bool(hwp.CellShape) and hwp.SelectionMode in (3, 19)


def set_border(hwp, which, line_type, width=None):
    """선택된 셀 블록의 한쪽(Top/Bottom/Left/Right) 테두리를 지정한
    선 종류/굵기로 설정한다 (토글이 아니라 항상 이 값으로 덮어씀).
    블록이 선택돼 있지 않으면 아무 것도 안 하고 False. 성공하면 True."""
    if not _has_cell_block(hwp):
        print("❌ 표 셀 블록을 선택한 상태에서 눌러주세요.")
        return False

    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorder", pset.HSet)
    setattr(pset, f"BorderType{which}", hwp.HwpLineType(line_type))
    if line_type != "None" and width:
        setattr(pset, f"BorderWidth{which}", hwp.HwpLineWidth(width))

    ok = hwp.HAction.Execute("CellBorder", pset.HSet)
    extra = f" ({width})" if (line_type != "None" and width) else ""
    print(f"{'✅' if ok else '❌'} {which} 테두리 → {line_type}{extra}")
    return ok


def set_inner_border(hwp, line_type, width=None):
    """선택된 셀 블록의 안쪽 가로·세로선을 지정한 선 종류/굵기로
    설정한다. 블록이 선택돼 있지 않으면 아무 것도 안 하고 False.
    성공하면 True."""
    if not _has_cell_block(hwp):
        print("❌ 표 셀 블록을 선택한 상태에서 눌러주세요.")
        return False

    pset = hwp.HParameterSet.HCellBorderFill
    hwp.HAction.GetDefault("CellBorderFill", pset.HSet)
    pset.TypeHorz = hwp.HwpLineType(line_type)
    pset.TypeVert = hwp.HwpLineType(line_type)
    if line_type != "None" and width:
        pset.WidthHorz = hwp.HwpLineWidth(width)
        pset.WidthVert = hwp.HwpLineWidth(width)

    ok = hwp.HAction.Execute("CellBorderFill", pset.HSet)
    extra = f" ({width})" if (line_type != "None" and width) else ""
    print(f"{'✅' if ok else '❌'} 안쪽 선 → {line_type}{extra}")
    return ok


def apply_style(hwp, mod, key):
    """모디파이어(1/2/3/4/`)와 방향키(4/6/8/2/5) 조합으로 스타일을 적용한다."""
    line_type, width = LINE_STYLES[mod]
    if key == "5":
        return set_inner_border(hwp, line_type, width)
    return set_border(hwp, _SIDE_MAP[key], line_type, width)


def _handle(get_hwp, mod, key):
    hwp = get_hwp()
    if hwp is None:
        return
    apply_style(hwp, mod, key)


def register_hotkeys(get_hwp):
    """모디파이어(1/2/3/4/`) × 숫자패드(4/6/8/2/5) 조합 25개를 전역으로 건다.
    get_hwp : 호출 시점의 살아있는 hwp 객체를 반환하는 함수 (예: lambda: hwp).
    프로그램 시작 시 한 번만 호출하면 된다."""
    for mod in LINE_STYLES:
        for key in ALL_KEYS:
            keyboard.add_hotkey(f"{mod} + num {key}",
                                 lambda m=mod, k=key: _handle(get_hwp, m, k))