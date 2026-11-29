# typoScanner.py
#
# 현재 열려 있는 한글 문서 "전체"에서 오타·맞춤법 오류를 AI(LLM)로 찾아
# termScanner.py 와 같은 모양의 결과(dict)로 돌려준다. 문서를 고치지는 않는다.
#
# 용어 검사(termScanner)와 마찬가지로 문서 전체 텍스트를 대상으로 하며,
# 문장·문단 단위로 쪼개서 여러 번 호출하지 않고 AI에게 한 번에 보낸다.
# (아주 긴 문서만 AI의 입력 한도 때문에 MAX_CHARS_PER_REQUEST 단위로 나눠 보낸다.)
#
# AI 는 내부용에서만 쓰며 내부망 LLM로 검사한다(MODEL_NAME, API_KEY, TIMEOUT).
# 공개용에는 AI 기능이 없다 — scan_paragraphs() 가 바로 "공개용에서는 제공하지 않음"을 돌려준다.
#
# ------------------------------------------------------------------
# 스레드 규칙(중요)
#
#   get_paragraphs(hwp)         : 한글(COM)을 읽는다 → tkinter 메인 스레드에서만 호출
#   scan_paragraphs(paragraphs) : 한글을 전혀 건드리지 않고 AI만 호출한다
#                                 → 워커 스레드에서 호출해도 안전(느리므로 그렇게 쓴다)
#
# 사용 예:
#
#     paragraphs = typoScanner.get_paragraphs(hwp)                 # 메인 스레드
#     findings, error = typoScanner.scan_paragraphs(paragraphs)    # 워커 스레드
#
# findings 의 각 항목은 termScanner.scan_document() 결과와 같은 키를 가진다
# (wrong / correct / reason / context / occurrence_index) + "kind": "typo".
# 그래서 팝업 표시와 termScanner.jump_to_occurrence()(클릭 시 위치 이동)를
# 그대로 쓸 수 있다.
# ------------------------------------------------------------------

import json

from . import termScanner   # 같은 폴더의 termScanner.py

try:
    from _00_common.config import *
except ImportError as _e:
    _CONFIG_ERROR = f"AI 설정(config.py)을 불러오지 못했습니다: {_e}"
else:
    _CONFIG_ERROR = None

# 내부망 AI — 내부용에서만 불러온다. _01_LLM 폴더는 내부용 전용이라
# 깃허브 소스·공개용 빌드에는 없다(공개용이면 아예 import 하지 않음).
InternalLlmChat, API_KEY = None, ""
_INTERNAL_LLM_ERROR = "공개용에서는 AI 검사를 제공하지 않습니다."
if is_internal_release():
    try:
        from _01_LLM.internal_llm_chat import InternalLlmChat
        from _01_LLM.config import API_KEY
        _INTERNAL_LLM_ERROR = None
    except ImportError as _e:
        _INTERNAL_LLM_ERROR = f"내부망 AI 설정(_01_LLM)을 찾을 수 없습니다: {_e}"


# ============================================================
# 설정
# ============================================================

# AI 한 번 호출에 보내는 최대 글자 수. 이보다 긴 문서만 문단 경계에서 나눠 보낸다.
MAX_CHARS_PER_REQUEST = 6000

# True 이면 AI에 보낸 글자 수, AI의 원래 응답, 걸러진 항목, 본문에서 못 찾은 항목을
# 콘솔에 출력한다. "오타를 못 찾는다"는 문제가 AI 응답 때문인지 이 코드 때문인지
# 가려내는 용도 — 원인이 정리되면 False 로 바꾼다.
DEBUG = True

# 한 번에 돌려받을 최대 오류 개수(프롬프트에 안내)
MAX_ISSUES = 50

# 본문에서 AI가 말한 words 를 정확히 찾지 못할 때, 끝에서 최대 이만큼의 글자를
# 덜어내며(예: AI가 "노등자는"이라고 조사까지 붙여 돌려준 경우) 다시 찾아 본다.
MAX_TRIM_CHARS = 3

