import re

# 번호박스(ㅁ_ · = · ㅁ=) — 문단 서식 유형에 따라 표 또는 문단 테두리로 만든다(numberBoxBorder.py)
from _02_outline.numberBoxBorder import (make_number_box_underbar,
                                         make_number_box_mieum_underbar,
                                         make_number_box_equal,
                                         make_number_box_mieum_equal)
from _02_outline.numberBoxBorder import make_basic_title_box   # 표/문단 테두리는 유형에 따라
from _04_box.userTemplate import make_user_template_at
from _04_box.importBox import import_box_at
from _04_box.importNumBox import import_num_box_at
from _04_box.importTitleBox import import_title_box_at

from _07_pageSetup.applyBasicPaper import apply_basic_paper
from _02_outline.outlineNumber import _format_one_para
# '규정 문서 작성' 유형을 쓰면 일반 문단은 조문 서식(조·항·호·목)으로 처리한다
from _02_outline_ruleDoc.ruleDocFormat import is_rule_doc_active, RuleDocContext, format_rule_para

from _00_common.constants import COLOR_NAMES

from settings import get_setting

from boxPicker import open_box_picker
from _03_table.tablePicker import open_table_picker


NUM_BOX_UNDERBAR = re.compile(rf'^\s*_\s*(\d+)?({COLOR_NAMES})?(?:\s+(.*))?\s*$')   # '_1 제목'
NUM_BOX_MIEUM_UNDERBAR = re.compile(rf'^\s*ㅁ_\s*(\d+)?({COLOR_NAMES})?(?:\s+(.*))?\s*$')
NUM_BOX_EQUAL = re.compile(rf'^\s*=\s*(\d+)?({COLOR_NAMES})?(?:\s+(.*))?\s*$')
NUM_BOX_MIEUM_EQUAL = re.compile(rf'^\s*ㅁ=\s*(\d+)?({COLOR_NAMES})?(?:\s+(.*))?\s*$')
BASIC_TITLE_BOX = re.compile(r'^\s*제목박스\s+(.+)\s*$')

# 사용자가 직접 만든 템플릿을 가져올 수 있다.
# 사용자가 직접 만든 템플릿을 가져올 수 있다.
BOX_RE = re.compile(r'^\s*글박스\s*(\d+)\s*$')   # '글박스01' + Ctrl+0 → templates\\box\\box01.hwp
NUM_BOX_RE_ = re.compile(r'^\s*번호박스\s*(\d+)\s*$')
TITLE_BOX_RE_ = re.compile(r'^\s*제목박스\s*(\d+)\s*$')
USER_TEMPLATE_RE = re.compile(r'^\s*#(\S+)\s*$')  # 사용자가 키워드도 만들어 쓸수 있도록


from _03_table.makeTable import make_table_at              # ← 추가
from _03_table.copyTable import make_table_copy_at         # '표01' → 사용자 표 파일 넣기
# TABLE_RE = re.compile(r'^\s*표\s*(\d+)\s+(\d+)\s*[*xX×]\s*(\d+)\s*$')
# '표3 o*o' 또는 '표2b o*o" 형태를 받아 주는 정규표현식
# TABLE_RE = re.compile(r'^\s*표\s*(\d+)([a-z]?)\s+(\d+)\s*[*xX×]\s*(\d+)\s*$')
TABLE_RE = re.compile(
    rf'^\s*표\s*(\d+)({COLOR_NAMES})?\s+(\d+)\s*[*xX×]\s*(\d+)\s*$'
)
from _03_table.applyTableStyle import apply_table_style   # ← 추가
TABLE_STYLE_RE = re.compile(
    rf'표스타일\s*(\d+)({COLOR_NAMES})?'
)

BASIC_PAPER_RE = re.compile(r'^\s*기본용지\s*$')
BOX_PICKER_RE = re.compile(r'^\s*글박스\s*$')   # '글박스' + Ctrl+0 → 박스 선택 창의 '글박스' 탭
TITLE_BOX_PICKER_RE = re.compile(r'^\s*제목박스\s*$')
NUMBER_BOX_PICKER_RE = re.compile(r'^\s*번호박스\s*$')

