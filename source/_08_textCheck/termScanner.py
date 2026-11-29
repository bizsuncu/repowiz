# termScanner.py
#
# 용어 검사 사전(termDict.get_rules — docuCheck 서버에서 받은 CSV)의
# "잘못된 용어" 목록을 기준으로, 현재 열려 있는
# 한글 문서를 검사해서 잘못된 용어/바꿀 용어/이유/문맥을 모아서 반환한다.
# 문서를 고치지는 않는다(찾기만 한다).
#
# ------------------------------------------------------------------
# 문서를 읽는 방법 — 한글의 "스캔" API
#
#   hwp.init_scan(...)으로 스캔을 시작하고 hwp.get_text()를 반복
#   호출해서 문단 단위로 텍스트를 받아온다. 이 스캔은 Select(블록선택)
#   와는 별개의 내부 포인터를 쓰는 읽기 전용 API라서, 화면에 아무것도
#   선택되지 않고 캐럿도 움직이지 않는다(깜빡임 없음).
#
#   실제 한글에서 진단으로 확인한 get_text()의 동작:
#     - 첫 문단은 state=2로, 그 문단 텍스트("...\r\n")와 함께 온다.
#     - 다음 문단부터는 state=3("다음 문단")으로 오는데, 새 문단의
#       텍스트가 바로 그 호출에 같이 실려 온다.
#     - state=4/5는 표·글상자 같은 컨트롤 "안으로 들어감/빠져나옴".
#
#   이 방식의 핵심 장점: 우리가 텍스트를 직접 쪼개서 문단 번호를
#   추측하지 않고, 한글이 세는 문단 번호를 그대로 따라간다. 그래서
#   각 검사 결과가 "본문 몇 번 문단"에서 나왔는지 정확히 알 수 있고,
#   결과를 클릭하면 그 문단으로 바로 이동할 수 있다(아래 3) 참고).
#
#   scan_document(hwp) : 문서 처음부터 끝까지 스캔('지금 바로 검사').
#   scan_nearby(hwp)   : 커서가 있는 문단 + 앞 2개 문단만 스캔(자동검사).
#                         필요한 문단까지만 읽고 멈춘다.
#
#   스캔이 실패하면 예전 방식(GetTextFile로 문서 전체를 텍스트로 읽기)
#   으로 후퇴한다 — 이때는 문단 번호를 알 수 없으므로, 그 결과들은
#   클릭 시 예전처럼 문서 처음부터 찾아가는 방식으로 이동한다.
# ------------------------------------------------------------------
#
# 사용 예:
#
#     import termScanner
#     findings = termScanner.scan_document(hwp)        # 지금 바로 검사(문서 전체)
#     findings = termScanner.scan_nearby(hwp)           # 자동검사(근처 문단만)
#     for f in findings:
#         print(f["context"], f["wrong"], "->", f["correct"], f["reason"])
#
#     # 팝업에서 특정 결과를 클릭했을 때
#     termScanner.jump_to_occurrence(hwp, f)
#
# 각 결과(finding)의 키:
#     wrong, correct, reason, context
#     occurrence_index : 문서 전체에서 이 용어가 몇 번째 출현인지(1부터)
#                        — 예비 이동 방식(문서 처음부터 찾기)용.
#                        scan_document 결과에만 들어 있고, scan_nearby
#                        결과는 None이다(자동검사가 매 회차 문서 앞부분을
#                        다시 읽지 않도록). None인 결과가 예비 이동이
#                        필요해지면 클릭한 그 순간에 계산한다
#                        (_resolve_occurrence_index 참고).
#     para             : 본문 문단 번호(한글 기준, 0부터). 표 안 등
#                        본문이 아닌 곳에서 찾았거나 알 수 없으면 None
#     nth_in_para      : 그 문단 안에서 이 용어가 몇 번째인지(1부터)
#     near_para        : (scan_nearby 결과만) 검사할 때 커서가 있던 문단
#                        번호 — 표 안 결과처럼 para가 None일 때, 클릭 시
#                        이 근처에서부터 찾아간다(_jump_near).
#     kind             : 날짜·요일 결과 "date", 계산식 결과 "calc",
#                        공공언어 바로 쓰기 결과 "public_lang"
#                        (용어 결과는 팝업에서 "term"을 붙인다)
#     grade            : (public_lang 결과만) 처리 등급 — 오류(수정) 등
# ------------------------------------------------------------------

# 검사할 용어 목록: docuCheck 서버에서 받아 저장한 CSV(term_rules.csv).
# CSV가 없으면 용어 검사는 하지 않는다(termDict.py 참고).
from . import termDict   # 같은 폴더의 termDict.py (get_rules / has_rules 사용)

# 날짜·요일 불일치 검사(규칙 기반) — 용어 검사와 함께 항상 돈다.
# 용어 사전(CSV)이 없어도 날짜·요일 검사는 한다.
from . import dateCheck  # 같은 폴더의 dateCheck.py

