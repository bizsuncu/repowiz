"""
lineTighten.py — 커서 앞 어절이 줄 끝에서 쪼개졌을 때, 자간을 줄여 윗줄로 붙인다.
hwp_jagan_fixer.py 의 핵심 로직을 이 프로젝트의 큐 기반 구조에 맞춰 정리.

    from lineTighten import tighten_line_at_cursor
    tighten_line_at_cursor(hwp)
"""

STEP        = 1      # 1회 축소 폭 (%)
MIN_SPACING = -20    # 자간 하한
LINE_IDX    = 5       # KeyIndicator()에서 '줄' 위치 — 환경마다 다를 수 있어 확인 필요
DEBUG       = False


def _line_no(hwp):
    """현재 커서가 있는 줄 번호"""
    return hwp.KeyIndicator()[LINE_IDX]


def _get_spacing(hwp):
    """현재 선택 범위의 자간. 범위 내 값이 섞여 있으면 0으로 통일."""
    d = hwp.get_charshape_as_dict()
    v = d.get("SpacingHangul")
    if DEBUG:
        print(f"   [진단] SpacingHangul = {v}")
    if v is None:
        if DEBUG:
            print("   → 자간 혼재, 0으로 통일 후 시작")
        hwp.set_font(Spacing=0)
        return 0
    return int(v)


def _select_range(hwp, start, end):
    """start~end 구간 선택"""
    hwp.set_pos(*start)
    hwp.Run("Select")
    hwp.set_pos(*end)


def _char_before_pos(hwp, pos):
    """pos 바로 앞 글자"""
    hwp.set_pos(*pos)
    hwp.Run("MoveSelPrevChar")
    ch = hwp.get_selected_text()
    hwp.Run("Cancel")
    hwp.set_pos(*pos)
    return ch


def _line_end_char(hwp, line_start):
    """line_start가 속한 줄의 마지막 글자"""
    hwp.set_pos(*line_start)
    hwp.Run("MoveLineEnd")
    end = hwp.get_pos()
    text = hwp.get_selected_text()
    hwp.Run("Cancel")
    return text[-1] if text else "", end


def tighten_line_at_cursor(hwp):
    """커서 위치를 기준으로, 그 앞 어절이 윗줄로 붙도록 자간을 좁힌다.
    hwp_jagan_fixer.py 의 tighten() 을 그대로 옮긴 버전."""
    cursor = hwp.get_pos()

    if DEBUG:
        print(f"\n[KeyIndicator] {hwp.KeyIndicator()}")

    target_line = _line_no(hwp)
    word_end = cursor

    # ── 윗줄의 시작 좌표 확보 ──
    hwp.Run("MoveLineBegin")
    hwp.Run("MoveUp")
    line_start = hwp.get_pos()

    if _line_no(hwp) != target_line - 1:
        hwp.set_pos(*cursor)
        print("⚠️  윗줄로 이동하지 못했습니다.")
        return False

    if line_start[1] != cursor[1]:
        hwp.set_pos(*cursor)
        print("⚠️  윗줄이 다른 문단입니다. 같은 문단 안에서만 조정할 수 있습니다.")
        return False

    if line_start == word_end:
        hwp.set_pos(*cursor)
        print("ℹ️  조정할 범위가 없습니다.")
        return False

    if DEBUG:
        print(f"   [윗줄 시작] {line_start}")

    target_char = _char_before_pos(hwp, cursor)
    if DEBUG:
        print(f"   [기준 글자] {target_char!r}")

    _select_range(hwp, line_start, word_end)
    original = _get_spacing(hwp)

    if DEBUG:
        print(f"   [범위] {hwp.get_selected_text()!r}  자간={original}")

    spacing = original
    while spacing - STEP >= MIN_SPACING:
        spacing -= STEP

        _select_range(hwp, line_start, word_end)
        hwp.set_font(Spacing=spacing)

        hwp.set_pos(*cursor)
        now = _line_no(hwp)

        end_char, _ = _line_end_char(hwp, line_start)
        if DEBUG:
            print(f"   자간 {spacing}% → 줄 {now} (목표 {target_line - 1}) "
                  f"기준글자={target_char!r} 끝글자={end_char!r}")

        if target_char == end_char:
            hwp.set_pos(*cursor)
            if DEBUG: print(f"✅ 커서 앞 글자를 윗줄로 옮기기 완료 — 자간 {spacing}% 적용")
            return True

        if now < target_line:
            hwp.set_pos(*cursor)
            if DEBUG: print(f"✅ 완료 — 자간 {spacing}% 적용")
            return True

    # 실패 → 원복
    _select_range(hwp, line_start, word_end)
    hwp.set_font(Spacing=original)
    hwp.set_pos(*cursor)
    print(f"⚠️  자간을 {MIN_SPACING}%까지 좁혀도 어절이 윗줄에 들어가지 않습니다. "
          f"원래 자간({original}%)으로 되돌렸습니다.")
    return False