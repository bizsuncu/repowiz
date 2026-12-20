"""
lawApi.py — 법제처 국가법령정보 OPEN API(open.law.go.kr)로 법령을 찾고 조문을 받아 온다.

    search_law(name)             → [{"mst", "id", "name", "short", "kind", "ef_date", "status"}, …]
    fetch_article(mst, jo)       → {"law": 법령명, "ef_date": 시행일, "art_ef_date": 조문 시행일,
                                    "lines": [(종류, 글자, 항번호), …]}
    web_url(ref)                 → 브라우저로 열 law.go.kr 주소 (API 없이도 열림)

· OC 값(OPEN API 신청 때 직접 입력한 값)은 소스에 넣지 않고 %APPDATA%\\RepoWiz\\law_api.json 에 둔다.
· 법제처는 신청 때 등록한 IP에서 온 요청만 받는다. 다른 IP면 '사용자 정보 검증에 실패' 응답이 온다.
· 네트워크 호출은 시간이 걸릴 수 있으니 메인 스레드가 아닌 곳에서 부른다(lawViewer 가 그렇게 한다).
· 받은 결과는 %APPDATA%\\RepoWiz\\lawcache 에 저장해 두고 다시 쓴다.
"""

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://www.law.go.kr/DRF"
TIMEOUT_SEC = 8
SEARCH_CACHE_SEC = 3600                 # 법령 찾기 결과: 1시간 (개정 시행되면 현행 일련번호가 바뀜)
ARTICLE_CACHE_SEC = 30 * 24 * 3600      # 조문: 일련번호(MST)가 같으면 내용도 같음


