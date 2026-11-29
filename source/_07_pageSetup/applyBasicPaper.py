"""
applyBasicPaper.py — '기본용지' 명령으로 용지 여백을 설정
outlineNumber.run_keyword_by_0 에서 호출된다.

    from applyBasicPaper import apply_basic_paper
    apply_basic_paper(hwp)

사용법:
    한글에서 '기본용지' 입력 후 블록 지정 → Ctrl+0
    → 용지 여백 변경, '기본용지' 문구는 삭제
"""

# ── 용지 여백 (mm) ──
# get_pagedef_as_dict()/set_pagedef() 는 mm 값을 그대로 쓰는 것으로 확인됨
# ⚠ '위쪽' 값이 요청에 빠져 있어 '아래쪽'(15)과 대칭으로 임시 지정했습니다.
MARGIN_MM = {
    "위쪽":   15,
    "아래쪽": 15,
    "머리말": 5,
    "꼬리말": 5,
    "왼쪽":   20,
    "오른쪽": 20,
}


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


def apply_basic_paper(hwp):
    """'기본용지' 명령 실행: 용지 여백 설정"""
    return _set_margins(hwp)