# 계산식 검사(규칙 기반: 한 줄 계산식·총계와 내역·기간 일수) — 설정창에서
# '계산식 검사'를 켰을 때 "지금 바로 검사"에서만 돈다(자동검사에는 넣지 않는다).
from _10_calcCheck import calcCheck   # _10_calcCheck 폴더의 calcCheck.py

# '공공언어 바로 쓰기' 검사(국립국어원 자료 기반 별도 사전) — 설정창에서
# '공공언어 바로 쓰기'를 켰을 때 "지금 바로 검사"에서 돈다.
# 결과는 용어 결과와 같은 모양이고, 구분용으로 "source": "public_lang"이 붙는다.
from . import publicLangDict   # 같은 폴더의 publicLangDict.py

# 문맥(앞뒤 글자)을 몇 자까지 보여줄지
CONTEXT_CHARS = 12

# 예비 이동 방식(문서 처음부터 찾기)의 시도 상한(무한루프 방지)
MAX_JUMP_ATTEMPTS = 500

# scan_nearby()가 기본으로 검사할 범위 — 커서가 있는 문단 기준으로
# 앞으로 몇 문단, 뒤로 몇 문단까지. (현재 커서가 있는 문단 + 그 앞
# 2개 문단만 본다 — 뒤 문단은 아직 쓰지 않은 내용이라 검사하지 않는다.)
NEARBY_BEFORE_PARAS = 4
NEARBY_AFTER_PARAS = 2

# init_scan()의 range 플래그.
#   시작: scanSposSpecified(0x0010) 지정 위치 / scanSposDocument(0x0070) 문서 시작
#   끝  : scanEposDocument(0x0007) 문서 끝 — 범위는 열어두고 필요한
#         문단까지 읽으면 우리가 먼저 멈춘다.
#   방향: scanForward(0x0000)
_SCAN_RANGE_FROM_SPECIFIED = 0x0010 | 0x0007
_SCAN_RANGE_WHOLE_DOCUMENT = 0x0070 | 0x0007

# init_scan()의 option — 공식 기본값이자 "모든 컨트롤 대상"인 0x07.
_SCAN_OPTION = 0x07
_SCAN_OPTION_BODY_ONLY = _SCAN_OPTION   # (예전 이름 — 진단 스크립트 호환용)

# get_text() 호출 횟수 안전장치
_MAX_GET_TEXT_CALLS = 1_000_000

# get_text()의 상태값
_ST_NONE = 0          # 텍스트 정보 없음
_ST_LIST_END = 1      # 리스트의 끝
_ST_TEXT = 2          # 일반 텍스트
_ST_NEXT_PARA = 3     # 다음 문단 (새 문단 텍스트가 같이 옴)
_ST_ENTER_CTRL = 4    # 컨트롤(표 등) 안으로 들어감
_ST_EXIT_CTRL = 5     # 컨트롤에서 빠져나옴


# ============================================================
# 1) 문서 읽기
# ============================================================

def _get_full_text(hwp):
    """(예비용) 문서 전체를 텍스트로 통째로 읽어온다. 스캔 API가
    실패했을 때만 쓴다. 완전 읽기전용."""

    try:
        text = hwp.GetTextFile("TEXT", "")
        if text:
            return text
    except Exception:
        pass

    try:
        text = hwp.GetTextFile(Format="TEXT", Option="")
        if text:
            return text
    except Exception:
        pass

    try:
        text = hwp.get_text_file("TEXT", "")
        if text:
            return text
    except Exception:
        pass

    print(
        "❌ 문서 텍스트 읽기 실패: GetTextFile 호출이 모두 실패했습니다. "
        "이 pyhwpx/한글 버전에서의 정확한 호출 방식을 확인해 주세요."
    )
    return ""


def _split_paragraphs(full_text):
    """(예비용) GetTextFile 결과를 문단 단위로 나눈다. 빈 문단은 뺀다."""
    raw = full_text.replace("\r\n", "\n").split("\n")
    return [p for p in raw if p.strip()]


def _clean(text):
    """문단 끝의 줄바꿈을 떼고, 혹시 안에 섞인 줄바꿈은 공백으로."""
    text = text.rstrip("\r\n")
    return text.replace("\r\n", " ").replace("\n", " ")