class LawApiError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 오류. kind: 'auth' | 'network' | 'notfound' | 'format'"""

    def __init__(self, msg, kind="format"):
        super().__init__(msg)
        self.kind = kind


# ─────────────────────────────────────────────
# 저장 위치 · OC
# ─────────────────────────────────────────────

def _app_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "RepoWiz")
    os.makedirs(d, exist_ok=True)
    return d


def _conf_path():
    return os.path.join(_app_dir(), "law_api.json")


def get_oc():
    try:
        with open(_conf_path(), encoding="utf-8") as f:
            return (json.load(f).get("oc") or "").strip()
    except Exception:
        return ""


def set_oc(oc):
    with open(_conf_path(), "w", encoding="utf-8") as f:
        json.dump({"oc": (oc or "").strip()}, f, ensure_ascii=False)


def _cache_dir():
    d = os.path.join(_app_dir(), "lawcache")
    os.makedirs(d, exist_ok=True)
    return d


def _cache_get(key, max_age):
    p = os.path.join(_cache_dir(), key + ".json")
    try:
        if time.time() - os.path.getmtime(p) > max_age:
            return None
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _cache_put(key, data):
    try:
        with open(os.path.join(_cache_dir(), key + ".json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


def _dump_raw(raw):
    """해석하지 못한 응답을 로그 폴더에 남긴다 (원인 확인용)."""
    try:
        d = os.path.join(_app_dir(), "logs")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "law_last_response.xml")
        with open(p, "wb") as f:
            f.write(raw)
        return p
    except Exception:
        return None


# ─────────────────────────────────────────────
# 호출
# ─────────────────────────────────────────────

def _get(endpoint, params):
    oc = get_oc()
    if not oc:
        raise LawApiError("법제처 OPEN API의 OC 값이 설정되어 있지 않습니다.", "auth")
    q = {"OC": oc, "type": "XML"}
    q.update(params)
    url = f"{BASE}/{endpoint}?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (RepoWiz)"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise LawApiError(f"law.go.kr 응답 오류 (HTTP {e.code})", "network")
    except Exception as e:
        raise LawApiError(
            "law.go.kr 에 연결하지 못했습니다. 인터넷(업무망 차단 여부)을 확인해 주세요.\n"
            f"({e.__class__.__name__}: {e})", "network")

    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        p = _dump_raw(raw)
        raise LawApiError("law.go.kr 응답을 읽지 못했습니다." + (f"\n(응답 저장: {p})" if p else ""))

    # 인증 실패: <Response><result>사용자 정보 검증에 실패…</result><msg>…</msg></Response>
    result = (root.findtext("result") or "").strip()
    if root.tag == "Response" or "실패" in result:
        msg = (root.findtext("msg") or "").strip()
        raise LawApiError(
            (result or "사용자 정보 검증에 실패했습니다.") + ("\n" + msg if msg else "") +
            "\n\nOC 값과, open.law.go.kr 신청 정보에 이 PC의 공인 IP가 등록되어 있는지 확인해 주세요.",
            "auth")
    return root, raw


def _t(el, tag):
    return (el.findtext(tag) or "").strip()


def search_law(name):
    """법령명으로 찾기. 법제처가 '현행'으로 표시한 법령만 돌려준다 (연혁·시행예정 등은 뺀다)."""
    key = "s_" + hashlib.md5(name.encode("utf-8")).hexdigest()
    cached = _cache_get(key, SEARCH_CACHE_SEC)
    if cached is not None:
        return cached

    root, _ = _get("lawSearch.do", {"target": "law", "query": name, "display": "50"})
    out = []
    for law in root.iter("law"):
        item = {
            "mst": _t(law, "법령일련번호"),
            "id": _t(law, "법령ID"),
            "name": _t(law, "법령명한글"),
            "short": _t(law, "법령약칭명"),
            "kind": _t(law, "법령구분명"),
            "ef_date": _t(law, "시행일자"),
            "status": _t(law, "현행연혁코드"),
        }
        if item["mst"] and item["status"] == "현행":
            out.append(item)
    _cache_put(key, out)
    return out


def pick_law(name, results):
    """검색 결과에서 법령명(또는 약칭)이 똑같은 것. 띄어쓰기 차이는 무시. 없으면 None."""
    from .lawRef import norm_name
    want = norm_name(name)
    for r in results:
        if norm_name(r["name"]) == want:
            return r
    for r in results:
        if r.get("short") and norm_name(r["short"]) == want:
            return r
    return None


_CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _hang_no(text):
    """'①' 또는 '1' → 1. 모르면 None."""
    text = (text or "").strip()
    if text and text[0] in _CIRCLED:
        return _CIRCLED.index(text[0]) + 1
    digits = "".join(ch for ch in text if ch.isdigit())
    return int(digits) if digits else None


def _ef_of(el):
    """요소 바로 아래에 '…시행일…' 태그(항시행일자·호시행일자 등)가 있으면 그 날짜(YYYYMMDD)."""
    for c in list(el):
        if "시행일" in c.tag:
            v = (c.text or "").strip()
            if len(v) == 8 and v.isdigit():
                return v
    return ""


def parse_article(root, jo=None):
    """lawService 응답에서 조문 줄들을 뽑는다.
    lines: [(종류, 글자, 항번호)]
        종류 = 'title' | 'hang' | 'ho' | 'mok' | 'text'
             | 'note:hang' | 'note:ho' | 'note:mok'  (그 항·호·목의 시행일이 조문 시행일과 다를 때만)
    본문 안에 '[시행일: …]' 같은 표시가 들어 있으면 본문 그대로 보인다."""
    law_name = ""
    ef_date = ""
    basic = root.find(".//기본정보")
    if basic is not None:
        law_name = _t(basic, "법령명_한글") or _t(basic, "법령명한글")
        ef_date = _t(basic, "시행일자")

    art_ef_date = ""
    want_jo = int(jo[:4]) if jo else None
    want_br = int(jo[4:]) if jo else None

    lines = []
    for unit in root.iter("조문단위"):
        if _t(unit, "조문여부") not in ("", "조문"):
            continue                                   # 편·장·절 제목 등
        if want_jo is not None:
            try:
                no = int(_t(unit, "조문번호") or -1)
                br = int(_t(unit, "조문가지번호") or 0)
            except ValueError:
                continue
            if no != want_jo or br != want_br:
                continue

        # 조문별 시행일(있을 때만) — 법령 시행일과 따로 표기한다
        unit_ef = _t(unit, "조문시행일자") or _t(unit, "시행일자")
        if want_jo is not None and not art_ef_date:
            art_ef_date = unit_ef

        head = _t(unit, "조문내용")
        if head:
            lines.append(("title", head, None))
        for hang in unit.findall("항"):
            hn = _hang_no(_t(hang, "항번호"))
            hang_ef = _ef_of(hang) or unit_ef
            if hang_ef and hang_ef != unit_ef:
                lines.append(("note:hang", f"이 항 시행일: {hang_ef}", hn))
            ht = _t(hang, "항내용")
            if ht:
                lines.append(("hang", ht, hn))
            for ho in hang.findall("호"):
                ho_ef = _ef_of(ho) or hang_ef
                if ho_ef and ho_ef != hang_ef:
                    lines.append(("note:ho", f"이 호 시행일: {ho_ef}", hn))
                t = _t(ho, "호내용")
                if t:
                    lines.append(("ho", t, hn))
                for mok in ho.findall("목"):
                    mok_ef = _ef_of(mok) or ho_ef
                    if mok_ef and mok_ef != ho_ef:
                        lines.append(("note:mok", f"이 목 시행일: {mok_ef}", hn))
                    for mt in mok.findall("목내용"):
                        if (mt.text or "").strip():
                            lines.append(("mok", mt.text.strip(), hn))
        if want_jo is not None and lines:
            break

    if not lines and want_jo is None:
        # 구조를 모를 때: '…내용' 태그를 차례대로
        for el in root.iter():
            if el.tag.endswith("내용") and (el.text or "").strip():
                lines.append(("text", el.text.strip(), None))
    return {"law": law_name, "ef_date": ef_date, "art_ef_date": art_ef_date, "lines": lines}


def fetch_article(mst, jo=None):
    """일련번호(MST)의 조문(jo='002300') 또는 법령 전체(jo=None)."""
    key = f"a_{mst}_{jo or 'all'}"
    cached = _cache_get(key, ARTICLE_CACHE_SEC)
    if cached is not None:
        cached["lines"] = [tuple(x) for x in cached["lines"]]
        return cached

    params = {"target": "law", "MST": mst}
    if jo:
        params["JO"] = jo
    root, raw = _get("lawService.do", params)
    data = parse_article(root, jo)
    if not data["lines"]:
        p = _dump_raw(raw)
        raise LawApiError("해당 조문을 찾지 못했습니다." + (f"\n(응답 저장: {p})" if p else ""),
                          "notfound")
    _cache_put(key, data)
    return data


def web_url(ref):
    """law.go.kr 웹 주소: https://www.law.go.kr/법령/근로기준법/제23조 (OC·IP 등록 없이 열림)."""
    path = "/법령/" + ref["name"]
    if ref.get("jo"):
        path += f"/제{ref['jo']}조"
        if ref.get("branch"):
            path += f"의{ref['branch']}"
    return "https://www.law.go.kr" + urllib.parse.quote(path)