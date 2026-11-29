"""
usageLog.py — RepoWiz 실행 기록을 docuCheck 서버에 남긴다(사용자 수 집계용).

용어 사전(termDict.py)처럼 서버 DB에 직접 접근하지 않고, docuCheck 서버의
API에 HTTP로 보낸다. 서버가 받은 내용을 DB에 저장한다.

보내는 내용(JSON, POST) — 이 네 가지만 보낸다:
    {
        "event":       "start",                       # 이벤트 이름(실행 기록)
        "app_version": "1.0",
        "client_time": "2026-10-18T15:50:12+09:00",   # PC 기준 실행 시각
        "ip":          "10.20.30.40"                  # 이 PC가 서버로 나갈 때 쓰는 IP
    }
    - ip는 서버 주소로 나가는 네트워크 카드의 IP를 확인해서 넣는다(실제로 패킷을
      보내지 않는 방식). 확인하지 못하면 ""로 보낸다.
    - 서버에서도 요청이 들어온 IP(접속 IP)를 함께 기록해 두면, 중간에 프록시 등이
      있어도 비교해 볼 수 있다.

동작 원칙:
    - 내부용(config.KIND_OF_RELEASE == internal_release)에서만 보낸다.
      공개용에서는 아무것도 보내지 않는다(docuCheck 서버는 내부망 전용).
    - RepoWiz가 시작할 때 딱 한 번 API를 호출한다.
    - 프로그램 시작을 늦추거나 막지 않는다: 별도 스레드에서 보내고, 3초 안에
      응답이 없거나 실패하면 그냥 끝낸다(다시 보내지 않고, PC에 아무것도 남기지 않는다).
    - 한글 COM은 건드리지 않는다.

★ docuCheck 서버 설정 — 아래 주소를 실제 API에 맞게 고쳐야 한다.
  _00_common/config.py에 같은 이름의 변수가 있으면 그 값이 우선한다.
  API 키·SSL 검증 설정은 용어 사전(termDict.py)과 같은 값을 쓴다.
"""

import datetime
import json
import socket
import sys
import threading
from urllib.parse import urlparse
from _00_common.config import APP_VERSION, DOCU_CHECK_SVR_IP, is_internal_release


def _usage_url(base):
    """서버 주소(프로필의 DOCU_CHECK_SVR_IP)로 실행 기록 API 주소를 만든다.
    주소에 http:// · https:// 가 이미 있으면 그대로, 없으면 http:// 를 붙인다.
    주소가 비어 있으면(공개용) 빈 문자열."""
    base = (base or "").strip().rstrip("/")
    if not base:
        return ""
    if "://" not in base:
        base = "http://" + base
    return base + "/api/usage-logs"


# 공개용이면 주소 자체를 비운다(보낼 곳이 없음)
DOCUCHECK_USAGE_API_URL = _usage_url(DOCU_CHECK_SVR_IP) if is_internal_release() else ""
# ※ 서버 주소는 소스에 적지 않는다 — private\profiles\internal.toml(빌드) / private\local_dev.toml(개발)의 DOCU_CHECK_SVR_IP
USAGE_LOG_ENABLED = True            # False로 하면 기록을 보내지 않는다
APP_VERSION = APP_VERSION           # 설치 파일(AppVersion)과 맞춰서 관리
TIMEOUT_SEC = 3


def _cfg(name, default):
    try:
        from _00_common import config as _c
        return getattr(_c, name, default)
    except Exception:
        return default


def _api_url():
    return (_cfg("DOCUCHECK_USAGE_API_URL", DOCUCHECK_USAGE_API_URL) or "").strip()


