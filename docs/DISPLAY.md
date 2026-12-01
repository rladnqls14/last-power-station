# TFT 첫 출력 테스트

## 현재 검증 상태

- 사용자 제공 장치 정보: `/dev/spidev0.0`, `/dev/gpiochip0`, `/dev/gpiochip4 -> gpiochip0`.
- 사용자 그룹에 `spi`, `gpio`가 포함되어 있다. 장치 파일 권한은 해당 그룹의 읽기·쓰기를 허용한다.
- 기존 부팅 설정: `dtparam=spi=on`, `dtoverlay=spi0-0cs`. 이번 구현에서는 이 파일을 변경하지 않는다.
- 기존 실습의 화면 설정: 240×240, 행 오프셋 80, 회전 180도, SPI 24MHz.
- 최신 Windows 검증: 게임 규칙 21개 + 화면·드라이버·오류 회귀 12개 + 렌더러·명령 연결 10개, 총 43개 통과. 이전 Pi 모의 테스트 30개 통과는 사용자 제공 결과로 확인했다.
- Pi에서 GPIO 검사·출력 요청 다음 단계인 SPI 모드 설정에서 EINVAL이 발생했다. SPI_NO_CS 플래그를 제거한 수정본(`18a5827`) 실행 안내 후 사용자가 실제 TFT에 화면이 보인다고 보고했다.
- 확인 범위는 첫 화면 표시까지다. 색상 순서·회전·화면 잘림·Ctrl+C 백라이트 종료는 아직 개별 확인하지 않았다. 버튼 읽기는 미구현이다.

## 구현 범위

`hardware.py`는 Python 표준 라이브러리의 `os`, `struct`, `fcntl`을 사용해 Linux GPIO v2와 SPI 장치에 직접 요청한다. 외부 GPIO·SPI·Adafruit·Pillow 패키지는 사용하지 않는다. 외부 라이브러리 소스도 포함하지 않는다.

RP1 칩과 GPIO8/25/24/26의 이름을 검사한 후 CS·DC·Reset·Backlight 출력을 확보한다. 칩·핀 매핑이 다르거나 다른 프로그램이 사용 중이면 강제 해제하지 않고 오류로 중단한다. SPI는 기본 모드 0으로 설정한다. 기존 `spi0-0cs` overlay가 CS 핀 설정을 분리한 환경에서 GPIO8로 CS를 수동 제어하고 픽셀 데이터를 최대 4096바이트 단위로 보낸다. 지원되지 않는 `SPI_NO_CS` 플래그는 요청하지 않는다. 종료와 초기화 오류 시 장치 핸들을 닫고 백라이트를 끄며 저장한 SPI 설정을 복구한다.

색상 테스트에 더해 `renderer.py`와 `main.py --tft`의 임시 게임 화면을 구현했다. 게임은 터미널 명령으로 조작하고 처리 후 화면을 갱신한다. `read_buttons()`와 물리 조이스틱·버튼 메뉴는 아직 구현하지 않았다.

## 실제 발견한 SPI 모드 오류

사용자 제공 Pi 출력은 모의 테스트 30개 통과 후 `Display test failed: [Errno 22] Invalid argument`였다. 추가 진단에서 실패 요청이 `SPI_IOC_WR_MODE32` (`0x40046B05`, 4바이트)이고 드라이버가 `SPI_NO_CS` 값 `0x40`을 쓰던 단계임을 확인했다.

[Raspberry Pi Linux 6.18 계열의 DW SPI 드라이버](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/spi/spi-dw-core.c)는 지원 모드에 이 플래그를 포함하지 않는다. [기존 spi0-0cs overlay](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/arch/arm/boot/dts/overlays/spi0-0cs-overlay.dts)는 CS 핀 설정을 분리하므로 현재 환경에서는 SPI 모드 0과 기존 수동 GPIO CS 제어를 사용하도록 수정했다. 부팅 설정을 바꾸거나 패키지를 설치하지 않았다.

