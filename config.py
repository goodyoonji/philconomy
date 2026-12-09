"""config.py - 필코노미 설정값 모음

사용량 제한, 초기화 시간 등 자주 바꾸는 값은 모두 이 파일(또는 .env)에서 관리합니다.
"""
import os

from dotenv import load_dotenv

load_dotenv()


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


APP_NAME = "필코노미"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "philconomy.db")
DEFAULT_USER = "demo"  # 기본 테스트 사용자

# ---- AI 사용량 제한 (무료 사용자) ----
FREE_AI_LIMIT = _int_env("FREE_AI_LIMIT", 5)      # 무료 AI 사용 가능 횟수
AI_RESET_HOURS = _int_env("AI_RESET_HOURS", 24)   # 마지막 사용 후 이 시간이 지나면 횟수 초기화

# ---- AI 소비 패턴 분석 실행 조건 ----
MIN_RECORDS_FOR_AI_ANALYSIS = _int_env("MIN_RECORDS_FOR_AI_ANALYSIS", 5)

# ---- 생성형 AI API (Google Gemini, 무료 사용량 제공) ----
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

# True이면 실제 API 없이 '데모 응답'을 반환 (사용량 제한 시연/테스트용)
AI_MOCK_MODE = os.getenv("AI_MOCK_MODE", "false").strip().lower() in ("1", "true", "yes")
