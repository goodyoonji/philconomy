"""waiting.py - 구매 숙려기간 (시작/종료 시각을 SQLite에 저장하므로 새로고침해도 유지)"""
from datetime import timedelta

import database as db

# 화면에 보여줄 숙려 시간 선택지 (라벨 -> 분)
WAIT_OPTIONS = {
    "1분 (시연용)": 1,
    "1시간": 60,
    "6시간": 360,
    "24시간": 1440,
    "48시간": 2880,
}


def format_minutes(minutes: int) -> str:
    if minutes < 60:
        return f"{minutes}분"
    if minutes % 60 == 0:
        hours = minutes // 60
        return f"{hours}시간"
    return f"{minutes // 60}시간 {minutes % 60}분"


def format_remaining(delta: timedelta) -> str:
    total = max(0, int(delta.total_seconds()))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    if days:
        return f"{days}일 {hours}시간 {minutes}분"
    if hours:
        return f"{hours}시간 {minutes}분"
    return f"{minutes}분 {seconds}초"


def start_wait(record_id: int, minutes: int) -> None:
    """숙려를 시작하고 시작/종료 시각을 저장합니다."""
    start = db.now()
    end = start + timedelta(minutes=int(minutes))
    with db.get_conn() as conn:
        conn.execute(
            """UPDATE records
               SET status = 'waiting', wait_minutes = ?, wait_start = ?, wait_end = ?
               WHERE id = ? AND status IN ('checked', 'waiting')""",
            (int(minutes), db.to_str(start), db.to_str(end), record_id),
        )


def list_pending(user_id) -> list:
    """숙려 시작 전(checked) 또는 숙려 중(waiting)인 기록"""
    with db.get_conn() as conn:
        rows = conn.execute(
            """SELECT * FROM records
               WHERE user_id = ? AND status IN ('checked', 'waiting')
               ORDER BY created_at DESC, id DESC""",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def remaining(record: dict) -> timedelta:
    end = db.from_str(record.get("wait_end"))
    if not end:
        return timedelta(0)
    return end - db.now()


def is_expired(record: dict) -> bool:
    return record.get("status") == "waiting" and remaining(record).total_seconds() <= 0


def progress_ratio(record: dict) -> float:
    start = db.from_str(record.get("wait_start"))
    end = db.from_str(record.get("wait_end"))
    if not start or not end or end <= start:
        return 1.0
    ratio = (db.now() - start).total_seconds() / (end - start).total_seconds()
    return max(0.0, min(1.0, ratio))


def decide(record_id: int, decision: str, desire_after: int) -> bool:
    """최종 결정 저장. decision 은 'buy' 또는 'skip'. 숙려가 끝난 기록만 결정할 수 있어요."""
    if decision not in ("buy", "skip"):
        raise ValueError("decision must be 'buy' or 'skip'")
    record = db.get_record(record_id)
    if not record or not is_expired(record):
        return False
    with db.get_conn() as conn:
        conn.execute(
            """UPDATE records
               SET status = 'decided', decision = ?, desire_after = ?, decided_at = ?
               WHERE id = ?""",
            (decision, int(desire_after), db.to_str(db.now()), record_id),
        )
    return True


def extend(record_id: int, minutes: int) -> bool:
    """'조금 더 고민하기' - 지금부터 새 숙려 시간을 시작합니다."""
    record = db.get_record(record_id)
    if not record or not is_expired(record):
        return False
    start = db.now()
    end = start + timedelta(minutes=int(minutes))
    with db.get_conn() as conn:
        conn.execute(
            """UPDATE records
               SET wait_minutes = ?, wait_start = ?, wait_end = ?, extend_count = extend_count + 1
               WHERE id = ?""",
            (int(minutes), db.to_str(start), db.to_str(end), record_id),
        )
    return True
