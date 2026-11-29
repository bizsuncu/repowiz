# test_publicLangDict.py — 공공언어 바로 쓰기 사전·검사 엔진 종합 시험
#
#   repowiz.py가 있는 폴더에서:  python test_publicLangDict.py
#   (corpus_clean.py, corpus_errors.py를 같은 폴더에 둔다)
#
# 시험 5가지
#   1) 규칙 시험      : 규칙마다 '찾을 말'이 잡히는지, 예외어는 안 잡히는지,
#                       책에 나온 원래 표현(example 열)이 잡히는지
#   2) 문맥 변형 시험 : 규칙마다 문장 앞·괄호·낫표·번호 뒤·쉼표 앞 등 8가지 문맥과
#                       '…하' 활용형(하여·한·해·할·함·했다·합니다)에서 잡히는지,
#                       단어 시작 규칙이 다른 낱말 속에서는 안 잡히는지
#   3) 패턴 규칙 시험 : 숫자·날짜·기호 규칙의 맞는 예와 틀린 예
#   4) 정상 문장 시험 : 바르게 쓴 행정·공공문서 문장(corpus_clean)에서 하나도 안 잡히는지
#   5) 오류 문장 시험 : 오류가 든 문장(corpus_errors)에서 꼭 잡혀야 할 말이 잡히는지
#
# 사전을 엑셀로 고친 뒤 이 시험을 돌리면, 고친 항목 때문에 다른 규칙이
# 깨지거나 오탐이 생기지 않았는지 바로 알 수 있다. 실패가 없으면 0으로 끝난다.

import csv
import re
import sys

from _08_textCheck import publicLangDict as p

try:
    from corpus_clean import CLEAN
    from corpus_errors import ERRORS
except ImportError:
    CLEAN, ERRORS = {}, []
    print("※ corpus_clean.py / corpus_errors.py가 없어 4)·5) 시험은 건너뜁니다.")

CTX = ["{f}", "○ {f} 관련 사항", "(참고: {f})", "「{f}」에 따라",
       "1. {f}을 검토", "이번 {f}에서", "{f}, 그리고", "- {f}"]
HA_FORMS = ("하여", "한", "해", "할", "함", "했다", "합니다")

# (문장, 잡혀야 하면 1 / 안 잡혀야 하면 0)
PATTERN_CASES = [
    # 2022 개정판에서 추가한 패턴
    ("오후 3시 20분", 1), ("오전 7시", 1), ("15:20", 0), ("07:09", 0), ("오전 중", 0),
    ("공사중입니다", 1), ("협의중인 사안", 1), ("시행중이다", 1), ("공사 중입니다", 0),
    ("한밤중이다", 0), ("부재중인 경우", 0), ("집중이다", 0), ("그중이다", 0),
    ("○○관으로부터 작품을 대여하고자", 1), ("작품을 대여받고자", 0), ("주민에게 대여하고자 한다", 0),
    ("그중에 있는 자료", 0), ("이 중에 있는", 0), ("공사 중에 있다", 1),
    ("당해 연도", 1), ("당해 직무", 1), ("피해를 당해 고생", 0), ("사기를 당해", 0),
    ("참고바람", 1), ("협조바람.", 1), ("소망바람", 0), ("참가자앞,", 1), ("○○부앞으로 보냄", 1), ("눈앞으로 다가온", 0), ("문앞에", 0), ("코앞이다", 0),
    ("기 제출한 서류", 1), ("기 설치된", 1), ("응원하기 위해", 0),
    ("협조 바람", 1), ("협조 바람.", 1), ("바람이 분다", 0), ("협조하시기 바랍니다.", 0),
    ("2026.3.2. 시행", 1), ("2026. 3.2. 시행", 1), ("2026.03.02", 1), ("(2026.3.2.)", 1),
    ("2026. 3. 2.(월)", 0), ("2026. 3. 2.까지", 0), ("버전 2.3.1", 0), ("전화 044.202.1234", 0),
    ("19세이상", 1), ("10만원이하", 1), ("5명미만", 1), ("3일이내", 1), ("30%초과", 1),
    ("2배이상", 1), ("5시간이상", 1), ("19세 이상", 0), ("이상하다", 0), ("이상 없음", 0),
    ("100만 원 이하", 0), ("이내에서", 0),
    ("3천명", 1), ("5천만원", 1), ("2만개", 1), ("10여회", 1), ("3천 명", 0), ("2명", 0),
    ("100원", 0), ("1,200억 원", 0),
    ("2026년말", 1), ("3월초", 1), ("12월중에", 1), ("10월 중순", 0), ("2026년 말", 0),
    ("3월 초", 0), ("1월중순", 0), ("2026년말씀", 0),
    ("9시30분", 1), ("9시 30분", 0), ("09:30", 0),
    ("제 3조", 1), ("제 2차", 1), ("제3조", 0), ("제 일", 0),
    ("10일 경", 1), ("하순 경", 1), ("10일경", 0), ("경기 지역", 0),
    ("5일내", 1), ("5일 내", 0), ("3일자로", 1), ("3일 자로", 0), ("6개월 간", 1), ("6개월간", 0),
    ("절반 가량", 1), ("절반가량", 0),
    ("3. 20.(금) 까지", 1), ("3. 20.(금)까지", 0), ("3. 20. 부터", 1),
    ("근거 : 법률", 1), ("근거: 법률", 0), ("시간 09:00", 0),
    ("09:00 ~ 18:00", 1), ("09:00~18:00", 0),
    ("3개부처", 1), ("3개 부처", 0), ("4대보험", 1),
    ("총5건", 1), ("총 5건", 0), ("총괄", 0), ("각3부", 1), ("각 3부", 0), ("각각", 0),
    ("15천㎡", 1), ("1천㎡", 0),
    ("3. 2.(월) 자에", 1), ("약 30여 명", 1), ("약 30명", 0), ("30여 명", 0),
    ("매 2년마다", 1), ("2년마다", 0), ("매년", 0),
    ("p.21 참고", 1), ("p21", 1), ("21쪽 참고", 0), ("Step 2", 1), ("2단계", 0), ("help 21", 0),
    ("붙임 1부.  끝", 1), ("끝.", 0), ("끝내다", 0),
    ("목표 년도", 1), ("년도별 실적", 1), ("2026년도", 0), ("전년도", 0), ("신청 년수", 1),
    ("일체 금지", 1), ("일체를 제출", 0), ("일체의 비용", 0),
    ("하수 오니 처리", 1), ("비가 오니", 0),
    ("문서 입니다", 1), ("문서입니다", 0), ("(예정) 입니다", 1),
]


