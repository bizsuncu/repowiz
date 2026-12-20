"""
applyBasicPaper.py — '기본용지' 명령으로 용지 여백을 설정하고 머리말을 넣는다.
outlineNumber.run_keyword_by_0 과 Ctrl+Alt 메뉴(basicPaperCmd)에서 호출된다.

    from applyBasicPaper import apply_basic_paper
    apply_basic_paper(hwp)

사용법:
    한글에서 '기본용지' 입력 후 블록 지정 → Ctrl+0
    (또는 빈 줄에서 Ctrl+Alt → '기본용지')
    → 용지 여백 변경 + 머리말(오른쪽 정렬) 넣기, '기본용지' 문구는 삭제
      (머리말이 이미 있으면 그대로 둔다)
"""

# ── 용지 여백 (mm) ──
# get_pagedef_as_dict()/set_pagedef() 는 mm 값을 그대로 쓰는 것으로 확인됨
MARGIN_MM = {
    "위쪽":   13,
    "아래쪽": 15,
    "머리말": 7,
    "꼬리말": 5,
    "왼쪽":   20,
    "오른쪽": 20,
}

# ── 머리말 문구 (오른쪽 정렬로 들어간다) ──
HEADER_TEXT = "<'ㅇㅇ.ㅇㅇ.ㅇㅇ., ㅇㅇㅇㅇ과>"


def _set_margins(hwp):
    """get_pagedef_as_dict() 로 현재 설정을 읽어와 필요한 항목만 교체 (mm 값 그대로)."""
    try:
        cur = hwp.get_pagedef_as_dict()
    except Exception as e:
        print(f"   ⚠️  용지 설정 읽기 실패: {e}")
        return False

    missing = [k for k in MARGIN_MM if k not in cur]
    if missing:
        print(f"   ⚠️  용지 설정 항목명이 다릅니다: {missing}")
        print(f"      현재 항목: {list(cur)}")

    for k, mm in MARGIN_MM.items():
        if k in cur:
            cur[k] = mm          # mm 값 그대로 대입 (변환 불필요)

    try:
        hwp.set_pagedef(cur)
        print("   ✅ 용지 여백 설정 완료")
        return True
    except Exception as e:
        print(f"   ⚠️  용지 설정 적용 실패: {e}")
        return False


# ─────────────────────────────────────────────
# 머리말
# ─────────────────────────────────────────────

def _has_header(hwp):
    """문서에 머리말 컨트롤이 이미 있으면 True."""
    try:
        ctrl = hwp.HeadCtrl
        while ctrl:
            try:
                if str(ctrl.CtrlID) == "head":
                    return True
            except Exception:
                pass
            ctrl = ctrl.Next
    except Exception as e:
        print(f"   ⚠️  머리말 찾기 실패: {e}")
    return False


def _insert_header(hwp):
    """현재 커서 자리에 '양쪽' 머리말을 만들고 HEADER_TEXT 를 오른쪽 정렬로 넣는다.
    문서에 머리말이 이미 있으면 건드리지 않고 그대로 둔다."""
    if _has_header(hwp):
        print("   ℹ️  머리말이 이미 있어 그대로 둡니다.")
        return True

    try:
        saved = hwp.get_pos()
    except Exception:
        saved = None

    entered = False
    try:
        pset = hwp.HParameterSet.HHeaderFooter
        hwp.HAction.GetDefault("HeaderFooter", pset.HSet)
        pset.HSet.SetItem("HeaderFooterStyle", 0)      # 0 = 빈 머리말
        pset.HSet.SetItem("HeaderFooterCtrlType", 0)   # 0 = 머리말, 1 = 꼬리말
        try:
            pset.HSet.SetItem("ApplyPageType", 0)      # 0 = 양쪽
        except Exception:
            pass
        entered = bool(hwp.HAction.Execute("HeaderFooter", pset.HSet))
    except Exception as e:
        print(f"   ⚠️  머리말 만들기 실패: {e}")
        entered = False

    if not entered:
        print("   ⚠️  머리말 편집 화면으로 들어가지 못했습니다.")
        return False

    ok = True
    try:
        # 새로 만든 빈 머리말 안: 오른쪽 정렬 후 문구 입력
        hwp.HAction.Run("ParagraphShapeAlignRight")
        hwp.insert_text(HEADER_TEXT)
        print(f"   ✅ 머리말 입력 완료: {HEADER_TEXT}")
    except Exception as e:
        print(f"   ⚠️  머리말 문구 입력 실패: {e}")
        ok = False
    finally:
        # 머리말 편집 닫기 (Shift+Esc) → 본문으로 돌아온다
        try:
            hwp.HAction.Run("CloseEx")
        except Exception:
            pass

    if saved is not None:
        try:
            hwp.set_pos(*saved)
        except Exception:
            pass

    return ok


def apply_basic_paper(hwp):
    """'기본용지' 명령 실행: 용지 여백 설정 + 머리말 넣기"""
    ok_margin = _set_margins(hwp)
    ok_header = _insert_header(hwp)
    return ok_margin and ok_header