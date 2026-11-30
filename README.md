# 마지막 발전소 (Last Power Station)

Raspberry Pi 5와 Adafruit 1.3인치 240×240 TFT Bonnet으로 만드는 턴제 디펜스 게임입니다. 세 진입로에 타워를 설치하고 한정된 에너지로 발전소를 지킵니다.

- 소스 코드: https://github.com/rladnqls14/last-power-station
- 시연 영상: 촬영·YouTube 업로드 후 링크 추가 예정
- [설계와 개발 순서](docs/DESIGN.md)
- [결과보고서 초안](docs/REPORT.md)
- [3~5분 시연 영상 구성](docs/DEMO.md)

## 현재 단계

프로젝트 구조와 개발 설계를 준비하는 단계입니다. 아래 구조를 기준으로 콘솔에서 검증할 게임 규칙을 구현한 후 TFT 화면과 입력을 연결합니다. 실제 장치에서의 실행 결과는 별도로 기록합니다.

## 파일 구성

```text
Project/
├── main.py             실행과 콘솔 조작
├── game.py             게임 상태·행동·턴 처리
├── config.py           설정 파일 읽기와 기본 검증
├── config.json         능력치·비용·12턴 출현표
├── tests/
│   └── test_game.py    게임 규칙 검증
└── docs/
    ├── DESIGN.md       설계·개발 단계·검증 기준
    ├── REPORT.md       결과보고서 초안
    └── DEMO.md         시연 영상 구성
```

화면과 하드웨어를 연결할 때 `renderer.py`, `inputs.py`, `hardware.py`를 추가합니다. 게임 규칙은 TFT나 GPIO에 의존하지 않습니다.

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
