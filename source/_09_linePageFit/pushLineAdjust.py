# pushLineAdjust.py
#
# Ctrl+Alt+아래화살표 처리의 2단계.
#
# pushLineDown.py가 실행되어 "페이지 맨 처음 ~ 커서" 구간이
# 줄간격 140% / 문단 위 8pt(맨 첫 문단은 0pt)로 맞춰진 다음,
# 이번에는 그 구간의 줄간격을 140%부터 160%까지 2%씩 늘려가면서
# 커서가 있는 줄을 "커서가 있는 페이지"의 맨 아래로 밀어낸다.
#
# pullLineAdjust.py와 반대 방향:
#   pullLineAdjust.py → 줄간격을 줄여서(160→140) 커서 줄을 이전 페이지로 당김
#   pushLineAdjust.py → 줄간격을 늘려서(140→160) 커서 줄을 다음 페이지 쪽,
#                        즉 현재 페이지 맨 아래로 밀어냄
#
# 판정 방법:
#   pullLineAdjust.py는 "커서의 페이지 번호가 줄었는가"로 성공을 판정했다.
#   여기서는 반대로, 줄간격을 늘리다가 "커서의 페이지 번호가 늘어나면"
#   그건 한 칸 너무 민 것(다음 페이지로 넘어가버림)이므로,
#   바로 그 직전 줄간격(아직 페이지가 넘어가지 않은 마지막 값)으로 되돌린다.
#   그 상태가 "커서 줄이 현재 페이지 맨 아래에 있는" 상태로 간주한다.
#
#   ⚠️ 참고: pyhwpx/한글 COM API에 "이 줄이 페이지의 마지막 줄인가"를
#   직접 물어보는 확실한 기능을 찾지 못해서, 페이지 번호 변화만으로
#   경계를 판정한다. 문서 레이아웃에 따라 완벽히 "맨 마지막 줄"이
#   아니라 "그 근처"에서 멈출 수 있다.
#
# 문단 위 간격(PrevSpacing)은 pushLineDown.py가 이미 맞춰 놓았으므로
# 여기서는 건드리지 않고 줄간격만 다시 적용한다 (pullLineAdjust.py와 동일한 방식).
#
# 사용 예 (Ctrl+Alt+아래 처리기에서):
#
#     import pushLineDown
#     import pushLineAdjust
#
#     pushLineDown.push_line_down(hwp)
#     pushLineAdjust.adjust_line_to_bottom(hwp)

# ============================================================
# 설정
# ============================================================

# 줄 간격을 늘리는 시작값 (pushLineDown.py가 적용해 놓은 값과 같아야 한다)
START_LINE_SPACING = 130

# 줄 간격을 2씩 증가
LINE_SPACING_STEP = 2

# 최대 줄 간격
MAX_LINE_SPACING = 180

# 너무 많은 문단이 선택되는 것을 방지
MAX_SELECT_PARAS = 500

DEBUG = False
# ============================================================
# 기본 함수
# ============================================================

def _restore_cursor(hwp, pos):
    """원래 커서 위치로 복원"""
    try:
        hwp.set_pos(pos[0], pos[1], pos[2])
    except Exception:
        pass


def _cancel_selection(hwp):
    """선택 상태 해제"""

    try:
        hwp.Run("Cancel")
        return
    except Exception:
        pass

    try:
        hwp.Run("CancelSel")
    except Exception:
        pass


def _get_current_page(hwp):
    """현재 커서가 위치한 페이지 번호"""

    try:
        return int(hwp.current_page)
    except Exception as e:
        print(f"❌ 현재 페이지 번호 확인 실패: {e}")
        return None


# ============================================================
# 문단 서식 (줄간격만 변경, 문단 위는 건드리지 않음)
# ============================================================

def _apply_paragraph_shape(hwp, line_spacing):
    """
    현재 선택된 블록에 줄 간격만 적용한다.
    문단 위 간격은 건드리지 않는다(기본값을 가져온 뒤 그대로 다시 적용).
    """

    para_shape = hwp.HParameterSet.HParaShape

    hwp.HAction.GetDefault(
        "ParagraphShape",
        para_shape.HSet
    )

    para_shape.LineSpacingType = 0
    para_shape.LineSpacing = line_spacing

    hwp.HAction.Execute(
        "ParagraphShape",
        para_shape.HSet
    )


