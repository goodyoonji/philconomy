"""ai_service.py - 생성형 AI API 호출 (Google Gemini REST API)

- 이 파일은 '호출'만 담당합니다. 사용량 차감/차단은 subscription.run_ai() 가 맡습니다.
- 호출이 실패하면 AIServiceError 를 발생시키고, 호출한 쪽에서 사용량을 차감하지 않습니다.
- 다른 AI(예: OpenAI, Claude)를 쓰고 싶다면 _call_llm() 한 함수만 바꾸면 됩니다.
"""
import requests

import config


class AIServiceError(Exception):
    """AI 호출 실패 (키 없음, 네트워크 오류, 응답 오류 등)"""


SYSTEM_PROMPT = (
    "너는 대학생의 합리적인 소비 결정을 돕는 소비 코치야. "
    "사용자의 구매를 무조건 반대하거나 비난하지 말고, 상황을 객관적으로 돌아볼 수 있게 도와줘. "
    "필요한 소비라면 구매해도 좋다고 인정하고, 최종 결정은 항상 사용자 본인이 한다는 점을 존중해. "
    "친근하지만 차분한 존댓말(~해요 체)을 쓰고, 불필요하게 길게 쓰지 마."
)


def is_configured() -> bool:
    return config.AI_MOCK_MODE or bool(config.GEMINI_API_KEY)


def _call_llm(prompt: str) -> str:
    """프롬프트를 보내고 텍스트 답변을 돌려줍니다. 실패하면 AIServiceError."""
    if config.AI_MOCK_MODE:
        return (
            "**[데모 응답]** 실제 AI를 호출하지 않는 테스트 모드예요.\n\n"
            "- 지금 느끼는 구매 욕구가 시간이 지나도 계속될지 생각해 보세요.\n"
            "- 비슷한 물건이 있는지, 예산 안에서 무리가 없는지 확인해 보세요.\n"
            "- 필요한 소비라면 구매해도 괜찮아요. 최종 결정은 본인의 몫이에요."
        )
    if not config.GEMINI_API_KEY:
        raise AIServiceError("API Key가 설정되지 않았어요. (.env 파일 확인)")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": config.GEMINI_API_KEY}
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 2048},
    }
    try:
        resp = requests.post(url, headers=headers, json=body, timeout=40)
    except requests.RequestException as exc:
        raise AIServiceError(f"네트워크 오류: {exc}") from exc

    if resp.status_code != 200:
        raise AIServiceError(f"API 오류 (코드 {resp.status_code}): {resp.text[:200]}")

    try:
        parts = resp.json()["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError, ValueError, TypeError) as exc:
        raise AIServiceError("AI 응답 형식을 해석할 수 없어요.") from exc

    if not text:
        raise AIServiceError("AI가 빈 답변을 보냈어요.")
    return text


# ---------------------------------------------------------------- 기능별 프롬프트
def generate_advice(info: dict, qa: list) -> str:
    """구매 전 점검 답변을 종합한 조언 (AI 1회 사용)"""
    qa_text = "\n".join(f"- Q. {q}\n  A. {a.strip() or '(답변 없음)'}" for q, a in qa)
    prompt = f"""아래는 사용자가 구매를 고민 중인 상황이야.

[구매 정보]
- 상품: {info['product_name']}
- 가격: {info['price']:,}원
- 소비 유형: {info['spend_type']}
- 구매하려는 이유: {info['reason']}
- 현재 감정(선택): {info.get('emotion') or '기록 안 함'}
- 지금 구매 욕구(1~10): {info.get('desire_before')}

[유형별 점검 질문과 사용자의 답변]
{qa_text}

위 내용을 종합해서 아래 형식으로 350자 안팎으로 답해 줘.
1. 상황 한 줄 정리
2. 다시 생각해 볼 점 2~3가지 (답변 내용을 구체적으로 인용)
3. 이런 경우라면 구매해도 괜찮고, 이런 경우라면 조금 더 기다려 보면 좋다는 기준
마지막 줄에는 최종 결정은 본인이 한다는 점을 따뜻하게 덧붙여 줘. 구매를 단정적으로 금지하지는 마."""
    return _call_llm(prompt)


def generate_pattern_analysis(context_text: str) -> str:
    """누적 소비 기록 기반 소비 패턴 해석 및 개선 제안 (AI 1회 사용)"""
    prompt = f"""아래는 한 대학생 사용자의 소비 고민 기록 통계와 최근 기록이야.
통계는 이미 Python으로 계산된 값이니 숫자를 다시 계산하지 말고 해석에 활용해 줘.

{context_text}

다음 형식으로 답해 줘 (전체 500자 안팎).
**소비 습관 해석**: 기록에서 보이는 경향 2~3가지 (예: "스트레스를 받을 때 계획에 없던 소비를 고민하는 경향이 있어요")
**잘하고 있는 점**: 1~2가지 (숙려 후 구매를 포기한 경우 등)
**개선 제안**: 실천 가능한 제안 2~3가지
기록에 근거가 없는 내용은 지어내지 마. 모든 소비를 줄이라고 하지 말고, 후회할 가능성이 있는 소비를 한 번 더 고민하도록 돕는 방향으로 써 줘."""
    return _call_llm(prompt)
