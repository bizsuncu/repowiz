; RepoWiz 설치 파일 — 공개용  (installer_public.iss)
;   만들기: venv\Scripts\python build.py public   (빌드 끝에 build.py 가 이 파일로 설치 파일까지 만든다)
;   직접 만들 때: Inno Setup 에서 이 파일을 열고 [Compile]   또는   ISCC installer_public.iss
;   결과: installer_output\RepoWiz_설치_공개용_<버전>.exe
;   담는 폴더: dist\public\repowiz\   (build.py public 의 빌드 결과)

#ifndef AppVer
  #define AppVer "1.0"
#endif
#if !FileExists(AddBackslash(SourcePath) + "dist\public\repowiz\repowiz.exe")
  #error 빌드 결과(dist\public\repowiz\repowiz.exe)가 없습니다. 먼저 "build.py public" 로 빌드하세요.
#endif

[Setup]
AppName=RepoWiz
AppVersion={#AppVer}
AppVerName=RepoWiz {#AppVer} (공개용)
DefaultDirName={autopf}\RepoWiz
DefaultGroupName=RepoWiz
OutputDir=installer_output
OutputBaseFilename=RepoWiz_설치_공개용_{#AppVer}
Compression=lzma
SolidCompression=yes
PrivilegesRequired=admin
; 설치 파일 자체의 아이콘 — .iss 파일과 같은 폴더의 repowiz.ico
SetupIconFile=repowiz.ico
; 제어판 '프로그램 제거' 목록에 보이는 아이콘
UninstallDisplayIcon={app}\repowiz.ico
; 실행 중인 RepoWiz를 묻지 않고 자동으로 닫는다
CloseApplications=force
; 설치 후 자동으로 다시 켜지 않는다 ('설치 후 바로 실행' 체크박스가 대신 함)
RestartApplications=no

[Tasks]
; 설치 화면의 체크박스. 기본으로 체크된 상태(끄려면 Flags: unchecked 추가).
Name: "autostart"; Description: "Windows 시작 시 RepoWiz 자동 실행"; GroupDescription: "추가 작업:"

[Files]
Source: "dist\public\repowiz\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; 바로가기·제거 목록에 쓸 아이콘 파일도 설치 폴더에 함께 복사
Source: "repowiz.ico"; DestDir: "{app}"; Flags: ignoreversion
; 내장 사전(_08_textCheck\term_rules_bundled.csv, public_lang_rules_bundled.csv)은
; build.py 가 PyInstaller 로 dist\public\repowiz 안에 넣어 주므로 위 한 줄로 함께 설치된다.
; 사용자 APPDATA로의 복사는 설치 때가 아니라 RepoWiz 실행 중 처음 필요할 때 한다(termDict.py).

[InstallDelete]
; 예전 버전이 '모든 사용자 시작프로그램 폴더'에 만든 바로가기 정리
; (이제는 사용자별 레지스트리로 등록하므로 남아 있으면 두 번 실행된다).
Type: files; Name: "{commonstartup}\RepoWiz.lnk"

[Icons]
; 시작 메뉴 / 바탕화면 바로가기 아이콘
Name: "{group}\RepoWiz"; Filename: "{app}\repowiz.exe"; IconFilename: "{app}\repowiz.ico"
Name: "{autodesktop}\RepoWiz"; Filename: "{app}\repowiz.exe"; IconFilename: "{app}\repowiz.ico"

[Run]
; 자동 실행 등록 — 관리자 계정이 아니라 '설치를 시작한 사용자' 계정으로 실행해서
; 그 사용자의 HKCU\...\Run 에 등록되게 한다(runasoriginaluser).
; 메뉴바 '기본 → Windows 시작 시 자동 실행'과 같은 곳이라, 설치 후에도
; 사용자가 메뉴에서 켜고 끌 수 있다.
Filename: "{app}\repowiz.exe"; Parameters: "--set-autostart on"; Tasks: autostart; \
    Flags: runasoriginaluser runhidden waituntilterminated
Filename: "{app}\repowiz.exe"; Description: "설치 후 바로 실행"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; 제거할 때 자동 실행 등록 해제
Filename: "{app}\repowiz.exe"; Parameters: "--set-autostart off"; \
    Flags: runhidden waituntilterminated; RunOnceId: "RemoveAutostart"