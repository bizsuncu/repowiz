#
# pushLineDown.py
#
# Ctrl+Alt+아래화살표 처리의 1단계.
#
# pullLineUp.py의 반대 방향:
#   pullLineUp.py  → 커서 줄을 "이전 페이지"로 당긴다 (뒤로)
#   pushLineDown.py → 커서 줄을 "현재(커서가 있는) 페이지" 안에서
#                      맨 아래로 밀어낸다 (앞으로)
#
# 이 파일은 그 중 1단계: 커서부터 "커서가 있는 페이지의 맨 처음"까지의
# 문단들을 pullLineUp.py와 같은 방식(표 인식 포함)으로,
# 줄간격 140% / 문단 위 8pt로 고정 적용한다.
# 단, 그 범위의 맨 첫 문단(=페이지 맨 처음 문단)은 문단 위 간격을 0으로 한다.
#
# 2단계(줄간격을 140→160까지 2씩 늘려가며 커서 줄을 페이지 맨 아래로
# 밀어내는 것)는 pushLineAdjust.py 가 담당한다.
#
# 사용 예 (Ctrl+Alt+아래 처리기에서):
#
#     import pushLineDown
#     import pushLineAdjust
#
#     pushLineDown.push_line_down(hwp)
#     pushLineAdjust.adjust_line_to_bottom(hwp)

LINE_SPACING = 140
LINE_SPACING_TYPE = 0

# 일반 문단의 문단 위 간격
PREV_SPACING_PT = 8

# 한글에서 PrevSpacing 적용값이 실제의 절반으로 들어가는 환경
PREV_SPACING_FACTOR = 2

# 2행 이상인 표
TABLE_MIN_ROWS = 2

MAX_SELECT_PARAS = 500
DEBUG = False

# ============================================================
# 기본 유틸리티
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
    """현재 커서가 있는 페이지 번호"""

    try:
        return int(hwp.current_page)

    except Exception as e:

        print(
            f"❌ 현재 페이지 번호 확인 실패: {e}"
        )

        return None


# ============================================================
# 표 컨트롤 정보 수집 (pullLineUp.py와 동일한 방식)
# ============================================================

def _get_table_anchor_info(
    hwp,
    target_list,
    start_para,
    end_para
):
    """
    본문에 존재하는 표 컨트롤 중, 이번에 서식을 적용할 대상 범위
    (target_list 안의 start_para ~ end_para) 안에 앵커가 있는
    표만 조사한다.

    반환:
        {
            (list_no, para_no): {"row_count": ..., "pos": ..., "ctrl": ...},
            ...
        }

    중요:
        - 표 안의 셀 문단을 조사하는 것이 아니다.
          표 컨트롤 자체의 앵커 위치를 조사한다.
        - 컨트롤 목록 자체는 hwp.HeadCtrl로 문서 전체를 훑지만,
          앵커 위치만 가볍게 확인하고 대상 범위 밖(다른 페이지 등)이면
          즉시 건너뛴다. 커서를 이동시키는 무거운 작업
          (_get_table_row_count_from_ctrl)은 대상 범위 안의 표에만
          호출한다. (범위 필터가 없으면 문서 전체의 표를 찾아다니며
          커서를 이동시키게 되어, 대상 페이지가 아닌 곳까지
          건드리는 것처럼 보인다 — pullLineUp.py에서 발견된 것과
          같은 문제라 여기도 동일하게 고쳤다.)
    """

    table_info = {}

    try:

        ctrl = hwp.HeadCtrl

        while ctrl:

            try:
                user_desc = str(ctrl.UserDesc)
            except Exception:
                user_desc = ""

            if user_desc == "표":

                try:

                    anchor = ctrl.GetAnchorPos(0)

                    if anchor is not None:

                        list_no = int(anchor.Item("List"))
                        para_no = int(anchor.Item("Para"))
                        pos = int(anchor.Item("Pos"))

                        # ----------------------------------------
                        # 대상 범위 밖이면 커서를 움직이지 않고 건너뛴다
                        # ----------------------------------------

                        if (
                            list_no != target_list
                            or para_no < start_para
                            or para_no > end_para
                        ):

                            ctrl = ctrl.Next
                            continue

                        row_count = _get_table_row_count_from_ctrl(
                            hwp,
                            ctrl
                        )

                        table_info[(list_no, para_no)] = {
                            "row_count": row_count,
                            "pos": pos,
                            "ctrl": ctrl
                        }

                        print(
                            f"📊 표 발견(대상 범위 내): "
                            f"list={list_no}, "
                            f"para={para_no}, "
                            f"pos={pos}, "
                            f"행={row_count}"
                        )

                except Exception as e:

                    print(
                        f"⚠️ 표 컨트롤 정보 확인 실패: {e}"
                    )

            try:
                ctrl = ctrl.Next
            except Exception:
                break

    except Exception as e:

        print(
            f"❌ 표 컨트롤 순회 실패: {e}"
        )

    return table_info


