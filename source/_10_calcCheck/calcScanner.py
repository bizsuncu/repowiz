# calcScanner.py  — (시험 기능) 문장 속 계산을 AI로 찾아 파이썬으로 검증
#
# "전년(1,200억원) 대비 20% 증액한 1,500억원"처럼 모양이 일정하지 않은 문장 속
# 계산은 규칙(calcCheck)으로 잡기 어렵다. 그래서 일을 나눈다.
#
#   ① AI   : 문단에서 계산이 들어 있는 부분을 찾아 "식"으로 바꾼다(판정은 하지 않는다).
#   ② 파이썬: AI가 돌려준 원문 구절과 결과 숫자가 본문에 정말 있는지,
#             식의 숫자가 본문 숫자에서 나온 것인지 확인한다(지어낸 숫자 차단).
#   ③ 파이썬: 식을 정확히 계산한다(calcCommon.safe_eval — eval 을 쓰지 않음).
#   ④ 파이썬: 문서에 쓴 결과와 다르면 "확인 필요"로 알린다(AI가 세운 식을 함께 보여 줌).
#
# 두 문단(줄)에 걸친 계산도 받는다:
#     "전년 예산은 1,200억원이다." / "올해는 20% 늘어 1,500억원이다."
#   → AI가 돌려준 구절이 한 문단에 없으면, 이웃한 두 문단을 이은 글에서 찾는다.
#     클릭하면 결과 숫자가 있는 문단 쪽으로 이동한다.
#
# AI 는 내부용에서만 쓰며 typoScanner 와 같은 내부망 AI 설정(API KEY·모델)을 쓴다.
# 공개용에는 AI 기능이 없다 — scan_paragraphs() 가 바로 "제공하지 않음"을 돌려준다.
# 스레드 규칙도 typoScanner 와 같다:
#     paragraphs = typoScanner.get_paragraphs(hwp)          # 메인 스레드(한글 COM)
#     findings, error = calcScanner.scan_paragraphs(paragraphs)   # 워커 스레드
#
# 시험용 — 한글 없이 텍스트 파일로 돌려 볼 수 있다(오탐 비율 확인):
#     python -m _10_calcCheck.calcScanner  문서.txt

import json
import re

from _08_textCheck import termScanner
from _08_textCheck import typoScanner as ts   # 내부망 AI 설정·API KEY 를 함께 쓴다
from .calcCommon import (decimals_of, fmt_number, judge, needed_decimals, parse_number,
                         safe_eval, unit_factor)

DEBUG = True
MAX_CHARS_PER_REQUEST = 4000
MAX_CONSECUTIVE_FAILS = 2

SYSTEM_PROMPT = "당신은 대한민국 행정 공문서에서 숫자 계산 관계를 찾아 수식으로 옮기는 도우미입니다."

