# pullLineAdjust.py

"""
pullLineUp.py가 실행된 후,
현재 커서가 있는 줄을 이전 페이지로 당기기 위해
줄 간격만 단계적으로 줄인다. (문단 위 간격은 건드리지 않음)

문단을 하나씩 따로 선택해서 적용하지 않고,
이전 페이지 시작 위치부터 현재 커서 위치까지를
한 번에 블록으로 선택한 뒤 그 블록 전체에 줄 간격을 적용한다.

처리 순서

1. 줄 간격
   160 → 155 → 150 → 145 → 140

2. 각 단계마다 현재 커서의 페이지를 확인한다.

3. 현재 커서 줄이 이전 페이지로 이동하면 즉시 종료한다.
"""

# ============================================================
# 설정
# ============================================================

# 줄 간격을 줄이는 시작값
START_LINE_SPACING = 180

# 줄 간격을 5씩 감소
LINE_SPACING_STEP = 2

# 최소 줄 간격
MIN_LINE_SPACING = 130

# 너무 많은 문단이 선택되는 것을 방지
MAX_SELECT_PARAS = 500

DEBUG = False

# ============================================================
# 기본 함수
# ============================================================

def _restore_cursor(hwp, pos):
    """원래 커서 위치로 복원"""
    try:
        hwp.set_pos(
            pos[0],
            pos[1],
            pos[2]
        )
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
        print(
            f"❌ 현재 페이지 번호 확인 실패: {e}"
        )
        return None


# ============================================================
# 문단 서식
# ============================================================

def _apply_paragraph_shape(
    hwp,
    line_spacing
):
    """
    현재 선택된 문단에 줄 간격만 적용한다.
    문단 위 간격은 건드리지 않는다(기본값을 가져온 뒤 그대로 다시 적용).
    """

    para_shape = hwp.HParameterSet.HParaShape

    # 기본값(현재 값) 가져오기
    hwp.HAction.GetDefault(
        "ParagraphShape",
        para_shape.HSet
    )

    # --------------------------------------------------------
    # 줄 간격만 변경
    # --------------------------------------------------------

    para_shape.LineSpacingType = 0
    para_shape.LineSpacing = line_spacing

    # --------------------------------------------------------
    # 적용
    # --------------------------------------------------------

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

        print(
            f"⚠️ 처리할 문단 수가 너무 많습니다: "
            f"{total}"
        )

        return False

    if DEBUG:
        print(
            f"   🔧 서식 적용: "
            f"줄간격={line_spacing}% "
            f"(para {start_para} ~ {end_para} 전체 블록 선택)"
        )

    try:

        # 블록 시작: 시작 문단의 맨 앞
        hwp.set_pos(
            list_no,
            start_para,
            0
        )

        # 선택 시작
        hwp.Run("Select")

        # 블록 끝: 끝 문단의 맨 앞으로 이동한 뒤 그 문단 끝까지 선택 확장
        hwp.set_pos(
            list_no,
            end_para,
            0
        )

        hwp.Run("MoveSelParaEnd")

        # 선택된 블록 전체에 서식 적용
        _apply_paragraph_shape(
            hwp,
            line_spacing
        )

        return True

    except Exception as e:

        print(
            f"   ❌ 블록 서식 적용 실패: {e}"
        )

        return False

    finally:

        _cancel_selection(hwp)


# ============================================================
# 현재 커서가 이전 페이지로 이동했는지 확인
# ============================================================

def _check_previous_page(
    hwp,
    original_page,
    cursor_pos
):
    """
    현재 커서를 원래 위치로 복원한 후
    현재 페이지를 확인한다.

    현재 페이지가 original_page보다 작으면
    현재 커서 줄이 이전 페이지로 이동한 것으로 판단한다.
    """

    _restore_cursor(
        hwp,
        cursor_pos
    )

    current_page = _get_current_page(hwp)

    if current_page is None:
        return False

    if DEBUG:
        print(
            f"   📄 현재 커서 페이지: "
            f"{current_page} "
            f"(원래 페이지={original_page})"
        )

    if current_page < original_page:

        print(
            "   🎯 성공! "
            "현재 커서 줄이 이전 페이지로 이동했습니다."
        )

        return True

    return False


# ============================================================
# 이전 페이지 시작 위치
# ============================================================

def _get_previous_page_start(
    hwp,
    original_page
):
    """
    이전 페이지의 시작 위치를 가져온다.
    """

    target_page = original_page - 1

    if target_page < 1:
        return None

    try:

        hwp.goto_page(
            target_page
        )

        pos = hwp.get_pos()

        print(
            f"   📍 이전 페이지 시작: "
            f"list={pos[0]}, "
            f"para={pos[1]}, "
            f"char={pos[2]}"
        )

        return pos

    except Exception as e:

        print(
            f"❌ 이전 페이지 시작 위치 확인 실패: {e}"
        )

        return None