def _scan_segments(hwp, start_para=0, max_body_paragraphs=None):
    """한글 스캔 API로 문서를 읽어서, 문서 순서대로
    [(본문 문단 번호 또는 None, 텍스트), ...] 목록을 돌려준다.

    start_para=None이면 문서 맨 처음부터, 정수이면 (커서가 있는 리스트
    기준) 그 문단의 처음부터 읽는다.

    max_body_paragraphs: 본문 문단을 이 개수만큼 읽으면 멈춘다
    (None이면 문서 끝까지).

    표·글상자 같은 컨트롤 안의 텍스트(state 4~5 사이)는 본문 문단 번호를
    매길 수 없으므로 None으로 표시한다 — 그 안에서도 용어 검사는 하지만,
    클릭 시 이동은 예비 방식(처음부터 찾기)을 쓴다. 컨트롤 안의 "다음
    문단"은 본문 문단 번호를 올리지 않는다.

    실패하면 None.
    """

    if max_body_paragraphs is not None and max_body_paragraphs <= 0:
        return []

    try:
        if start_para is None:
            ok = hwp.init_scan(option=_SCAN_OPTION, range=_SCAN_RANGE_WHOLE_DOCUMENT)
            body_para = 0
        else:
            ok = hwp.init_scan(
                option=_SCAN_OPTION,
                range=_SCAN_RANGE_FROM_SPECIFIED,
                spara=start_para,
                spos=0,
            )
            body_para = start_para
    except Exception as e:
        print(f"⚠️ init_scan 호출 실패: {e}")
        return None

    if not ok:
        return None

    segments = []          # [[para_or_None, [chunks]], ...]
    depth = 0              # 컨트롤 중첩 깊이(0이면 본문)
    body_seen = 1          # 지금까지 읽기 시작한 본문 문단 수

    def open_segment(para):
        segments.append([para, []])

    open_segment(body_para)

    try:
        for _ in range(_MAX_GET_TEXT_CALLS):

            state, text = hwp.get_text()

            if state in (_ST_NONE, _ST_LIST_END) or state >= 100:
                break

            if state == _ST_ENTER_CTRL:
                depth += 1
                open_segment(None)
                # state=4의 텍스트는 바로 다음 state=2에서 똑같이 다시
                # 오므로(pyhwpx 문서 예제) 중복을 피하려고 버린다.
                continue

            if state == _ST_EXIT_CTRL:
                depth = max(0, depth - 1)
                open_segment(body_para if depth == 0 else None)

            elif state == _ST_NEXT_PARA:
                if depth == 0:
                    if max_body_paragraphs is not None and body_seen >= max_body_paragraphs:
                        break
                    body_seen += 1
                    body_para += 1
                    open_segment(body_para)
                else:
                    open_segment(None)

            if text:
                segments[-1][1].append(text)

    except Exception as e:
        print(f"⚠️ 문서 스캔(get_text) 중 오류: {e}")
        segments = None

    finally:
        try:
            hwp.release_scan()
        except Exception:
            pass

    if segments is None:
        return None

    return [(para, _clean("".join(chunks))) for para, chunks in segments]


def _make_context(para_text, start, end):
    """매치된 용어 앞뒤로 CONTEXT_CHARS만큼의 문맥을 잘라서
    '…앞문맥[용어]뒷문맥…' 형태의 문자열로 만든다."""

    left = max(0, start - CONTEXT_CHARS)
    right = min(len(para_text), end + CONTEXT_CHARS)

    prefix = "…" if left > 0 else ""
    suffix = "…" if right < len(para_text) else ""

    return (
        f"{prefix}{para_text[left:start]}"
        f"[{para_text[start:end]}]"
        f"{para_text[end:right]}{suffix}"
    )


# ============================================================
# 2) 용어 찾기
# ============================================================

