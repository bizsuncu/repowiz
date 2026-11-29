# tableSumCheck.py
#
# 문서 안 표의 합계·소계·비율·증감이 맞는지 규칙으로 확인한다(AI를 쓰지 않는다).
# 문서는 고치지 않는다.
#
# ------------------------------------------------------------------
# 절차
#   1) 표 읽기 — 본문의 표를 하나씩 블록으로 잡아 한글 표 저장 형식(HWPML)으로
#      내보내고, 칸마다 행·열·병합 범위·글자를 읽는다(pyhwpx table_to_df 와 같은 방식).
#      검사가 끝나면 커서를 원래 자리로 되돌린다.
#   2) 숫자 읽기 — 1,200 / △300 / (300) / 12.5% / "-"·빈칸=0
#   3) 머리 행·제목 열 찾기 — 맨 위 몇 행(연도 같은 제목 숫자만 있는 행)이 머리 행,
#      맨 왼쪽 몇 열(숫자가 거의 없는 열, '연번' 열)이 제목 열.
#   4) 합계 칸 찾기 — 제목에 "합계·계·총계·합·총액·전체"(합계), "소계·○○ 계"(소계)
#   5) 검사
#      - 합계 행: 각 열에서 일반 행(소계가 있으면 소계들)의 합 = 합계 칸
#      - 소계 행: 그 묶음(왼쪽 병합 칸 범위, 없으면 소계 앞/뒤의 일반 행들)의 합 = 소계 칸
#      - 합계 열: 각 행에서 같은 묶음 열들의 합 = 합계 칸
#      - 비율 열(비율·구성비·비중): 그 행 값 ÷ 합계 × 100
#      - 증감 열: 바로 왼쪽 두 열의 차(뒤 − 앞),  증감률 열: 증감 ÷ 앞 × 100
#   6) 반올림 — 끝자리 한 단위 안의 차이는 맞음. 칸마다 반올림해서 생길 수 있는
#      범위의 차이는 "반올림 차이일 수 있음"으로 따로(REPORT_ROUNDING).
#
# 결과(finding)는 용어 검사 결과와 같은 모양 + 표 위치:
#   kind="table", wrong(칸에 쓴 값), correct(계산한 값), reason, context,
#   table_index(본문 몇 번째 표, 0부터), table_row, table_col(0부터)
#   → 팝업에서 클릭하면 jump_to_cell()로 그 칸에 커서를 옮긴다.
#
# 한계(처음 버전): 글상자 안의 표, 표 안의 표, 합계 칸에 이름이 없는 표,
#   두 표로 나눠 그린 표는 검사하지 않는다.
# ------------------------------------------------------------------

import re
import xml.etree.ElementTree as ET

from .calcCommon import decimals_of, fmt_number, judge

DEBUG = True
REPORT_ROUNDING = True       # 반올림 차이일 수 있는 것도 (약하게) 알릴지

GRAND_LABELS = {"합계", "총계", "계", "합", "총액", "전체", "총합계", "총괄", "total", "합산"}
SKIP_SUM_HEADERS = ("평균", "단가", "순위", "연번", "순번", "번호", "비고", "코드", "기준")
RATIO_HEADERS = ("비율", "구성비", "비중", "점유율")
RATE_HEADERS = ("증감률", "증감율", "증가율", "감소율", "신장률", "성장률")
DIFF_HEADERS = ("증감", "증감액", "차이", "차액")
SERIAL_HEADERS = ("연번", "순번", "번호", "no", "No", "NO")

_VALUE_UNITS = ("조원", "억원", "천만원", "백만원", "십만원", "만원", "천원", "원",
                "%", "명", "개소", "개", "건")
_CELL_NUM_RE = re.compile(
    r"^(?P<neg>[△▲\-−–])?\s*(?P<par>\()?\s*(?P<num>\d[\d,]*(?:\.\d+)?|\.\d+)\s*\)?\s*(?P<unit>"
    + "|".join(re.escape(u) for u in _VALUE_UNITS) + r")?$"
)
_EMPTY_MARKS = ("", "-", "−", "–", "—", "―", "‐", "·")


def _debug(msg):
    if DEBUG:
        print(f"   [표합계] {msg}")


def _norm(text):
    return re.sub(r"\s+", "", text or "")


# ============================================================
# 숫자 칸
# ============================================================

