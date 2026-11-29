import os

from _00_common.templatePaths import user_box_dir, find_box_file, box_number

# 사용자 박스 폴더: %APPDATA%\RepoWiz\boxes\numberBox
# (사용자가 넣고 지울 수 있다. 처음 한 번 프로그램의 기본 박스를 복사해 둔다)
TEMPLATE_DIR = user_box_dir("numberBox")


def _template_path(n):
    """numberBox<n>.hwpx 또는 .hwp 의 경로. 없으면 None."""
    return find_box_file("numberBox", "numberBox", n)


def import_num_box_at(hwp, list_id, para, n):
    """지정 문단(list_id, para)의 '박스N' 을 지우고 numberBox{box_number(n)}.hwpx 를 끼워넣는다.
    성공하면 True."""
    path = _template_path(n)
    if not path:
        print(f"❌ 박스 파일이 없습니다: numberBox{box_number(n)}.hwpx / .hwp")
        print(f"   이 폴더에 넣어 주세요: {TEMPLATE_DIR}")
        return False

    try:
        # 1) 해당 문단 전체 선택 후 삭제
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        # 2) 그 자리에 템플릿 박스 끼워넣기 (창 안 뜸, 서식 유지)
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

        print(f"✅ 박스 삽입 완료: {os.path.basename(path)}")
        return True
    except Exception as e:
        print(f"❌ 박스 삽입 실패: {e}")
        import traceback
        traceback.print_exc()
        return False