PROMPT = """아래 [본문]에서 "문장으로 표현된 계산 관계"를 빠짐없이 찾아 수식으로 옮겨 주세요.
계산이 맞는지는 판단하지 마세요. 수식만 정확히 세우면 됩니다.

찾을 것 — 문장 속에 숨어 있는 계산(예시의 숫자는 설명용이며 본문과 무관):
- 증감: "작년(800억원)보다 25% 늘어난 1,000억원"      → expr "800*1.25", result "1,000"
- 증감률: "40건에서 50건으로 25% 증가"              → expr "(50-40)/40*100", result "25"
- 배수: "150명에서 2배 늘어난 300명"               → expr "150*2", result "300"
- 단가×수량: "1인당 30만원씩 100명, 총 3천만원"       → expr "30*100/1000", result "3"
  (결과 단위에 맞춰 환산: 30만원×100명 = 3,000만원 = 3천만원)
- 비중: "전체 500건 중 125건(25%)"                → expr "125/500*100", result "25"
- 누적·합: "상반기 60개소, 하반기 40개소로 누적 100개소" → expr "60+40", result "100"

찾지 말 것:
- "=" 기호로 이미 식이 적혀 있는 것(예: "1,200 + 800 = 2,000") — 다른 검사에서 따로 확인한다.
- 단순히 숫자를 나열한 것, 추정·전망("약", "내외", "이상"), 계산 관계가 없는 숫자.

규칙(매우 중요):
- "text": 계산 관계가 담긴 구절을 본문에서 철자 하나까지 그대로 복사한다(짧을수록 좋다).
  계산 재료와 결과가 두 줄에 나뉘어 있으면 두 줄을 공백 하나로 이어서 적는다.
- "result": 문서에 적힌 결과 숫자를 본문 표기 그대로 복사한다(예: "1,000").
- "expr": 파이썬 산술식. 숫자와 + - * / ( ) 만 쓴다. 쉼표·단위·%기호는 쓰지 않는다.
  결과가 퍼센트면 식도 퍼센트 값이 나오게 *100 을 넣는다.
  식의 숫자는 본문에 있는 숫자를 그대로 쓴다(단위 환산이나 1+비율처럼 꼭 필요한 경우만 변형).
- 본문 전체를 처음부터 끝까지 확인하고, 해당하는 것을 모두 적는다. 없으면 빈 배열 [] 만. 최대 __MAX__개.

아래 형식의 JSON 배열만 출력하세요. 다른 설명은 쓰지 마세요.
[
  {"text": "작년(800억원)보다 25% 늘어난 1,000억원", "expr": "800*1.25", "result": "1,000"}
]

[본문]
__TEXT__"""

MAX_ITEMS = 30


def _debug(msg):
    if DEBUG:
        print(f"[계산검증(AI)] {msg}")


# ============================================================
# 1) AI 호출 (typoScanner 와 같은 설정)
# ============================================================

def _ask_internal(prompt):
    if ts._INTERNAL_LLM_ERROR:
        return None, ts._INTERNAL_LLM_ERROR
    if ts.InternalLlmChat is None:
        return None, "내부망 AI 모듈을 찾을 수 없습니다."
    if not ts.API_KEY:
        return None, "내부망 AI API_KEY를 찾을 수 없습니다.(기본 메뉴 > API KEY에서 설정)"
    try:
        chat = ts.InternalLlmChat(ts.API_KEY, ts._cfg("MODEL_NAME"))
        chat.set_system_prompt(SYSTEM_PROMPT)
        return chat.ask(prompt, stream=False, timeout=ts._cfg("TIMEOUT", 120)), None
    except Exception as e:
        return None, f"내부망 AI 호출 실패: {e}"


def _ask_llm(text):
    if ts._CONFIG_ERROR:
        return None, ts._CONFIG_ERROR
    prompt = PROMPT.replace("__MAX__", str(MAX_ITEMS)).replace("__TEXT__", text)
    return _ask_internal(prompt)


def _parse(raw):
    _debug(f"AI 원래 응답({len(raw or '')}자): {(raw or '')[:600]!r}")
    if not raw or not raw.strip():
        return None, "AI 응답이 비었습니다."
    s = raw.strip().replace("```json", "").replace("```", "")
    a, b = s.find("["), s.rfind("]")
    if a == -1 or b == -1:
        return None, "AI 응답에서 JSON을 찾지 못했습니다."
    try:
        data = json.loads(s[a:b + 1])
    except Exception as e:
        return None, f"AI 응답 JSON 파싱 실패: {e}"
    items = []
    for it in data if isinstance(data, list) else []:
        if isinstance(it, dict) and it.get("text") and it.get("expr") and it.get("result") not in (None, ""):
            items.append({k: str(it.get(k, "")).strip() for k in ("text", "expr", "result")})
    return items, None


# ============================================================
# 2) 파이썬 검증
# ============================================================

_NUM_IN_TEXT = re.compile(r"\d[\d,]*(?:\.\d+)?")
_NUM_IN_EXPR = re.compile(r"\d+(?:\.\d+)?")


