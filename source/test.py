"""
test_summary_info.py — 한글 '문서 정보'(요약 정보)에 값을 쓰고, 저장·다시 열기·형식 변환·이름 바꾸기 뒤에도
그 값이 남는지 확인하는 시험 스크립트.

    (C:\\02_repowiz 의 가상환경에서)  python test_summary_info.py

- 보이지 않는 한글 창을 새로 띄워 '시험용 새 문서'만 다룬다. 지금 열려 있는 문서는 건드리지 않는다.
- 이 스크립트가 있는 폴더에 '_summary_test' 폴더를 만들고 그 안에서만 파일을 만든다.
- 결과는 화면과 _summary_test\\결과.txt 에 남는다. 결과.txt 내용을 그대로 붙여 주면 된다.

쓰는 방법 두 가지를 모두 시험한다.
  A. COM 객체  Active_XHwpDocument.XHwpSummaryInfo 의 속성에 직접 쓰기
  B. 한글 액션 'DocSummaryInfo'(파일 → 문서 정보 창과 같은 동작)의 파라미터셋에 넣고 실행
"""

import os
import shutil
import traceback
import uuid

from pyhwpx import Hwp

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "_summary_test")
MARK = f"RepoWiz-ID:{uuid.uuid4().hex[:12]}"

# 문서 정보 항목 이름 후보(공식 이름을 확실히 몰라 있는 것을 모두 찾아본다)
COM_NAMES = ["Title", "Subject", "Author", "Keywords", "Keyword", "Comments", "Comment",
             "Etc", "Date", "LastSavedBy", "CreatedDate", "LastSavedDate"]
SET_NAMES = ["Title", "Subject", "Author", "Keyword", "Keywords", "Comment", "Comments",
             "Etc", "Date", "Description"]

log_lines = []


def log(msg=""):
    print(msg)
    log_lines.append(str(msg))


def summary_obj(hwp):
    return hwp.hwp.XHwpDocuments.Active_XHwpDocument.XHwpSummaryInfo


def read_com(hwp):
    """방법 A로 읽기 — {이름: 값} (없는 이름은 빠진다)"""
    out = {}
    try:
        si = summary_obj(hwp)
    except Exception as e:
        log(f"   XHwpSummaryInfo 를 얻지 못함: {e}")
        return out
    for n in COM_NAMES:
        try:
            out[n] = getattr(si, n)
        except Exception:
            pass
    return out


def write_com(hwp, value):
    """방법 A로 쓰기 — 쓰기에 성공한 이름 목록"""
    ok = []
    si = summary_obj(hwp)
    for n in ("Comments", "Comment", "Keywords", "Keyword", "Etc"):
        try:
            setattr(si, n, value)
            if str(getattr(si, n)) == value:
                ok.append(n)
        except Exception as e:
            log(f"   A 쓰기 실패 {n}: {type(e).__name__}: {e}")
    return ok


def read_set(hwp):
    """방법 B로 읽기 — 파라미터셋에 있는 항목 {이름: 값}"""
    out = {}
    try:
        act = hwp.hwp.CreateAction("DocSummaryInfo")
        ps = act.CreateSet()
        act.GetDefault(ps)
        for n in SET_NAMES:
            try:
                if ps.ItemExist(n):
                    out[n] = ps.Item(n)
            except Exception:
                pass
    except Exception as e:
        log(f"   DocSummaryInfo 액션을 만들지 못함: {e}")
    return out


def write_set(hwp, value):
    """방법 B로 쓰기 — 넣은 항목 이름 목록(실행 성공 시)"""
    act = hwp.hwp.CreateAction("DocSummaryInfo")
    ps = act.CreateSet()
    act.GetDefault(ps)
    used = []
    for n in ("Comment", "Comments", "Etc", "Keyword", "Keywords"):
        try:
            if ps.ItemExist(n):
                ps.SetItem(n, value)
                used.append(n)
        except Exception as e:
            log(f"   B 항목 넣기 실패 {n}: {e}")
    if not used:
        return []
    r = act.Execute(ps)
    log(f"   B Execute 결과: {r}")
    return used if r else []