def _apply_block_format(
    hwp,
    list_no,
    start_para,
    end_para,
    line_spacing
):
    """
    문단 하나하나를 따로 선택하지 않고,
    시작 문단(start_para) 처음부터 끝 문단(end_para) 끝까지를
    한 번에 블록으로 선택한 뒤, 그 블록 전체에 줄 간격을 한 번에 적용한다.
    """

    total = end_para - start_para + 1

    if total <= 0:
        return False

    if total > MAX_SELECT_PARAS:
        print(f"⚠️ 처리할 문단 수가 너무 많습니다: {total}")
        return False
    if DEBUG:
        print(
            f"   🔧 서식 적용: 줄간격={line_spacing}% "
            f"(para {start_para} ~ {end_para} 전체 블록 선택)"
        )

    try:

        hwp.set_pos(list_no, start_para, 0)
        hwp.Run("Select")

        hwp.set_pos(list_no, end_para, 0)
        hwp.Run("MoveSelParaEnd")

        _apply_paragraph_shape(hwp, line_spacing)

        return True

    except Exception as e:

        print(f"   ❌ 블록 서식 적용 실패: {e}")
        return False

    finally:

        _cancel_selection(hwp)


# ============================================================
# 커서가 다음 페이지로 넘어갔는지 확인 (너무 많이 민 경우)
# ============================================================

def _check_pushed_too_far(hwp, original_page, cursor_pos):
    """
    현재 커서를 원래 위치로 복원한 후 현재 페이지를 확인한다.

    현재 페이지가 original_page보다 크면
    커서 줄이 다음 페이지로 넘어가 버린 것(너무 많이 민 것)으로 판단한다.
    """

    _restore_cursor(hwp, cursor_pos)

    current_page = _get_current_page(hwp)

    if current_page is None:
        return False
    if DEBUG:
        print(
            f"   📄 현재 커서 페이지: {current_page} "
            f"(원래 페이지={original_page})"
        )

    if current_page > original_page:
        print(
            "   ⚠️ 너무 많이 밀었습니다. "
            "커서 줄이 다음 페이지로 넘어갔습니다."
        )
        return True

    return False


# ============================================================
# 현재 페이지의 맨 처음 위치
# ============================================================

def _get_page_start(hwp, page_no):
    """현재 페이지(page_no)의 시작 위치를 가져온다."""

    try:

        hwp.goto_page(page_no)

        pos = hwp.get_pos()

        print(
            f"   📍 페이지 맨 처음: "
            f"list={pos[0]}, para={pos[1]}, char={pos[2]}"
        )

        return pos

    except Exception as e:

        print(f"❌ 페이지 맨 처음 위치 확인 실패: {e}")
        return None


# ============================================================
# 메인 기능 (2단계)
# ============================================================