def _numbers_in(text):
    return [float(x.replace(",", "")) for x in _NUM_IN_TEXT.findall(text)]


def _expr_numbers_ok(expr, source_numbers):
    """식에 쓴 숫자가 본문 숫자에서 나온 것인지. 허용: 본문 숫자 그대로, ×10^k(단위 환산),
    100·1 같은 상수, 1±p/100 · p/100 (p 는 본문 숫자)."""
    allowed = set()
    for v in source_numbers:
        for k in range(-12, 13):
            allowed.add(round(v * 10 ** k, 9))
        allowed.update({round(1 + v / 100, 9), round(1 - v / 100, 9), round(v / 100, 9)})
    allowed.update({1.0, 100.0, 10.0, 1000.0, 10000.0, 12.0})
    for x in _NUM_IN_EXPR.findall(expr):
        if round(float(x), 9) not in allowed:
            return False, x
    return True, None


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


# AI가 구절을 옮겨 적을 때 흔히 달라지는 것(띄어쓰기, 괄호, 쉼표, 따옴표, 가운뎃점)은
# 무시하고 본문에서 찾는다. 찾으면 본문에 실제로 있는 글자를 그대로 쓴다.
_LOOSE_DROP = re.compile(r"[\s()（）\[\]{}·ㆍ,，'\"’‘“”「」『』<>〈〉]")


def _loose_find(window, text):
    """window 안에서 text 를 느슨하게 찾아, window 에 실제로 있는 해당 부분을 돌려준다."""
    keep, where = [], []
    for k, ch in enumerate(window):
        if not _LOOSE_DROP.match(ch):
            keep.append(ch)
            where.append(k)
    lw = "".join(keep)
    lt = _LOOSE_DROP.sub("", text or "")
    if not lt:
        return None
    pos = lw.find(lt)
    if pos == -1:
        return None
    return window[where[pos]:where[pos + len(lt) - 1] + 1]


def _locate(paragraphs, indices, text):
    """AI 구절이 본문 어디에 있는지 찾는다(띄어쓰기·괄호·쉼표 차이는 무시).
    한 문단 안 → (i, None, 문단글, 본문구절),  이웃한 두 문단에 걸침 → (i, i+1, 이은글, 본문구절)."""
    for i in indices:
        w = _norm(paragraphs[i])
        found = _loose_find(w, text)
        if found:
            return i, None, w, found
    for i in indices:
        if i + 1 < len(paragraphs):
            w = _norm(paragraphs[i]) + " " + _norm(paragraphs[i + 1])
            found = _loose_find(w, text)
            if found:
                return i, i + 1, w, found
    return None


def _jump_target(paragraphs, loc, text, result):
    """클릭했을 때 찾아갈 (문단 번호, 그 문단 안의 글자). 두 문단에 걸친 구절이면
    결과 숫자가 있는 쪽 문단의 부분만 쓴다(한글 '찾기'는 문단을 넘어 찾지 못한다)."""
    i, j, window = loc[:3]
    t = _norm(text)
    if j is None:
        return i, t
    b = len(_norm(paragraphs[i]))
    s = window.find(t)
    part1, part2 = window[s:b].strip(), window[b + 1:s + len(t)].strip()
    if part2 and (_has_number(part2, result) or not part1):
        return j, part2
    return i, part1


def _occurrence(paragraphs, idx, needle):
    """문서 처음부터 셌을 때 paragraphs[idx] 안의 needle 이 몇 번째 출현인지."""
    before = sum(_norm(p).count(needle) for p in paragraphs[:idx])
    return before + 1


_NUM_UNIT_IN_TEXT = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s*(조원|억원|천만원|백만원|십만원|만원|천원|조|억|천만|백만|만|천)?")


