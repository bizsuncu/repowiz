"""
copyTable.py — 표 선택 화면 '표 가져오기' 탭에서 고른 표 파일(table{NN}.hwpx / .hwp)을 끼워넣는다.

    from _03_table.copyTable import make_table_copy_at
    make_table_copy_at(hwp, list_id, para, n)

표 파일 위치: 사용자 폴더  %APPDATA%\\RepoWiz\\boxes\\table
    table01.hwpx + table01.png(미리보기), table02.hwp …  (번호 두 자리, 한 파일에 표 하나)
    예전 이름(table1.hwp)도 찾아 준다. 처음 한 번만 프로그램의 기본 표를 복사한다.
insert_file 은 템플릿을 화면에 열지 않고 커서 위치에 삽입한다.
"""

import os

from _00_common.templatePaths import user_box_dir, find_box_file, box_number
TEMPLATE_DIR = user_box_dir("table")             # 사용자 표 폴더(넣고 지울 수 있음)


def _template_path(n):
    """table{NN}.hwpx → .hwp 순으로 찾는다(대소문자 무시). 없으면 None."""
    return find_box_file("table", "table", n)


def make_table_copy_at(hwp, list_id, para, n):
    """지정 문단(list_id, para)을 지우고 table{n}.hwpx / .hwp 를 끼워넣는다.
    성공하면 True."""
    path = _template_path(n)
    if not path:
        print(f"❌ 표 파일이 없습니다: table{box_number(n)}.hwpx / .hwp")
        print(f"   이 폴더에 넣어 주세요: {TEMPLATE_DIR}")
        return False

    try:
        # 1) 해당 문단 전체 선택 후 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 그 자리에 템플릿 표 끼워넣기 (창 안 뜸, 서식 유지)
        hwp.set_pos(list_id, para, 0)
        try:
            hwp.insert_file(
                path,
                keep_section=0, keep_charshape=1,
                keep_parashape=1, keep_style=1,
                move_doc_end=False,
            )
        except TypeError:                 # 이 버전이 keep_* 인자를 안 받으면
            hwp.insert_file(path)         # 기본값(모두 유지)으로 재호출

        print(f"✅ 표 삽입 완료: {os.path.basename(path)}")
        return True
    except Exception as e:
        print(f"❌ 표 삽입 실패: {e}")
        import traceback
        traceback.print_exc()
        return False