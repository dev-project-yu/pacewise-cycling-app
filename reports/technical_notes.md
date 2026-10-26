# 기술 구현과 재현·교부 상태

기준일: 2026-10-26. 현재 코드·파일·실행 로그를 대조했습니다. 문서 정리 과정에서 제품 알고리즘·UI·DB·seed·APK는 변경하지 않았습니다.

## 1. 구조와 데이터 처리

Web 브라우저와 Android Capacitor가 동일한 HTML/CSS/JavaScript와 FastAPI REST API를 사용합니다. 데이터와 개인 설정은 SQLite에 저장합니다.

| 경로 | 역할 |
|---|---|
| `static/` | 공통 화면·번역·차트 |
| `app/main.py`, `app/profile_analysis.py` | API·기록·완료 시각 및 과거 재생 |
| `app/physiology.py` | HRR·회차 평균 TRIMP·부하·목표 평가·권고 |
| `app/cycling_quality.py`, `app/cycling_store.py` | 품질·초기화·익명 응답 |
| `app/demo_physiology.py` | 계정별 모의 개인 설정 |
| `android/`, `mobile/`, `scripts/` | 네이티브 셸·빌드·검증 |

공개 원천은 [UCSD FitRec / Endomondo](https://cseweb.ucsd.edu/~jmcauley/datasets/fitrec.html)입니다. 전체 추출본 대신 다섯 계정의 선별 기간 320회를 seed로 제공합니다. 날짜 이동과 계정 익명화는 시연을 위한 처리이며 원 운동수치·원본 파일과 구분합니다. 현재 순서는 A114/B73/C13/D7/E113회입니다. 기존 DB의 E에는 수동 기록 1회가 추가되어 새 seed와 다릅니다.

시간 역전·중복·긴 단절·부족한 유효 구간을 검사합니다. 원 속도가 없으면 적합한 GPS·시간 구간에서만 계산하고 복구 불가능한 거리·속도는 null로 남깁니다. 원 계정 식별자와 GPS 궤적은 API에 노출하지 않습니다. 심박 구간은 인접 구간을 선형 보간해 시간을 합산하며 충분한 유효 시계열이 없으면 생성하지 않습니다. 평균 심박만 있는 기록의 TRIMP와 시계열 강도 평가는 별개입니다.

순수 가져오기 계정은 마지막 완료 시각, 수동 기록 계정은 현재 시각을 기준으로 분석합니다. 명시적 `as_of`는 과거 재생을 유지합니다. 기록 시작일과 분석 기준일은 다를 수 있으며 미완료·미래 기록은 제외합니다. 현재 개인값으로 과거를 재계산하므로 당시 실측 개인값으로 해석하지 않습니다.

부하 비율의 데이터 문턱은 유효 TRIMP 기록 기간 28일 이상, 최근28일 최소3개 서로 다른 유효 운동일, 최근7일 이전의 참고 기록입니다. 활동량은 두 완료 UTC 주의 분·횟수·운동일을 비교합니다. 이 문턱은 프로젝트 가정이며 로그 완전성을 증명하지 않습니다. 무기록일은 기록상 추가 부하0, 평가 불가 기록은 누락으로 구분합니다.

## 2. 최종 확인 결과

아래 숫자는 서로 다른 범위의 실제 실행 기록이며 합산하지 않습니다. 문서 정리 후 관련 회귀 46개·프런트엔드 14개 및 네 합성 시나리오를 다시 확인했습니다. 전체 백엔드·브라우저·Android 수치는 아래의 기존 실행 범위로 구분합니다.

| 범위 | 확인된 결과 | 시점·범위 |
|---|---|---|
| 전체 백엔드 | 115/115 | 수치 경계 수정 후, `load-boundary-backend.log` |
| 관련 권고 회귀 | 46/46 | 같은 수정 후, `load-boundary-regression.log` |
| 프런트엔드 | 14/14 | 최종 계정 순서 회귀 및 문서 정리 후 재확인 |
| 브라우저 | 20/20 | 최종 순서 회귀, 세 언어·모바일·계정·연결 복구 등, `final-order-browser.log` |
| 다섯 계정 화면 | 7그룹 | 최종 순서 회귀, 320/390/760/1440px |
| Android API 37 | 7그룹 | 이전 실제 WebView·Capacitor HTTP 실행. 최근 백엔드 수정 후 재실행하지 않음 |

최종 일정 부하 분류와 0.8/1.0/1.3 경계, 실제 계정·반사실 검증은 최종 결과로 확인했습니다. 개인 계획 저장·새로고침·계정 격리, 원본 읽기 전용, 수동 기록과 과거 재생은 기존 회귀 범위에 포함됩니다. 테스트 수치는 위 실행 로그를 기준으로 하며 현재 APK 해시는 아래에 명시했습니다.

## 3. 재현 명령

Web·Android 기본 실행은 README를 따릅니다. 테스트는 프로젝트 루트와 활성 Python 환경에서 실행합니다.

```bash
pip install httpx
python -m unittest discover -s tests -v
npm ci
npm run test:frontend
python scripts/validate_recommendation_cases.py
python scripts/validate_physiology.py
```

사례 검증은 `reports/recommendation_case_validation_outputs_after_boundary_fix.json`을 갱신합니다. 합성 검증은 `reports/validation_outputs.json` 및 보존용 `reports/archive/synthetic_validation_latest.md`에 쓰며 이 핵심 보고서를 덮어쓰지 않습니다. `validate_goal_evaluation.py`, `validate_demo_physiology.py`도 유지되어 있고 기존 출력 경로를 사용합니다. 결과 JSON을 보존하려면 실행 전에 복사합니다. 원 제품 DB에 합성 기록을 저장하지 않습니다.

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

설치 파일은 `releases/app-debug.apk`, 직접 빌드 산출물은 `android/app/build/outputs/apk/debug/app-debug.apk`입니다. Node.js22+, JDK21, SDK Platform36/Build Tools36.0.0 및 Gradle Wrapper를 사용하며 compile/target SDK36, min SDK24입니다.

현재 APK SHA-256: `cd0a29873f7e23a4f0a9348daad6ed875c948ac186668553b5247c3ff27f7f02`.

기본 언어를 한국어로 설정한 최신 프런트엔드로 Debug APK를 재빌드했습니다(Gradle BUILD SUCCESSFUL). 모든 번들 파일을 생성된 www와 바이트 단위로 대조했고 기본 한국어 및 저장된 언어 우선 적용 코드를 확인했습니다. 번들 공통 정적 파일을 현재 소스와 대조했습니다. CSS는 기존 빌드 규칙에 따라 외부 폰트 import를 제거하므로 바이트 차이가 있으며 이를 적용한 결과와 비교합니다. 이 파일 비교는 새 장치 실행 검증이 아닙니다. Android7그룹 통과는 이전 엔지니어링 실행의 증거이며 현재 APK 해시와 동일 실행이라고 단정하지 않습니다.

백엔드는 별도 서버가 필요하며 앱 설정에서 현재 IP를 저장해야 합니다. Debug HTTP 허용·개발 서명 상태입니다. 모든 실기기, 정식 release 서명·배포와 최신 APK의 전체 네이티브 회귀는 미완료입니다.

## 5. 제출 범위

외부 설명 문서는 README와 세 핵심 보고서로 구성합니다. 과거 연구·검증 원문은 로컬 `reports/archive/`에 보존하고 제출 제외 규칙을 설정했습니다. 스크립트가 사용하는 기준·JSON·출력 경로는 유지했습니다. 이 작업 공간에는 Git 메타데이터가 없어 실제 커밋 생성·추적 파일 제외 상태까지 확인한 것은 아닙니다.

`data/cycling_seed.json`은 현재 `.gitignore`에 포함되어 있으므로 새 Git 저장소로 제출할 때 반드시 실제 포함 여부를 확인해야 합니다. seed를 빼면 자동 초기화 시연을 재현할 수 없습니다. APK 포함 여부도 제출 크기 제한에 맞춰 확인해야 합니다. 연구 문서는 제품 효과·안전성 또는 원 참여자의 개인 생리 타당성을 보증하지 않습니다.