def cell_number(text):
    """표 칸 하나를 숫자로 읽는다. 반환 (값, 빈칸인지). 숫자가 아니면 (None, False).
    빈칸·'-'·'―' 는 (0, True)."""
    s = (text or "").strip().replace(" ", "")
    if s in _EMPTY_MARKS:
        return 0.0, True
    m = _CELL_NUM_RE.match(s.replace(" ", ""))
    if not m:
        return None, False
    v = float(m.group("num").replace(",", ""))
    if m.group("neg") or m.group("par"):
        v = -v
    return v, False


def _year_like(text):
    s = _norm(text)
    return bool(re.fullmatch(r"(?:19|20)\d{2}(?:년)?|['’‘`]\d{2}(?:년)?|\d{1,2}월|\d분기", s))


# ============================================================
# 1) HWPML → 칸 목록
# ============================================================

def _local(tag):
    return tag.rsplit("}", 1)[-1].upper()


def _cell_text(cell):
    """CELL 안 글자. 표 안의 표(TABLE)는 건너뛴다. 문단은 공백으로 잇는다."""
    parts = []

    def walk(el):
        for ch in el:
            t = _local(ch.tag)
            if t == "TABLE":
                continue
            if t == "CHAR" and ch.text:
                parts.append(ch.text)
            elif t == "P" and parts:
                parts.append(" ")
            walk(ch)

    walk(cell)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def parse_hwpml_table(xml_text):
    """HWPML 문자열에서 첫 번째(바깥) 표를 읽는다.
    반환 (cells, row_count, col_count) — cells: [{"r","c","rs","cs","text"}, ...]"""
    root = ET.fromstring(xml_text)
    table = None
    for el in root.iter():
        if _local(el.tag) == "TABLE":
            table = el
            break
    if table is None:
        return [], 0, 0

    rows = [ch for ch in table if _local(ch.tag) == "ROW"]
    row_count = int(table.attrib.get("RowCount", len(rows)) or len(rows))
    col_count = int(table.attrib.get("ColCount", 0) or 0)

    raw = []
    for r_idx, row in enumerate(rows):
        for cell in row:
            if _local(cell.tag) != "CELL":
                continue
            raw.append({
                "row_el": r_idx,
                "rs": int(cell.attrib.get("RowSpan", "1") or 1),
                "cs": int(cell.attrib.get("ColSpan", "1") or 1),
                "c_attr": cell.attrib.get("ColAddr"),
                "r_attr": cell.attrib.get("RowAddr"),
                "text": _cell_text(cell),
            })

    if not col_count:
        col_count = max((sum(c["cs"] for c in raw if c["row_el"] == i) for i in range(len(rows))),
                        default=0)

    # 칸 위치: ColAddr/RowAddr 가 있으면 그대로, 없으면 병합을 고려해 빈 자리를 채운다.
    occupied = [[False] * col_count for _ in range(max(row_count, len(rows)))]
    cells = []
    for c in raw:
        if c["c_attr"] is not None and c["r_attr"] is not None:
            r0, c0 = int(c["r_attr"]), int(c["c_attr"])
        else:
            r0, c0 = c["row_el"], 0
            while c0 < col_count and occupied[r0][c0]:
                c0 += 1
        if r0 >= len(occupied) or c0 >= col_count:
            continue
        for i in range(c["rs"]):
            for j in range(c["cs"]):
                if r0 + i < len(occupied) and c0 + j < col_count:
                    occupied[r0 + i][c0 + j] = True
        cells.append({"r": r0, "c": c0, "rs": c["rs"], "cs": c["cs"], "text": c["text"]})
    return cells, len(occupied), col_count


# ============================================================
# 2) 표 분석 (한글과 무관한 순수 계산 — 시험하기 쉽도록 분리)
# ============================================================

class _Table:
    def __init__(self, cells, nrows, ncols):
        self.n, self.m = nrows, ncols
        self.grid = [[None] * ncols for _ in range(nrows)]
        for c in cells:
            for i in range(c["rs"]):
                for j in range(c["cs"]):
                    if c["r"] + i < nrows and c["c"] + j < ncols:
                        self.grid[c["r"] + i][c["c"] + j] = c

    def cell(self, r, c):
        return self.grid[r][c]

    def origin(self, r, c):
        x = self.grid[r][c]
        return x is not None and x["r"] == r and x["c"] == c

    def text(self, r, c):
        x = self.grid[r][c]
        return x["text"] if x else ""

    def value(self, r, c):
        """(값, 빈칸) — 병합으로 가려진 자리는 (None, False)."""
        if not self.origin(r, c):
            return None, False
        return cell_number(self.text(r, c))


