# RepoWiz

한글(HWP) 보고서를 **키워드 몇 글자와 단축키**로 빠르게 꾸며 주는 Windows 도우미 프로그램입니다.

문서 한 줄에 `ㅁ 추진 배경`, `_1 추진계획`, `표1 3*4` 같은 키워드를 쓰고 **Ctrl+0**을 누르면, 정해 둔 문단 서식·제목박스·표로 바뀝니다. 공문서 보고서를 쓸 때 반복되는 서식 작업을 줄이는 것이 목적입니다.

---
## 업데이트 안내 (26.12.20.)
1. 법규정 작성 기능 신규 추가
   - 폰트에서 '규정 문서 작성'을 선택합니다. 조문을 작성 후 ctrl+0을 누르면 자동으로 서식이 적용됩니다.
2. 버전기록 기능 신규 추가
   - 도구 -> 버전기록에서 작업 내용을 기록하면 별도의 폴더에 자동으로 버전과 버전별 파일을 관리합니다.
   - 작업중인 문서를 다른이름으로 저장하고 파일명에 버전을 표시할 필요가 없어 집니다.
   - 작업중인 문서의 파일명을 변경하여도 기록관리 됩니다.
3. 드롭다운에서 명령 실행하기 추가
   - ctrl + alt를 눌렀다 떼면 커서가 위치한 곳에서 사용가능한 명령 목록이 표시되며 선택해서 사용할 수 있습니다.
   - repowiz 키워드, 단축키를 몰라도 ctrl+alt만 누르면 repowiz 명령을 사용할 수 있습니다.
4. 기타 오류 등
   - 자동 줄당김으로 한페이지 맞추기에서 발생하던 오류(이전 이전 페이지까지 줄당기기 현상) FIX
---

## 주요 기능

| 기능 | 설명 |
|---|---|
| 문단 자동 서식 | `1.` `ㅁ` `ㅇ` `-` `*` 문단의 기호·글꼴·크기·색·앞 칸·내어쓰기를 한 번에 맞춤 (표 안에서도 동작) |
| 제목박스·번호박스 | `제목박스 제목`, `_1 제목`, `ㅁ=1 제목` 등으로 보고서 제목 박스 생성, 번호 뒤 색 이름으로 색 지정 |
| 문단 서식 유형 | 문단·박스 모양을 '유형'으로 묶어 관리, 기본 유형을 복제해 나만의 유형 만들기 |
| 박스 템플릿 | `번호박스01`, `글박스03`처럼 미리 만든 한글 박스 넣기, 내 박스 추가 가능 |
| 표 | `표1 3*4`로 새 표 만들기, `표01`로 저장해 둔 표 넣기, 표 서식 적용, 엑셀에서 붙인 표 정리 |
| 기본용지·사용자 템플릿 | `기본용지`로 여백·머리말 설정, `#키워드`로 자주 쓰는 내용 불러오기 |
| 용어·공공언어 검사 | 용어 사전, 공공언어 바로쓰기 규칙, 간단한 계산식(합계·기간 일수 등) 검사 |
| 편집 보조 단축키 | 특수기호 바꾸기(Ctrl+.), 줄 끝 단어 쪼개짐 정리, 줄을 앞·뒤 페이지로 옮기기, 표 테두리 켜기/끄기 |

자세한 사용법은 [사용자 매뉴얼](source/_99_manual)을 참고하세요.

> 이 저장소의 공개판에는 **AI 기능이 포함되어 있지 않습니다.**

---

## 사용 예

| 입력 후 Ctrl+0 | 결과 |
|---|---|
| `ㅁ 추진 배경` | □ 추진 배경 (설정한 글꼴·크기·색, 내어쓰기 적용) |
| `ㅇ1 세부 내용` | ① 세부 내용 |
| `_1 추진계획` | "1. 추진계획" + 아래쪽 선 박스 |
| `ㅁ=3초록 향후 계획` | 초록 네모 번호 + 위아래 선 박스 |
| `표2파랑 5*6` | 표2 스타일, 파랑 음영, 5행 6열 표 |
| `#인사말` | 사용자 템플릿 `인사말.hwpx` 내용 넣기 |

---



## 설치 (일반 사용자)

1. [Releases](releases/) 에서 `RepoWiz_설치_공개용_<버전>.exe`를 내려받아 실행하세요.
2. 한글을 켠 뒤 RepoWiz를 실행하면 화면 오른쪽 아래에 메뉴바가 나타납니다.
3. 메뉴바가 파란색이면 한글과 연결된 상태입니다.

**필요 환경:** Windows 10/11, 한컴오피스 한글(HWP)

사용자 데이터(내 문단 유형, 박스·표, 사전 CSV)는 `%APPDATA%\RepoWiz` 에 저장되며, 다시 설치해도 지워지지 않습니다.

---

## 개발 환경

### 요구 사항

- Windows 10/11, 한컴오피스 한글
- Python 3 (64비트)
- 주요 패키지: `pyhwpx`, `pywin32`, `keyboard`, `pyperclip`, `Pillow`, `requests`

