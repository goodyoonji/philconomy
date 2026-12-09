"""subscription.py - 무료/프리미엄 구독 상태 및 AI 사용량 관리

핵심 규칙
1. AI 호출 '직전'에 서버 측(이 파일)에서 사용량을 검사한다. (화면 표시만으로 막지 않음)
2. AI 호출이 '성공'한 경우에만 사용량을 1회 차감한다. 실패하면 차감하지 않는다.
3. 마지막 사용 시각 + AI_RESET_HOURS 가 지나면 사용 횟수가 0으로 초기화된다.
4. 프리미엄 사용자는 제한/초기화 규칙을 적용하지 않는다.
모든 값은 SQLite에 저장되므로 새로고침/재실행해도 유지된다.
"""
from datetime import timedelta

import ai_service
import config
import database as db

PLAN_FREE = "free"
PLAN_PREMIUM = "premium"

LIMIT_MESSAGE = "오늘의 무료 AI 이용 횟수를 모두 사용했어요. 프리미엄 구독으로 AI 기능을 제한 없이 이용해 보세요!"
NO_KEY_MESSAGE = "AI API Key가 설정되지 않아 기본 기능으로 진행했어요. (.env 파일을 확인해 주세요)"


# ---------------------------------------------------------------- 사용량 조회/초기화
def _load_usage(conn, user_id):
    """사용 횟수를 읽어오되, 초기화 시간이 지났으면 0으로 되돌립니다."""
    conn.execute("INSERT OR IGNORE INTO ai_usage (user_id, used_count) VALUES (?, 0)", (user_id,))
    row = conn.execute(
        "SELECT used_count, last_used_at FROM ai_usage WHERE user_id = ?", (user_id,)
    ).fetchone()
    used = row["used_count"]
    last = db.from_str(row["last_used_at"])
    if used > 0 and last and db.now() - last >= timedelta(hours=config.AI_RESET_HOURS):
        conn.execute("UPDATE ai_usage SET used_count = 0 WHERE user_id = ?", (user_id,))
        used = 0
    return used, last


def get_status(user_id) -> dict:
    with db.get_conn() as conn:
        user = conn.execute("SELECT plan FROM users WHERE id = ?", (user_id,)).fetchone()
        plan = user["plan"] if user else PLAN_FREE
        used, last = _load_usage(conn, user_id)

    is_premium = plan == PLAN_PREMIUM
    remaining = None if is_premium else max(0, config.FREE_AI_LIMIT - used)
    next_reset = last + timedelta(hours=config.AI_RESET_HOURS) if (used > 0 and last) else None
    return {
        "plan": plan,
        "is_premium": is_premium,
        "limit": None if is_premium else config.FREE_AI_LIMIT,
        "used": used,
        "remaining": remaining,
        "last_used_at": last,
        "next_reset_at": next_reset,
    }


def consume(user_id) -> None:
    """AI 호출 성공 후 사용량 1회 차감 (프리미엄은 차감하지 않음)"""
    with db.get_conn() as conn:
        user = conn.execute("SELECT plan FROM users WHERE id = ?", (user_id,)).fetchone()
        if user and user["plan"] == PLAN_PREMIUM:
            return
        _load_usage(conn, user_id)  # 초기화 시간이 지났다면 먼저 0으로 되돌림
        conn.execute(
            "UPDATE ai_usage SET used_count = used_count + 1, last_used_at = ? WHERE user_id = ?",
            (db.to_str(db.now()), user_id),
        )


def limit_message(status: dict) -> str:
    text = LIMIT_MESSAGE
    if status.get("next_reset_at"):
        text += f"\n\n다음 AI 사용 가능 시각: {status['next_reset_at'].strftime('%Y-%m-%d %H:%M')}"
    return text


# ---------------------------------------------------------------- AI 실행 (검사 → 호출 → 성공 시 차감)
def run_ai(user_id, func, *args, **kwargs) -> dict:
    """AI 기능은 반드시 이 함수를 통해 호출합니다.

    반환: {"status": "ok" | "blocked" | "no_key" | "error", "result": 텍스트 또는 None, "message": 안내문}
    """
    if not ai_service.is_configured():
        return {"status": "no_key", "result": None, "message": NO_KEY_MESSAGE}

    status = get_status(user_id)
    if not status["is_premium"] and status["remaining"] <= 0:  # ① 호출 직전 서버 측 검사
        return {"status": "blocked", "result": None, "message": limit_message(status)}

    try:
        result = func(*args, **kwargs)  # ② 실제 AI 호출
    except ai_service.AIServiceError as exc:
        return {"status": "error", "result": None,
                "message": f"AI 호출에 실패했어요. 사용 횟수는 차감되지 않았어요. ({exc})"}
    except Exception as exc:  # 예상 못한 오류도 차감하지 않음
        return {"status": "error", "result": None,
                "message": f"예상치 못한 오류가 발생했어요. 사용 횟수는 차감되지 않았어요. ({exc})"}

    consume(user_id)  # ③ 성공한 경우에만 차감
    return {"status": "ok", "result": result, "message": ""}


# ---------------------------------------------------------------- 구독 상태 변경
def set_plan(user_id, plan: str) -> None:
    with db.get_conn() as conn:
        if plan == PLAN_PREMIUM:
            conn.execute("UPDATE users SET plan = ?, premium_since = ? WHERE id = ?",
                         (plan, db.to_str(db.now()), user_id))
        else:
            conn.execute("UPDATE users SET plan = ?, premium_since = NULL WHERE id = ?",
                         (PLAN_FREE, user_id))


class PaymentProvider:
    """실제 결제 연동 자리. 나중에 토스페이먼츠/스트라이프 등을 이 인터페이스로 붙이면 됩니다."""

    def subscribe(self, user_id) -> bool:
        raise NotImplementedError

    def cancel(self, user_id) -> bool:
        raise NotImplementedError


class MockPaymentProvider(PaymentProvider):
    """MVP용 가짜 결제: 결제 없이 구독 상태만 바꿉니다."""

    def subscribe(self, user_id) -> bool:
        set_plan(user_id, PLAN_PREMIUM)
        return True

    def cancel(self, user_id) -> bool:
        set_plan(user_id, PLAN_FREE)
        return True


payment = MockPaymentProvider()


# ---------------------------------------------------------------- 개발자용 테스트 도구
def debug_reset_usage(user_id) -> None:
    with db.get_conn() as conn:
        conn.execute("INSERT OR IGNORE INTO ai_usage (user_id, used_count) VALUES (?, 0)", (user_id,))
        conn.execute("UPDATE ai_usage SET used_count = 0, last_used_at = NULL WHERE user_id = ?", (user_id,))


def debug_shift_last_used(user_id, hours: int) -> bool:
    """마지막 사용 시각을 과거로 당겨 '시간이 지난 상황'을 시연합니다."""
    with db.get_conn() as conn:
        row = conn.execute("SELECT last_used_at FROM ai_usage WHERE user_id = ?", (user_id,)).fetchone()
        last = db.from_str(row["last_used_at"]) if row else None
        if not last:
            return False
        conn.execute("UPDATE ai_usage SET last_used_at = ? WHERE user_id = ?",
                     (db.to_str(last - timedelta(hours=hours)), user_id))
        return True