def _get_table_row_count_from_ctrl(hwp, ctrl):
    """특정 표 컨트롤의 행 수를 확인한다 (pullLineUp.py와 동일)."""

    original_pos = None

    try:
        original_pos = hwp.get_pos()
    except Exception:
        pass

    try:

        anchor = ctrl.GetAnchorPos(0)

        if anchor is None:
            return None

        list_no = int(anchor.Item("List"))
        para_no = int(anchor.Item("Para"))
        pos = int(anchor.Item("Pos"))

        hwp.set_pos(list_no, para_no, pos)

        try:
            hwp.Run("TableSelCell")
        except Exception:
            pass

        try:
            if not hwp.is_cell():
                hwp.Run("MoveRight")
        except Exception:
            pass

        try:
            if hwp.is_cell():
                row_count = hwp.get_row_num()
                if row_count is not None:
                    return int(row_count)
        except Exception:
            pass

        return None

    except Exception as e:

        print(
            f"⚠️ 표 행 수 확인 실패: {e}"
        )

        return None

    finally:

        if original_pos is not None:
            try:
                hwp.set_pos(
                    original_pos[0],
                    original_pos[1],
                    original_pos[2]
                )
            except Exception:
                pass

        _cancel_selection(hwp)


# ============================================================
# 문단 테두리로 만든 번호박스 제목 알아보기
# ============================================================

def _is_border_title(para_shape):
    """GetDefault 로 읽어 온 문단 모양에 위·아래 문단 테두리 선이 있으면 True.
    (문단 서식 유형 'AI친화 문서용' 등에서 numberBoxBorder.py 가 만든
     ㅁ_ · = · ㅁ= 번호박스 제목 — 이 문단은 문단 위 간격을 항상 0pt 로 둔다)
    읽지 못하면 False(예전과 똑같이 처리)."""
    try:
        bf = para_shape.BorderFill
        return bool(int(bf.BorderTypeTop) or int(bf.BorderTypeBottom))
    except Exception:
        return False


# ============================================================
# 문단 위 간격 설정
# ============================================================

def _set_paragraph_spacing(
    hwp,
    list_no,
    para_no,
    line_spacing,
    prev_spacing_pt
):
    """본문에 있는 특정 문단의 문단 모양(줄간격/문단 위)을 변경한다."""

    try:

        hwp.set_pos(list_no, para_no, 0)

        para_shape = hwp.HParameterSet.HParaShape

        hwp.HAction.GetDefault(
            "ParagraphShape",
            para_shape.HSet
        )

        para_shape.LineSpacingType = LINE_SPACING_TYPE
        para_shape.LineSpacing = line_spacing

        # 문단 테두리 번호박스 제목은 문단 위 0pt
        if prev_spacing_pt != 0 and _is_border_title(para_shape):
            print("   🔲 문단 테두리 번호박스 제목 → 문단 위 = 0pt")
            prev_spacing_pt = 0

        if prev_spacing_pt == 0:
            para_shape.PrevSpacing = 0
        else:
            para_shape.PrevSpacing = hwp.PointToHwpUnit(
                prev_spacing_pt * PREV_SPACING_FACTOR
            )

        hwp.HAction.Execute(
            "ParagraphShape",
            para_shape.HSet
        )

        return True

    except Exception as e:

        print(
            f"   ❌ 문단 서식 설정 실패 "
            f"(para={para_no}): {e}"
        )

        return False


# ============================================================
# 일반 문단 / 표 문단 서식 적용
# ============================================================

def _apply_paragraph_format(
    hwp,
    list_no,
    para_no,
    table_info,
    is_first=False
):
    """
    본문 문단 하나의 서식을 적용한다.

    일반 문단 / 1행 표:
        줄간격 140%
        문단 위 8pt

    2행 이상 표:
        줄간격 140%
        문단 위 0pt

    대상 블록(페이지 맨 처음 ~ 커서)의 첫 번째 문단(is_first=True):
        위 규칙과 무관하게 항상 문단 위 = 0pt
    """

    key = (list_no, para_no)

    if is_first:

        print(
            "   🥇 페이지 맨 처음 문단 "
            "→ 문단 위 = 0pt"
        )

        return _set_paragraph_spacing(
            hwp, list_no, para_no, LINE_SPACING, 0
        )

    if key in table_info:

        info = table_info[key]
        row_count = info["row_count"]

        if row_count is not None and row_count >= TABLE_MIN_ROWS:

            print(
                f"   📊 2행 이상 표 (행={row_count}) "
                "→ 문단 위 = 0pt"
            )

            return _set_paragraph_spacing(
                hwp, list_no, para_no, LINE_SPACING, 0
            )

        print(
            f"   📊 1행 표 (행={row_count}) "
            f"→ 문단 위 = {PREV_SPACING_PT}pt"
        )

        return _set_paragraph_spacing(
            hwp, list_no, para_no, LINE_SPACING, PREV_SPACING_PT
        )

    if DEBUG: print("   📝 일반 본문 문단")

    return _set_paragraph_spacing(
        hwp, list_no, para_no, LINE_SPACING, PREV_SPACING_PT
    )


# ============================================================
# 메인 기능 (1단계)
# ============================================================