TABLE_PICKER_RE = re.compile(r'^\s*표\s*$')

# '표01' + Ctrl+0 → 표 선택 창 '표 가져오기' 탭의 table01.hwpx 를 그 자리에 넣는다
# ('표1 3*4' 처럼 행*열이 붙으면 TABLE_RE(새 표 만들기)가 처리한다)
TABLE_COPY_RE = re.compile(r'^\s*표\s*(\d+)\s*$')

# '표정리' — 표 셀 안에 쓰고 Ctrl+0 → 그 글자를 지우고 표 창의 '표 정리' 탭을 연다
TABLE_CLEAN_RE = re.compile(r'^\s*표정리\s*$')


def open_table_picker_from_menu(hwp):
    """메뉴바 '도구 → 표'에서 호출 — '표' + Ctrl+0 과 같은 표 선택 창을 연다.

    '표' + Ctrl+0 은 '표'라고 적힌 문단을 지우고 그 자리에 표를 만든다.
    메뉴에서 열 때는 그런 문단이 없으므로 from_menu=True 로 연다 — 그러면
    표 선택 창이 '실제로 표를 넣는 순간'에만, 커서 문단에 글자가 있으면
    그 아래에 빈 문단을 만들어 거기에 넣는다(기존 글자가 지워지지 않도록).
    창을 열기만 하고 취소하면 문서는 전혀 바뀌지 않는다.
    """

    try:
        pos = hwp.get_pos()
        list_id, para = pos[0], pos[1]
    except Exception as e:
        print(f"❌ 커서 위치를 읽지 못했습니다: {e}")
        return

    open_table_picker(hwp, list_id, para, from_menu=True)


def open_box_picker_from_menu(hwp, tab=0):
    """메뉴바 '도구 → 번호박스/박스/제목박스'에서 호출 — '번호박스'·'박스'·
    '제목박스' + Ctrl+0 과 같은 박스 선택 창을 해당 탭으로 연다.

    tab: 0=번호박스, 1=박스, 2=제목박스.
    키워드로 열 때와 달리 문서에서 아무것도 지우지 않는다(from_menu=True).
    박스를 실제로 넣는 순간, 커서 문단에 글자가 있으면 아래에 빈 문단을
    만들어 거기에 넣는다. 창을 닫으면 문서는 그대로다.
    """

    try:
        pos = hwp.get_pos()
        list_id, para = pos[0], pos[1]
    except Exception as e:
        print(f"❌ 커서 위치를 읽지 못했습니다: {e}")
        return

    open_box_picker(hwp, list_id, para, tab=tab, from_menu=True)


