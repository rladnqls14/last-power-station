# 마지막 발전소 (Last Power Station)

Raspberry Pi 5와 Adafruit 1.3인치 240×240 TFT Bonnet으로 만드는 턴제 디펜스 게임입니다. 세 진입로에 타워를 설치하고 한정된 에너지로 발전소를 지킵니다.

- 소스 코드: https://github.com/rladnqls14/last-power-station
- 시연 영상: 촬영·YouTube 업로드 후 링크 추가 예정
- [설계와 개발 순서](docs/DESIGN.md)
- [유선 LAN으로 Pi에 코드 전달](docs/TRANSFER.md)
- [TFT 첫 출력 테스트](docs/DISPLAY.md)
- [결과보고서 초안](docs/REPORT.md)
- [3~5분 시연 영상 구성](docs/DEMO.md)

## 현재 단계

| 상태 | 내용 |
| --- | --- |
| 완료 | 설계·공개 저장소·결과보고서 초안·시연 영상 구성 |
| 완료 | 콘솔에서 설치·강화·수리·턴 처리·승패·재시작 |
| 완료 | Windows Python 3.12.10에서 테스트 43개 통과(게임 21 + 하드웨어 12 + 화면·연결 10); 이전 Pi 모의 테스트 기록은 30개 통과 |
| 첫 출력 확인 | SPI 모드 오류 수정 후 실제 TFT에 화면이 보인다는 사용자 보고 확인; 색상·방향·잘림·종료 동작은 별도 검증 필요 |
| 구현·PC 검증 완료 | 임시 도형 게임 화면과 터미널 명령에 따른 TFT 갱신; 실제 게임 화면은 Pi 재검증 필요 |
| 미완료 | 조이스틱·버튼 입력, 사용자 제공 UI 적용, 이미지·연출 |
| 검증 필요 | TFT 색상·방향·가독성, 버튼 입력, 게임 난이도와 시간, 5판 연속 플레이 |
| 미완료 | 최종 결과보고서·영상 촬영·YouTube 업로드·LXP 제출 |

현재는 콘솔 명령으로 게임을 조작하면서 TFT에 임시 전장·상태를 표시할 수 있는 단계입니다. 첫 색상 출력은 사용자 보고로 확인했고 새 게임 화면은 Pi 재검증이 필요합니다. 사용자가 보고한 하단 노이즈에 대해 패널 주소 설정을 수정했으며 실물 재확인을 기다리고 있습니다. 물리 버튼은 아직 연결하지 않았습니다. UI는 사용자가 추후 제공할 예정이며 현재 도형·배치는 기능 검사용입니다.

## 파일 구성

```text
Project/
├── main.py             콘솔 조작과 선택적 TFT 게임 화면
├── renderer.py         임시 도형·영문·숫자를 RGB565로 그리기
├── hardware.py         표준 라이브러리로 SPI·GPIO·TFT 제어
├── test_display.py     첫 TFT 출력용 색상 테스트
├── game.py             게임 상태·행동·턴 처리
├── config.py           설정 파일 읽기와 기본 검증
├── config.json         능력치·비용·12턴 출현표
├── tests/
│   ├── test_game.py    게임 규칙 검증
│   ├── test_hardware.py 모의 장치 전송·정리·오류 검증
│   └── test_renderer.py 화면 데이터·상태 분리·명령 연결 검증
└── docs/
    ├── DESIGN.md       설계·개발 단계·검증 기준
    ├── DISPLAY.md      TFT 첫 출력 테스트
    ├── TRANSFER.md     인터넷 없는 Pi로 코드 전달
    ├── REPORT.md       결과보고서 초안
    └── DEMO.md         시연 영상 구성
```

`hardware.py`가 화면을 전송하고 `renderer.py`가 게임 상태를 그립니다. 물리 버튼을 연결할 때 `inputs.py`를 추가합니다. 게임 규칙은 TFT나 GPIO에 의존하지 않습니다.

## 외부 라이브러리 사용 금지

사용자 요청에 따라 Python 표준 라이브러리와 프로젝트에서 직접 작성한 모듈만 사용합니다. 이미 설치된 패키지도 예외가 아닙니다. Pillow, NumPy, Adafruit/Blinka, Python GPIO·SPI 패키지와 게임 엔진은 사용하지 않습니다. 외부 라이브러리를 프로젝트에 복사하거나 다른 프로그램을 통해 간접 호출하는 방식도 사용하지 않습니다.

현재 코드의 import는 Python 표준 라이브러리와 자체 모듈뿐입니다. 하드웨어 파일의 `fcntl`도 Linux에서 기본 제공하는 표준 모듈입니다. 기존 시스템의 패키지는 제거하지 않고 보존합니다.

TFT 화면은 직접 작성한 화면 버퍼·도형·5×7 영문·숫자 글꼴로 그립니다. 외부 이미지·폰트 파일은 사용하지 않습니다. 첫 출력 코드는 Linux SPI·GPIO 인터페이스를 표준 라이브러리로 직접 호출합니다. 사용자 제공 결과로 장치 파일·그룹 권한과 SPI 모드 수정 후 실제 화면 표시를 확인했습니다. 색상·방향·버튼은 별도 검증 대상입니다. 자세한 내용은 [첫 출력 안내](docs/DISPLAY.md)에 있습니다.

