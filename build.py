"""
build.py — RepoWiz 배포판 빌드 (repowiz 폴더에서 실행)

    venv\\Scripts\\python build.py public      → 대외(공개)용   dist\\public\\repowiz\\
    venv\\Scripts\\python build.py internal    → 기관 내부용 dist\\internal\\repowiz\\
    (끝에 --no-setup 을 붙이면 설치 파일은 만들지 않는다)

하는 일
  1) private\\profiles\\<종류>.toml 을 읽어 source\\_00_common\\_build_info.py 를 만든다.
     (config.py 가 이 값으로 기본값을 덮어쓴다 — 소스에는 내부 값이 남지 않는다)
  2) 공개용이면: 소스 코드의 문자열에 내부 서버 주소·키·집 IP 가 들어 있지 않은지 검사한다.
     (private\\profiles\\internal.toml 과 private\\local_dev.toml 의 '비밀 값'으로 찾는다)
  3) PyInstaller 로 빌드한다(예전 명령과 같은 옵션 + 내장 사전 CSV).
     공개용은 AI 폴더(_01_AI, _01_LLM)를 통째로 빼고 빌드한 뒤, 정말 빠졌는지 확인한다.
  4) 끝나면(성공·실패 모두) _build_info.py 를 지운다.
  5) Inno Setup(ISCC)이 있으면 설치 파일을 만든다.
       public → installer_public.iss / internal → installer_internal.iss
       installer_output\\RepoWiz_설치_공개용_1.0.exe / RepoWiz_설치_내부용_1.0.exe

폴더 구조
  repowiz\\
    build.py                 ← 이 파일
    repowiz.ico
    source\\                  ← 코드 (깃허브에 올림)
    private\\                 ← 깃허브·배포판에 넣지 않음 (.gitignore)
      profiles\\public.toml
      profiles\\internal.toml
      local_dev.toml         ← 소스로 바로 실행할 때만 쓰는 개발용 값
    build\\<종류>\\  dist\\<종류>\\  ← 빌드 결과
"""

import os
import shutil
import subprocess
import sys
import tokenize

ROOT = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(ROOT, "source")
PRIVATE = os.path.join(ROOT, "private")
BUILD_INFO = os.path.join(SOURCE, "_00_common", "_build_info.py")

# 프로필에서 받아들이는 이름(config.OVERRIDABLE 과 같게 유지)
ALLOWED = (
    "APP_VERSION", "KIND_OF_RELEASE",
    "INTERNAL_LLM_URL", "MODEL_NAME", "TIMEOUT",
    "DOCU_CHECK_SVR_IP", "DOCUCHECK_API_KEY",
)
# 예전에 쓰던 이름 — 이제는 KIND_OF_RELEASE 하나로 정한다(프로필에 남아 있으면 지우라고 알림)
REMOVED_KEYS = ("IS_HOME", "USE_AI", "LLM_TYPE", "OLLAMA_LOCAL_URL", "OLLAMA_REMOTE_URL",
                "OLLAMA_MODEL_LOCAL", "OLLAMA_MODEL_REMOTE")
# 공개용에 들어가면 안 되는 '비밀' 이름 — 이 값들이 소스 문자열에 있으면 공개용 빌드를 멈춘다
SECRET_KEYS = ("DOCU_CHECK_SVR_IP", "DOCUCHECK_API_KEY", "INTERNAL_LLM_URL", "MODEL_NAME")

KIND_VALUE = {"public": "public_release", "internal": "internal_release"}

# 공개용 빌드에 넣지 않는 내부 전용 코드 — 공개용에는 AI 기능이 아예 없으므로
# AI 폴더(_01_AI, _01_LLM)를 통째로 뺀다. 부르는 쪽은 모두 is_internal_release() 로 막혀 있다.
# 이 폴더·파일들은 '공개용 점검'에서도 검사하지 않는다(어차피 안 들어감).
INTERNAL_ONLY_PACKAGES = (
    "_01_AI",                               # AI 탈고·요약·채우기·대화
    "_01_LLM",                              # 내부망 LLM 연결·API KEY
)
INTERNAL_ONLY_MODULES = (
    "_00_common.internal_secret",
)