def _find_header_rows(t):
    h = 0
    for r in range(t.n):
        real_number = False
        for c in range(1, t.m):
            if not t.origin(r, c):
                continue
            v, empty = t.value(r, c)
            if v is not None and not empty and not _year_like(t.text(r, c)):
                real_number = True
                break
        if real_number:
            break
        h = r + 1
    # 머리 칸이 아래로 병합되어 있으면 그 범위까지 머리 행
    for c in range(t.m):
        for r in range(h):
            x = t.cell(r, c)
            if x and x["r"] + x["rs"] > h:
                h = x["r"] + x["rs"]
    return min(h, t.n)


def _find_label_cols(t, h):
    data_rows = range(h, t.n)
    labels = 0
    for c in range(t.m):
        head = _norm(" ".join(t.text(r, c) for r in range(h)))
        if any(k in head for k in SERIAL_HEADERS):
            labels = c + 1
            continue
        nums = sum(1 for r in data_rows if t.origin(r, c)
                   and (lambda v: v[0] is not None and not v[1])(t.value(r, c)))
        texts = sum(1 for r in data_rows if t.origin(r, c) and t.value(r, c)[0] is None
                    and t.text(r, c).strip())
        if texts >= nums:
            labels = c + 1
        else:
            break
    return labels


def _header_of(t, h, c):
    seen, parts = set(), []
    for r in range(h):
        x = t.cell(r, c)
        if x and id(x) not in seen:
            seen.add(id(x))
            parts.append(x["text"])
    return " ".join(parts)


def _row_kind(t, r, lc):
    """("grand"|"sub"|"item", 묶음 칸) — 묶음 칸: 소계가 속한 왼쪽 병합 칸."""
    labels = []
    for c in range(lc):
        x = t.cell(r, c)
        if x and (not labels or labels[-1] is not x):
            labels.append(x)
    if not labels:
        return "item", None
    texts = [_norm(x["text"]) for x in labels]
    for i in range(len(labels) - 1, -1, -1):
        s = texts[i]
        if not s:
            continue
        if s in GRAND_LABELS or s.lower() in GRAND_LABELS:
            # 바깥(왼쪽)에 여러 행에 걸친 묶음 이름이 있으면 그 묶음의 소계다.
            for j in range(i - 1, -1, -1):
                if labels[j]["rs"] > 1 and texts[j] and texts[j] not in GRAND_LABELS:
                    return "sub", labels[j]
            return "grand", None
        if "소계" in s or (s.endswith("계") and len(s) >= 2 and not s.endswith("관계")
                          and not s.endswith("단계") and not s.endswith("체계")
                          and not s.endswith("설계") and not s.endswith("회계")):
            for j in range(i - 1, -1, -1):
                if labels[j]["rs"] > 1:
                    return "sub", labels[j]
            return "sub", None
        break
    return "item", None


def _col_kind(header):
    hn = _norm(header)
    if any(k in hn for k in RATE_HEADERS):
        return "rate"
    if any(k in hn for k in RATIO_HEADERS) or hn.endswith("%") or "(%)" in hn:
        return "ratio"
    if any(k in hn for k in DIFF_HEADERS):
        return "diff"
    if any(k in hn for k in SKIP_SUM_HEADERS) or "율" in hn or "률" in hn:
        return "skip"
    if hn in GRAND_LABELS or "소계" in hn or (hn.endswith("계") and len(hn) <= 4):
        return "total"
    return "value"