플래그 `0x40`을 거절하는 모의 커널을 추가해 이전 코드의 실패를 재현했고, 수정 후 초기화·전송 테스트를 통과했다. 이후 ioctl 오류에는 요청 번호와 원래 errno가 표시된다. 이후 사용자가 실제 TFT에 화면이 보인다고 보고해 첫 출력 성공으로 기록했다. 상세 색상·방향과 버튼 동작까지 확인한 것으로 해석하지 않는다.

## 하단 노이즈 수정 (실물 재확인 대기)

사용자가 화면 아래에 노이즈가 남는다고 보고했다. 코드에서는 행 주소를 80~319로 전송하면서 MADCTL을 0x00(RGB) 또는 0x08(BGR)로 설정하고 있었다. Bonnet의 행 오프셋 80에는 MY/MX 반전 설정이 함께 필요하다. 이 조합이 빠지면 패널의 가시 영역 중 80행을 갱신하지 않는 주소 매핑이 된다. 사용자 화면을 직접 촬영·확인한 것은 아니므로 이것이 실물 증상의 전부인지는 재확인이 필요하다.

`hardware.py`의 MADCTL 설정을 0xC0(RGB), 0xC8(BGR)로 수정했다. 픽셀의 소프트웨어 회전과 행 오프셋 80은 유지한다. 외부 패키지를 설치하거나 import하지 않았고, 부팅 설정·SPI 속도도 변경하지 않았다.