def _enabled(r):
    return (r.get("enabled") or "Y").strip().upper() != "N"


def test_rules(rows):
    fails = []
    for r in rows:
        if r["kind"] == "term":
            stem = r["find"][:-1] if r["find"].endswith("하") else r["find"]
            if not any(h["found"].startswith(stem) for h in p.scan_text(f"이번 {r['find']} 문장")):
                fails.append(("찾을 말 미검출", r["find"], ""))
            for ex in [e.strip() for e in r["exceptions"].split(",") if e.strip()]:
                if any(h["found"] == r["find"] for h in p.scan_text(f"이번 {ex} 문장")):
                    fails.append(("예외어인데 검출", r["find"], ex))
        for ex in [e.strip() for e in re.split(r" \| | / ", r["example"]) if e.strip()]:
            if not p.scan_text(ex):
                fails.append(("책 예문 미검출", r["find"][:30], ex[:40]))
    return fails


def test_contexts(rows):
    fails, n = [], 0
    for r in rows:
        if r["kind"] != "term":
            continue
        f = r["find"]
        if f.endswith("하"):
            variants, key = [f[:-1] + x for x in HA_FORMS], f[:-1]
        else:
            variants, key = [f], f
        for v in variants:
            for c in CTX:
                s = c.format(f=v)
                n += 1
                if not any(key in h["found"] or h["found"] in key for h in p.scan_text(s)):
                    fails.append(("문맥 미검출", f, s))
        if r["match"] == "word_start":
            s = "가" + f + " 검토"
            n += 1
            if any(h["found"] == f and h["start"] == 1 for h in p.scan_text(s)):
                fails.append(("낱말 속 오검출", f, s))
    return fails, n


def test_patterns():
    fails = []
    for s, expect in PATTERN_CASES:
        got = 1 if p.scan_text(s) else 0
        if got != expect:
            fails.append(("패턴 " + ("미검출" if expect else "오검출"), s,
                          [(h["found"], h["suggest"]) for h in p.scan_text(s)]))
    return fails


def test_corpus():
    fails, n_clean = [], 0
    for kind, sents in CLEAN.items():
        for s in sents:
            n_clean += 1
            for h in p.scan_text(s):
                fails.append(("정상 문장 오탐", f"{h['found']}→{h['suggest']}", f"[{kind}] {s}"))
    for s, must in ERRORS:
        found = [h["found"] for h in p.scan_text(s)]
        for m in must:
            if not any(m in f or f in m for f in found):
                fails.append(("오류 문장 미검출", m, f"{s} | 실제: {found}"))
        if not must and found:
            fails.append(("걸리면 안 되는데 걸림", ", ".join(found), s))
    return fails, n_clean


def test_large():
    """6) 대규모 합성 말뭉치(corpus_gen.py) — 정상·오류 문장을 수천 개 만들어 시험."""
    import run_large
    clean, errs, fp, fp_ex, miss = run_large.run(verbose=False)
    fails = [("대규모 정상 오탐", f"{k[0]}→{k[1]} ×{c}", fp_ex[k]) for k, c in fp.items()]
    fails += [("대규모 오류 미검출", ", ".join(keys), s) for s, keys in miss]
    return fails, len(clean), len(errs)


def main():
    rows = [r for r in csv.DictReader(open(p.BUNDLED_CSV_PATH, encoding="utf-8-sig")) if _enabled(r)]
    f1 = test_rules(rows)
    f2, n2 = test_contexts(rows)
    f3 = test_patterns()
    f4, n4 = test_corpus()
    f6, n6c, n6e = test_large()
    print(f"1) 규칙 시험       : 규칙 {len(rows)}개 — 실패 {len(f1)}")
    print(f"2) 문맥 변형 시험  : {n2}건 — 실패 {len(f2)}")
    print(f"3) 패턴 규칙 시험  : {len(PATTERN_CASES)}건 — 실패 {len(f3)}")
    print(f"4·5) 말뭉치 시험   : 정상 문장 {n4}개 · 오류 문장 {len(ERRORS)}개 — 실패 {len(f4)}")
    print(f"6) 대규모 합성 시험: 정상 문장 {n6c}개 · 오류 문장 {n6e}개 — 실패 {len(f6)}")
    fails = f1 + f2 + f3 + f4 + f6
    for f in fails:
        print("   ", *f)
    print("통과" if not fails else f"실패 {len(fails)}건")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