# 연속으로 이만큼 호출이 실패하면(서버 꺼짐·키 오류 등) 나머지를 포기한다.
MAX_CONSECUTIVE_FAILS = 2

SYSTEM_PROMPT = "당신은 대한민국 행정 공문서의 오타·맞춤법 교정 전문가입니다."

PROMPT = """아래 [본문]에서 "오타"와 "맞춤법 오류"만 모두 찾아 주세요.

찾을 것(이것만):
- 오타: 자판 오타, 중복/누락된 글자, 명백히 잘못 쳐진 단어
- 맞춤법 오류: 한글 맞춤법/표준어 규정에 어긋난 표기
- 특히 주의: 받침이나 모음 하나만 바뀌어 "국어사전에 없는 말"이 된 경우도
  반드시 찾습니다. 예) "파악하다"→"파익하다", "바탕으로"→"바팅으로"
  본문의 모든 단어가 실제 한국어 단어인지 하나하나 확인하세요.

찾지 말 것(지적 금지):
- 띄어쓰기, 문체·어투·문장 구조, 문맥상 어색함
- 맞춤법은 맞지만 더 나은 표현이나 용어
- 고유명사·약어·영어·숫자·기호

작성 규칙(매우 중요):
- "words": 본문에 실제로 있는 오류 부분만, 철자 하나까지 원문 그대로 복사합니다.
  단어(어절) 하나가 가장 좋고, 필요하면 최대 2~3개 단어의 짧은 구절까지만 허용합니다.
  문장 전체나 오류와 무관한 앞뒤 단어를 넣지 마세요.
- "fix": "words"와 같은 범위만 올바르게 고친 결과. 문장을 다시 쓰지 마세요.
- "reason": 간단한 사유.
- 같은 오류가 여러 번 나와도 한 번만 적습니다(본문에서 모두 찾아 표시합니다).
- 오류가 없으면 빈 배열 []만 출력합니다. 최대 __MAX__개.

아래 형식의 JSON 배열만 출력하세요. 다른 설명이나 머리말은 쓰지 마세요.
[
  {"words": "깨다졌습니다", "fix": "깨달았습니다", "reason": "오타로 보이는 표기"},
  {"words": "할수 있습니다", "fix": "할 수 있습니다", "reason": "맞춤법 오류"}
]

[본문]
__TEXT__"""

def _debug(msg):
    if DEBUG:
        print(f"[오타검사] {msg}")


def _cfg(name, default=None):
    """config.py 에서 가져온 설정값(없으면 default)."""
    return globals().get(name, default)


# ============================================================
# 1) 문서 읽기 (한글 COM — 메인 스레드)
# ============================================================

def get_paragraphs(hwp):
    """문서 전체를 문단 목록으로 읽어온다(읽기전용). 메인 스레드에서 호출."""

    if hwp is None:
        return []

    full_text = termScanner._get_full_text(hwp)

    if not full_text:
        return []

    return termScanner._split_paragraphs(full_text)


# ============================================================
# 2) AI 호출 (워커 스레드)
# ============================================================

def _parse_issues(raw):
    """AI 응답에서 JSON 배열만 뽑아 [{words, fix, reason}]로 정리한다.
    반환: (issues, error)"""

    _debug(f"AI 원래 응답({len(raw or '')}자): {(raw or '')[:800]!r}")

    if not raw or not raw.strip():
        return None, "AI 응답이 비었습니다."

    s = raw.strip().replace("```json", "").replace("```", "").strip()
    start, end = s.find("["), s.rfind("]")

    if start == -1 or end == -1:
        return None, f"AI 응답에서 JSON을 찾지 못했습니다: {raw[:80]}"

    try:
        data = json.loads(s[start:end + 1])
    except Exception as e:
        return None, f"AI 응답 JSON 파싱 실패: {e}"

    # AI가 지적한 항목은 걸러내지 않고 모두 돌려준다(words 가 비어 있어 표시할
    # 내용이 없는 항목만 제외).
    issues = []

    for it in data:

        if not isinstance(it, dict):
            continue

        words = str(it.get("words") or "").strip()

        if not words:
            continue

        issues.append({
            "words": words,
            "fix": str(it.get("fix") or "").strip(),
            "reason": str(it.get("reason") or "").strip(),
        })

    _debug(f"AI가 지적한 항목 {len(issues)}개: {[(i['words'], i['fix']) for i in issues]}")

    return issues, None


