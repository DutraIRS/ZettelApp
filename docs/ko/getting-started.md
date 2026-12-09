# 시작하기

## 설치

ZettelApp은 **Windows 10(21H2 이상), Windows 11, 최근 64비트 Linux 데스크톱, Android 8.0 이상**에서 실행됩니다.
[최신 릴리스](https://github.com/DutraIRS/ZettelApp/releases/latest)에서 내려받거나 Microsoft Store, Snap Store,
Google Play에서 설치하세요.

### Windows

| 다운로드 | 이럴 때 사용하세요 |
|---|---|
| [Microsoft Store](https://apps.microsoft.com/detail/9PB0HCDXF63D) | 가장 쉬운 방법입니다. 스토어에서 설치하고, 자동으로 업데이트되며, SmartScreen 경고가 나타나지 않습니다. |
| `ZettelApp-Setup.exe` | 시작 메뉴 항목, *설정 ▸ 앱*의 제거 프로그램, Anki에서 노트를 여는 `zettelapp://` 링크를 갖춘 일반 설치를 원할 때. 관리자 권한이 필요 없으며, 내 계정에만 설치됩니다. |
| `ZettelApp-Portable.zip` | 소프트웨어를 설치할 수 없거나 USB 드라이브에서 실행하고 싶을 때. 아무 곳에나 압축을 풀고 `ZettelApp.exe`를 실행하세요. |

설치 프로그램은 사용할 언어를 묻고 Windows 표시 언어를 추천합니다. 설치 프로그램과 앱은 11개 언어로 번역되어 있으며,
앱의 언어는 *옵션*에서 바꿀 수 있습니다.

릴리스마다 SHA-256 체크섬(`SHA256SUMS.txt`)이 함께 제공됩니다. PowerShell에서 내려받은 파일을 확인하려면 다음을
실행하세요.

```powershell
Get-FileHash .\ZettelApp-Setup.exe -Algorithm SHA256
```

### Linux

| 다운로드 | 이럴 때 사용하세요 |
|---|---|
| `ZettelApp-Linux-amd64.deb` | Debian, Ubuntu, Mint 등 `.deb` 기반 배포판. `sudo apt install ./ZettelApp-Linux-amd64.deb`로 설치하거나 소프트웨어 센터에서 여세요. |
| `ZettelApp-Linux-x86_64.tar.gz` | 그 밖의 배포판, 또는 설치 없이 쓰고 싶을 때. 원하는 곳에 압축을 풀고 `ZettelApp/zettelapp`을 실행하세요. |
| `ZettelApp-Linux-x86_64.flatpak` | Flatpak을 사용한다면: `flatpak install --user ./ZettelApp-Linux-x86_64.flatpak`(런타임은 Flathub에서 받습니다). |
| `zettelapp`(Snap) | Snap Store에서: `sudo snap install zettelapp`. |

모든 패키지에 Python과 Qt가 포함되어 있습니다. 표준 그래픽 라이브러리를 갖춘 64비트 데스크톱(X11 또는 Wayland — GNOME,
KDE 등)이 필요합니다. 터미널에서 내려받은 파일을 확인하려면 다음을 실행하세요.

```bash
sha256sum ZettelApp-Linux-amd64.deb
```

앱과 설명서는 11개 언어로 번역되어 있으며, 앱의 언어는 *옵션*에서 바꿀 수 있습니다.

API 키는 Secret Service(GNOME Keyring 또는 KWallet)에 저장되며, 키링이 없으면 메모리에만 보관됩니다. Anki 카드의
`zettelapp://` 링크는 `.deb`로 설치하면 바로 노트를 엽니다. 다른 방식으로 설치했다면 *옵션 ▸ 데스크톱 통합*에서 핸들러를
설정하세요. Flatpak 매니페스트와 Snap 레시피는 저장소(`packaging/`)에 있습니다.

### Android

[Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp)에서 ZettelApp을 설치하세요(Android 8.0 이상). 휴대폰과 컴퓨터에서 같은 노트를
쓰려면 공유 폴더나 Wi-Fi로 동기화하세요. [Android용 ZettelApp](android.md)을 참고하세요.

### "Windows의 PC 보호"

빌드에는 아직 코드 서명이 되어 있지 않아서, 설치 프로그램을 처음 실행할 때 Microsoft Defender SmartScreen이 경고할 수
있습니다. 공식 릴리스 페이지에서 내려받았고 체크섬이 일치한다면 **추가 정보 ▸ 실행**을 선택하세요.

## 첫 볼트

**볼트**는 노트를 담는 폴더입니다. 데이터베이스 파일(`zettel.db`)과 이미지용 `assets` 폴더로 이루어집니다. 처음
시작하면 ZettelApp이 **Documents\ZettelApp**(Windows) 또는 **~/Documents/ZettelApp**(Linux)에 서로 링크된 시작
노트 11개가 든 볼트를 만듭니다. *ZettelApp에 오신 것을 환영해요* 노트가 링크, 태그, 이미지, 마인드맵, 플래시카드 등 앱의
기능을 차례로 안내합니다. 선택 사항인 10분짜리 모험에서는 같은 내용을 직접 해 보며 둘러볼 수 있습니다. *파일 ▸ 새
볼트…*나 *파일 ▸ 볼트 열기…*로 만든 새 볼트에도 같은 시작 노트가 들어가므로, 다른 곳(예: OneDrive 폴더)에서도 작업할 수
있습니다. *파일 ▸ 최근 항목 열기*에는 최근에 사용한 볼트가 나옵니다. 여러 컴퓨터에서 같은 노트를 쓰려면
[기기 간 동기화](export-import.md#기기-간-동기화)를 참고하세요.

노트는 입력하는 대로 자동으로 저장됩니다. 저장 버튼은 없습니다.

## 창 둘러보기

![노트 페이지](../website/assets/screenshots/notes-light.png)

왼쪽의 **탐색 레일**로 페이지를 전환합니다(Ctrl+1~Ctrl+6).

- **노트**: 노트 목록, 편집기, 측면 패널.
  - *목록*에는 검색(`tag:name` 필터도 됩니다), 태그 필터, 정렬, 휴지통이 있습니다.
  - *편집기*에는 제목, 태그, 선택 사항인 출처 링크가 있고, **노트**(Markdown. 편집, 분할 보기, 읽기 보기 모드),
    **마인드맵**, **플래시카드** 탭이 있습니다.
  - *측면 패널*에는 **제안된 링크**, 노트의 **링크**, **백링크**가 표시됩니다.
- **그래프**: 노트를 2D 또는 3D 네트워크로 보여 주며, 태그나 주제 클러스터별로 색을 칠합니다.
- **인사이트**: 볼트에 대한 통계와 차트.
- **복습**: 간격 반복 복습, 퀴즈, Anki.
- **질문**: 원하는 AI 공급자로 노트에 대해 질문합니다(선택 사항).
- **활동**: 볼트에서 무엇이 바뀌었고 누가 바꿨는지(나, AI 도우미, 다른 기기, 가져오기) 보여 주며, *이 묶음 실행 취소…*를
  쓸 수 있습니다. 도우미가 제안한 변경 사항과 동기화로 대체된 편집도 여기서 내 확인을 기다립니다([MCP 서버](mcp-server.md)와
  [기기 간 동기화](export-import.md#기기-간-동기화) 참고).

**옵션**(레일 맨 아래, 또는 *도구 ▸ 옵션…*, Ctrl+,)에서 테마, 편집기 글자 크기, 링크 제안, 링크 유형, AI, MCP 서버,
Anki, Zotero, 데스크톱 통합, 백업 같은 환경설정을 바꿀 수 있습니다.

앱은 시스템의 **밝게/어둡게** 설정과 **강조 색**(Windows, GNOME, KDE)을 따릅니다. *보기 ▸ 테마*에서 테마를 고정할 수
있습니다.

앱이 열려 있는 동안 강조 색을 바꾸면 바로 반영됩니다.

*검정 (OLED)*은 OLED 화면을 위해 완전한 검정 바탕을 쓰는 어두운 테마입니다. *옵션 ▸ 일반*에서 **기본 색상**(버튼 등
강조 요소), **보조 색상**(링크), **하이라이트 색상**(선택한 텍스트와 찾기 결과), **글자 색상**을 직접 고를 수 있습니다.
*테마 색상 사용*을 누르면 원래 색으로 돌아갑니다.

## 업데이트

시작하고 약 4초 뒤, ZettelApp은 최신 버전을 확인하려고 `https://dutrairs.github.io/ZettelApp/version.json`에 HTTPS
요청을 한 번 보냅니다. 그 밖에는 아무것도 보내지 않으며(`ZettelApp/<version>` 사용자 에이전트뿐), 요청이 실패해도 아무
표시가 없습니다. 새 버전이 있으면 오른쪽 아래에 작은 알림이 버전마다 한 번만 나타납니다. Windows에서는
Microsoft Store가 그 버전을 제공할 때까지 기다리며, 출시 후 몇 시간에서 영업일 기준 3일까지 걸릴 수 있습니다(스토어
확인은 웹사이트가 하므로 ZettelApp이 보내는 요청은 여전히 이 한 번뿐입니다). 알림에는 새 버전에서 달라지는 점이 한 문장으로 적혀 있습니다. 알림이 포커스를 가져가지는
않습니다. **다운로드**는 Microsoft Store로 연결하고(Linux에서는 Snap Store, 소프트웨어 센터 또는 사용 중인 패키지 파일로),
**✕**는 알림을 닫으며, **업데이트 확인 안 함**은 확인을
끕니다. *도구 ▸ 옵션 ▸ 일반 ▸ ZettelApp을 시작할 때 업데이트 확인*에서 다시 켤 수 있습니다. ZettelApp은 스스로 아무것도
설치하지 않습니다.

## 제거

Windows에서는 *Windows 설정 ▸ 앱 ▸ 설치된 앱 ▸ ZettelApp ▸ 제거*에서 제거합니다. 확인하면 기본적으로 체크되지 않은
**내 ZettelApp 설정과 데이터도 삭제** 옵션이 있는 대화 상자가 나타납니다. 이 옵션은 설정, 저장된 API 키, 로그, 캐시, 자동
백업(`%LOCALAPPDATA%\ZettelApp`)과 **모든 노트**(볼트의 데이터베이스와 첨부 파일)를 삭제합니다. 노트를 남기려면 체크하지
마세요. 포터블 버전은 폴더를 삭제하면 됩니다. Linux에서는 패키지를 제거하세요(`sudo apt remove zettelapp`, 또는
소프트웨어 센터에서 제거). 노트와 `~/.config/ZettelApp`의 설정은 직접 지우지 않는 한 남아 있습니다.

## 다음 단계

- [노트와 링크](notes-and-links.md)에서 노트 문법을 익히세요.
- [링크 제안](link-suggestions.md)이 어떻게 동작하는지 읽어 보세요.
- 언제든 **F1**을 누르면 이 설명서가 열립니다. [키보드 단축키](keyboard-shortcuts.md)도 참고하세요.