def _scan_segments_for_terms(segments, occurrence_counters=None,
                             terms=True, dates=True, calc=False,
                             public_lang=False, public_grades=None):
    """[(para, text), ...]에서 용어 사전(termDict.get_rules)의 잘못된 용어를 찾아
    findings를 만든다.

    terms / dates / calc: 용어 · 날짜요일 · 계산식 검사를 할지(기본: 용어+날짜요일).
    public_lang: '공공언어 바로 쓰기' 검사를 할지(기본: 안 함).
    public_grades: 공공언어 검사에서 볼 처리 등급 목록(None이면 전부)
                   예: ("오류(수정)", "확인 필요(문맥)")

    occurrence_counters: {wrong: 이 구간 시작 전까지의 누적 출현 횟수}.
    nth_in_para는 같은 문단 번호를 가진 조각들을 이어서 센다(문단 중간에
    표가 끼어 있어 한 문단이 여러 조각으로 나뉘어도 맞게 세도록).
    """

    occurrence_counters = dict(occurrence_counters or {})
    in_para_counters = {}   # {(para, wrong): count}
    para_offsets = {}       # {para: 같은 문단의 앞 조각들 글자 수 합}
    para_years = {}         # {para: 그 문단에서 마지막으로 나온 연도} — 날짜 검사용
    findings = []
    rules = termDict.get_rules() if terms else []   # 비어 있어도 날짜·요일 검사는 한다

    def add_rule_findings(kind, errors, para, text, offset, extra=None):
        """dateCheck / calcCheck / publicLangDict 결과를 finding 으로 바꿔 붙인다."""
        for e in errors:
            wrong = e["wrong"]
            occurrence_counters[wrong] = occurrence_counters.get(wrong, 0) + 1
            nth = None
            if para is not None:
                key = (para, wrong)
                in_para_counters[key] = in_para_counters.get(key, 0) + 1
                nth = in_para_counters[key]
            f = {
                "wrong": wrong,
                "correct": e["correct"],
                "reason": e["reason"],
                "context": _make_context(text, e["start"], e["end"]),
                "occurrence_index": occurrence_counters[wrong],
                "para": para,
                "nth_in_para": nth,
                "pos_in_para": (offset + e["start"]) if para is not None else None,
            }
            if kind is not None:
                f["kind"] = kind
            if e.get("grade"):
                f["grade"] = e["grade"]
            if extra:
                f.update(extra)
            findings.append(f)

    prev_body = None   # 바로 앞 본문 문단 (문단 번호, 글자) — 두 문단에 걸친 계산식용

    for para, text in segments:

        if not text:
            continue

        # 한 문단이 표 때문에 여러 조각으로 나뉘어 온 경우, 뒤 조각의
        # 글자 위치를 문단 처음 기준으로 맞추기 위한 보정값.
        offset = para_offsets.get(para, 0) if para is not None else 0
        if para is not None:
            para_offsets[para] = offset + len(text)

        term_spans = []   # 이 조각에서 용어 사전이 잡은 구간 — 공공언어와 겹치면 용어 사전 우선

        for rule in rules:

            wrong = rule.get("wrong", "")
            if not wrong:
                continue

            correct = rule.get("correct", "")
            reason = rule.get("reason", "") or ""

            start = 0
            while True:

                idx = text.find(wrong, start)
                if idx == -1:
                    break

                occurrence_counters[wrong] = occurrence_counters.get(wrong, 0) + 1

                nth = None
                if para is not None:
                    key = (para, wrong)
                    in_para_counters[key] = in_para_counters.get(key, 0) + 1
                    nth = in_para_counters[key]

                findings.append({
                    "wrong": wrong,
                    "correct": correct,
                    "reason": reason,
                    "context": _make_context(text, idx, idx + len(wrong)),
                    "occurrence_index": occurrence_counters[wrong],
                    "para": para,
                    "nth_in_para": nth,
                    # 문단 안에서의 글자 위치(대략값 — 정렬용).
                    "pos_in_para": (offset + idx) if para is not None else None,
                })
                term_spans.append((idx, idx + len(wrong)))

                start = idx + len(wrong)

        # ── 공공언어 바로 쓰기 (별도 사전 — publicLangDict) ──
        # 용어 사전이 이미 잡은 자리와 겹치는 결과는 버린다(기관 용어 사전 우선).
        if public_lang:
            pl_errors = []
            for h in publicLangDict.scan_text(text, grades=public_grades):
                if any(h["start"] < te and ts < h["end"] for ts, te in term_spans):
                    continue
                pl_errors.append({
                    "wrong": h["found"],
                    "correct": h["suggest"],
                    "reason": f"[{h['grade']}] {h['memo']}",   # 팝업이 (공공언어)를 앞에 붙인다
                    "start": h["start"], "end": h["end"],
                    "grade": h["grade"],
                })
            add_rule_findings("public_lang", pl_errors, para, text, offset,
                              extra={"source": "public_lang"})

        # ── 날짜·요일 불일치 (용어 사전과 상관없이) ──
        # 연도 없는 날짜는 같은 문단 앞쪽의 연도를 쓴다. 표 때문에 한 문단이
        # 여러 조각으로 오면 앞 조각의 연도를 이어받는다(문단 번호를 모르면 조각 단위).
        if dates:
            prev_year = para_years.get(para) if para is not None else None
            date_errors, last_year = dateCheck.find_date_errors(text, prev_year)
            if para is not None:
                para_years[para] = last_year
            add_rule_findings("date", date_errors, para, text, offset)

        # ── 계산식 (한 줄 계산식 · 총계와 내역 · 기간 일수) ──
        if calc:
            add_rule_findings("calc", calcCheck.find_calc_errors(text), para, text, offset)
            # 두 문단에 걸친 계산식(앞 문단이 × 로 끝나거나 이 문단이 = 로 시작) —
            # 바로 앞 본문 문단과 이어서 본다. 결과는 이 문단 위치로 표시한다.
            if (para is not None and prev_body is not None and prev_body[0] == para - 1
                    and offset == 0):
                add_rule_findings("calc", calcCheck.find_formula_across(prev_body[1], text),
                                  para, text, offset)
        if para is not None:
            prev_body = (para, text)

    return findings


def _distance_from_cursor(finding, cur_para, cur_pos):
    """커서에서 얼마나 가까운지를 나타내는 정렬 키(작을수록 가깝다).

    1순위: 문단 거리 — 커서가 있는 문단이 가장 가깝고, 바로 앞 문단,
           그 앞 문단 순.
    2순위: 같은 문단 안에서의 거리
           - 커서가 있는 문단: 커서 위치와의 글자 수 차이
           - 커서보다 앞 문단: 문단 끝 쪽(커서에 가까운 쪽)일수록 위로
           - 커서보다 뒤 문단: 문단 앞쪽일수록 위로
    문단 번호를 모르는 결과(표 안 등)는 맨 아래.
    """

    para = finding.get("para")
    if para is None:
        return (float("inf"), 0)

    pos = finding.get("pos_in_para") or 0

    if para == cur_para:
        return (0, abs(pos - cur_pos))
    if para < cur_para:
        return (cur_para - para, -pos)
    return (para - cur_para, pos)


