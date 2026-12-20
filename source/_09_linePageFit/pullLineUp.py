#
# pullLineUp.py

LINE_SPACING = 160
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
# 표 컨트롤 정보 수집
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
            (list_no, para_no): row_count,
            ...
        }

    즉,

        (0, 5): 3

    이라면

        본문 list=0,
        para=5

    문단에 3행짜리 표가 들어 있다는 의미이다.

    중요:
        - 표 안의 셀 문단을 조사하는 것이 아니다.
          표 컨트롤 자체의 앵커 위치를 조사한다.
        - hwp.HeadCtrl로 문서 전체를 훑긴 하지만, 앵커 위치가
          대상 범위 밖(다른 페이지 등)인 표는 range 체크만 하고
          건너뛴다 — 범위 밖 표 때문에 커서가 그쪽으로 이동하는
          _get_table_row_count_from_ctrl()는 대상 범위 안의 표에만
          호출한다. (예전 버전은 이 필터가 없어서, 문서에 있는
          모든 표를 찾아다니며 커서를 이동시켰다 — 이전 페이지
          전부를 건드리는 것처럼 보였던 원인이 이것이다.)
    """

    table_info = {}

    try:

        # HeadCtrl부터 모든 컨트롤 순회 (컨트롤 목록 자체는
        # 문서 전체를 링크드리스트로 훑을 수밖에 없지만,
        # 앵커 위치만 가볍게 확인하고 범위 밖이면 즉시 건너뛴다)
        ctrl = hwp.HeadCtrl

        while ctrl:

            try:

                user_desc = str(
                    ctrl.UserDesc
                )

            except Exception:

                user_desc = ""

            # ------------------------------------------------
            # 표 컨트롤인지 확인
            # ------------------------------------------------
            if user_desc == "표":

                try:

                    anchor = ctrl.GetAnchorPos(0)

                    if anchor is not None:

                        list_no = int(
                            anchor.Item("List")
                        )

                        para_no = int(
                            anchor.Item("Para")
                        )

                        pos = int(
                            anchor.Item("Pos")
                        )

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

                        # 표 행 수 확인 (대상 범위 안의 표만
                        # 커서를 이동시켜 확인한다)
                        row_count = _get_table_row_count_from_ctrl(
                            hwp,
                            ctrl
                        )

                        table_info[
                            (list_no, para_no)
                        ] = {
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
    """
    특정 표 컨트롤의 행 수를 확인한다.

    표 컨트롤 자체를 선택/이동하여
    표 내부로 들어간 뒤 get_row_num()을 사용한다.

    표 안의 문단 서식을 변경하는 것이 아니라
    오직 행 수 확인만 한다.
    """

    original_pos = None

    try:

        original_pos = hwp.get_pos()

    except Exception:

        pass

    try:

        # 표 컨트롤의 앵커 위치
        anchor = ctrl.GetAnchorPos(0)

        if anchor is None:
            return None

        list_no = int(
            anchor.Item("List")
        )

        para_no = int(
            anchor.Item("Para")
        )

        pos = int(
            anchor.Item("Pos")
        )

        # 표 앵커 위치로 이동
        hwp.set_pos(
            list_no,
            para_no,
            pos
        )

        # 표 안으로 진입하기 위해
        # 오른쪽 이동을 시도
        try:

            hwp.Run("TableSelCell")

        except Exception:

            pass

        # 현재 위치가 표 안인지 확인
        try:

            if not hwp.is_cell():

                # 앵커 바로 앞에서 한 칸 이동
                hwp.Run("MoveRight")

        except Exception:

            pass

        # 실제 표 안이면 행 수 확인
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

        # 원래 위치 복원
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
    """
    본문에 있는 특정 문단의 문단 모양을 변경한다.

    이 함수는 표 안으로 들어가지 않는다.

    표 자체가 들어 있는 본문 문단이라면
    그 본문 문단의 PrevSpacing을 0으로 설정한다.
    """

    try:

        # 해당 본문 문단으로 이동
        hwp.set_pos(
            list_no,
            para_no,
            0
        )

        # 현재 문단의 ParaShape 사용
        para_shape = hwp.HParameterSet.HParaShape

        hwp.HAction.GetDefault(
            "ParagraphShape",
            para_shape.HSet
        )

        # 줄 간격
        para_shape.LineSpacingType = LINE_SPACING_TYPE
        para_shape.LineSpacing = line_spacing

        # 문단 테두리 번호박스 제목은 문단 위 0pt
        if prev_spacing_pt != 0 and _is_border_title(para_shape):
            print("   🔲 문단 테두리 번호박스 제목 → 문단 위 = 0pt")
            prev_spacing_pt = 0

        # 문단 위 간격
        if prev_spacing_pt == 0:

            para_shape.PrevSpacing = 0

        else:

            para_shape.PrevSpacing = hwp.PointToHwpUnit(
                prev_spacing_pt * PREV_SPACING_FACTOR
            )

        # 적용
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

    일반 문단:
        줄간격 160%
        문단 위 8pt

    1행 표:
        줄간격 160%
        문단 위 8pt

    2행 이상 표:
        줄간격 160%
        문단 위 0pt

    대상 블록(커서 ~ 이전 페이지 시작)의 첫 번째 문단(is_first=True):
        위 규칙과 무관하게 항상 문단 위 = 0pt

    핵심:
        표 안의 셀 문단을 수정하는 것이 아니라
        표 컨트롤이 들어 있는 본문 문단을 수정한다.
    """

    key = (
        list_no,
        para_no
    )

    # --------------------------------------------------------
    # 대상 블록의 첫 번째 문단은 항상 문단 위 = 0pt
    # --------------------------------------------------------

    if is_first:

        print(
            "   🥇 대상 블록의 첫 문단 "
            "→ 문단 위 = 0pt"
        )

        return _set_paragraph_spacing(
            hwp,
            list_no,
            para_no,
            LINE_SPACING,
            0
        )

    # --------------------------------------------------------
    # 2행 이상 표
    # --------------------------------------------------------

    if key in table_info:

        info = table_info[key]

        row_count = info["row_count"]

        if (
            row_count is not None
            and row_count >= TABLE_MIN_ROWS
        ):

            print(
                f"   📊 2행 이상 표 "
                f"(행={row_count})"
            )

            print(
                "   ➡ 표가 들어 있는 "
                "본문 문단의 문단 위 = 0pt"
            )

            return _set_paragraph_spacing(
                hwp,
                list_no,
                para_no,
                LINE_SPACING,
                0
            )

        # ----------------------------------------------------
        # 1행 표
        # ----------------------------------------------------

        print(
            f"   📊 1행 표 "
            f"(행={row_count})"
        )

        print(
            f"   ➡ 표가 들어 있는 "
            f"본문 문단의 문단 위 = "
            f"{PREV_SPACING_PT}pt"
        )

        return _set_paragraph_spacing(
            hwp,
            list_no,
            para_no,
            LINE_SPACING,
            PREV_SPACING_PT
        )

    # --------------------------------------------------------
    # 일반 문단
    # --------------------------------------------------------

    if DEBUG:
        print(
            "   📝 일반 본문 문단"
        )

    return _set_paragraph_spacing(
        hwp,
        list_no,
        para_no,
        LINE_SPACING,
        PREV_SPACING_PT
    )