def run_keyword_by_0(hwp):

    orig_list_id, orig_para = None, None
    try:
        pos = hwp.get_pos()
        orig_list_id, orig_para = pos[0], pos[1]
    except Exception:
        pass

    # 블록이 지정돼 있으면 그 범위를, 없으면 커서가 있는 문단 하나만 처리
    sel = hwp.get_selected_pos()
    if sel[0]:
        _, list_id, start_para, _, _, end_para, _ = sel
    else:
        try:
            pos = hwp.get_pos()
            list_id, start_para = pos[0], pos[1]
            end_para = start_para
        except Exception as e:
            print(f"❌ 커서 위치를 읽지 못했습니다: {e}")
            return

    changed = 0
    para = start_para

    # 규정 문서 유형이면 조문 서식으로 처리한다(앞 문단은 읽지 않음 — 블록 안의 '부칙'만 기억)
    rule_ctx = RuleDocContext() if is_rule_doc_active() else None

    # 번호박스가 표를 삽입하면 문단 수가 바뀔 수 있어 while 로 순회
    while para <= end_para:
        # 1) 읽기
        if not hwp.set_pos(list_id, para, 0):
            break
        hwp.MoveSelParaEnd()
        line = hwp.get_selected_text()
        hwp.Cancel()

        if line.startswith("\r\n"):          # 표·그림 등은 건너뜀
            para += 1
            continue


        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # '박스' (숫자 없이 단독) → 종류 선택 대화상자
        mpicker = NUMBER_BOX_PICKER_RE.match(line)
        if mpicker:
            open_box_picker(hwp, list_id, para, tab=0)
            para += 1
            continue

        mpicker = BOX_PICKER_RE.match(line)
        if mpicker:
            open_box_picker(hwp, list_id, para, tab=1)
            para += 1
            continue

        mpicker = TITLE_BOX_PICKER_RE.match(line)
        if mpicker:
            open_box_picker(hwp, list_id, para, tab=2)
            para += 1
            continue
        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # '박스' (숫자 없이 단독) → 종류 선택 대화상자
        # '표정리' (표 셀 안) → 키워드를 지우고 표 창을 '표 정리' 탭으로 연다.
        # (바로 정리하지 않고, 화면에서 항목을 확인한 뒤 '정리하기'로 실행)
        if TABLE_CLEAN_RE.match(line):
            hwp.set_pos(list_id, para, 0)
            if not hwp.is_cell():
                print("⚠️ '표정리'는 표 셀 안에 써야 합니다.")
                para += 1
                continue
            hwp.MoveSelParaEnd()
            hwp.Delete()
            hwp.set_pos(list_id, para, 0)      # 커서를 그 셀에 둔 채로 창을 연다
            open_table_picker(hwp, list_id, para, from_menu=True, tab="표 정리")
            changed += 1
            para += 1
            continue

        tpicker = TABLE_PICKER_RE.match(line)
        if tpicker:
            open_table_picker(hwp, list_id, para)
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 네모 및 밑줄  박스를 구현
        # 한글 파일에서 서식을 가져오는 형태로 구현 방식을 바꾸자

        # 2) '_숫자[색상] 제목' → "1. 제목" + 아래 선 (문단 테두리 번호박스)
        m = NUM_BOX_UNDERBAR.match(line)
        if m:
            number = m.group(1) or ''
            color_name = m.group(2)  # 없으면 None → 문단 서식 유형의 색
            if color_name == None:
                color_name = get_setting("underbar_numbox_color")
            title = m.group(3).strip() if m.group(3) else ''

            if make_number_box_underbar(hwp, list_id, para, number, title, color_name):
                changed += 1
            para += 1
            continue

        # 2) 'ㅁ_숫자[색상] 제목' → 번호박스 표로 변환 (별도 분기)
        m = NUM_BOX_MIEUM_UNDERBAR.match(line)
        if m:
            number = m.group(1) or ''
            color_name = m.group(2)  # 없으면 None
            if color_name == None:
                color_name = get_setting("mieum_underbar_numbox_color")
            title = m.group(3).strip() if m.group(3) else ''

            if make_number_box_mieum_underbar(hwp, list_id, para, number, title, color_name):
                changed += 1
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 두줄 박스 =  박스를 구현
        # 한글 파일에서 서식을 가져오는 형태로 구현 방식을 바꾸자

        # 2) '=숫자[색상] 제목' → 번호박스 표로 변환 (별도 분기)
        m = NUM_BOX_EQUAL.match(line)
        if m:
            number = m.group(1) or ''
            color_name = m.group(2)  # 없으면 None

            if color_name == None:
                color_name = get_setting("equal_numbox_color")
            title = m.group(3).strip() if m.group(3) else ''

            if make_number_box_equal(hwp, list_id, para, number, title, color_name):
                changed += 1
            para += 1
            continue
        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 두줄 박스 =  박스를 구현
        # 한글 파일에서 서식을 가져오는 형태로 구현 방식을 바꾸자

        # 2) '=숫자[색상] 제목' → 번호박스 표로 변환 (별도 분기)
        m = NUM_BOX_MIEUM_EQUAL.match(line)
        if m:
            number = m.group(1) or ''
            color_name = m.group(2)  # 없으면 None
            if color_name == None:
                color_name = get_setting("mieum_equal_numbox_color")
            title = m.group(3).strip() if m.group(3) else ''

            if make_number_box_mieum_equal(hwp, list_id, para, number, title, color_name):
                changed += 1
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

        # 기본 제목박스를 생성
        # 'line = '제목 2025년 상반기 추진실적'
        m = BASIC_TITLE_BOX.match(line)  # 매치되는 문자를 가져온다. m.group(0), m.group(1) .......
        if m:
            title = m.group(1).strip() if m.group(1) else ''

            if make_basic_title_box(hwp, list_id, para, title):
                changed += 1
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # '기본용지' → 용지 여백·머리말·꼬리말 일괄 설정 후 문구 삭제
        mpaper = BASIC_PAPER_RE.match(line)
        if mpaper:
            ok = apply_basic_paper(hwp)
            if ok:
                hwp.set_pos(list_id, para, 0)
                hwp.MoveSelParaEnd()
                hwp.Delete()
                changed += 1
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 표 만들기 명령 시('표1 5*6' 입력시)
        mtbl = TABLE_RE.match(line)
        if mtbl:
            n = mtbl.group(1)
            color = mtbl.group(2)
            rows, cols = int(mtbl.group(3)), int(mtbl.group(4))
            if color == None:
                color = get_setting("table_fill_color")
            make_table_at(hwp, list_id, para, n, color, rows, cols)
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # '표01' → 사용자 표 폴더(%APPDATA%\RepoWiz\boxes\table)의 table01.hwpx 를 그 자리에 넣기
        mcopy = TABLE_COPY_RE.match(line)
        if mcopy:
            if make_table_copy_at(hwp, list_id, para, mcopy.group(1)):
                changed += 1
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 집에서 추가 '표스타일N' → 그 텍스트를 지우고, 현재 표에 스타일 적용
        # '표스타일N' → 표 안이면 스타일 적용 후 그 문구만 삭제
        mstyle = TABLE_STYLE_RE.search(line)
        if mstyle:
            n = mstyle.group(1)
            color = mstyle.group(2)
            if color == None:
                color = get_setting("table_fill_color")
            hwp.set_pos(list_id, para, 0)          # 표 셀 안으로 커서 이동
            ok = apply_table_style(hwp, n, color)          # 표 안이면 스타일 적용

            if ok:
                # 문구 위치(문자 단위)만 정확히 선택해서 삭제
                start, end = mstyle.start(), mstyle.end()
                hwp.set_pos(list_id, para, start)
                for _ in range(end - start):
                    hwp.MoveSelNextChar()
                hwp.Delete()

            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 네모에 번호가 들어가고, 제목에 밑줄이 들어가는 개요 박스

        mbox = NUM_BOX_RE_.match(line)  # 매치되는 문자를 가져온다. m.group(0), m.group(1) .......

        if mbox:
            n = mbox.group(1)
            import_num_box_at(hwp, list_id, para, n)
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 네모에 번호가 들어가고, 제목에 밑줄이 들어가는 개요 박스

        mbox = TITLE_BOX_RE_.match(line)  # 매치되는 문자를 가져온다. m.group(0), m.group(1) .......

        if mbox:
            print('title box re __')
            n = mbox.group(1)
            import_title_box_at(hwp, list_id, para, n)
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 여러가지 박스를 선택해서 사용할 수 있도록 기능 구현
        # 여러가지 박스는 templates폴더 하위에 box(숫자).hwp에 등록하면됨
        # 사용법은 박스+숫자를 블록 지정하여 사용

        box = BOX_RE.match(line)  # 매치되는 문자를 가져온다. m.group(0), m.group(1) .......

        if box:
            n = box.group(1)
            import_box_at(hwp, list_id, para, n)
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # '@키워드' → templates/userTemplates/키워드.hwpx 삽입
        m_user = USER_TEMPLATE_RE.match(line)
        if m_user:
            keyword = m_user.group(1)
            make_user_template_at(hwp, list_id, para, keyword)
            para += 1
            continue


        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 3) 일반 마커 문단 처리
        if rule_ctx is not None:            # 규정 문서: 제○조·①·1.·가. 첫머리를 보고 조문 서식
            if format_rule_para(hwp, list_id, para, line, rule_ctx):
                changed += 1
        elif _format_one_para(hwp, list_id, para, line, orig_list_id, orig_para):
            changed += 1
        para += 1

    print(f"→ {changed}개 문단 반영 완료")