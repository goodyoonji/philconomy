"""database.py - SQLite 저장소 (사용자 / 구독 / AI 사용량 / 소비 기록 / 분석 캐시)"""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

import config

DT_FORMAT = "%Y-%m-%d %H:%M:%S"


# ---------------------------------------------------------------- 시간 도우미
def now() -> datetime:
    return datetime.now().replace(microsecond=0)


def to_str(dt: datetime) -> str:
    return dt.strftime(DT_FORMAT)


def from_str(text):
    return datetime.strptime(text, DT_FORMAT) if text else None


# ---------------------------------------------------------------- 연결
@contextmanager
def get_conn():
    """with 블록이 끝나면 자동 commit, 오류가 나면 rollback 합니다."""
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    plan          TEXT NOT NULL DEFAULT 'free',      -- 'free' | 'premium'
    premium_since TEXT,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_usage (
    user_id      INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    used_count   INTEGER NOT NULL DEFAULT 0,
    last_used_at TEXT
);

CREATE TABLE IF NOT EXISTS records (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_name   TEXT NOT NULL,
    price          INTEGER NOT NULL,
    spend_type     TEXT NOT NULL,
    reason         TEXT,
    emotion        TEXT,                -- 선택 사항 (없으면 NULL)
    answers        TEXT,                -- 유형별 질문/답변 (JSON)
    ai_advice      TEXT,                -- 구매 점검 결과
    advice_source  TEXT,                -- 'ai' | 'basic' | 'sample'
    desire_before  INTEGER,             -- 점검 당시 구매 욕구 (1~10)
    desire_after   INTEGER,             -- 숙려 후 구매 욕구 (1~10)
    wait_minutes   INTEGER,             -- 설정한 숙려 시간(분)
    wait_start     TEXT,
    wait_end       TEXT,
    extend_count   INTEGER NOT NULL DEFAULT 0,
    status         TEXT NOT NULL DEFAULT 'checked',  -- checked | waiting | decided
    decision       TEXT,                -- 'buy' | 'skip' | NULL
    created_at     TEXT NOT NULL,
    decided_at     TEXT
);

CREATE INDEX IF NOT EXISTS idx_records_user ON records(user_id, created_at);

CREATE TABLE IF NOT EXISTS analysis_cache (
    user_id    INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    signature  TEXT NOT NULL,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)
    get_or_create_user(config.DEFAULT_USER)


# ---------------------------------------------------------------- 사용자
def get_or_create_user(username: str) -> int:
    username = username.strip()
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if row:
            return row["id"]
        cur = conn.execute(
            "INSERT INTO users (username, plan, created_at) VALUES (?, 'free', ?)",
            (username, to_str(now())),
        )
        user_id = cur.lastrowid
        conn.execute("INSERT INTO ai_usage (user_id, used_count) VALUES (?, 0)", (user_id,))
        return user_id


def list_users() -> list:
    with get_conn() as conn:
        rows = conn.execute("SELECT id, username, plan FROM users ORDER BY id").fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- 소비 기록
def create_record(user_id, product_name, price, spend_type, reason, emotion,
                  answers, ai_advice, advice_source, desire_before) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO records
               (user_id, product_name, price, spend_type, reason, emotion, answers,
                ai_advice, advice_source, desire_before, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'checked', ?)""",
            (user_id, product_name, int(price), spend_type, reason, emotion,
             json.dumps(answers, ensure_ascii=False), ai_advice, advice_source,
             desire_before, to_str(now())),
        )
        return cur.lastrowid


def get_record(record_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone()
    return dict(row) if row else None


def list_records(user_id) -> list:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM records WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_record(record_id, user_id) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM records WHERE id = ? AND user_id = ?", (record_id, user_id))


# ---------------------------------------------------------------- AI 분석 캐시
def get_cached_analysis(user_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM analysis_cache WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def save_cached_analysis(user_id, signature, content) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO analysis_cache (user_id, signature, content, created_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET
                 signature = excluded.signature,
                 content = excluded.content,
                 created_at = excluded.created_at""",
            (user_id, signature, content, to_str(now())),
        )


# ---------------------------------------------------------------- 시연용 샘플 데이터
# (상품, 가격, 유형, 이유, 감정, 결정, 욕구전, 욕구후, 며칠 전, 숙려(분))
_SAMPLES = [
    ("무선 이어폰", 89000, "할인·한정 판매", "블랙프라이데이 40% 할인", "기쁨/들뜸", "skip", 8, 4, 75, 1440),
    ("후드 집업", 45000, "할인·한정 판매", "1+1 이벤트라서", None, "buy", 7, 7, 68, 360),
    ("키캡 세트", 32000, "스트레스·기분 전환", "시험 끝나고 기분 전환", "스트레스", "skip", 9, 5, 60, 360),
    ("말랑이 장난감", 12000, "스트레스·기분 전환", "과제 스트레스", "스트레스", "skip", 8, 3, 52, 60),
    ("텀블러", 28000, "갖고 싶은 소비", "예뻐서 갖고 싶음", None, "skip", 7, 4, 45, 360),
    ("전공 서적", 24000, "계획 외 구매", "수업에서 필요해짐", "평온", "buy", 6, 8, 40, 360),
    ("게임 아이템", 22000, "스트레스·기분 전환", "우울해서 질렀다 싶음", "우울/무기력", "skip", 8, 4, 31, 360),
    ("백팩", 69000, "할인·한정 판매", "한정 수량 문구", "불안", "skip", 7, 3, 24, 1440),
    ("운동화", 119000, "갖고 싶은 소비", "신상 출시", "기쁨/들뜸", "buy", 9, 8, 17, 2880),
    ("보조배터리", 19000, "계획 외 구매", "배터리가 자주 부족함", None, "buy", 6, 7, 11, 60),
    ("디퓨저", 35000, "스트레스·기분 전환", "지루해서 쇼핑 앱 구경", "지루함", "skip", 6, 2, 6, 360),
    ("에어프라이어", 59000, "할인·한정 판매", "타임특가 3시간 남음", "스트레스", "skip", 8, 5, 2, 1440),
]


def insert_sample_data(user_id) -> int:
    """발표/시연용 샘플 기록 12건을 추가합니다."""
    base = now()
    with get_conn() as conn:
        for (name, price, stype, reason, emo, decision, d_before, d_after, days_ago, wait_min) in _SAMPLES:
            created = base - timedelta(days=days_ago)
            wait_end = created + timedelta(minutes=wait_min)
            conn.execute(
                """INSERT INTO records
                   (user_id, product_name, price, spend_type, reason, emotion, answers,
                    ai_advice, advice_source, desire_before, desire_after, wait_minutes,
                    wait_start, wait_end, status, decision, created_at, decided_at)
                   VALUES (?, ?, ?, ?, ?, ?, '[]', '(시연용 샘플 데이터)', 'sample', ?, ?, ?,
                           ?, ?, 'decided', ?, ?, ?)""",
                (user_id, name, price, stype, reason, emo, d_before, d_after, wait_min,
                 to_str(created), to_str(wait_end), decision, to_str(created), to_str(wait_end)),
            )
    return len(_SAMPLES)