# ============================================================
# 메인 기능
# ============================================================

def pull_line_to_prev_page(hwp):
    """
    현재 커서 위치에서

    1. 현재 페이지의 이전 페이지 시작 위치로 이동
    2. 이전 페이지 시작 문단부터 현재 문단까지 확인
    3. 각 본문 문단에 160% 줄 간격 적용
    4. 일반 문단 / 1행 표:
         문단 위 8pt
    5. 2행 이상 표:
         표 자체가 들어 있는 본문 문단의
         문단 위 0pt
    6. 대상 블록의 첫 번째 문단(이전 페이지 시작 문단)은
         위 규칙과 무관하게 항상 문단 위 0pt
    7. 원래 커서 위치 복원
    """

    if hwp is None:

        print(
            "❌ HWP 객체가 없습니다."
        )

        return

    # ========================================================
    # 현재 위치
    # ========================================================

    try:

        cursor_pos = hwp.get_pos()

    except Exception as e:

        print(
            f"❌ 현재 위치를 가져올 수 없습니다: {e}"
        )

        return

    cursor_list = cursor_pos[0]
    cursor_para = cursor_pos[1]
    cursor_char = cursor_pos[2]

    print(
        f"📍 현재 위치: "
        f"list={cursor_list}, "
        f"para={cursor_para}, "
        f"char={cursor_char}"
    )

    # ========================================================
    # 현재 페이지
    # ========================================================

    current_page = _get_current_page(
        hwp
    )

    if current_page is None:

        return

    print(
        f"📄 현재 페이지: {current_page}"
    )

    if current_page <= 1:

        print(
            "ℹ️ 첫 페이지이므로 처리하지 않습니다."
        )

        return

    # ========================================================
    # 이전 페이지 시작
    # ========================================================

    target_page = current_page - 1

    try:

        hwp.goto_page(
            target_page
        )

    except Exception as e:

        print(
            f"❌ 이전 페이지로 이동 실패: {e}"
        )

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return

    try:

        start_pos = hwp.get_pos()

    except Exception as e:

        print(
            f"❌ 이전 페이지 시작 위치 확인 실패: {e}"
        )

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return

    start_list = start_pos[0]
    start_para = start_pos[1]
    start_char = start_pos[2]

    print(
        f"📍 이전 페이지 시작 위치: "
        f"list={start_list}, "
        f"para={start_para}, "
        f"char={start_char}"
    )

    # ========================================================
    # 리스트 확인
    # ========================================================

    if start_list != cursor_list:

        print(
            f"⚠️ 시작 list({start_list})와 "
            f"현재 list({cursor_list})가 다릅니다."
        )

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return

    # ========================================================
    # 문단 범위
    # ========================================================

    steps = cursor_para - start_para

    if steps < 0:

        print(
            "⚠️ 문단 위치가 올바르지 않습니다."
        )

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return

    if steps > MAX_SELECT_PARAS:

        print(
            f"⚠️ 선택 문단 수가 너무 많습니다: "
            f"{steps}"
        )

        _restore_cursor(
            hwp,
            cursor_pos
        )

        return

    total_paras = steps + 1

    print(
        f"📝 처리 범위: "
        f"{total_paras}개 문단 "
        f"(para {start_para} ~ {cursor_para})"
    )

    # ========================================================
    # 매우 중요
    #
    # 대상 범위(start_para ~ cursor_para) 안의 표 컨트롤만 조사한다.
    #
    # 표 내부 셀을 조사하는 것이 아니라
    # 표 컨트롤의 본문 앵커 위치를 조사한다.
    # (범위 밖의 표는 커서를 이동시키지 않고 건너뛴다)
    # ========================================================

    print()
    print(
        "🔎 대상 범위 안의 표 컨트롤 조사 중..."
    )

    table_info = _get_table_anchor_info(
        hwp,
        start_list,
        start_para,
        cursor_para
    )

    print(
        f"🔎 확인된 표 컨트롤: "
        f"{len(table_info)}개"
    )

    # ========================================================
    # 각 본문 문단 처리
    # ========================================================

    success_count = 0
    fail_count = 0

    try:

        for index in range(
            total_paras
        ):

            para_no = (
                start_para
                + index
            )

            print()
            print(
                f"[{index + 1}/{total_paras}] "
                f"para={para_no}"
            )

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

        print(
            f"❌ 문단 처리 중 오류: {e}"
        )

    finally:

        # ====================================================
        # 원래 커서 복원
        # ====================================================

        _restore_cursor(
            hwp,
            cursor_pos
        )

    print()
    print("=" * 60)
    print(
        "🎉 이전 페이지 문단 서식 적용 완료"
    )
    print(
        f"   성공: {success_count}개"
    )
    print(
        f"   실패: {fail_count}개"
    )
    print("=" * 60)

    # 2단계(pullLineAdjust)가 같은 기준(원래 페이지·이전 페이지 시작)을
    # 쓰도록 넘겨준다. 1단계만으로 커서 줄이 이미 이전 페이지로 올라가도
    # 2단계가 페이지를 다시 읽어 한 페이지 더 앞(이전의 이전 페이지)부터
    # 블록을 잡는 일이 없게 하기 위함이다.
    return {
        "page": current_page,
        "list": start_list,
        "para": start_para,
    }
