
"""config.py - 필코노미 설정값 모음"""
import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def _get_setting(name, default=""):
    try:
        return st.secrets.get(name, os.getenv(name, default))
    except Exception:
        return os.getenv(name, default)


def _int_env(name, default):
    try:
        return int(_get_setting(name, default))
    except (TypeError, ValueError):
        return default


APP_NAME = "필코노미"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "philconomy.db")

# 사용자별 데이터 구분
DEFAULT_USER = None

FREE_AI_LIMIT = _int_env("FREE_AI_LIMIT", 5)
AI_RESET_HOURS = _int_env("AI_RESET_HOURS", 24)
MIN_RECORDS_FOR_AI_ANALYSIS = _int_env(
    "MIN_RECORDS_FOR_AI_ANALYSIS", 5
)

GEMINI_API_KEY = str(
    _get_setting("GEMINI_API_KEY", "")
).strip()

GEMINI_MODEL = str(
    _get_setting("GEMINI_MODEL", "gemini-3.5-flash-lite")
).strip()

AI_MOCK_MODE = str(
    _get_setting("AI_MOCK_MODE", "false")
).strip().lower() in ("1", "true", "yes")