def adjust_line_to_bottom(hwp, base=None):
    """
    커서가 있는 줄을 커서가 있는 페이지의 맨 아래로 밀어낸다.

    base: pushLineDown.push_line_down() 이 돌려준 기준
          {"page": 원래 페이지, "list": .., "para": 페이지 시작 문단}
          있으면 페이지·시작 위치를 다시 계산하지 않고 그대로 쓴다.

    줄 간격을
    140 → 142 → 144 → ... → 160
    순서로 늘리며, 문단 위 간격은 건드리지 않는다
    (pushLineDown.py가 이미 맞춰 놓은 값을 그대로 유지).

    각 단계마다 커서가 다음 페이지로 넘어갔는지 확인해서,
    넘어가는 순간 바로 그 직전(아직 안 넘어간 마지막) 줄간격으로 되돌린다.
    """

    if hwp is None:
        print("❌ HWP 객체가 없습니다.")
        return False

    # ========================================================
    # 현재 위치 저장
    # ========================================================

    try:
        cursor_pos = hwp.get_pos()
    except Exception as e:
        print(f"❌ 현재 위치 확인 실패: {e}")
        return False

    cursor_list = cursor_pos[0]
    cursor_para = cursor_pos[1]
    cursor_char = cursor_pos[2]

    original_page = _get_current_page(hwp)

    if original_page is None:
        return False

    # 1단계가 넘겨준 기준이 있으면 그 페이지를 원래 페이지로 쓴다
    if base:
        original_page = base["page"]

    print()
    print("=" * 60)
    print("📌 페이지 맨 아래로 밀어내기 자동 조정 시작")
    print("=" * 60)

    print(
        f"📍 현재 위치: "
        f"list={cursor_list}, para={cursor_para}, char={cursor_char}"
    )
    print(f"📄 현재 페이지: {original_page}")

    # ========================================================
    # 현재 페이지의 맨 처음 위치
    # ========================================================

    if base:
        start_pos = (base["list"], base["para"], 0)
        print(
            f"   📍 페이지 맨 처음(1단계 기준): "
            f"list={start_pos[0]}, para={start_pos[1]}"
        )
    else:
        start_pos = _get_page_start(hwp, original_page)

    if start_pos is None:
        _restore_cursor(hwp, cursor_pos)
        return False

    start_list = start_pos[0]
    start_para = start_pos[1]

    if start_list != cursor_list:
        print(
            f"⚠️ 시작 list({start_list})와 "
            f"현재 list({cursor_list})가 다릅니다."
        )
        _restore_cursor(hwp, cursor_pos)
        return False

    # ========================================================
    # 문단 수
    # ========================================================

    total_paras = cursor_para - start_para + 1

    if total_paras <= 0:
        print("❌ 처리할 문단 범위가 올바르지 않습니다.")
        _restore_cursor(hwp, cursor_pos)
        return False

    if total_paras > MAX_SELECT_PARAS:
        print(f"❌ 처리할 문단 수가 너무 많습니다: {total_paras}")
        _restore_cursor(hwp, cursor_pos)
        return False

    print(
        f"📝 조정 대상: {total_paras}개 문단 "
        f"(para {start_para} ~ {cursor_para})"
    )

    # ========================================================
    # 줄 간격
    # 140 → 142 → ... → 160
    # ========================================================

    line_spacing = START_LINE_SPACING
    last_good_spacing = None

    while line_spacing <= MAX_LINE_SPACING:

        if DEBUG:
            print()
            print(f"🔼 줄 간격 {line_spacing}% 적용")

        _apply_block_format(
            hwp,
            start_list,
            start_para,
            cursor_para,
            line_spacing
        )

        if _check_pushed_too_far(hwp, original_page, cursor_pos):

            # 너무 많이 밀었으므로, 아직 페이지가 안 넘어갔던
            # 마지막 줄간격으로 되돌린다.
            if last_good_spacing is not None:

                print()
                print(
                    f"↩️ 줄 간격 {last_good_spacing}%로 되돌립니다 "
                    f"(그 값이 페이지 맨 아래에 해당)"
                )

                _apply_block_format(
                    hwp,
                    start_list,
                    start_para,
                    cursor_para,
                    last_good_spacing
                )

                _restore_cursor(hwp, cursor_pos)

                print()
                print(
                    f"🎉 줄 간격 {last_good_spacing}%에서 "
                    f"커서 줄이 페이지 맨 아래로 이동(추정) 완료"
                )

                return True

            # 시작 줄간격(START_LINE_SPACING)에서부터 이미
            # 다음 페이지로 넘어가 있었다는 뜻 — 되돌릴 곳이 없다.
            print()
            print(
                f"⚠️ 시작 줄간격({START_LINE_SPACING}%)에서도 "
                "이미 다음 페이지로 넘어가 있습니다."
            )

            _apply_block_format(
                hwp,
                start_list,
                start_para,
                cursor_para,
                START_LINE_SPACING
            )

            _restore_cursor(hwp, cursor_pos)

            return False

        last_good_spacing = line_spacing
        line_spacing += LINE_SPACING_STEP

    # ========================================================
    # 최대 줄간격까지 늘렸지만 페이지가 넘어가지 않은 경우
    # (더 이상 밀 수 없음 — 현재 상태가 최선)
    # ========================================================

    _restore_cursor(hwp, cursor_pos)

    final_page = _get_current_page(hwp)

    print()
    print("=" * 60)
    print(f"ℹ️ 최대 줄간격({MAX_LINE_SPACING}%)까지 늘렸지만")
    print("   커서 줄이 다음 페이지로 넘어가지 않았습니다.")
    print(f"   최종 줄간격: {MAX_LINE_SPACING}%")
    print(f"   최종 커서 페이지: {final_page}")
    print("=" * 60)

    return True