def _match_result(text, result):
    """AI가 준 결과값이 본문의 어느 숫자인지 찾는다. 쉼표 차이(1500 / 1,500)와
    단위 환산(AI는 200000000, 본문은 "2억원")을 고려한다.
    반환: (본문 숫자 글자, 단위 배수, 단위) 또는 None."""
    v = parse_number(str(result))
    if v is None:
        return None
    v = abs(v)
    for m in _NUM_UNIT_IN_TEXT.finditer(text):
        n = float(m.group(1).replace(",", ""))
        if abs(n - v) < 1e-9 * max(1.0, v):
            return m.group(1), 1.0, m.group(2) or ""
    for m in _NUM_UNIT_IN_TEXT.finditer(text):
        u = m.group(2) or ""
        f = unit_factor(u) if u else 1.0
        if f != 1.0 and abs(float(m.group(1).replace(",", "")) * f - v) < 1e-9 * max(1.0, v):
            return m.group(1), f, u
    return None


def _has_number(text, result):
    return _match_result(text, result) is not None


def _result_text(text, result):
    """본문에 적힌 모양 그대로의 결과(예: 1500 → "1,500", 200000000 → "2억원")."""
    mr = _match_result(text, result)
    if mr is None:
        return str(result)
    return mr[0] + mr[2]


def _unit_of(text, result):
    mr = _match_result(text, result)
    return mr[2] if mr else ""


def _verify(paragraph_text, item):
    """AI 항목 하나를 검증. 반환: (계산값, 소수자릿수, "ok"/"wrong") 또는 None(버림).
    item["text"] 는 _locate 가 본문에서 찾은 실제 구절이다."""
    text, expr, result = _norm(item["text"]), str(item["expr"]), str(item["result"])
    if text not in paragraph_text:
        _debug(f"원문에 없는 구절 → 버림: {text!r}")
        return None
    if not _has_number(text, result):
        _debug(f"결과 숫자가 구절에 없음 → 버림: {result!r} / {text!r}")
        return None
    num_text, factor, unit = _match_result(text, result)
    written = float(num_text.replace(",", ""))   # 본문에 적힌 단위 기준의 값
    expr = expr.replace(",", "")          # AI가 식에 1,200 처럼 쉼표를 넣은 경우
    ok, bad = _expr_numbers_ok(expr, _numbers_in(text))
    if not ok:
        _debug(f"식의 숫자 {bad}가 본문에서 나온 것이 아님 → 버림: {expr!r}")
        return None
    try:
        value = safe_eval(expr)
    except Exception as e:
        _debug(f"식 계산 실패 → 버림: {expr!r} ({e})")
        return None
    # AI가 원 단위로 계산했고 본문은 "2억원"처럼 썼으면 본문 단위로 맞춘다.
    value /= factor
    d = decimals_of(num_text)
    if factor != 1.0:
        # 구절에 더 작은 단위가 함께 있으면(1억원 + 5천만원 = 2억원) 그 단위로 비교한다 —
        # 그래야 2억원을 1.5억원의 반올림으로 봐주지 않는다.
        units = [unit_factor(u) for u in re.findall(
            r"\d\s*(조원|억원|천만원|백만원|십만원|만원|천원|조|억|천만|백만|만|천)", text)]
        scale = min(units + [factor])
        shift = round(__import__("math").log10(factor / scale))
        level = judge(value * factor / scale, written * factor / scale, max(0, d - shift))
    else:
        level = judge(value, written, d)
    return value, needed_decimals(value, d) if factor != 1.0 else d, level


# ============================================================
# 3) 진입점
# ============================================================

def _chunks(paragraphs):
    """AI에 보낼 묶음 — 문단 번호 목록들. 숫자가 있는 문단만 보내되, 바로 앞뒤 문단은
    두 문단에 걸친 계산을 위해 숫자가 없어도 함께 보낸다."""
    keep = set()
    for i, p in enumerate(paragraphs):
        if p.strip() and any(ch.isdigit() for ch in p):
            keep.update(k for k in (i - 1, i, i + 1) if 0 <= k < len(paragraphs))
    out, buf, size = [], [], 0
    for i in sorted(keep):
        p = paragraphs[i]
        if not p.strip():
            continue
        if buf and size + len(p) + 1 > MAX_CHARS_PER_REQUEST:
            out.append(buf)
            buf, size = [buf[-1]], len(paragraphs[buf[-1]]) + 1   # 경계 문단은 다음 묶음에도
        buf.append(i)
        size += len(p) + 1
    if buf:
        out.append(buf)
    return out


