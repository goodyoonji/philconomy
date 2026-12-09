# 💙 필코노미 (Philconomy)

구매 전 점검 → 숙려 → 최종 결정 → 소비 기록 누적 → 소비 패턴 분석으로 이어지는 **AI 기반 소비 관리 서비스** MVP입니다.
(Python · Streamlit · SQLite · Plotly · Google Gemini API)

> 모든 소비를 막는 서비스가 아니라, 후회할 가능성이 있는 소비를 **사용자가 스스로 한 번 더 고민**하게 돕는 서비스예요.
> AI의 답변은 참고 정보이며, 최종 구매 결정은 항상 사용자가 직접 내려요.

---

## 1. Python 설치 및 가상환경

1. https://www.python.org/downloads/ 에서 Python 3.10 이상을 설치합니다. (Windows는 설치 화면에서 **Add python.exe to PATH** 체크)
2. 터미널(Windows: PowerShell / Mac: 터미널)에서 프로젝트 폴더로 이동합니다.
   ```bash
   cd philconomy
   ```
3. 가상환경을 만들고 켭니다.
   ```bash
   # Windows
   python -m venv venv
   venv\Scripts\activate

   # Mac / Linux
   python3 -m venv venv
   source venv/bin/activate
   ```
   (Windows에서 실행 정책 오류가 나면 PowerShell에서 `Set-ExecutionPolicy -Scope Process RemoteSigned` 후 다시 시도)

## 2. 라이브러리 설치

```bash
pip install -r requirements.txt
```

## 3. API Key 발급 및 .env 설정

1. https://aistudio.google.com/apikey 에서 Google 계정으로 로그인 후 **Create API key** (무료 사용량 제공)
2. `.env.example` 파일을 복사해서 이름을 `.env` 로 바꿉니다.
   ```bash
   # Windows
   copy .env.example .env
   # Mac / Linux
   cp .env.example .env
   ```
3. `.env` 파일을 열어 `GEMINI_API_KEY=` 뒤에 발급받은 키를 붙여넣고 저장합니다.
4. `.env` 는 `.gitignore` 에 들어 있어 GitHub에 올라가지 않아요. **키를 코드나 카톡에 공유하지 마세요.**

> API Key가 없어도 앱은 실행돼요. AI 조언 대신 **기본 점검(규칙 기반)** 결과가 나옵니다.
> 키 없이 무료/프리미엄 사용량 제한을 시연하고 싶다면 `.env` 에서 `AI_MOCK_MODE=true` 로 바꾸세요. (데모 응답으로 횟수가 차감돼요)

## 4. 실행

