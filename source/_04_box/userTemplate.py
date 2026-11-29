"""
userTemplate.py — '#키워드' 문단을 사용자 정의 템플릿(hwpx)으로 치환
outlineNumber.run_keyword_by_0 에서 좌표를 받아 호출된다.

    from userTemplate import make_user_template_at
    make_user_template_at(hwp, list_id, para, keyword)

사용법:
    사용자 템플릿 폴더(%APPDATA%\\RepoWiz\\userTemplates)에 원하는 내용을 담은 hwpx 파일을 만들고,
    파일명을 키워드로 정한다. (예: 서명란.hwpx, 참고문헌.hwpx)
    한글에서 '#서명란' 이라고 입력 → Ctrl+0
    → 그 문구를 지우고 userTemplates\\서명란.hwpx 내용을 삽입.

폴더 위치는 _00_common/templatePaths.py가 정한다. 프로그램에 들어 있는
templates/userTemplates(예시)는 RepoWiz 시작 시 이 폴더로 복사된다.

insert_file 은 템플릿을 화면에 열지 않고 커서 위치에 삽입한다.
"""

import os
from tkinter import messagebox

from _00_common.templatePaths import user_templates_dir

# 사용자가 직접 hwpx 파일을 넣는 폴더: %APPDATA%\RepoWiz\userTemplates
TEMPLATE_DIR = user_templates_dir()


def _template_path(keyword):
    return os.path.join(TEMPLATE_DIR, f"{keyword}.hwpx")


def list_user_templates():
    """사용자 템플릿 폴더에 등록된 키워드 목록을 반환."""
    if not os.path.isdir(TEMPLATE_DIR):
        return []
    return sorted(
        os.path.splitext(f)[0]
        for f in os.listdir(TEMPLATE_DIR)
        if f.lower().endswith(".hwpx")
    )


def make_user_template_at(hwp, list_id, para, keyword):
    """지정 문단(list_id, para)의 '#키워드' 를 지우고
    사용자 템플릿 폴더의 키워드.hwpx 내용을 삽입한다. 성공하면 True."""
    if not keyword:
        messagebox.showwarning("사용자 템플릿", "키워드가 비어 있습니다.\n'#키워드' 형태로 입력해주세요.")
        return False

    path = _template_path(keyword)
    if not os.path.exists(path):
        available = list_user_templates()
        if available:
            msg = (f"'#{keyword}' 템플릿을 찾을 수 없습니다.\n\n"
                   f"등록된 키워드 ({len(available)}개):\n"
                   + "\n".join(f"  #{k}" for k in available))
        else:
            msg = (f"'#{keyword}' 템플릿을 찾을 수 없습니다.\n\n"
                   f"등록된 템플릿이 없습니다.\n"
                   f"아래 폴더에 {keyword}.hwpx 파일을 넣어주세요.\n{TEMPLATE_DIR}")
        print(f"❌ 템플릿이 없습니다: {path}")

        try:
            messagebox.showwarning("사용자 템플릿 없음", msg)
        except Exception as e:
            import traceback
            print(f"⚠️  팝업 표시 실패: {e}")
            traceback.print_exc()

        return False

    try:
        hwp.set_pos(list_id, para, 0)
        hwp.MoveSelParaEnd()
        hwp.Delete()

        hwp.set_pos(list_id, para, 0)
        try:
            hwp.insert_file(
                path,
                keep_section=0,     # 쪽 설정을 가져오지 않음 → 다음 페이지로 안 넘어감
                keep_charshape=1,
                keep_parashape=1,
                keep_style=1,
                move_doc_end=False,
            )
        except TypeError:
            hwp.insert_file(path)

        print(f"✅ 사용자 템플릿 삽입 완료: #{keyword}")
        return True
    except Exception as e:
        print(f"❌ 사용자 템플릿 삽입 실패: {e}")
        import traceback
        traceback.print_exc()
        messagebox.showerror("사용자 템플릿 삽입 실패", str(e))
        return False