def _scan_paragraphs(paragraphs, occurrence_counters=None, **checks):
    """(호환용) 문단 문자열 목록 — 문단 번호를 모르는 경우."""
    return _scan_segments_for_terms([(None, p) for p in paragraphs], occurrence_counters, **checks)


def _scan_document_fallback(hwp, **checks):
    """스캔 API가 실패했을 때의 예비 경로: GetTextFile로 전체를 읽는다.
    문단 번호를 알 수 없으므로 para=None인 결과가 나온다."""

    full_text = _get_full_text(hwp)
    if not full_text:
        return []
    return _scan_paragraphs(_split_paragraphs(full_text), **checks)


def scan_document(hwp, terms=True, dates=True, calc=False,
                  public_lang=False, public_grades=None):
    """
    문서 전체를 검사한다('지금 바로 검사'). 화면/캐럿에 영향 없음.

    public_lang=True이면 '공공언어 바로 쓰기' 검사도 한다(결과 kind="public_lang").
    public_grades: 공공언어 검사에서 볼 처리 등급(None이면 전부).

    반환(문서 순서대로): [
        {
            "wrong": "근로자", "correct": "노동자", "reason": "...",
            "context": "…문단 속 [근로자] 주변 글자…",
            "occurrence_index": 1,
            "para": 12,          # 본문 문단 번호(모르면 None)
            "nth_in_para": 1,
        },
        ...
    ]
    """

    if hwp is None:
        return []

    checks = {"terms": terms, "dates": dates, "calc": calc, "public_lang": public_lang}
    if not any(checks.values()):
        return []
    checks["public_grades"] = public_grades

    # 용어 사전이 없어도 날짜·요일·계산식 검사는 해야 하므로 문서는 읽는다.
    if terms and not termDict.has_rules():
        print("⚠️ 용어 사전이 없습니다 — 용어 검사는 건너뜁니다.")
    if public_lang and not publicLangDict.has_rules():
        print("⚠️ 공공언어 사전이 없습니다 — 공공언어 검사는 건너뜁니다.")

    segments = _scan_segments(hwp, start_para=None)

    if segments is None:
        print("⚠️ 문서 스캔 실패 — 예전 방식(전체 텍스트 읽기)으로 검사합니다.")
        return _scan_document_fallback(hwp, **checks)

    return _scan_segments_for_terms(segments, **checks)


# ============================================================
# 2-1) 커서 근처만 검사 (자동검사용)
# ============================================================

def _get_pos_raw(hwp):
    """hwp.get_pos() -> (List, Para, Pos). 0-based, List=0이 본문
    (pyhwpx 소스로 확인). 버전 차이에 대비해 몇 가지 방식을 시도."""

    try:
        pos = hwp.get_pos()
        return int(pos[0]), int(pos[1]), int(pos[2])
    except Exception:
        pass

    try:
        pos = hwp.GetPos()
        return int(pos[0]), int(pos[1]), int(pos[2])
    except Exception:
        pass

    for getter in (getattr(hwp, "get_pos", None), getattr(hwp, "GetPos", None)):
        if getter is None:
            continue
        try:
            pos = getter()
            return int(pos.List), int(pos.Para), int(pos.Pos)
        except Exception:
            pass

    return None


# 자동검사를 건너뛴 이유(같은 이유로 매 회차 콘솔이 도배되지 않도록,
# 이유가 바뀔 때만 한 번 출력한다).
_last_skip_reason = None


def _skip(reason):
    """이번 회차 자동검사를 건너뛴다(None 반환). 같은 이유가 연속되면
    메시지는 처음 한 번만 출력한다."""

    global _last_skip_reason

    if reason != _last_skip_reason:
        print(f"ℹ️ 자동검사 건너뜀: {reason}")
        _last_skip_reason = reason

    return None


