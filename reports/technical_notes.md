# 기술 구현과 재현·교부 상태

기준일: 2026-10-26. 제출 코드와 기능 검증 결과를 기준으로 기술 구현 및 실행 방법을 설명합니다.

## 1. 구조와 데이터 처리

Web 브라우저와 Android Capacitor가 동일한 HTML/CSS/JavaScript와 FastAPI REST API를 사용합니다. 데이터와 개인 설정은 SQLite에 저장합니다.

| 경로 | 역할 |
|---|---|
| `static/` | 공통 화면·번역·차트 |
| `app/main.py`, `app/profile_analysis.py` | API·기록·완료 시각 및 과거 재생 |
| `app/physiology.py` | HRR·회차 평균 TRIMP·부하·목표 평가·권고 |
| `app/cycling_quality.py`, `app/cycling_store.py` | 품질·초기화·익명 응답 |
| `app/demo_physiology.py` | 계정별 모의 개인 설정 |
| `mobile/`, `scripts/` | 공통 모바일 설정·빌드 보조·검증 스크립트 (`android/` 네이티브 프로젝트는 제출 제외) |

공개 원천은 [UCSD FitRec / Endomondo](https://cseweb.ucsd.edu/~jmcauley/datasets/fitrec.html)입니다. 전체 추출본 대신 다섯 계정의 선별 기간 320회를 seed로 제공합니다. 날짜 이동과 계정 익명화는 시연을 위한 처리이며 원 운동수치·원본 파일과 구분합니다. 현재 순서는 A114/B73/C13/D7/E113회입니다. Rider E의 수동 기록 추가 검증 사례는 초기 seed에 포함되지 않으며 재현 조건은 검증 보고서에 설명합니다.

시간 역전·중복·긴 단절·부족한 유효 구간을 검사합니다. 원 속도가 없으면 적합한 GPS·시간 구간에서만 계산하고 복구 불가능한 거리·속도는 null로 남깁니다. 원 계정 식별자와 GPS 궤적은 API에 노출하지 않습니다. 심박 구간은 인접 구간을 선형 보간해 시간을 합산하며 충분한 유효 시계열이 없으면 생성하지 않습니다. 평균 심박만 있는 기록의 TRIMP와 시계열 강도 평가는 별개입니다.

순수 가져오기 계정은 마지막 완료 시각, 수동 기록 계정은 현재 시각을 기준으로 분석합니다. 명시적 `as_of`는 과거 재생을 유지합니다. 기록 시작일과 분석 기준일은 다를 수 있으며 미완료·미래 기록은 제외합니다. 현재 개인값으로 과거를 재계산하므로 당시 실측 개인값으로 해석하지 않습니다.

부하 비율의 데이터 문턱은 유효 TRIMP 기록 기간 28일 이상, 최근28일 최소3개 서로 다른 유효 운동일, 최근7일 이전의 참고 기록입니다. 활동량은 두 완료 UTC 주의 분·횟수·운동일을 비교합니다. 이 문턱은 프로젝트 가정이며 로그 완전성을 증명하지 않습니다. 무기록일은 기록상 추가 부하0, 평가 불가 기록은 누락으로 구분합니다.

## 2. 기능 및 테스트 결과

| 테스트 범위 | 결과 | 주요 확인 내용 |
|---|---|---|
| 백엔드 | 115/115 통과 | API·데이터 처리·분석 로직 |
| 권고 경계 조건 회귀 | 46/46 통과 | 부하 비율 0.8/1.0/1.3 경계, 권고 조건 |
| 프런트엔드 | 14/14 통과 | 화면 및 계정별 동작 |
| 브라우저 | 20/20 통과 | 다국어·모바일 화면·계정 전환·연결 복구 |
| 다섯 계정 화면 | 7개 그룹 확인 | 320/390/760/1440px 레이아웃 |
| Android API 37 에뮬레이터 | 7개 그룹 통과 | WebView·Capacitor HTTP 연결 (제출 APK 자체 재검증 제외) |

개인 계획 저장·새로고침·계정 격리, 원본 기록의 읽기 전용 처리, 수동 기록, 과거 시점 재생과 실제 계정별 권고도 검증했습니다.

## 3. 재현 명령

Web 실행 및 Android APK 연결 방법은 README를 따릅니다. 테스트는 프로젝트 루트와 활성 Python 환경에서 실행합니다.

```bash
pip install httpx
python -m unittest discover -s tests -v
npm ci
npm run test:frontend
python scripts/validate_recommendation_cases.py
python scripts/validate_physiology.py
```

검증 스크립트는 결과 JSON을 생성하거나 갱신합니다. 테스트 출력은 프로그램 DB의 운동 기록을 변경하지 않으며, 결과 파일을 별도로 보존하려면 실행 전에 복사합니다.

브라우저 검사는 실행 중인 서버, Node.js 22+, 별도 사용자 디렉터리의 Chrome CDP가 필요합니다.

```bash
# macOS 예시: 별도 터미널에서 Chrome 실행
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9223 --user-data-dir=/tmp/pacewise-browser-check
# LAN 주소는 현재 컴퓨터의 실제 주소로 변경
LAN_URL='http://컴퓨터의_실제_IP:8000' npm run test:browser
```

서버는 LAN 접근 시 `--host 0.0.0.0`으로 실행합니다. 브라우저의 네이티브 브리지 모의 검사는 실제 Android 장치 검사를 대신하지 않습니다.

## 4. Android 교부

설치 가능한 Debug APK는 `releases/app-debug.apk`에 제공합니다. Android 네이티브 빌드 프로젝트(`android/`)는 제출 저장소에 포함하지 않았으며, APK는 별도로 빌드한 산출물입니다. 따라서 이 제출본만으로 Android 네이티브 APK 재빌드를 재현할 수는 없습니다.

현재 APK SHA-256: `35a08d7427441d800615b023f7a8ebb5b536f683fbf4be483fecf27473d34d57`.

Debug APK에는 한국어 기본 언어 설정과 사용자가 저장한 언어를 우선 적용하는 로직이 포함되어 있습니다. APK 내 공통 프런트엔드 자원은 제출 소스와 대조했습니다. Android 에뮬레이터 테스트는 제출 APK 전체의 기기별 호환성을 보증하지 않습니다.

백엔드는 별도 서버가 필요하며 앱 설정에서 현재 IP를 저장해야 합니다. Debug HTTP 허용·개발 서명 상태입니다. 모든 실기기, 정식 release 서명·배포와 최신 APK의 전체 네이티브 회귀는 미완료입니다.

## 5. 제출 범위

제출 문서는 README와 연구·검증·기술 보고서 세 개입니다. 검증 스크립트는 포함되어 있으며 실행 로그와 생성 JSON 전체는 별도로 제공하지 않습니다.

`data/cycling_seed.json`은 최초 실행 시연 데이터이며, `releases/app-debug.apk`는 Android 설치 파일입니다. Android 원생 빌드 프로젝트는 포함하지 않았습니다.