## 실행 — Windows PowerShell

현재 코드는 Python 3.10 이상과 표준 라이브러리만 사용하므로 추가 패키지 설치가 필요 없습니다.

```powershell
cd 'C:\Users\ASUS\Desktop\항공대\임베디드\Project'
python main.py
```

실행 후 다음과 같이 입력합니다. 진입로 번호는 1~3입니다.

```text
build 1
end
build 2
end
upgrade 1
repair
status
new
quit
```

각 줄은 독립적인 명령 예시입니다. 에너지·행동·체력 조건에 맞지 않는 명령은 안내만 표시합니다. `help`로 명령을 확인할 수 있습니다.

```powershell
python main.py --check
python -m unittest discover -s tests -v
python test_display.py --dry-run
```

`--check`는 설정과 초기 상태만 확인하고 종료합니다. 콘솔에는 발전소와 가까운 칸부터 표시하며, `N`은 일반형, `A`는 중장갑형, 뒤 숫자는 남은 체력입니다.

## 임시 게임 화면 — Raspberry Pi 터미널

최신 번들을 Pi에 반영한 후 VS Code의 Pi 원격 터미널에서 실행합니다.

```bash
cd /home/rladnqls14/projects/tft-game
source /home/rladnqls14/.venvs/adafruit/bin/activate
python main.py --tft
```

전장은 TFT에 표시되고 명령은 터미널의 `>` 프롬프트에 입력합니다. 먼저 `build 1`, `end`를 차례로 입력해 타워 설치와 적 출현·이동을 확인합니다. `new`는 재시작, `quit` 또는 `Ctrl+C`는 종료입니다. GPIO 조이스틱·버튼은 아직 동작하지 않습니다.

상단의 `HP`는 발전소 체력, `E`는 에너지, `AP`는 남은 행동입니다. `NEXT`는 이번 턴을 종료할 때 나올 적이며 `N`은 일반형, `A`는 중장갑형입니다. 아래에는 행동 비용과 최근 명령 결과를 표시합니다. 긴 안내는 줄여 표시하고 전체 내용은 터미널에 출력합니다.

패널 색상 옵션은 `python main.py --tft --bgr`, 회전 옵션은 `--rotation 0` 또는 `180`입니다. 기본값은 기존 첫 출력과 같은 회전 180도입니다. `python main.py --tft --check`는 장치를 열지 않고 설정과 초기 상태만 검사합니다.

## Raspberry Pi로 가져오기 — 유선 LAN

현재는 **Windows에서 코드와 GitHub를 관리하고, Pi에 Git 번들을 SCP로 전달**합니다. Pi의 인터넷이나 핫스팟 연결 없이 기존 유선 LAN을 사용합니다. 번들은 커밋된 코드와 이력을 담으며 Pi의 기존 가상환경과 시스템 설정은 포함하지 않습니다.

실제 전송·최초 복제·이후 업데이트 명령은 [유선 LAN 전송 안내](docs/TRANSFER.md)에 정리했습니다. 사용자가 SCP 전송 성공과 Pi에서 테스트 21개 통과 결과를 제공했습니다. 콘솔 전체 플레이와 TFT·버튼 동작은 별도 검증 대상입니다.

`python main.py`는 콘솔 모드, `python main.py --tft`는 임시 TFT 게임 화면 모드입니다. 첫 색상 테스트 성공과 게임 화면 검증은 구분해 기록하며, 최신 게임 화면은 Pi 확인 대기 상태입니다.

## 변경 기록 남기기

검증 후 변경한 파일을 확인하고 해당 파일만 stage합니다. 아래는 `game.py`를 수정한 경우의 예시입니다.

```powershell
python -m unittest discover -s tests -v
git diff
git add game.py
git diff --cached
git commit -m "fix: correct turn resolution"
git push
```

- 변경 사항을 검증하고, 사용자가 요청할 때 커밋·GitHub push를 진행합니다. 기본 브랜치는 `main`입니다.

## 개발 원칙

- 주석은 모듈 역할과 큰 처리 구간에만 작성합니다.
- 확인된 기존 Pi 환경과 교수님 실습 저장소는 유지합니다.
- 기능 단위로 검증한 뒤 커밋하고 GitHub에 push합니다.
- 코드·설정·설명 문서만 Git에 포함합니다. 비밀번호·키·가상환경·영상 원본은 제외합니다.
- 공개 저장소이므로 외부 코드·이미지·폰트는 출처와 이용 조건을 확인한 뒤 추가합니다.

## 참고 자료

- 사용자 작성 프로젝트 제안서: `ESW_Suggestion_2022125013_김우빈.pdf`
- 교수님 실습 저장소: https://github.com/Shinsungjun/TA-ESW

현재 초기 코드는 새로 작성한 코드이며 교수님 예제 파일이나 외부 이미지·폰트는 포함하지 않습니다. 제안서의 Raspberry Pi 4 표기는 실제 보유한 Raspberry Pi 5에 맞춰 설계에 반영합니다.