def scan_nearby(hwp, before=NEARBY_BEFORE_PARAS, after=NEARBY_AFTER_PARAS,
                public_lang=False, public_grades=None):
    """
    자동검사용 — 커서가 있는 문단 기준으로 앞 before개, 뒤 after개
    문단만 검사한다. 필요한 문단까지만 스캔하고 멈춘다.

    public_lang=True이면 같은 문단으로 '공공언어 바로 쓰기' 검사도 한다
    (결과 kind="public_lang"). public_grades로 볼 처리 등급을 정한다 —
    자동검사는 termCheckPopup에서 '꼭 고칠 것'(오류·확인 필요)만 넘긴다.
    문단은 용어 검사용으로 이미 읽은 것을 그대로 쓰므로 한글 COM 호출은
    늘지 않는다(문자열 검사만 문단당 1ms 안팎 늘어남).

    근처 문단을 정할 수 없는 경우 — 커서가 본문이 아닌 곳(표·글상자·
    머리말·각주 등, List≠0)에 있거나, 커서 위치를 못 읽었거나, 스캔이
    실패한 경우 — 에는 문서 전체를 대신 검사하지 않고 None을 돌려준다
    ("이번 회차는 건너뜀"). 호출 쪽(termCheckPopup)은 None이면 팝업을
    이전 결과 그대로 둔다. 본문으로 돌아오면 다음 회차부터 다시 검사한다.

    반환: findings 리스트, 또는 건너뛸 때 None.
    """

    global _last_skip_reason

    if hwp is None:
        return []

    # 용어 사전이 없어도 날짜·요일 검사는 하므로 건너뛰지 않는다.

    raw = _get_pos_raw(hwp)

    if raw is None:
        return _skip("커서 위치(get_pos)를 읽지 못했습니다.")

    list_id, cur_para, _char_pos = raw

    if list_id != 0:
        return _skip(
            "커서가 본문이 아닌 곳(표·글상자·머리말·각주 등)에 있습니다. "
            "본문으로 돌아오면 다시 검사합니다."
        )

    cur_para = max(0, cur_para)
    start_para = max(0, cur_para - before)
    window_count = (cur_para - start_para) + max(0, after) + 1

    window = _scan_segments(hwp, start_para=start_para, max_body_paragraphs=window_count)

    if window is None:
        return _skip("근처 문단을 읽지(스캔) 못했습니다.")

    # 정상적으로 검사했으므로, 다음에 다시 건너뛰게 되면 메시지를 또 보여준다.
    _last_skip_reason = None

    findings = _scan_segments_for_terms(window, public_lang=public_lang,
                                        public_grades=public_grades)

    # occurrence_index(문서 전체 기준 번호)는 여기서 계산하지 않는다.
    # 예전에는 이 번호를 맞추려고 매 회차 "문서 처음 ~ 검사 구간 앞"까지
    # 추가로 스캔했는데, 커서가 문서 뒤쪽일수록 매번 문서 대부분을 다시
    # 읽게 되어 자동검사 부담의 대부분을 차지했다. 이 번호는 클릭 시
    # "예비 이동"(문서 처음부터 찾기)에만 쓰이고, 그마저 표 안 결과이거나
    # 바로 이동 확인에 실패했을 때뿐이라 — 그 경우에만 클릭한 순간에
    # 계산한다(_resolve_occurrence_index). 이제 자동검사는 문서 길이와
    # 상관없이 매 회차 근처 문단만 읽는다.
    for f in findings:
        f["occurrence_index"] = None
        f["near_para"] = cur_para

    # 팝업에서 커서에 가까운 결과가 위에 오도록 정렬한다(지금 막 쓰고
    # 있는 곳의 문제를 먼저 보이게). 클릭 이동에 쓰는 정보(para,
    # nth_in_para, context)는 각 결과에 그대로 있으므로 순서를 바꿔도
    # 이동에는 영향이 없다. "지금 바로 검사"(scan_document)는 문서 순서
    # 그대로 둔다.
    findings.sort(key=lambda f: _distance_from_cursor(f, cur_para, _char_pos))

    return findings


# ============================================================
# 3) 결과를 클릭했을 때의 이동
# ============================================================

def _find_forward(hwp, wrong):
    try:
        return hwp.find(wrong, direction="Forward")
    except TypeError:
        return hwp.find(wrong)


# 바로 이동할 때, 검사 후 문서가 바뀌어 문단 번호가 밀렸을 수 있으므로
# 원래 문단 번호 앞뒤로 이만큼의 문단을 읽어서 "같은 문맥"을 찾는다.
JUMP_SEARCH_RADIUS = 20

# 표·글상자 안 결과(문단 번호 없음)를 근처에서 찾아갈 때 읽는 범위 — 자동검사가
# 본 범위(커서 앞 NEARBY_BEFORE_PARAS ~ 뒤 NEARBY_AFTER_PARAS 문단)에 1문단씩 여유.
# 이 시작점부터 '찾기'를 반복하므로 좁을수록 거쳐 가는 단어가 적다.
JUMP_NEAR_BEFORE = NEARBY_BEFORE_PARAS + 1
JUMP_NEAR_AFTER = NEARBY_AFTER_PARAS + 1


def _locate_by_context(hwp, finding):
    """결과의 원래 문단 번호 주변(±JUMP_SEARCH_RADIUS)을 스캔 API로 읽어서,
    같은 용어 + 같은 앞뒤 문맥을 가진 출현을 찾는다. 원래 번호에 가장
    가까운 것을 (문단 번호, 문단 내 순번)으로 돌려준다. 못 찾으면 None.

    문단 번호만 믿고 이동하면, 검사 뒤 위쪽에 문단을 추가/삭제했을 때
    "다른 문단의 같은 단어"로 가버릴 수 있어서 내용으로 확인하는 것이다.
    (스캔 API는 화면/캐럿에 영향이 없다.)
    """

    para = int(finding["para"])
    wrong = finding.get("wrong", "")
    context = finding.get("context", "")

    start = max(0, para - JUMP_SEARCH_RADIUS)
    count = (para - start) + JUMP_SEARCH_RADIUS + 1

    segments = _scan_segments(hwp, start_para=start, max_body_paragraphs=count)
    if not segments:
        return None

    candidates = []
    in_para = {}

    for p, text in segments:
        if p is None or not text:
            continue
        pos = 0
        while True:
            idx = text.find(wrong, pos)
            if idx == -1:
                break
            in_para[p] = in_para.get(p, 0) + 1
            if _make_context(text, idx, idx + len(wrong)) == context:
                candidates.append((abs(p - para), p, in_para[p]))
            pos = idx + len(wrong)

    if not candidates:
        return None

    candidates.sort()
    _, best_para, best_nth = candidates[0]
    return best_para, best_nth


