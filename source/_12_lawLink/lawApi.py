"""
lawApi.py — 법제처 국가법령정보 OPEN API(open.law.go.kr)로 법령을 찾고 조문을 받아 온다.

    search_law(name)             → [{"target": "law", "mst", "id", "name", "short", "kind", "ef_date", "status"}, …]
    search_admrul(name)          → [{"target": "admrul", "mst"(행정규칙일련번호), "name", "kind"(훈령·고시…), …}, …]
    resolve(ref)                 → ("done", 고른 항목) 또는 ("choose", 후보 목록)   — 법령·행정규칙을 차례로 찾는다
    fetch(item, jo)              → 법령이면 fetch_article, 행정규칙이면 fetch_admrul
    fetch_article(mst, jo)       → {"law": 법령명, "ef_date": 시행일, "art_ef_date": 조문 시행일,
                                    "lines": [(종류, 글자, 항번호), …]}
    web_url(ref)                 → 브라우저로 열 law.go.kr 주소 (API 없이도 열림)

· OC 값(OPEN API 신청 때 직접 입력한 값)은 소스에 넣지 않고 %APPDATA%\\RepoWiz\\law_api.json 에
  Windows DPAPI 로 암호화해 둔다 (같은 PC·같은 윈도우 계정에서만 풀림).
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


# ── OC 암호화 저장 (Windows DPAPI) ─────────────
# Windows 가 로그인한 사용자 계정의 키로 암호화한다(CryptProtectData).
#   · 같은 PC·같은 윈도우 계정에서만 풀 수 있다 → 파일을 다른 PC나 다른 계정으로 복사해도 못 읽는다.
#   · 암호 키를 소스에 둘 필요가 없다 (공개 소스여도 안전).
#   · 추가 설치(라이브러리) 없이 ctypes 로 Windows 기능을 직접 부른다.
# 파일 모양: {"oc_dpapi": "<base64>"}
# 예전처럼 {"oc": "평문"} 으로 저장돼 있으면 처음 읽을 때 암호화해서 다시 저장한다.

_DPAPI_ENTROPY = b"RepoWiz/law_api/OC"   # 추가 구분값 (비밀 아님 — 다른 프로그램 값과 섞이지 않게)


def _dpapi(data, encrypt):
    """DPAPI 암호화/복호화. Windows 가 아니거나 실패하면 None."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        def blob(b):
            buf = ctypes.create_string_buffer(b, len(b))
            return BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        src, _keep1 = blob(data)
        ent, _keep2 = blob(_DPAPI_ENTROPY)
        out = BLOB()
        CRYPTPROTECT_UI_FORBIDDEN = 0x01
        fn = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
        if encrypt:
            ok = fn(ctypes.byref(src), "RepoWiz OC", ctypes.byref(ent), None, None,
                    CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out))
        else:
            ok = fn(ctypes.byref(src), None, ctypes.byref(ent), None, None,
                    CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out))
        if not ok:
            return None
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            kernel32.LocalFree(out.pbData)
    except Exception:
        return None


def _read_conf():
    try:
        with open(_conf_path(), encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception:
        return {}


def get_oc():
    """저장된 OC 를 풀어서 돌려준다. 없거나 풀 수 없으면 ''."""
    import base64
    conf = _read_conf()
    enc = conf.get("oc_dpapi")
    if enc:
        try:
            raw = _dpapi(base64.b64decode(enc), encrypt=False)
        except Exception:
            raw = None
        # 다른 PC·다른 계정에서 만든 파일이면 풀리지 않는다 → 다시 입력받게 '' 를 돌려준다
        return raw.decode("utf-8").strip() if raw else ""

    plain = (conf.get("oc") or "").strip()      # 예전 평문 저장 → 암호화해서 다시 저장
    if plain:
        try:
            set_oc(plain)
        except Exception:
            pass
    return plain


def set_oc(oc):
    """OC 를 DPAPI 로 암호화해 저장한다.
    Windows 가 아닌 환경(개발·시험용)에서만 평문으로 저장한다."""
    import base64
    oc = (oc or "").strip()
    enc = _dpapi(oc.encode("utf-8"), encrypt=True) if oc else None
    if enc:
        data = {"oc_dpapi": base64.b64encode(enc).decode("ascii")}
    elif os.name != "nt":
        data = {"oc": oc}
    else:
        raise LawApiError("OC 값을 암호화하지 못해 저장하지 않았습니다.", "auth")
    tmp = _conf_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, _conf_path())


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
            "target": "law",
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
            # 편·장·절 제목: 조문 하나만 볼 때는 빼고, 법령 전체를 볼 때는 제목 줄로 넣는다
            if want_jo is None and _t(unit, "조문내용"):
                lines.append(("chapter", _t(unit, "조문내용"), None))
            continue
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


# ─────────────────────────────────────────────
# 행정규칙 (훈령·예규·고시·공고·지침·기타)
#   목록: lawSearch.do?target=admrul (nw=1 현행)   본문: lawService.do?target=admrul&ID=행정규칙일련번호
#   본문은 법령과 달리 조문이 '조문내용' 글자 덩어리로 온다(항·호가 따로 나뉘어 있지 않음).
# ─────────────────────────────────────────────