def found(d):
    """읽은 값 중 MARK 가 들어 있는 항목 이름"""
    return [k for k, v in d.items() if v is not None and MARK in str(v)]


def show(title, hwp):
    a, b = read_com(hwp), read_set(hwp)
    log(f"   [{title}] A(XHwpSummaryInfo): {a}")
    log(f"   [{title}] B(DocSummaryInfo) : {b}")
    log(f"   [{title}] 표식 발견 → A: {found(a) or '없음'}  /  B: {found(b) or '없음'}")
    return bool(found(a) or found(b))


def main():
    if os.path.isdir(WORK):
        shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK, exist_ok=True)
    p_hwpx = os.path.join(WORK, "시험문서_v1.hwpx")
    p_hwp = os.path.join(WORK, "시험문서_변환.hwp")
    p_back = os.path.join(WORK, "다시변환.hwpx")
    p_ren = os.path.join(WORK, "이름바꾼문서.hwpx")

    log(f"표식 값: {MARK}")
    log(f"작업 폴더: {WORK}\n")

    hwp = Hwp(new=True, visible=False)
    results = {}
    try:
        hwp.insert_text("버전기록 시험 문서입니다.")
        hwp.save_as(p_hwpx, "HWPX")

        log("① 새 문서의 문서 정보 읽기(쓰기 전)")
        show("쓰기 전", hwp)

        log("\n② 방법 A로 쓰기")
        a_ok = write_com(hwp, MARK + " A")
        log(f"   A 로 써진 항목: {a_ok or '없음'}")

        log("\n③ 방법 B로 쓰기")
        try:
            b_ok = write_set(hwp, MARK + " B")
        except Exception as e:
            b_ok = []
            log(f"   B 실패: {e}")
        log(f"   B 로 넣은 항목: {b_ok or '없음'}")

        log("\n④ 쓰고 나서 바로 읽기")
        results["쓴 직후"] = show("쓴 직후", hwp)
        log(f"   문서 수정됨 표시(IsModified): {hwp.IsModified}")

        log("\n⑤ 저장 → 닫기 → 다시 열기 (HWPX)")
        hwp.save(False)
        hwp.close()
        hwp.open(p_hwpx)
        results["저장 후 다시 열기"] = show("다시 열기", hwp)

        log("\n⑥ HWP 형식으로 다른 이름 저장 → 다시 열기")
        hwp.save_as(p_hwp, "HWP")
        hwp.close()
        hwp.open(p_hwp)
        results["HWP 로 변환"] = show("HWP 변환", hwp)

        log("\n⑦ HWP → 다시 HWPX 로 저장 → 다시 열기")
        hwp.save_as(p_back, "HWPX")
        hwp.close()
        hwp.open(p_back)
        results["다시 HWPX 로 변환"] = show("HWPX 재변환", hwp)
        hwp.close()

        log("\n⑧ 탐색기에서 이름 바꾸기(os.rename) → 다시 열기")
        os.rename(p_hwpx, p_ren)
        hwp.open(p_ren)
        results["파일 이름 바꾸기"] = show("이름 변경", hwp)
        hwp.close()
    except Exception:
        log("\n❌ 시험 중 오류")
        log(traceback.format_exc())
    finally:
        try:
            hwp.quit()
        except Exception:
            pass

    log("\n=== 요약 ===")
    for k, v in results.items():
        log(f"  {k:<14}: {'남아 있음 ✅' if v else '없음 ❌'}")


    with open(os.path.join(WORK, "결과.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines))
    print(f"\n결과 파일: {os.path.join(WORK, '결과.txt')}")
    print("시험이 끝나면 _summary_test 폴더는 지워도 됩니다.")


if __name__ == "__main__":
    main()