def _ask_internal(prompt):

    if _INTERNAL_LLM_ERROR:
        return None, _INTERNAL_LLM_ERROR
    if InternalLlmChat is None:
        return None, "내부망 AI 모듈을 찾을 수 없습니다."
    if not API_KEY:
        return None, "내부망 AI API_KEY를 찾을 수 없습니다.(기본 메뉴 > API KEY에서 설정)"

    try:
        chat = InternalLlmChat(API_KEY, _cfg("MODEL_NAME"))
        chat.set_system_prompt(SYSTEM_PROMPT)
        return chat.ask(prompt, stream=False, timeout=_cfg("TIMEOUT", 120)), None
    except Exception as e:
        return None, f"내부망 AI 호출 실패: {e}"


def _ask_llm(text):
    """내부망 AI 에 text 검사를 요청한다. 반환: (issues, error)"""

    if _CONFIG_ERROR:
        return None, _CONFIG_ERROR

    prompt = PROMPT.replace("__MAX__", str(MAX_ISSUES)).replace("__TEXT__", text)

    _debug(f"AI 호출: 내부망, 본문 {len(text)}자")
    raw, err = _ask_internal(prompt)

    if err:
        return None, err

    return _parse_issues(raw)


def _make_requests(paragraphs):
    """AI에 보낼 본문 덩어리를 만든다. 보통은 문서 전체가 한 덩어리이고,
    MAX_CHARS_PER_REQUEST 를 넘는 긴 문서만 문단 경계에서 나눈다."""

    chunks, buf, size = [], [], 0

    for p in paragraphs:

        if not p.strip():
            continue

        if buf and size + len(p) + 1 > MAX_CHARS_PER_REQUEST:
            chunks.append("\n".join(buf))
            buf, size = [], 0

        buf.append(p)
        size += len(p) + 1

    if buf:
        chunks.append("\n".join(buf))

    return chunks


# ============================================================
# 3) 결과를 문서 위치로 환산
# ============================================================

def _find_all(paragraphs, words):
    """본문에서 words 가 나오는 모든 위치를 [(문단번호, 글자위치)]로 돌려준다."""

    hits = []

    for para_no, para in enumerate(paragraphs):

        start = 0

        while True:

            idx = para.find(words, start)

            if idx == -1:
                break

            hits.append((para_no, idx))
            start = idx + len(words)

    return hits