def search_admrul(name):
    """행정규칙명으로 찾기. 현행만 (요청에 nw=1, 결과의 현행연혁구분도 '현행'인 것만)."""
    key = "sa_" + hashlib.md5(name.encode("utf-8")).hexdigest()
    cached = _cache_get(key, SEARCH_CACHE_SEC)
    if cached is not None:
        return cached

    root, _ = _get("lawSearch.do", {"target": "admrul", "query": name, "nw": "1", "display": "50"})
    out = []
    for el in root.iter("admrul"):
        status = _t(el, "현행연혁구분") or _t(el, "현행연혁코드")
        item = {
            "target": "admrul",
            "mst": _t(el, "행정규칙일련번호"),
            "id": _t(el, "행정규칙ID"),
            "name": _t(el, "행정규칙명"),
            "short": "",
            "kind": _t(el, "행정규칙종류"),
            "ef_date": _t(el, "시행일자"),
            "org": _t(el, "소관부처명"),
            # 구분 값이 비어 있으면 nw=1(현행) 요청 결과이므로 현행으로 본다
            "status": status or "현행",
        }
        if item["mst"] and item["status"] == "현행":
            out.append(item)
    _cache_put(key, out)
    return out


def _adm_lines(text, hang_from=None):
    """조문내용 글자 덩어리 → [(종류, 글자, 항번호)]. 줄 머리로 항(①)·호(1.)·목(가.)을 가린다."""
    import re
    lines = []
    hn = hang_from
    for raw in (text or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.match(r"^(제\s*\d+\s*조(?:\s*의\s*\d+)?\s*(?:\([^)]*\))?)\s*(.*)$", s)
        if m and not lines:                          # 첫 줄: 조 제목 (뒤에 ① 이 붙어 오면 나눈다)
            lines.append(("title", m.group(1), None))
            s = m.group(2).strip()
            if not s:
                continue
        if s[0] in _CIRCLED:
            hn = _CIRCLED.index(s[0]) + 1
            lines.append(("hang", s, hn))
        elif re.match(r"^\d+\.\s", s) or re.match(r"^\d+\.$", s):
            lines.append(("ho", s, hn))
        elif re.match(r"^[가-하]\.\s", s):
            lines.append(("mok", s, hn))
        else:
            lines.append(("hang" if not lines or lines[-1][0] == "title" else lines[-1][0], s, hn))
    return lines


def parse_admrul(root, jo=None):
    """행정규칙 본문 응답 → {"law", "ef_date", "lines"}. jo='000500' 이면 제5조만."""
    import re
    name = ""
    ef = ""
    for el in root.iter("행정규칙명"):
        name = (el.text or "").strip()
        break
    for el in root.iter("시행일자"):
        ef = (el.text or "").strip()
        break

    texts = [(el.text or "").strip() for el in root.iter("조문내용") if (el.text or "").strip()]
    if jo:
        n, br = int(jo[:4]), int(jo[4:])
        pat = re.compile(r"^\s*제\s*%d\s*조" % n + (r"\s*의\s*%d(?!\d)" % br if br else r"(?!\s*의\s*\d)"))
        hit = next((x for x in texts if pat.match(x)), None)
        lines = _adm_lines(hit) if hit else []
    else:
        lines = []
        for x in texts:
            lines.extend(_adm_lines(x))
    return {"law": name, "ef_date": ef, "art_ef_date": "", "lines": lines}


def fetch_admrul(seq, jo=None):
    """행정규칙일련번호(seq)의 조문(jo) 또는 전체."""
    key = f"aa_{seq}_{jo or 'all'}"
    cached = _cache_get(key, ARTICLE_CACHE_SEC)
    if cached is not None:
        cached["lines"] = [tuple(x) for x in cached["lines"]]
        return cached

    root, raw = _get("lawService.do", {"target": "admrul", "ID": seq})
    data = parse_admrul(root, jo)
    if not data["lines"]:
        p = _dump_raw(raw)
        raise LawApiError("해당 조문을 찾지 못했습니다." + (f"\n(응답 저장: {p})" if p else ""),
                          "notfound")
    _cache_put(key, data)
    return data


# ─────────────────────────────────────────────
# 법령 + 행정규칙 함께 찾기
# ─────────────────────────────────────────────

def resolve(ref):
    """이름이 똑같은 현행 법령·행정규칙을 찾는다.
    ref['hint'] 가 'admrul'(지침·고시·세칙 …)이면 행정규칙부터, 아니면 법령부터 찾고,
    똑같은 이름이 없으면 다른 쪽도 찾아본다.
    반환: ("done", 항목) | ("choose", 후보 목록)."""
    order = [search_admrul, search_law] if ref.get("hint") == "admrul" else [search_law, search_admrul]
    pool = []
    for fn in order:
        results = fn(ref["name"])
        hit = pick_law(ref["name"], results)
        if hit is not None:
            return "done", hit
        pool.extend(results)
    if not pool:
        raise LawApiError(f"'{ref['name']}' 법령·행정규칙을 찾지 못했습니다.", "notfound")
    return "choose", pool


def fetch(item, jo=None):
    if item.get("target") == "admrul":
        return fetch_admrul(item["mst"], jo)
    return fetch_article(item["mst"], jo)


def web_url(ref):
    """law.go.kr 웹 주소 (OC·IP 등록 없이 열림)
        법령    : https://www.law.go.kr/법령/근로기준법/제23조
        행정규칙: https://www.law.go.kr/행정규칙/공공데이터관리지침"""
    if ref.get("target") == "admrul":
        return "https://www.law.go.kr" + urllib.parse.quote("/행정규칙/" + ref["name"].replace(" ", ""))
    path = "/법령/" + ref["name"]
    if ref.get("jo"):
        path += f"/제{ref['jo']}조"
        if ref.get("branch"):
            path += f"의{ref['branch']}"
    return "https://www.law.go.kr" + urllib.parse.quote(path)