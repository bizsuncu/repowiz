# diag_scan_nearby.py
#
# "커서가 위치한 문단보다 두번째 이전 문단만 검사하고 있어" 문제를
# 정확히 진단하기 위한 1회성 스크립트입니다.
#
# init_scan()/get_text()로 받아오는 원본 (state, text) 시퀀스를 그대로
# 출력합니다 — 이걸 보면 상태값 3("다음 문단")이 실제로 문단 경계에서만
# 나오는지, 아니면 다른 패턴인지 정확히 알 수 있습니다.
#
# 쓰는 법:
#   1. 한글에서 실제 문서를 열고, 문제가 재현되는 위치(자동검사가
#      엉뚱하게 좁게 검사한다고 느껴지는 바로 그 지점)에 커서를 둔다.
#   2. 이 스크립트를 실행한다. (한글 프로그램이 이미 켜져 있어야 함)
#   3. 콘솔에 출력된 내용을 그대로 복사해서 보내주세요.
#
# 문서 내용을 바꾸지 않습니다(읽기전용 스캔 API만 사용. 선택/블록도
# 만들지 않습니다).

import sys

try:
    from pyhwpx import Hwp
    hwp = Hwp(new=False)  # 이미 열려 있는 한글 창에 연결
except Exception as e:
    print(f"❌ pyhwpx로 한글에 연결하지 못했습니다: {e}")
    sys.exit(1)

from _08_textCheck import termScanner as ts

print("=" * 70)
print("1) hwp.get_pos() 원본 값")
print("=" * 70)

raw = ts._get_pos_raw(hwp)
print("raw (List, Para, Pos):", raw)

if raw is None:
    print("❌ get_pos() 조회 자체가 실패했습니다.")
    sys.exit(1)

list_id, cur_para, char_pos = raw
print(f"List = {list_id} (0이어야 본문)")
print(f"Para(현재 문단 번호) = {cur_para}")

before = ts.NEARBY_BEFORE_PARAS
after = ts.NEARBY_AFTER_PARAS
start_para = max(0, cur_para - before)
window_para_count = (cur_para - start_para) + max(0, after) + 1

print()
print(f"before={before}, after={after}")
print(f"-> start_para = {start_para}, window_para_count = {window_para_count}")
print(f"   (즉 문단 {start_para}번부터 {window_para_count}개 문단을 기대함)")

print()
print("=" * 70)
print("2) init_scan() + get_text() 원본 (state, text) 시퀀스")
print("   (최대 30번까지만 출력 — 그 이상은 생략)")
print("=" * 70)

ok = hwp.init_scan(
    option=ts._SCAN_OPTION_BODY_ONLY,
    range=ts._SCAN_RANGE_FROM_SPECIFIED,
    spara=start_para,
    spos=0,
)
print(f"init_scan(spara={start_para}, spos=0) -> {ok}")

if not ok:
    print("❌ init_scan() 자체가 실패했습니다.")
    sys.exit(1)

state_names = {
    0: "0(텍스트 없음)",
    1: "1(리스트 끝)",
    2: "2(일반 텍스트)",
    3: "3(다음 문단)",
    4: "4(제어문자 진입)",
    5: "5(제어문자 탈출)",
}

para_counter = 0
for i in range(30):
    state, text = hwp.get_text()
    label = state_names.get(state, str(state))
    print(f"[{i}] state={label:18s} text={text!r}")
    if state == 3:
        para_counter += 1
        print(f"      (-> 문단 경계 #{para_counter} 통과)")
    if state in (0, 1):
        print("      (-> 스캔 자연 종료)")
        break

try:
    hwp.release_scan()
except Exception as e:
    print(f"release_scan 실패: {e}")

print()
print("=" * 70)
print("3) termScanner.scan_nearby()가 실제로 돌려준 결과")
print("=" * 70)

findings = ts.scan_nearby(hwp)
for f in findings:
    print(f" - {f['wrong']} -> {f['correct']}  context={f['context']!r}  occ={f['occurrence_index']}")
if not findings:
    print(" (결과 없음)")

print()
print("위 1)~3) 출력을 그대로 복사해서 보내주세요.")