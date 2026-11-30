# 인터넷 없이 Pi에 코드 전달하기

## 현재 작업 방식

Windows의 `C:\Users\ASUS\Desktop\항공대\임베디드\Project`를 코드 수정과 GitHub 관리의 기준으로 사용한다. Pi는 기존 유선 LAN으로 코드를 받아 `~/.venvs/adafruit` 환경에서 실행한다.

```text
Windows Project ── 인터넷 ── GitHub (Public)
      │
      └── 유선 LAN / SCP ── Raspberry Pi
```

전송 파일인 Git 번들은 커밋된 코드와 이력을 담는다. 미커밋 파일, 가상환경, GitHub 로그인 자격 증명은 담지 않는다. Pi의 인터넷 연결이나 새 패키지 설치는 이 전송 과정에 필요하지 않다. 게임 코드는 Python 표준 라이브러리와 직접 작성한 모듈만 사용하며, 기존 설치된 패키지를 포함해 외부 라이브러리를 사용하지 않는다.

사용자 제공 출력으로 SCP 전송 성공과 Pi에서 테스트 21개 통과를 확인했다. 아래 절차는 최초 복제와 이후 업데이트를 위한 안내이며, 콘솔 전체 플레이·TFT·버튼 동작은 별도 검증 대상이다.

## 1. Windows에서 번들 만들기

Windows PowerShell에서 실행한다. 코드를 수정했다면 테스트와 커밋을 먼저 끝낸다. `main` 브랜치의 최신 커밋을 전달하므로 현재 개발 브랜치가 다르면 먼저 사용할 버전을 확인한다.

```powershell
cd 'C:\Users\ASUS\Desktop\항공대\임베디드\Project'
git status --short --branch
New-Item -ItemType Directory -Force -Path 'output\transfer' | Out-Null
git bundle create output/transfer/tft-game.bundle main
git bundle verify output/transfer/tft-game.bundle
```

`output/`은 `.gitignore`에 있어 번들 자체를 GitHub에 올리지 않는다. 번들 생성·검증이 성공한 뒤 전송한다.

## 2. Windows에서 Pi로 전송

Pi에 로그인한 터미널은 열어둔다. **새 Windows PowerShell 창**에서 다음 명령을 실행한다. `rladnqls14@pi4dev` 프롬프트 안에서 실행하는 명령이 아니다.

```powershell
wsl --exec scp '/mnt/c/Users/ASUS/Desktop/항공대/임베디드/Project/output/transfer/tft-game.bundle' rladnqls14@192.168.100.2:/home/rladnqls14/tft-game.bundle
```

기존에 SSH 호스트 키를 확인한 WSL의 SCP를 사용한다. Pi 비밀번호는 해당 터미널에 입력한다. 기존 호스트 키와 다르다는 경고가 나오면 진행을 멈추고 확인한다. 전송은 Pi 홈의 `tft-game.bundle` 파일을 갱신하며 게임 폴더는 변경하지 않는다.

## 3. Pi에서 최초 복제

전송 성공 후 **기존 Pi SSH 터미널**에서 실행한다.

```bash
mkdir -p /home/rladnqls14/projects
git clone --branch main /home/rladnqls14/tft-game.bundle /home/rladnqls14/projects/tft-game
```

GitHub 대신 전달받은 로컬 파일에서 복제한다. 대상 폴더가 없거나 비어 있어야 한다. 폴더가 비어 있지 않다는 오류가 나오면 삭제하지 말고 내용을 먼저 확인한다.

최초 복제가 성공한 뒤 다음을 실행한다. `origin` URL 변경은 Git 설정만 기록하며 인터넷에 접속하지 않는다.

```bash
cd /home/rladnqls14/projects/tft-game
git remote set-url origin https://github.com/rladnqls14/last-power-station.git
source /home/rladnqls14/.venvs/adafruit/bin/activate
python main.py --check
python -m unittest discover -s tests -v
```

테스트가 성공하면 `python main.py`로 콘솔 게임을 실행한다. 아직 TFT 출력과 물리 버튼 입력은 연결되지 않은 버전이다.

## 4. 이후 코드 업데이트

1. Windows에서 코드 수정, 테스트, commit, GitHub push를 한다.
2. 1단계 명령으로 새 번들을 만들고 2단계의 SCP 명령으로 다시 보낸다.
3. 실행 중인 게임을 종료한 뒤 Pi 터미널에서 상태를 확인한다.

```bash
cd /home/rladnqls14/projects/tft-game
git status --short --branch
```

Pi에서 수정한 파일이 있다면 먼저 보존·검토한다. 변경 사항이 없는 것을 확인한 뒤 다음 명령을 한 줄씩 실행한다.

```bash
git fetch /home/rladnqls14/tft-game.bundle main
git merge --ff-only FETCH_HEAD
source /home/rladnqls14/.venvs/adafruit/bin/activate
python main.py --check
python -m unittest discover -s tests -v
```

`fetch`와 `merge`는 전달받은 로컬 번들만 사용한다. 이력이 갈라지거나 수정 파일 충돌로 merge가 거절되면 강제 초기화하지 말고 상태를 확인한다. 다음 명령으로 Windows와 Pi의 실행 버전을 비교할 수 있다.

```text
git rev-parse --short HEAD
```