# ============================================================
# 메인 기능
# ============================================================

def adjust_line_to_previous_page(hwp, base=None):
    """
    현재 커서가 있는 줄을 이전 페이지로 당긴다.

    base: pullLineUp.pull_line_to_prev_page() 가 돌려준 기준
          {"page": 원래 페이지, "list": .., "para": 이전 페이지 시작 문단}
          있으면 페이지·시작 위치를 다시 계산하지 않고 그대로 쓴다.
          (1단계에서 커서 줄이 이미 올라가 페이지 번호가 바뀌었어도
           블록이 이전의 이전 페이지부터 잡히지 않게)

    줄 간격을
    160 → 155 → 150 → 145 → 140
    순서로 줄이며, 문단 위 간격은 건드리지 않는다.

    각 단계마다 실제 페이지 이동 여부를 확인한다.
    """

    if hwp is None:

        print(
            "❌ HWP 객체가 없습니다."
        )

        return False

    # ========================================================
    # 현재 위치 저장
    # ========================================================

    try:

        cursor_pos = hwp.get_pos()

    except Exception as e:

        print(
            f"❌ 현재 위치 확인 실패: {e}"
        )

        return False

    cursor_list = cursor_pos[0]
    cursor_para = cursor_pos[1]
    cursor_char = cursor_pos[2]

    # ========================================================
    # 현재 페이지
    # ========================================================

    original_page = _get_current_page(hwp)

    if original_page is None:
        return False

    # 1단계가 넘겨준 기준이 있으면 그 페이지를 원래 페이지로 쓴다
    if base:
        original_page = base["page"]

    print()
    print("=" * 60)
    print("📌 이전 페이지 밀어넣기 자동 조정 시작")
    print("=" * 60)

    print(
        f"📍 현재 위치: "
        f"list={cursor_list}, "
        f"para={cursor_para}, "
        f"char={cursor_char}"
    )

    print(
        f"📄 현재 페이지: {original_page}"
    )

    # 이미 첫 페이지라면 처리하지 않는다.
    if original_page <= 1:

        print(
            "ℹ️ 현재 커서가 첫 페이지에 있습니다."
        )

        return False

    # ========================================================
    # 이전 페이지 시작 위치
    # ========================================================

    if base:

        start_pos = (base["list"], base["para"], 0)

        print(
            f"   📍 이전 페이지 시작(1단계 기준): "
            f"list={start_pos[0]}, "
            f"para={start_pos[1]}"
        )

    else:

        start_pos = _get_previous_page_start(
            hwp,
            original_page
        )

    if start_pos is None:

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return False

    start_list = start_pos[0]
    start_para = start_pos[1]

    # 다른 리스트라면 처리하지 않는다.
    if start_list != cursor_list:

        print(
            f"⚠️ 시작 list({start_list})와 "
            f"현재 list({cursor_list})가 다릅니다."
        )

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return False

    # ========================================================
    # 문단 수
    # ========================================================

    total_paras = (
        cursor_para
        - start_para
        + 1
    )

    if total_paras <= 0:

        print(
            "❌ 처리할 문단 범위가 올바르지 않습니다."
        )

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return False

    if total_paras > MAX_SELECT_PARAS:

        print(
            f"❌ 처리할 문단 수가 너무 많습니다: "
            f"{total_paras}"
        )

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return False

    print(
        f"📝 조정 대상: "
        f"{total_paras}개 문단 "
        f"(para {start_para} ~ {cursor_para})"
    )

    # ========================================================
    # 줄 간격
    # 160 → 155 → 150 → 145 → 140
    # ========================================================

    line_spacing = START_LINE_SPACING

    while line_spacing >= MIN_LINE_SPACING:

        if DEBUG:
            print()
            print(
                f"🔽 줄 간격 {line_spacing}% 적용"
            )

        _apply_block_format(
            hwp,
            start_list,
            start_para,
            cursor_para,
            line_spacing
        )

        # 페이지 확인
        if _check_previous_page(
            hwp,
            original_page,
            cursor_pos
        ):

            print()
            print(
                f"🎉 줄 간격 {line_spacing}%에서 "
                f"이전 페이지 이동 성공"
            )

            return True

        # 다음 단계
        line_spacing -= LINE_SPACING_STEP

    # ========================================================
    # 실패
    # ========================================================

    _restore_cursor(
        hwp,
        cursor_pos
    )

    final_page = _get_current_page(
        hwp
    )

    print()
    print("=" * 60)
    print("⚠️ 줄 간격을 모두 줄여봤지만")
    print("   현재 커서 줄을 이전 페이지로 이동하지 못했습니다.")
    print(
        f"   최종 줄간격: {MIN_LINE_SPACING}%"
    )
    print(
        f"   최종 커서 페이지: {final_page}"
    )
    print("=" * 60)

    return False