def read_simple_toml(path):
    """key = 값 형식의 간단한 TOML(문자열·숫자·true/false, # 주석)."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith(("#", "[")) or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip()
            if val[:1] in ('"', "'"):
                q = val[0]
                end = val.find(q, 1)
                val = val[1:end] if end > 0 else val[1:]
            else:
                val = val.split("#", 1)[0].strip()
                if val.lower() in ("true", "false"):
                    val = (val.lower() == "true")
                else:
                    try:
                        val = int(val)
                    except ValueError:
                        try:
                            val = float(val)
                        except ValueError:
                            pass
            out[key] = val
    return out


def fail(msg):
    print(f"\n❌ {msg}")
    sys.exit(1)


def load_profile(kind):
    path = os.path.join(PRIVATE, "profiles", f"{kind}.toml")
    if not os.path.isfile(path):
        fail(f"프로필이 없습니다: {path}")
    prof = read_simple_toml(path)
    old = [k for k in prof if k in REMOVED_KEYS]
    if old:
        fail(f"{os.path.basename(path)} 에 이제 쓰지 않는 이름이 있습니다(지워 주세요): {', '.join(old)}\n"
             "   AI 사용 여부·LLM 종류는 KIND_OF_RELEASE(공개용=AI 없음, 내부용=내부망 AI)로 정해집니다.")
    unknown = [k for k in prof if k not in ALLOWED]
    if unknown:
        fail(f"{os.path.basename(path)} 에 모르는 이름이 있습니다(오타 확인): {', '.join(unknown)}")
    prof["KIND_OF_RELEASE"] = KIND_VALUE[kind]          # 종류는 명령으로 정한다(파일 값보다 우선)
    if kind == "public":
        prof["DOCUCHECK_API_KEY"] = ""                  # 공개용에는 키·서버 주소를 절대 넣지 않음
        prof["DOCU_CHECK_SVR_IP"] = ""
        prof["INTERNAL_LLM_URL"] = ""
        prof.pop("MODEL_NAME", None)                    # 내부망 AI 모델 이름도 넣지 않음
    return prof


def write_build_info(prof, kind):
    lines = ["# 자동 생성 — build.py 가 빌드 때만 만들고 끝나면 지운다. 직접 고치거나 커밋하지 말 것.",
             f"# 빌드 종류: {kind}"]
    for k in ALLOWED:
        if k in prof:
            lines.append(f"{k} = {prof[k]!r}")
    with open(BUILD_INFO, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def secret_values():
    """내부 프로필·개발 설정에 적힌 비밀 값들(주소는 호스트 부분도 함께)."""
    vals = set()
    for path in (os.path.join(PRIVATE, "profiles", "internal.toml"),
                 os.path.join(PRIVATE, "local_dev.toml")):
        if not os.path.isfile(path):
            continue
        prof = read_simple_toml(path)
        for k in SECRET_KEYS:
            v = str(prof.get(k) or "").strip()
            if len(v) < 6 or "localhost" in v or "127.0.0.1" in v:
                continue
            vals.add(v)
            host = v.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0]
            if len(host) >= 6:
                vals.add(host)
    return vals


def scan_source_for_secrets():
    """소스(.py)의 '문자열'에 비밀 값이 있는지 찾는다. 주석은 exe 에 안 들어가므로 경고만."""
    secrets = secret_values()
    if not secrets:
        print("  (비교할 비밀 값이 없어 검사를 건너뜀 — private\\profiles\\internal.toml 확인)")
        return
    skip = {os.path.normpath(os.path.join(SOURCE, *m.split("."))) + ".py"
            for m in INTERNAL_ONLY_MODULES}
    hits, notes = [], []
    for dirpath, dirnames, files in os.walk(SOURCE):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__",) + INTERNAL_ONLY_PACKAGES]  # 공개용에 안 들어가는 폴더
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, ROOT)
            if os.path.normpath(path) in skip:
                continue                                   # 공개용에 안 들어가는 내부 전용 파일
            try:
                with tokenize.open(path) as f:
                    for tok in tokenize.generate_tokens(f.readline):
                        if tok.type not in (tokenize.STRING, tokenize.COMMENT):
                            continue
                        for s in secrets:
                            if s in tok.string:
                                where = f"{rel}:{tok.start[0]}"
                                (hits if tok.type == tokenize.STRING else notes).append((where, s))
            except (SyntaxError, UnicodeDecodeError, tokenize.TokenError) as e:
                print(f"  ⚠️ {rel} 을 읽지 못함: {e}")
    for where, s in notes:
        print(f"  ⚠️ 주석에 내부 값이 있습니다(exe 에는 안 들어가지만 깃허브에는 보임): {where}  ← {s}")
    if hits:
        for where, s in hits:
            print(f"  ❌ 코드 문자열에 내부 값이 있습니다: {where}  ← {s}")
        fail("공개용 빌드를 멈춥니다. 위 값을 소스에서 빼고 프로필로 옮겨 주세요.")
    print("  ✅ 소스 문자열에 내부 서버 주소·키가 없습니다.")


def forbidden_words():
    """private\\forbidden_words.txt — 공개 소스에 나오면 안 되는 낱말(한 줄에 하나, # 주석)."""
    path = os.path.join(PRIVATE, "forbidden_words.txt")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [w.strip() for w in f if w.strip() and not w.strip().startswith("#")]


def scan_forbidden_words():
    """공개되는 파일(코드·주석·파일 이름)에 금지 낱말이 있는지 찾는다. 대소문자는 가리지 않는다.
    AI 폴더(_01_AI, _01_LLM)는 공개되지 않으므로 검사하지 않는다."""
    words = [w.lower() for w in forbidden_words()]
    if not words:
        print("  (private\\forbidden_words.txt 가 없어 금지 낱말 검사를 건너뜀)")
        return
    targets = [os.path.join(ROOT, n) for n in os.listdir(ROOT)
               if n.endswith((".py", ".iss")) or n == ".gitignore"]
    for dirpath, dirnames, files in os.walk(SOURCE):
        dirnames[:] = [d for d in dirnames if d not in ("__pycache__",) + INTERNAL_ONLY_PACKAGES]
        targets += [os.path.join(dirpath, n) for n in files if n.endswith((".py", ".csv", ".md", ".txt"))]
    hits = []
    for path in targets:
        rel = os.path.relpath(path, ROOT)
        for w in words:
            if w in rel.lower():
                hits.append((rel, 0, w))
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                for no, line in enumerate(f, 1):
                    low = line.lower()
                    hits += [(rel, no, w) for w in words if w in low]
        except OSError:
            pass
    if hits:
        for rel, no, w in hits:
            print(f"  ❌ 금지 낱말 '{w}': {rel}" + (f":{no}" if no else " (파일 이름)"))
        fail("공개되는 파일에 금지 낱말이 있습니다. 이름을 바꾼 뒤 다시 빌드해 주세요.")
    print("  ✅ 공개되는 파일에 금지 낱말이 없습니다.")


def find_data(name):
    """templates / _99_manual 은 source 안 또는 repowiz 바로 아래 어디에 있든 찾는다."""
    for base in (SOURCE, ROOT):
        p = os.path.join(base, name)
        if os.path.exists(p):
            return p
    fail(f"'{name}' 폴더/파일을 찾지 못했습니다(source 또는 repowiz 바로 아래).")


def run_pyinstaller(kind):
    work = os.path.join(ROOT, "build", kind)
    dist = os.path.join(ROOT, "dist", kind)
    datas = [
        (find_data("templates"), "templates"),
        (find_data("_99_manual"), "_99_manual"),
        (os.path.join(SOURCE, "_08_textCheck", "term_rules_bundled.csv"), "_08_textCheck"),
        (os.path.join(SOURCE, "_08_textCheck", "public_lang_rules_bundled.csv"), "_08_textCheck"),
    ]
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
           "--onedir", "--noconsole",
           "--icon", os.path.join(ROOT, "repowiz.ico"),
           "--name", "repowiz",
           "--paths", SOURCE,
           "--workpath", work, "--distpath", dist, "--specpath", work]
    for src, dst in datas:
        if not os.path.exists(src):
            fail(f"빌드에 넣을 파일이 없습니다: {src}")
        cmd += ["--add-data", f"{src}{os.pathsep}{dst}"]
    if kind == "public":
        for m in INTERNAL_ONLY_PACKAGES + INTERNAL_ONLY_MODULES:   # 내부 전용(AI)은 공개판에서 뺀다
            cmd += ["--exclude-module", m]
    cmd.append(os.path.join(SOURCE, "repowiz.py"))
    print("\n▶ PyInstaller 실행\n  " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        fail("PyInstaller 빌드가 실패했습니다.")
    if kind == "public":
        check_no_ai_in_build(work)
    return os.path.join(dist, "repowiz")


def check_no_ai_in_build(work):
    """공개용 결과물에 AI 폴더(_01_AI, _01_LLM)의 코드가 들어가지 않았는지 확인한다."""
    toc = None
    for dirpath, _, files in os.walk(work):
        for name in files:
            if name.startswith("PYZ") and name.endswith(".toc"):
                toc = os.path.join(dirpath, name)
    if not toc:
        print("  (PYZ 목록 파일을 찾지 못해 AI 코드 포함 여부 확인을 건너뜀)")
        return
    with open(toc, encoding="utf-8", errors="ignore") as f:
        text = f.read()
    found = sorted({p for p in INTERNAL_ONLY_PACKAGES + INTERNAL_ONLY_MODULES
                    if f"'{p}'" in text or f"'{p}." in text})
    if found:
        fail(f"공개용 결과물에 내부 전용 코드가 들어갔습니다: {', '.join(found)}")
    print("  ✅ 공개용 결과물에 AI(내부 전용) 코드가 없습니다.")


ISCC_CANDIDATES = (
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
)


def make_setup(kind, version):
    """종류에 맞는 .iss 로 설치 파일을 만든다(ISCC 가 없으면 안내만)."""
    iss_name = "installer_public.iss" if kind == "public" else "installer_internal.iss"
    iss = os.path.join(ROOT, iss_name)
    if not os.path.isfile(iss):
        print(f"  ({iss_name} 가 없어 설치 파일은 건너뜀)")
        return
    iscc = shutil.which("ISCC") or next((p for p in ISCC_CANDIDATES if os.path.isfile(p)), None)
    if not iscc:
        print("  (Inno Setup(ISCC.exe)을 찾지 못해 설치 파일은 건너뜀 — 직접 만들 때: "
              f"Inno Setup 에서 {iss_name} 을 열고 [Compile])")
        return
    ver = str(version or "1.0").lstrip("vV")
    cmd = [iscc, f"/DAppVer={ver}", iss]
    print("\n▶ 설치 파일 만들기\n  " + " ".join(cmd))
    if subprocess.run(cmd, cwd=ROOT).returncode != 0:
        fail("설치 파일 만들기가 실패했습니다.")
    name = f"RepoWiz_설치_{'공개용' if kind == 'public' else '내부용'}_{ver}.exe"
    print(f"✅ 설치 파일: {os.path.join(ROOT, 'installer_output', name)}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1 or args[0] not in KIND_VALUE:
        print(__doc__)
        sys.exit(2)
    kind = args[0]
    no_setup = "--no-setup" in sys.argv
    print(f"■ RepoWiz 빌드 — {kind}")

    prof = load_profile(kind)
    shown = {k: ("***" if k == "DOCUCHECK_API_KEY" and v else v) for k, v in prof.items()}
    print("  설정:", shown)

    if kind == "public":
        print("\n▶ 공개용 점검")
        scan_source_for_secrets()
        scan_forbidden_words()

    write_build_info(prof, kind)
    try:
        out = run_pyinstaller(kind)
    finally:
        if os.path.exists(BUILD_INFO):
            os.remove(BUILD_INFO)                           # 소스에 남기지 않는다
        cache = os.path.join(SOURCE, "_00_common", "__pycache__")
        for f in (os.listdir(cache) if os.path.isdir(cache) else []):
            if f.startswith("_build_info."):
                os.remove(os.path.join(cache, f))
    print(f"\n✅ 빌드 완료: {out}")
    if not no_setup:
        make_setup(kind, prof.get("APP_VERSION"))


if __name__ == "__main__":
    main()