[ST7789 데이터시트](https://cdn-learn.adafruit.com/assets/assets/000/092/512/original/ST7789.pdf)의 MADCTL MY/MX 정의와 [제조사 드라이버의 최종 초기화 설정](https://github.com/adafruit/Adafruit_CircuitPython_RGB_Display/blob/main/adafruit_rgb_display/st7789.py)을 확인해 레지스터 값을 바로잡았다. 외부 드라이버 코드를 프로젝트에 포함하지 않았다.

회귀 테스트는 회전 0/180과 RGB/BGR 조합에서 초기화 명령을 읽어 패널의 가시 행 0~239 전체에 검정 프레임이 기록되는 주소 범위를 검사한다. 기존 코드에서 네 조합 모두 실패했고 수정 후 전체 43개 테스트가 통과했다. 최신 번들을 반영해 `python main.py --tft`로 하단 비용·메시지까지 보이는지 확인한다. 방향이 뒤집혔다면 종료 후 `python main.py --tft --rotation 0`으로 확인한다. 노이즈가 남으면 사진과 실행 명령을 기록해 추가 진단한다.

## Windows에서 장치 없는 검사

```powershell
cd 'C:\Users\ASUS\Desktop\항공대\임베디드\Project'
python test_display.py --dry-run
python -m unittest discover -s tests -v
```

`--dry-run`은 115200바이트의 색상 패턴만 생성한다. SPI·GPIO를 열지 않는다. 자동 테스트도 실제 장치 대신 커널 응답을 모사하므로 실물 출력 성공을 증명하지 않는다.

## Pi로 코드 전달

기존 유선 LAN과 [전송 안내](TRANSFER.md)의 Git 번들 방식을 사용한다. Windows에서 최신 번들을 만든 뒤 새 Windows PowerShell에서 전송한다.

```powershell
wsl --exec scp '/mnt/c/Users/ASUS/Desktop/항공대/임베디드/Project/output/transfer/tft-game.bundle' rladnqls14@192.168.100.2:/home/rladnqls14/tft-game.bundle
```

전송 성공 후 Pi SSH 터미널에서 상태를 확인한다. Pi에서 수정한 파일이 있다면 덮어쓰지 않고 먼저 보존·검토한다.

```bash
cd /home/rladnqls14/projects/tft-game
git status --short --branch
```

변경 파일이 없으면 다음 명령을 한 줄씩 실행한다. 어느 단계든 오류가 나오면 그 출력부터 확인한다.

```bash
git fetch /home/rladnqls14/tft-game.bundle main
git merge --ff-only FETCH_HEAD
source /home/rladnqls14/.venvs/adafruit/bin/activate
python -m unittest discover -s tests -v
python test_display.py
```

기존 가상환경의 Python을 사용하지만 외부 패키지는 import하지 않는다. `sudo`, 인터넷 연결, 패키지 설치는 이 테스트 절차에 필요하지 않다.

## 실제 화면에서 확인할 것

다른 TFT·GPIO 예제를 종료한 상태에서 실행한다. 정상 동작의 목표는 다음과 같다.

1. TFT가 빨강 → 초록 → 파랑으로 각각 약 1초씩 바뀐다.
2. 마지막에는 세로 색상 막대와 흰 모서리 표시가 유지된다.
3. 터미널에 GPIO 정보와 `Showing RED`, `Showing GREEN`, `Showing BLUE`가 출력된다.
4. `Ctrl+C`로 종료하면 백라이트가 꺼진다.

출력은 보드의 작은 TFT에서 확인한다. VNC 데스크톱에 별도 게임 창이 열리는 방식이 아니다. 터미널의 전송 성공 문구만으로 실제 패널 출력까지 성공했다고 판단하지 않는다.

빨강과 파랑만 바뀌어 보이면 프로그램을 종료한 뒤 다음 옵션으로 패널 색 순서를 확인할 수 있다.

```bash
python test_display.py --bgr
```

회전은 기본값 180도이며 `--rotation 0`도 지원한다. 화면이 꺼져 있거나 잘리거나 칩 검사 오류가 나오면 실제 현상과 터미널 출력을 기록한다. 부팅·네트워크·GPIO 설정이나 권한을 임의로 바꾸지 않는다.

## 임시 게임 화면 실행

사용자가 제작할 UI를 받기 전 기능 확인을 위한 도형 화면이다. 최신 번들을 전송·반영한 뒤 Pi 터미널에서 실행한다.

```bash
source /home/rladnqls14/.venvs/adafruit/bin/activate
cd /home/rladnqls14/projects/tft-game
python main.py --tft
```

실행 후 터미널의 `>` 프롬프트에 다음 명령을 한 줄씩 입력한다.

```text
build 1
end
build 2
end
new
quit
```

타워 설치 시 E와 AP가 감소하고 타워 도형이 나타나야 한다. `end` 후에는 적 출현·공격·이동과 다음 턴 상태가 화면에 반영되어야 한다. `new`는 초기 상태를 표시하고 `quit` 또는 `Ctrl+C`는 장치를 정리한다. 처음에는 타워·적이 없는 상태가 정상이며 명령을 입력하면 표시된다.

상단: HP=발전소 체력, E=에너지, AP=남은 행동. 중앙: BASE=발전소, TWR=타워, NEXT=현재 턴 출현 예고. N=일반형, A=중장갑형. 하단: READY/VICTORY/DEFEAT 상태, 행동 비용, 최근 결과. 타워 설치·강화 명령에 사용한 진입로는 노란 테두리로 표시한다.

이 버전은 이미지·외부 폰트 없이 도형과 자체 글꼴만 사용한다. 키보드 명령을 받는 동안 화면을 반복 전송하지 않으며 물리 버튼은 아직 연결하지 않았다. Windows에서 버퍼·명령 연결과 초기·전투 상태 미리보기를 확인했지만 실제 TFT의 새 화면 가독성·배치·갱신은 사용자 검증이 필요하다.

## 구현 근거

- [Linux GPIO character device API](https://docs.kernel.org/userspace-api/gpio/chardev.html): GPIO v2 요청과 구조체 정의.
- [Linux SPI userspace API](https://docs.kernel.org/spi/spidev.html): 장치 설정과 전송 API.
- [ST7789 데이터시트](https://cdn-learn.adafruit.com/assets/assets/000/092/512/original/ST7789.pdf): reset, sleep out, RGB565, 주소 창, 메모리 쓰기 명령.
- [교수님 실습의 Joystick.py](https://github.com/Shinsungjun/TA-ESW/blob/main/2.Basic2/py_code/Joystick.py): 기존에 동작한 핀 번호·오프셋·회전·속도 설정만 확인했다. 해당 파일이나 드라이버 코드는 복사·import하지 않았다.