def _locate(paragraphs, issues):
    """AI가 지적한 항목을 빠짐없이 findings 로 만든다(걸러내는 항목 없음).

    - 같은 words 가 본문 여러 곳에 있으면 나온 곳마다 각각 결과로 만든다.
    - occurrence_index 는 "문서 전체에서 몇 번째 출현인지" — 팝업에서 클릭했을 때
      termScanner.jump_to_occurrence() 가 문서 처음부터 hwp.find()를 반복해
      그 위치로 커서를 옮기는 데 쓴다(용어 검사와 같은 방식).
    - AI가 원문과 조금 다르게(조사를 붙이는 등) 돌려줘서 본문에서 정확히 찾지
      못하면, 끝 글자를 덜어내며 다시 찾는다. 찾으면 본문에 실제로 있는 글자를
      "wrong" 으로 삼아 그 위치로 이동할 수 있게 한다.
    - 그래도 못 찾으면 결과에서 빼지 않고 "위치 미확인"으로 표시한다(클릭해도
      이동하지 않음, occurrence_index = 0).
    결과는 문서에 나오는 순서대로 정렬하고, 위치 미확인 항목은 맨 뒤에 둔다.
    """

    findings = []
    seen = set()
    placed = set()   # 같은 자리에 같은 결과가 두 번 생기지 않게

    for it in issues:

        words, fix = it["words"], it["fix"]

        if (words, fix) in seen:
            continue

        seen.add((words, fix))

        target, target_fix = words, fix
        hits = _find_all(paragraphs, target)

        if not hits:
            # 끝 글자를 덜어내며 재시도
            for cut in range(1, MAX_TRIM_CHARS + 1):

                if len(words) - cut < 2:
                    break

                trimmed = words[:-cut]
                hits = _find_all(paragraphs, trimmed)

                if hits:
                    target = trimmed
                    # 고친 말도 같은 끝 글자를 달고 있으면 같이 덜어낸다.
                    if fix.endswith(words[-cut:]):
                        target_fix = fix[:-cut]
                    _debug(f"{words!r} 를 그대로 못 찾아 {target!r} 로 위치를 잡음")
                    break

        if not hits:
            _debug(f"{words!r} 의 위치를 본문에서 찾지 못함(결과에는 포함)")
            findings.append({
                "kind": "typo",
                "wrong": words,
                "correct": fix,
                "reason": it["reason"],
                "context": "(본문에서 위치를 찾지 못했습니다 — AI가 원문과 다르게 돌려줌)",
                "occurrence_index": 0,
                "_order": (float("inf"), 0),
            })
            continue

        # 문서 앞쪽부터 센 누적 출현 순번 — hits 가 이미 문서 순서대로다.
        for n, (para_no, idx) in enumerate(hits, start=1):

            if (target, para_no, idx) in placed:
                continue

            placed.add((target, para_no, idx))

            findings.append({
                "kind": "typo",
                "wrong": target,
                "correct": target_fix,
                "reason": it["reason"],
                "context": termScanner._make_context(paragraphs[para_no], idx, idx + len(target)),
                "occurrence_index": n,
                "_order": (para_no, idx),
            })

    findings.sort(key=lambda f: f["_order"])

    for f in findings:
        del f["_order"]

    return findings


# ============================================================
# 4) 진입점
# ============================================================

def scan_paragraphs(paragraphs, on_progress=None):
    """문서 전체를 AI로 검사한다. 한글(COM)은 건드리지 않는다(워커 스레드용).

    on_progress(done, total): 진행 알림(선택) — 긴 문서를 여러 번 나눠 보낼 때
                              몇 번째인지 알려준다. 워커 스레드에서 불리므로 화면을
                              직접 만지지 말고 값만 저장할 것.

    반환: (findings, error)
        error 가 None 이 아니면 AI 호출에 문제가 있었다는 뜻이다. 그 전까지
        찾은 findings 는 함께 돌려주므로 호출 쪽에서 둘 다 보여줄 수 있다.
    """

    if not is_internal_release():                 # 공개용에는 AI 검사가 없다
        return [], _INTERNAL_LLM_ERROR

    chunks = _make_requests(paragraphs)
    total = len(chunks)

    issues = []
    ok = 0
    fails = 0
    consecutive = 0
    last_error = None

    for n, chunk in enumerate(chunks):

        if on_progress:
            on_progress(n, total)

        found, err = _ask_llm(chunk)

        if err:
            fails += 1
            consecutive += 1
            last_error = err
            print(f"⚠️  오타·맞춤법 검사 호출 실패: {err}")

            if consecutive >= MAX_CONSECUTIVE_FAILS:
                break

            continue

        consecutive = 0
        ok += 1
        issues.extend(found or [])

    if on_progress:
        on_progress(total, total)

    findings = _locate(paragraphs, issues)

    if fails:
        if ok == 0:
            return findings, last_error
        return findings, f"일부 구간({fails}/{total})의 AI 검사에 실패했습니다: {last_error}"

    return findings, None