def scan_paragraphs(paragraphs, on_progress=None):
    """문서 문단 목록을 검사한다(한글 COM 안 씀 — 워커 스레드용). 반환: (findings, error)"""
    if not ts.is_internal_release():              # 공개용에는 AI 검사가 없다
        return [], ts._INTERNAL_LLM_ERROR

    chunks = _chunks(paragraphs)
    total = len(chunks)
    findings, seen = [], set()
    fails = consecutive = ok_calls = 0
    last_error = None

    for n, buf in enumerate(chunks):
        if on_progress:
            on_progress(n, total)
        items, err = None, None
        raw, err = _ask_llm("\n".join(paragraphs[i] for i in buf))
        if not err:
            items, err = _parse(raw)
        if err:
            fails += 1
            consecutive += 1
            last_error = err
            print(f"⚠️ 계산 검증(AI) 호출 실패: {err}")
            if consecutive >= MAX_CONSECUTIVE_FAILS:
                break
            continue
        consecutive = 0
        ok_calls += 1

        for it in items:
            key = _norm(it["text"])
            if key in seen:
                continue
            loc = _locate(paragraphs, buf, it["text"])
            if loc is None:
                _debug(f"원문에 없는 구절 → 버림: {it['text']!r}")
                continue
            it = dict(it, text=loc[3])     # AI가 옮겨 적은 구절 대신 본문의 실제 구절
            res = _verify(loc[2], it)
            if res is None:
                continue
            value, d, level = res
            if level == "ok":
                continue
            seen.add(key)

            # 클릭 이동: 결과 숫자가 있는 문단의 부분 글자를 문서 처음부터 몇 번째로 찾을지.
            t_idx, target = _jump_target(paragraphs, loc, it["text"], it["result"])
            p = _norm(paragraphs[t_idx])
            s = p.find(target)
            spans = loc[1] is not None
            findings.append({
                "kind": "calc_ai",
                "wrong": target,
                "correct": f"{it['expr']} → {fmt_number(value, d)}{_unit_of(it['text'], it['result'])}",
                "reason": f"AI가 읽은 식으로 계산하면 {fmt_number(value, d)}{_unit_of(it['text'], it['result'])}입니다"
                          f"(문서: {_result_text(it['text'], it['result'])}) — 식이 맞는지 확인해 주세요"
                          + (f"  [두 줄에 걸친 문장: {key}]" if spans else ""),
                "context": termScanner._make_context(p, s, s + len(target)) if s >= 0 else target,
                "occurrence_index": _occurrence(paragraphs, t_idx, target)
                                    + (p[:s].count(target) if s > 0 else 0),
                "para": None, "near_para": None,
            })

    if on_progress:
        on_progress(total, total)

    if fails:
        msg = last_error if ok_calls == 0 else f"일부 구간({fails}/{total})의 AI 검사에 실패했습니다: {last_error}"
        return findings, msg
    return findings, None


# ------------------------------------------------------------
# 시험용 실행: python -m _10_calcCheck.calcScanner 문서.txt
# ------------------------------------------------------------
if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("사용법: python -m _10_calcCheck.calcScanner 문서.txt")
        raise SystemExit(1)
    with open(sys.argv[1], encoding="utf-8-sig", errors="replace") as fp:
        paras = [ln.rstrip("\n") for ln in fp if ln.strip()]
    found, error = scan_paragraphs(paras)
    print(f"\n=== 결과 {len(found)}건 ===")
    for i, f in enumerate(found, 1):
        print(f"[{i}] {f['wrong']}\n     식: {f['correct']}\n     {f['reason']}")
    if error:
        print("오류:", error)