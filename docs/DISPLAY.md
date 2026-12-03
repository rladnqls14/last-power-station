# TFT 실행과 검증 기록

## 현재 상태

2026-12-03 사용자가 하단 노이즈 수정 후 화면이 정상적으로 나온다고 확인했다. 전체 게임 플레이, 물리 버튼, 종료 시 백라이트 동작까지 검증한 것으로 확대하지 않는다.

최초 색상 검사에 사용한 `test_display.py`와 전용 패턴 테스트는 역할을 마쳐 삭제했다. 화면은 게임 실행으로 확인한다. 게임 규칙·드라이버·렌더러 회귀 테스트 42개는 유지한다. 임시 PNG 미리보기와 Python 캐시는 삭제하며 최신 전송용 Git 번들은 보존한다.

## 실행

최신 코드를 [유선 LAN 전송 안내](TRANSFER.md)에 따라 반영한 뒤 Pi 터미널에서 실행한다.

```bash
cd /home/rladnqls14/projects/tft-game
source /home/rladnqls14/.venvs/adafruit/bin/activate
python -m unittest discover -s tests
python main.py --tft
```

게임의 `>` 프롬프트에서 `build 1`, `end`, `new`, `quit`를 입력한다. 명령 처리 후 TFT를 갱신한다. `quit` 또는 Ctrl+C는 장치를 정리한다. 화면 방향을 바꿔야 할 경우 종료 후 `python main.py --tft --rotation 0`으로 실행한다. 빨강·파랑 순서만 다른 패널은 `--bgr`를 사용할 수 있다.

출력은 작은 SPI TFT에서 확인한다. VNC 데스크톱의 게임 창이 아니다. 물리 조이스틱·버튼은 아직 연결하지 않았다.

## 장치와 구현

- 장치: `/dev/spidev0.0`, `/dev/gpiochip0` (`gpiochip4`는 별칭).
- 사용자 그룹: `spi`, `gpio`; 부팅 설정: `dtparam=spi=on`, `dtoverlay=spi0-0cs`.
- 화면: 240×240, 행 오프셋 80, 소프트웨어 회전 기본 180도, SPI 24MHz.
- `hardware.py`: 표준 라이브러리 `os`, `struct`, `fcntl`로 GPIO v2·SPI를 직접 제어한다. RP1 칩·핀 이름·점유 상태를 검사한다.
- MODE0와 수동 GPIO8 CS를 사용하며 최대 4096바이트씩 전송한다. 종료 시 백라이트를 끄고 SPI 설정·핸들을 정리한다.
- 외부 패키지 설치·import, 부팅 설정 변경은 하지 않는다.

## 실제 해결한 문제

1. SPI 모드 설정의 EINVAL: Pi가 `SPI_NO_CS`를 거절했다. 기존 overlay에서 수동 CS를 유지하면서 MODE0으로 수정했다. 사용자 보고로 첫 화면 표시를 확인했다.
2. 하단 노이즈: 행 오프셋 80에 맞는 MY/MX 반전이 빠져 있었다. MADCTL을 RGB 0xC0 / BGR 0xC8로 수정했다. 기존 코드가 가시 영역 80행을 갱신하지 않는 주소 매핑임을 모의 테스트로 재현했다. 수정 후 43개 테스트가 통과했고, 2026-12-03 사용자 보고로 화면 정상 출력을 확인했다. 이후 전용 색상 테스트 삭제로 유지 테스트는 42개다.

## 구현 근거

- [Linux GPIO API](https://docs.kernel.org/userspace-api/gpio/chardev.html)
- [Linux SPI API](https://docs.kernel.org/spi/spidev.html)
- [ST7789 데이터시트](https://cdn-learn.adafruit.com/assets/assets/000/092/512/original/ST7789.pdf)
- [제조사 초기화 설정](https://github.com/adafruit/Adafruit_CircuitPython_RGB_Display/blob/main/adafruit_rgb_display/st7789.py): 레지스터 확인에만 참고했으며 외부 라이브러리를 포함하지 않았다.