```bash
streamlit run app.py
```
브라우저가 자동으로 열립니다. (안 열리면 http://localhost:8501 접속) 종료는 터미널에서 `Ctrl + C`.
`.env` 를 수정했다면 앱을 껐다가 다시 실행해 주세요.

## 5. 기능 설명

| 페이지 | 설명 |
|---|---|
| 🏠 홈 | 서비스 소개, 소비 현황 요약, 구독 상태/AI 잔여 횟수 |
| 🧾 구매 전 점검 | 소비 유형 5가지 선택 → 구매 정보 입력 → 유형별 맞춤 질문(Python) → AI 구매 조언 → 숙려 시작 |
| ⏳ 구매 숙려 | 추천 숙려 시간(금액·유형 기반) 선택/직접 입력, 남은 시간 표시, 종료 후 **구매하기 / 구매하지 않기 / 조금 더 고민하기** 중 직접 선택 |
| 📊 소비 패턴 분석 | 통계 카드, 원형·막대 그래프(Plotly), 통계 요약, AI 소비 패턴 분석 (기록 5건 이상일 때) |
| 🗂️ 소비 기록 | 전체 기록 조회, 상세 보기, 개별 삭제 (삭제하면 통계에서도 제외) |
| 💎 프리미엄 구독 | 무료/프리미엄 비교, 테스트용 구독 전환, 개발자용 테스트 도구 |

- 숙려 시작/종료 시각, AI 사용량, 구독 상태는 모두 `philconomy.db`(SQLite)에 저장돼서 **새로고침/재실행해도 유지**돼요.
- AI는 ① 구매 전 점검 조언 ② 소비 패턴 분석, 두 곳에서만 호출해요. 질문 생성·통계 계산·그래프는 AI 없이 Python으로 처리해 비용을 줄였어요.
- 소비 패턴 AI 분석은 기록이 바뀌지 않았다면 저장된 결과를 재사용해요. (AI 사용량 차감 없음)
- 음성 인식/AI 감정 분석은 없고, 감정은 사용자가 직접 선택해요. 카드번호·계좌번호 등 금융정보는 수집하지 않아요.

## 6. 무료 / 프리미엄 테스트 방법

설정값은 `config.py`(또는 `.env`)의 `FREE_AI_LIMIT`(기본 5회), `AI_RESET_HOURS`(기본 24시간)에서 바꿀 수 있어요.

1. **차감 확인**: 구매 전 점검을 실행할 때마다 사이드바의 `AI 남은 횟수`가 1씩 줄어요.
2. **차단 확인**: 5회를 모두 쓰면 `오늘의 무료 AI 이용 횟수를 모두 사용했어요...` 안내와 다음 사용 가능 시각이 나와요. (기본 점검과 숙려는 계속 사용 가능)
3. **초기화 확인**: 💎 프리미엄 구독 → 🛠 개발자용 테스트 도구 → `마지막 사용 시각을 24시간 앞으로 당기기` 클릭 → 횟수가 5회로 돌아와요.
4. **프리미엄 확인**: `프리미엄 체험 시작` 클릭 → 사이드바에 💎 프리미엄 표시, AI 횟수 제한 없음.
5. **실패 시 미차감 확인**: `.env` 의 `GEMINI_API_KEY` 를 잘못된 값으로 바꾸고 실행하면 AI 호출이 실패하지만 남은 횟수는 줄지 않아요.
6. **재접속 확인**: 브라우저 새로고침 또는 `Ctrl+C` 후 재실행해도 상태가 유지돼요.

시연용 팁
- 숙려 시간 선택지에 **1분(시연용)** 이 있어서 발표 중에도 숙려 종료 → 최종 결정까지 보여줄 수 있어요.
- `시연용 샘플 데이터 추가` 버튼으로 기록 12건을 한 번에 넣으면 그래프와 AI 분석을 바로 보여줄 수 있어요.
- 사이드바의 `테스트 사용자`를 바꾸면 사용자별로 기록/구독/사용량이 분리돼요.

화면 없이 핵심 로직만 검증하려면 `python test_logic.py` 를 실행하세요. (임시 DB 사용, 실제 데이터에 영향 없음)

## 7. 자주 발생하는 오류와 해결 방법

| 증상 | 해결 |
|---|---|
| `streamlit: command not found` / 인식되지 않음 | 가상환경이 켜져 있는지 확인(`venv\Scripts\activate`) 후 `pip install -r requirements.txt` 다시 실행. 또는 `python -m streamlit run app.py` |
| `ModuleNotFoundError: No module named ...` | `pip install -r requirements.txt` 를 가상환경이 켜진 상태에서 실행 |
| AI 대신 "기본 점검"만 나와요 | `.env` 파일 이름(`.env`)과 `GEMINI_API_KEY` 값 확인 후 앱 재실행 |
| `API 오류 (코드 400/403)` | API Key가 잘못되었거나 만료됨 → 새로 발급 |
| `API 오류 (코드 404)` | 모델 이름 변경 가능성 → `.env` 의 `GEMINI_MODEL` 을 최신 모델명으로 수정 |
| `API 오류 (코드 429)` | 무료 호출 한도 초과 → 잠시 후 다시 시도 (이때 서비스 내 AI 횟수는 차감되지 않아요) |
| 한글이 깨져요 | 파일을 UTF-8로 저장했는지 확인 |
| 기록을 처음부터 다시 시작하고 싶어요 | 앱을 종료하고 `philconomy.db` 파일을 삭제한 뒤 재실행 |
| 숙려 남은 시간이 안 줄어요 | 5초마다 자동 갱신돼요. 바로 보려면 브라우저를 새로고침하세요 |

## 8. 파일 구조

```
philconomy/
├── app.py            # 화면(Streamlit) 및 페이지 구성
├── config.py         # 설정값 (무료 사용 횟수, 초기화 시간 등)
├── database.py       # SQLite 테이블/저장/조회
├── ai_service.py     # 생성형 AI 호출 (Gemini)
├── diagnosis.py      # 소비 유형별 질문, 숙려시간 추천, 기본 점검
├── waiting.py        # 숙려 시작/남은 시간/최종 결정
├── analysis.py       # 통계 계산 + Plotly 그래프
├── subscription.py   # 무료/프리미엄, AI 사용량 검사·차감·초기화
├── test_logic.py     # 핵심 로직 테스트
├── requirements.txt / .env.example / .gitignore / README.md
```

## 9. 앞으로 확장하려면

- 실제 결제: `subscription.py` 의 `PaymentProvider` 를 상속해 결제 서비스 연동 → `payment` 객체만 교체
- 여러 사용자: `users` 테이블과 모든 데이터가 `user_id` 로 분리되어 있어 로그인만 붙이면 돼요
- 다른 AI 사용: `ai_service.py` 의 `_call_llm()` 한 함수만 교체
- 프리미엄 예정 기능(장기 리포트, 목표 설정 및 달성률): 현재는 기획 소개만 있고 미구현