def _jump_direct(hwp, finding):
    """문단 번호로 바로 이동한다.

    1) 그 문단 근처로 캐럿을 먼저 옮기고(클릭했으니 어차피 이동한다 —
       이렇게 해야 스캔이 본문 기준으로 동작한다)
    2) 주변 문단을 읽어 같은 문맥의 출현이 실제로 몇 번 문단 몇 번째인지
       확인한 뒤(_locate_by_context)
    3) 그 문단 맨 앞에서 그 순번만큼만 찾아서 단어를 선택한다.
    4) 도착한 곳이 정말 그 문단인지 다시 확인한다.

    어느 단계든 실패하면 False(→ 예비 방식: 문서 처음부터 찾기).
    """

    para = finding.get("para")
    wrong = finding.get("wrong", "")

    if para is None or not wrong:
        return False

    try:
        hwp.set_pos(0, int(para), 0)
    except Exception as e:
        print(f"⚠️ 문단 {para}번으로 이동 실패: {e}")
        return False

    located = _locate_by_context(hwp, finding)
    if located is None:
        return False

    target_para, nth = located

    try:
        hwp.set_pos(0, target_para, 0)
    except Exception as e:
        print(f"⚠️ 문단 {target_para}번으로 이동 실패: {e}")
        return False

    for _ in range(nth):
        try:
            if not _find_forward(hwp, wrong):
                return False
        except Exception as e:
            print(f"⚠️ '{wrong}' 찾기 실패: {e}")
            return False

    pos = _get_pos_raw(hwp)
    return pos is not None and pos[0] == 0 and pos[1] == target_para


def _jump_near(hwp, finding):
    """문단 번호가 없는 결과(표·글상자 안 등)를 '문서 처음'이 아니라 결과 근처에서
    찾아간다. 자동검사 결과에는 검사할 때 커서가 있던 문단(near_para)이 있으므로,
    그 앞 JUMP_NEAR_BEFORE 문단부터 읽어서 같은 문맥의 출현이 몇 번째인지 세고,
    그 자리부터 그 횟수만큼만 찾는다(문서 처음부터 같은 단어를 하나하나 거쳐
    가는 모습이 보이지 않게).

    한글의 '찾기'도 표 안까지 문서 순서대로 찾으므로, 스캔 순서로 센 번호와 같다.
    실패하면 False(→ 예비 방식: 문서 처음부터 찾기).
    """

    ref = finding.get("near_para")
    wrong = finding.get("wrong", "")
    context = finding.get("context", "")

    if ref is None or not wrong:
        return False

    ref = int(ref)
    start = max(0, ref - JUMP_NEAR_BEFORE)
    count_paras = (ref - start) + JUMP_NEAR_AFTER + 1

    try:
        hwp.set_pos(0, start, 0)          # 스캔이 본문 기준으로 동작하도록 먼저 옮긴다
    except Exception as e:
        print(f"⚠️ 문단 {start}번으로 이동 실패: {e}")
        return False

    segments = _scan_segments(hwp, start_para=start, max_body_paragraphs=count_paras)
    if not segments:
        return False

    count = 0
    last_body_para = start
    candidates = []   # (기준 문단과의 거리, start부터 센 번호)

    for para, text in segments:
        if para is not None:
            last_body_para = para
        approx_para = para if para is not None else last_body_para
        if not text:
            continue
        pos = 0
        while True:
            idx = text.find(wrong, pos)
            if idx == -1:
                break
            count += 1
            if _make_context(text, idx, idx + len(wrong)) == context:
                candidates.append((abs(approx_para - ref), count))
            pos = idx + len(wrong)

    if not candidates:
        return False

    candidates.sort()
    nth = candidates[0][1]

    try:
        hwp.set_pos(0, start, 0)
    except Exception as e:
        print(f"⚠️ 문단 {start}번으로 이동 실패: {e}")
        return False

    for _ in range(nth):
        try:
            if not _find_forward(hwp, wrong):
                return False
        except Exception as e:
            print(f"⚠️ '{wrong}' 찾기 실패: {e}")
            return False

    return True