def analyze_table(cells, nrows, ncols):
    """표 하나를 검사한다. 반환: [{"row","col","written","computed","decimals","level","reason"}]"""
    t = _Table(cells, nrows, ncols)
    issues = []
    if t.n < 2 or t.m < 2:
        return issues

    h = _find_header_rows(t)
    lc = _find_label_cols(t, h)
    if h >= t.n or lc >= t.m:
        return issues
    data = list(range(h, t.n))
    vcols = list(range(lc, t.m))
    kinds = {c: _col_kind(_header_of(t, h, c)) for c in vcols}
    rows = {r: _row_kind(t, r, lc) for r in data}
    _debug(f"머리 행 {h}개, 제목 열 {lc}개, 열 종류 {kinds}, "
           f"합계 행 {[r for r in data if rows[r][0] == 'grand']}, "
           f"소계 행 {[r for r in data if rows[r][0] == 'sub']}")

    def col_name(c):
        return _norm(_header_of(t, h, c)) or f"{c + 1}열"

    def row_name(r):
        return " ".join(_norm(t.text(r, c)) for c in range(lc) if _norm(t.text(r, c))) or f"{r + 1}행"

    def report(r, c, written_text, computed, terms, what):
        written, _ = t.value(r, c)
        d = max(decimals_of(written_text), 0)
        level = judge(computed, written, d, terms)
        if level == "ok" or (level == "round" and not REPORT_ROUNDING):
            return
        issues.append({
            "row": r, "col": c, "written": written_text, "computed": computed,
            "decimals": d, "level": level,
            "reason": f"[{row_name(r)}] 행 · [{col_name(c)}] 열: {what}은 {fmt_number(computed, d)}입니다"
                      + (" (반올림 차이일 수 있음)" if level == "round" else ""),
        })

    def nums(rr, c):
        """행 목록 rr 의 c 열 값들(빈칸 제외 개수도)."""
        vals, filled = [], 0
        for r in rr:
            v, empty = t.value(r, c)
            if v is None:
                continue
            vals.append(v)
            filled += 0 if empty else 1
        return vals, filled

    # ── 세로: 합계 행·소계 행 ──
    grand_rows = [r for r in data if rows[r][0] == "grand"]
    sub_rows = [r for r in data if rows[r][0] == "sub"]
    item_rows = [r for r in data if rows[r][0] == "item"]

    groups = {}           # 소계 행 → 그 묶음의 일반 행들
    if sub_rows:
        grand_first = bool(grand_rows) and grand_rows[0] == data[0]
        for s in sub_rows:
            grp = rows[s][1]
            if grp is not None:
                span = range(grp["r"], grp["r"] + grp["rs"])
                groups[s] = [r for r in item_rows if r in span]
            else:
                # 병합 칸이 없으면 위치로: 합계가 맨 위에 있는 표는 소계가 묶음 앞에,
                # 아니면 묶음 뒤에 온다고 본다.
                idx = data.index(s)
                members = []
                step = 1 if grand_first else -1
                k = idx + step
                while 0 <= k < len(data) and rows[data[k]][0] == "item":
                    members.append(data[k])
                    k += step
                groups[s] = members
    grouped = {r for g in groups.values() for r in g}

    for c in vcols:
        if kinds[c] not in ("value", "total"):
            continue
        for s, members in groups.items():
            vals, filled = nums(members, c)
            v, empty = t.value(s, c)
            if v is None or not filled or empty:
                continue
            report(s, c, t.text(s, c), sum(vals), len(vals), "묶음의 합")
        if grand_rows:
            parts = sub_rows + [r for r in item_rows if r not in grouped] if sub_rows else item_rows
            vals, filled = nums(parts, c)
            for g in grand_rows:
                v, empty = t.value(g, c)
                if v is None or not filled or empty:
                    continue
                report(g, c, t.text(g, c), sum(vals), len(vals),
                       "소계들의 합" if sub_rows else "위 칸들의 합")

    # ── 가로: 합계 열 ──
    for tc in [c for c in vcols if kinds[c] == "total"]:
        parent = t.cell(0, tc) if h > 1 else None
        if parent is not None and parent["cs"] > 1:
            sib = [c for c in range(parent["c"], parent["c"] + parent["cs"])
                   if c != tc and kinds.get(c) == "value"]
        else:
            sib = [c for c in vcols if c != tc and kinds[c] == "value"
                   and (t.cell(0, c) is None or t.cell(0, c)["cs"] == 1 or h == 1)]
        if len(sib) < 2:
            continue
        for r in data:
            v, empty = t.value(r, tc)
            if v is None or empty:
                continue
            vals, filled = [], 0
            for c in sib:
                x, e = t.value(r, c)
                if x is not None:
                    vals.append(x)
                    filled += 0 if e else 1
            if filled:
                report(r, tc, t.text(r, tc), sum(vals), len(vals), "옆 칸들의 합")

    # ── 비율·증감·증감률 열 ──
    def left_values(c, n):
        out, k = [], c - 1
        while k >= lc and len(out) < n:
            if kinds.get(k) in ("value", "total"):
                out.append(k)
            elif kinds.get(k) in ("ratio",):
                return None   # 비율 열 사이의 증감은 %p 일 수 있어 건너뜀
            k -= 1
        return list(reversed(out)) if len(out) == n else None

    for c in vcols:
        kind = kinds[c]
        if kind == "ratio" and grand_rows:
            base = left_values(c, 1)
            if not base:
                continue
            b = base[0]
            g_val, _ = t.value(grand_rows[0], b)
            if not g_val:
                continue
            for r in data:
                v, empty = t.value(r, c)
                x, xe = t.value(r, b)
                if v is None or empty or x is None:
                    continue
                report(r, c, t.text(r, c), x / g_val * 100, 1, "합계 대비 비율")
        elif kind in ("diff", "rate"):
            k = c - 1
            while k >= lc and kinds.get(k) in ("diff", "rate"):
                k -= 1
            base = left_values(k + 1, 2)
            if not base:
                continue
            a, b = base
            for r in data:
                v, empty = t.value(r, c)
                x, xe = t.value(r, a)
                y, ye = t.value(r, b)
                if v is None or empty or x is None or y is None or (xe and ye):
                    continue
                if kind == "diff":
                    report(r, c, t.text(r, c), y - x, 1, "증감(뒤 − 앞)")
                elif x:
                    report(r, c, t.text(r, c), (y - x) / x * 100, 1, "증감률")
    return issues