```bat
git clone https://github.com/<계정>/repowiz.git
cd repowiz
python -m venv venv
venv\Scripts\activate
pip install pyhwpx pywin32 keyboard pyperclip Pillow requests pyinstaller
```

### 소스로 실행

```bat
cd source
python repowiz.py
```

실행하면 콘솔에 어떤 설정으로 동작하는지 한 줄로 나옵니다.

```
[설정] 기본값 → public_release (AI 없음)
```

### 빌드

```bat
python build.py public              :: PyInstaller 빌드 + 설치 파일(Inno Setup) 생성
python build.py public --no-setup   :: 설치 파일 없이 빌드만
```

- 결과물: `dist\public\repowiz\`
- 설치 파일을 만들려면 [Inno Setup 6](https://jrsoftware.org/isinfo.php)이 필요합니다(`installer_public.iss`).
- 공개판 빌드는 빌드 전에 소스에 서버 주소·키 같은 값이 들어 있지 않은지 자동으로 검사합니다.

### 폴더 구조

```
repowiz/
├─ build.py                 빌드 스크립트 (PyInstaller + Inno Setup)
├─ installer_public.iss     공개판 설치 파일 설정
├─ repowiz.ico
└─ source/
   ├─ repowiz.py            프로그램 시작점 (단축키 감시, 메뉴바)
   ├─ menuBar.py            화면 오른쪽 아래 메뉴바
   ├─ runByCtrl_0.py        Ctrl+0 키워드 처리
   ├─ _00_common/           공통 설정(config.py)·도움말 등
   ├─ _02_outline/          문단 자동 서식
   ├─ _03_table/            표 만들기·가져오기·서식·정리
   ├─ _04_box/              제목박스·번호박스·박스 템플릿
   ├─ _06_hwpx/             사용자 템플릿
   ├─ _07_pageSetup/        기본용지
   ├─ _08_textCheck/        용어·공공언어 검사
   ├─ _09_linePageFit/      줄·페이지 맞춤
   ├─ _10_calcCheck/        계산식 검사
   ├─ templates/            기본 박스·표 템플릿
   └─ _99_manual/           사용자 매뉴얼
```

### 설정

기본 설정은 `source/_00_common/config.py`에 있으며, 그대로 두면 공개판으로 동작합니다. 개인 개발 환경에서 값을 바꾸고 싶으면 저장소 밖에 두는 `private/local_dev.toml`로 덮어쓸 수 있습니다(이 폴더는 `.gitignore`에 포함되어 저장소에 올라가지 않습니다).

```toml
# repowiz/private/local_dev.toml (선택)
KIND_OF_RELEASE = "public_release"
```

---

## 알려진 제한

- Windows와 한컴오피스 한글 전용입니다(한글 COM 자동화를 사용).
- 한글 버전에 따라 일부 서식 동작이 다를 수 있습니다.
- 키보드 전역 단축키를 쓰므로, 다른 프로그램과 단축키가 겹치면 동작하지 않을 수 있습니다.

---

## 라이선스

이 프로젝트는 [MIT 라이선스](LICENSE)로 배포됩니다.

누구나 자유롭게 사용·복사·수정·배포(상업적 이용 포함)할 수 있으며, 복사본이나 주요 부분에 저작권 표시와 라이선스 문구를 함께 넣어야 합니다. 이 프로그램은 "있는 그대로" 제공되며, 사용으로 생긴 문제에 대해 만든이는 책임을 지지 않습니다.

```
Copyright (c) 2026 SUNCU
```

### 사용한 오픈소스

RepoWiz는 아래 오픈소스를 사용합니다. 각 라이선스는 해당 프로젝트를 따릅니다.

| 패키지 | 용도 | 라이선스 |
|---|---|---|
| [pyhwpx](https://github.com/martiniifun/pyhwpx) | 한글(HWP) 자동화 | MIT |
| [pywin32](https://github.com/mhammond/pywin32) | Windows COM 연동 | PSF |
| [keyboard](https://github.com/boppreh/keyboard) | 전역 단축키 | MIT |
| [pyperclip](https://github.com/asweigart/pyperclip) | 클립보드 | BSD-3-Clause |
| [Pillow](https://github.com/python-pillow/Pillow) | 미리보기 그림 | MIT-CMU (HPND) |
| [requests](https://github.com/psf/requests) | HTTP 통신 | Apache-2.0 |
| [PyInstaller](https://github.com/pyinstaller/pyinstaller) | 실행 파일 빌드 | GPL-2.0 (부트로더 예외 — 빌드 결과물 배포 허용) |

- pyhwpx 패키지에 함께 들어 있는 한글 보안 승인 모듈(`FilePathCheckerModule.dll`)은 한글과컴퓨터의 파일이며 MIT 라이선스 대상이 아닙니다. 이 저장소에는 포함하지 않습니다.
- 한컴오피스 한글은 한글과컴퓨터의 상용 소프트웨어입니다. RepoWiz를 쓰려면 정품 한글이 설치되어 있어야 합니다.
- "한글", "한컴오피스"는 한글과컴퓨터의 상표입니다. RepoWiz는 한글과컴퓨터와 관련이 없는 개인 프로젝트입니다.

---

## 만든이

SUNCU (현직 공무원)