def push_line_down(hwp):
    """
    커서가 있는 페이지 안에서, 커서 줄을 맨 아래로 밀어내기 위한 1단계.

    1. 커서가 있는 페이지의 맨 처음 위치를 구한다.
    2. 페이지 맨 처음 문단부터 커서가 있는 문단까지,
       각 문단에 줄간격 140% / 문단 위 8pt 를 적용한다.
       (2행 이상 표가 들어 있는 본문 문단은 문단 위 0pt)
    3. 다만 그 범위의 첫 문단(페이지 맨 처음 문단)은
       위 규칙과 무관하게 항상 문단 위 0pt로 만든다.
    4. 원래 커서 위치를 복원한다.

    이 함수가 끝난 뒤, 커서 줄을 페이지 맨 아래까지 마저 밀어내려면
    pushLineAdjust.adjust_line_to_bottom(hwp) 를 이어서 호출한다.
    """

    if hwp is None:
        print("❌ HWP 객체가 없습니다.")
        return False

    # ========================================================
    # 현재 위치 / 페이지
    # ========================================================

    try:
        cursor_pos = hwp.get_pos()
    except Exception as e:
        print(f"❌ 현재 위치를 가져올 수 없습니다: {e}")
        return False

    cursor_list = cursor_pos[0]
    cursor_para = cursor_pos[1]
    cursor_char = cursor_pos[2]

    print(
        f"📍 현재 위치: "
        f"list={cursor_list}, para={cursor_para}, char={cursor_char}"
    )

    current_page = _get_current_page(hwp)

    if current_page is None:
        return False

    print(f"📄 현재 페이지: {current_page}")

    # ========================================================
    # 현재 페이지의 맨 처음 위치
    # ========================================================

    try:
        hwp.goto_page(current_page)
    except Exception as e:
        print(f"❌ 현재 페이지 맨 처음으로 이동 실패: {e}")
        _restore_cursor(hwp, cursor_pos)
        return False

    try:
        start_pos = hwp.get_pos()
    except Exception as e:
        print(f"❌ 페이지 맨 처음 위치 확인 실패: {e}")
        _restore_cursor(hwp, cursor_pos)
        return False

    start_list = start_pos[0]
    start_para = start_pos[1]
    start_char = start_pos[2]

    print(
        f"📍 페이지 맨 처음 위치: "
        f"list={start_list}, para={start_para}, char={start_char}"
    )

    if start_list != cursor_list:
        print(
            f"⚠️ 시작 list({start_list})와 "
            f"현재 list({cursor_list})가 다릅니다."
        )
        _restore_cursor(hwp, cursor_pos)
        return False

    # ========================================================
    # 문단 범위
    # ========================================================

    steps = cursor_para - start_para

    if steps < 0:
        print("⚠️ 문단 위치가 올바르지 않습니다.")
        _restore_cursor(hwp, cursor_pos)
        return False

    if steps > MAX_SELECT_PARAS:
        print(f"⚠️ 선택 문단 수가 너무 많습니다: {steps}")
        _restore_cursor(hwp, cursor_pos)
        return False

    total_paras = steps + 1

    print(
        f"📝 처리 범위: {total_paras}개 문단 "
        f"(para {start_para} ~ {cursor_para})"
    )

    # ========================================================
    # 대상 범위(start_para ~ cursor_para) 안의 표 컨트롤만 조사
    # ========================================================

    print()
    print("🔎 대상 범위 안의 표 컨트롤 조사 중...")

    table_info = _get_table_anchor_info(
        hwp,
        start_list,
        start_para,
        cursor_para
    )

    print(f"🔎 확인된 표 컨트롤: {len(table_info)}개")

    # ========================================================
    # 각 본문 문단 처리
    # ========================================================

    success_count = 0
    fail_count = 0

    try:

        for index in range(total_paras):

            para_no = start_para + index

            print()
            print(f"[{index + 1}/{total_paras}] para={para_no}")

            if _apply_paragraph_format(
                hwp,
                start_list,
                para_no,
                table_info,
                is_first=(index == 0)
            ):
                success_count += 1
            else:
                fail_count += 1

    except Exception as e:

        print(f"❌ 문단 처리 중 오류: {e}")

    finally:

        _restore_cursor(hwp, cursor_pos)

    print()
    print("=" * 60)
    print("🎉 페이지 맨 처음 → 커서 구간 1단계(140%/8pt) 적용 완료")
    print(f"   성공: {success_count}개")
    print(f"   실패: {fail_count}개")
    print("=" * 60)

    # 2단계(pushLineAdjust)가 같은 기준(원래 페이지·페이지 시작)을
    # 쓰도록 넘겨준다. 140% 적용으로 커서 줄이 앞 페이지로 올라가도
    # 2단계가 엉뚱한 페이지를 기준으로 잡지 않게 하기 위함이다.
    # (예전처럼 성공 여부만 필요하면 bool(결과)로 쓰면 된다)
    if fail_count:
        return None

    return {
        "page": current_page,
        "list": start_list,
        "para": start_para,
    }