# ============================================================
# 3) 한글에서 표 읽기 / 칸으로 이동
# ============================================================

def _iter_tables(hwp):
    """본문의 표 컨트롤을 문서 앞쪽부터(get_into_nth_table 과 같은 순서) 돌려준다."""
    ctrl = hwp.HeadCtrl
    while ctrl:
        try:
            if ctrl.UserDesc == "표":
                yield ctrl
        except Exception:
            pass
        ctrl = ctrl.Next


def _read_table_xml(hwp, ctrl):
    hwp.SetPosBySet(ctrl.GetAnchorPos(0))
    hwp.FindCtrl()
    try:
        return hwp.GetTextFile("HWPML2X", "saveblock")
    finally:
        try:
            hwp.Cancel()
        except Exception:
            pass


def scan_tables(hwp):
    """문서의 모든 표를 검사해서 findings 를 돌려준다. 커서는 원래 자리로 되돌린다."""
    if hwp is None:
        return []
    findings = []
    try:
        start = hwp.get_pos()
    except Exception:
        start = None

    try:
        for idx, ctrl in enumerate(_iter_tables(hwp)):
            try:
                xml = _read_table_xml(hwp, ctrl)
                cells, nr, nc = parse_hwpml_table(xml)
            except Exception as e:
                _debug(f"표 {idx + 1} 읽기 실패: {e}")
                continue
            for it in analyze_table(cells, nr, nc):
                d = it["decimals"]
                findings.append({
                    "kind": "table",
                    "wrong": it["written"],
                    "correct": fmt_number(it["computed"], d),
                    "reason": f"표 {idx + 1} {it['reason']}",
                    "context": f"표 {idx + 1} · {it['row'] + 1}행 {it['col'] + 1}열",
                    "occurrence_index": None, "para": None, "near_para": None,
                    "table_index": idx, "table_row": it["row"], "table_col": it["col"],
                })
    finally:
        if start is not None:
            try:
                hwp.set_pos(*start)
            except Exception:
                pass
    return findings


def _col_letters(col):
    s, n = "", col + 1
    while n:
        n, rem = divmod(n - 1, 26)
        s = chr(65 + rem) + s
    return s


def jump_to_cell(hwp, finding):
    """표 결과를 클릭했을 때: 그 표의 그 칸으로 커서를 옮긴다."""
    idx = finding.get("table_index")
    r, c = finding.get("table_row"), finding.get("table_col")
    if idx is None or r is None or c is None:
        return False
    try:
        if not hwp.get_into_nth_table(idx):
            print(f"⚠️ 표 {idx + 1}을(를) 찾지 못했습니다(문서가 바뀌었을 수 있음).")
            return False
        if hwp.goto_addr(f"{_col_letters(c)}{r + 1}"):
            return True
        print(f"⚠️ 표 {idx + 1}의 {_col_letters(c)}{r + 1} 칸으로 이동하지 못했습니다.")
    except Exception as e:
        print(f"⚠️ 표 칸으로 이동 실패: {e}")
    return False