import re

from _00_common.config import use_ai

# AI 기능(_01_AI)은 내부용에서만 있다. 공개용 빌드에는 _01_AI 폴더가 아예 들어가지 않는다.
open_ai_chat_at = fill_ai_inline_at = None
if use_ai():
    try:
        from _01_AI.aiInlineFillInternal import fill_ai_inline_at      # '@지시@' → 내부망 AI 가 그 자리를 채움
    except ImportError as _e:
        print(f"⚠️  AI 채우기(aiInlineFillInternal)를 불러오지 못했습니다: {_e}")
    try:
        from _01_AI.localAiChat import open_ai_chat_at             # '#ai 명령' → AI 대화창
    except ImportError as _e:
        print(f"⚠️  AI 대화창(localAiChat)을 불러오지 못했습니다: {_e}")


# 사용자가 직접 만든 템플릿을 가져올 수 있다.
AI_CHAT_RE = re.compile(r'^\s*#ai\s+(.+)\s*$')   # '#AI 명령내용' 형태로 수정7
# AI_CHAT_RE =  re.compile(r'^\s*ai\s*$')   # '#AI 명령내용' 형태로 수정7
AI_INLINE_RE = re.compile(r'\@(.+?)\@')

def runBy_ctrl_alt_0(hwp):
    if not use_ai():                              # 공개용에는 AI 기능이 없다
        return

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
        # AI 관련 명령 처리
        # '#AI 명령내용' → 로컬 LLM 대화창 열기
        mai = AI_CHAT_RE.match(line)
        if mai and open_ai_chat_at:
            print("AI_CHAT_RE")
            command = mai.group(1).strip()
            open_ai_chat_at(hwp, list_id, para, command)
            changed += 1
            para += 1
            continue



        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 문단 중간의 '$ai 지시내용$' → 채팅창 없이, 그 자리만 AI가 즉시 채움
        m_inline = AI_INLINE_RE.search(line)
        if m_inline and fill_ai_inline_at:
            fill_ai_inline_at(hwp, list_id, para, line, m_inline)
            changed += 1
            para += 1
            continue

        # +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # 3) 일반 마커 문단 처리
        # if _format_one_para(hwp, list_id, para, line, orig_list_id, orig_para):
        #     changed += 1


        para += 1

    print(f"→ {changed}개 문단 반영 완료")