def _jump_by_occurrence(hwp, finding):
    """예비 방식: 문서 맨 처음부터 occurrence_index번째까지 찾아간다."""

    wrong = finding.get("wrong", "")
    target_index = finding.get("occurrence_index", 1)

    if not wrong or not isinstance(target_index, int) or target_index < 1:
        return False

    try:
        hwp.MoveDocBegin()
    except Exception as e:
        print(f"❌ 문서 처음으로 이동 실패: {e}")
        return False

    for attempt in range(MAX_JUMP_ATTEMPTS):

        try:
            found = _find_forward(hwp, wrong)
        except Exception as e:
            print(f"⚠️ '{wrong}' 찾기 실패: {e}")
            return False

        if not found:
            print(
                f"⚠️ '{wrong}'의 {target_index}번째 출현을 찾지 못했습니다 "
                "(그 사이 문서 내용이 바뀌었을 수 있습니다)."
            )
            return False

        if attempt + 1 == target_index:
            return True

    print(f"⚠️ '{wrong}' 찾기 시도 횟수를 초과했습니다.")
    return False


def _resolve_occurrence_index(hwp, finding):
    """occurrence_index가 없는 결과(자동검사 결과)를 예비 방식으로 이동해야
    할 때, 클릭한 그 순간에 문서를 한 번 스캔해서 "문서 전체에서 몇 번째
    출현인지"를 구한다.

    같은 용어 + 같은 앞뒤 문맥을 가진 출현을 찾는데, 그런 곳이 여러 개면
    결과가 있던 문단(para, 표 안 결과는 검사 당시 커서 문단 near_para)에
    가장 가까운 것을 고른다. 표 안 텍스트는 그 표가 들어 있는 본문 문단
    위치로 계산한다. 지금 문서 기준으로 세므로, 검사 뒤 앞쪽에 같은 용어를
    더 써 넣었어도 맞게 센다. 못 찾으면 None.
    """

    wrong = finding.get("wrong", "")
    context = finding.get("context", "")
    if not wrong:
        return None

    ref = finding.get("para")
    if ref is None:
        ref = finding.get("near_para")

    segments = _scan_segments(hwp, start_para=None)
    if segments is None:
        full_text = _get_full_text(hwp)
        segments = [(None, p) for p in _split_paragraphs(full_text)] if full_text else []

    count = 0
    last_body_para = 0
    candidates = []   # (문단 거리, 문서 전체 기준 번호)

    for para, text in segments:

        if para is not None:
            last_body_para = para
        approx_para = para if para is not None else last_body_para

        if not text:
            continue

        pos = 0
        while True:
            idx = text.find(wrong, pos)
            if idx == -1:
                break
            count += 1
            if _make_context(text, idx, idx + len(wrong)) == context:
                dist = abs(approx_para - ref) if ref is not None else 0
                candidates.append((dist, count))
            pos = idx + len(wrong)

    if not candidates:
        return None

    candidates.sort()
    return candidates[0][1]


def jump_to_occurrence(hwp, finding):
    """
    사용자가 팝업에서 결과를 클릭했을 때만 호출한다.

    1) 결과에 본문 문단 번호(para)가 있으면 그 문단으로 바로 이동해서
       해당 용어를 선택한다(대부분 여기서 끝난다).
    1-1) 문단 번호가 없는 자동검사 결과(표·글상자 안)는 검사 때 커서가
       있던 문단(near_para) 근처에서부터 찾아간다(_jump_near).
    2) 문단 번호가 없거나(표 안, 오타 검사 결과 등) 바로 이동 확인에
       실패하면, 예비 방식으로 문서 처음부터 occurrence_index번째까지
       찾아간다. 자동검사 결과는 occurrence_index가 없으므로(None) 이때
       문서를 한 번 스캔해서 구한다(_resolve_occurrence_index).

    반환: 성공하면 True, 실패하면 False.
    """

    if hwp is None:
        return False

    # 표 합계 결과: 그 표의 그 칸으로 이동한다.
    if finding.get("table_index") is not None:
        from _10_calcCheck.tableSumCheck import jump_to_cell
        return jump_to_cell(hwp, finding)

    print(f"ℹ️ 결과로 이동: '{finding.get('wrong', '')}' "
          f"(문단={finding.get('para')}, 검사 때 커서 문단={finding.get('near_para')})")

    if finding.get("para") is not None:
        if _jump_direct(hwp, finding):
            return True
        print("⚠️ 바로 이동할 위치를 확인하지 못해(문서가 바뀌었을 수 있음) 처음부터 찾습니다.")
    elif finding.get("near_para") is not None:
        # 표·글상자 안 결과(자동검사): 문서 처음이 아니라 근처에서 찾아간다.
        if _jump_near(hwp, finding):
            return True
        print("⚠️ 근처에서 위치를 확인하지 못해(문서가 바뀌었을 수 있음) 처음부터 찾습니다.")

    if finding.get("occurrence_index") is None:
        idx = _resolve_occurrence_index(hwp, finding)
        if idx is None:
            print(
                f"⚠️ '{finding.get('wrong', '')}' 결과의 위치를 문서에서 찾지 "
                "못했습니다(검사 뒤 그 부분이 바뀌었을 수 있습니다)."
            )
            return False
        finding = dict(finding, occurrence_index=idx)

    return _jump_by_occurrence(hwp, finding)