def _route_ip(host, port):
    """host로 나갈 때 운영체제가 고르는 출발 IP. UDP 소켓을 '연결'만 해서
    읽는다(UDP라 실제로 패킷은 나가지 않는다). 실패하면 ""."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((host, port))
            return s.getsockname()[0]
        finally:
            s.close()
    except Exception:
        return ""


def _usable(ip):
    """PC를 구분하는 데 쓸 수 있는 IP인지: 127.x(자기 자신), 169.254.x(주소를
    못 받은 상태), 0.0.0.0은 제외."""
    return bool(ip) and not ip.startswith(("127.", "169.254.", "0."))


def _ip_from_gateway_adapter():
    """Windows: 기본 게이트웨이가 설정된 네트워크 카드(=실제로 망에 연결된 물리 카드)의
    IPv4. VMware·VirtualBox 같은 가상 카드는 보통 게이트웨이가 없어서 걸러진다."""
    if not sys.platform.startswith("win"):
        return ""
    try:
        import subprocess
        ps = ("Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -ne $null "
              "-and $_.NetAdapter.Status -eq 'Up' } | ForEach-Object { $_.IPv4Address.IPAddress }")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=8,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for line in out.stdout.split():
            if _usable(line.strip()):
                return line.strip()
    except Exception:
        pass
    return ""


def _ip_from_hostname():
    """PC 이름으로 조회한 IPv4 중 쓸 수 있는 것(사설망 대역 우선)."""
    try:
        ips = {ai[4][0] for ai in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    except Exception:
        return ""
    ips = [ip for ip in ips if _usable(ip)]
    private = [ip for ip in ips if ip.startswith(("10.", "192.168.")) or
               (ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31)]
    return (private or ips or [""])[0]


def get_local_ip():
    """이 PC의 물리 네트워크 카드 IP.
    1) 서버로 나갈 때 쓰는 IP (서버가 다른 PC일 때 가장 정확)
    2) 서버가 같은 PC(127.0.0.1)라 1)이 127.x이면 → 기본 경로(외부로 나가는 길)의 IP
    3) 그래도 안 되면 → 기본 게이트웨이가 있는 네트워크 카드의 IP (Windows)
    4) 마지막으로 → PC 이름으로 조회한 IP"""
    try:
        u = urlparse(_api_url())
        host = u.hostname
        port = u.port or (443 if u.scheme == "https" else 80)
    except Exception:
        host, port = None, 80

    for ip in (
        _route_ip(host, port) if host else "",
        _route_ip("8.8.8.8", 53),      # 기본 경로 기준(UDP '연결'만 — 실제로 나가지 않음)
    ):
        if _usable(ip):
            return ip
    for fn in (_ip_from_gateway_adapter, _ip_from_hostname):
        ip = fn()
        if _usable(ip):
            return ip
    return ""


def _make_record(event):
    return {
        "event": event,
        "app_version": _cfg("APP_VERSION", APP_VERSION),
        "client_time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "ip": get_local_ip(),
    }


def _headers():
    # API 키·인증 헤더는 용어 사전과 같은 설정을 쓴다.
    try:
        from _08_textCheck import termDict as td
        key = td._cfg("DOCUCHECK_API_KEY", td.DOCUCHECK_API_KEY)
        header = td._cfg("DOCUCHECK_AUTH_HEADER", td.DOCUCHECK_AUTH_HEADER) or "Authorization"
    except Exception:
        key, header = "", "Authorization"
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    if key:
        h[header] = f"Bearer {key}" if header.lower() == "authorization" else key
    return h


def _verify_ssl():
    try:
        from _08_textCheck import termDict as td
        return td._cfg("DOCUCHECK_VERIFY_SSL", td.DOCUCHECK_VERIFY_SSL)
    except Exception:
        return True


def _post(record):
    """한 건 전송. 성공하면 True. 공개용이면 절대 보내지 않는다."""
    if not is_internal_release():
        return False
    import requests
    url = _api_url()
    if not url:
        return False
    resp = requests.post(url, data=json.dumps(record, ensure_ascii=False).encode("utf-8"),
                         headers=_headers(), timeout=TIMEOUT_SEC, verify=_verify_ssl())
    ok = 200 <= resp.status_code < 300
    if not ok:
        # 실패 원인을 알 수 있도록 상태 코드와 응답 앞부분을 남긴다.
        print(f"ℹ️ 실행 기록 응답: HTTP {resp.status_code} {resp.text[:200]!r}")
    return ok


def _send_once(event):
    if not is_internal_release():                 # 공개용: 기록을 만들지도 보내지도 않음
        return
    # 기록 만들기(IP 확인 시 서버 이름 조회가 있을 수 있음)도 이 작업 스레드에서 한다.
    # 실패해도 다시 보내거나 따로 남기지 않는다.
    try:
        record = _make_record(event)
        print(f"ℹ️ 실행 기록 전송: {record}")
        ok = _post(record)
    except Exception as e:
        # 연결 실패·시간 초과 등 예외 종류를 남긴다.
        print(f"ℹ️ 실행 기록 전송 오류: {type(e).__name__}: {e}")
        ok = False
    if not ok:
        print("ℹ️ 실행 기록을 서버에 보내지 못했습니다(무시하고 계속).")


def send_start_log():
    """RepoWiz 시작 기록을 백그라운드로 보낸다(호출 즉시 돌아온다).
    공개용에서는 보내지 않는다."""
    if not is_internal_release():
        return
    if not _cfg("USAGE_LOG_ENABLED", USAGE_LOG_ENABLED):
        return
    threading.Thread(target=_send_once, args=("start",), daemon=True).start()