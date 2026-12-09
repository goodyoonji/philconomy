"""analysis.py - 소비 패턴 통계 계산(Python)과 Plotly 그래프

단순 통계는 모두 여기서 Python(pandas)으로 계산하고, AI는 이 통계를 '해석'하는 데만 사용합니다.
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

import database as db

BLUE_SEQ = ["#2563EB", "#60A5FA", "#93C5FD", "#1E3A8A", "#9CA3AF", "#BFDBFE"]
DECISION_LABEL = {"buy": "구매", "skip": "구매 안 함"}


def load_df(user_id) -> pd.DataFrame:
    df = pd.DataFrame(db.list_records(user_id))
    if df.empty:
        return df
    df["created_at"] = pd.to_datetime(df["created_at"])
    df["month"] = df["created_at"].dt.strftime("%Y-%m")
    return df


def signature(df: pd.DataFrame) -> str:
    """기록이 바뀌었는지 확인하는 값 (AI 분석 결과 재사용 여부 판단에 사용)"""
    if df.empty:
        return "empty"
    n_decided = int(df["decision"].isin(["buy", "skip"]).sum())
    return f"{len(df)}|{n_decided}|{int(df['id'].sum())}"


def compute_stats(df: pd.DataFrame) -> dict:
    total = len(df)
    decided = df[df["decision"].isin(["buy", "skip"])]
    n_decided = len(decided)

    skip_rate = float((decided["decision"] == "skip").mean() * 100) if n_decided else None

    type_counts = df["spend_type"].value_counts()

    if n_decided:
        ct = pd.crosstab(decided["spend_type"], decided["decision"])
        for col in ("buy", "skip"):
            if col not in ct.columns:
                ct[col] = 0
        ct["total"] = ct["buy"] + ct["skip"]
        ct["buy_rate"] = ct["buy"] / ct["total"] * 100
        ct["skip_rate"] = ct["skip"] / ct["total"] * 100
    else:
        ct = pd.DataFrame(columns=["buy", "skip", "total", "buy_rate", "skip_rate"])

    emotions = df["emotion"].dropna()
    emotions = emotions[emotions != "선택 안 함"]
    emotion_counts = emotions.value_counts()

    both = decided.dropna(subset=["desire_before", "desire_after"])
    desire_change = float((both["desire_after"] - both["desire_before"]).mean()) if len(both) else None

    return {
        "total": total,
        "avg_price": int(df["price"].mean()) if total else 0,
        "n_decided": n_decided,
        "n_waiting": int(df["status"].isin(["checked", "waiting"]).sum()),
        "skip_rate": skip_rate,
        "type_counts": type_counts,
        "type_decisions": ct,
        "emotion_counts": emotion_counts,
        "desire_change": desire_change,
    }


# ---------------------------------------------------------------- 그래프
def _style(fig, height=330):
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family="Pretendard, Noto Sans KR, sans-serif", size=13, color="#374151"),
        legend=dict(orientation="h", y=-0.15),
    )
    return fig


def fig_type_pie(stats):
    counts = stats["type_counts"]
    fig = px.pie(names=counts.index, values=counts.values, hole=0.5,
                 color_discrete_sequence=BLUE_SEQ, title="소비 유형별 비율")
    fig.update_traces(textinfo="percent+label")
    return _style(fig)


def fig_monthly(df):
    monthly = df.groupby("month").size().reset_index(name="count")
    fig = px.bar(monthly, x="month", y="count", text="count", title="월별 소비 고민 횟수",
                 color_discrete_sequence=["#2563EB"])
    fig.update_xaxes(title="월", type="category")
    fig.update_yaxes(title="횟수", dtick=1)
    return _style(fig)


def fig_decision_by_type(stats):
    ct = stats["type_decisions"]
    fig = go.Figure()
    fig.add_bar(x=ct.index, y=ct["buy_rate"], name="구매", marker_color="#2563EB")
    fig.add_bar(x=ct.index, y=ct["skip_rate"], name="구매 안 함", marker_color="#93C5FD")
    fig.update_layout(barmode="stack", title="소비 유형별 구매 결정 비율 (%)")
    fig.update_yaxes(range=[0, 100], title="%")
    return _style(fig)


def fig_emotion(stats):
    counts = stats["emotion_counts"]
    fig = px.bar(x=counts.index, y=counts.values, text=counts.values, title="감정별 소비 고민 빈도",
                 color_discrete_sequence=["#60A5FA"])
    fig.update_xaxes(title="기록한 감정")
    fig.update_yaxes(title="횟수", dtick=1)
    return _style(fig)


# ---------------------------------------------------------------- 텍스트 (AI 없이)
def rule_based_insights(df: pd.DataFrame, stats: dict) -> list:
    """AI 없이 통계만으로 만드는 요약 문장"""
    out = []
    if stats["total"] == 0:
        return out
    top_type = stats["type_counts"].index[0]
    out.append(f"가장 자주 고민한 소비 유형은 **{top_type}** ({int(stats['type_counts'].iloc[0])}회)예요.")
    if len(stats["emotion_counts"]):
        out.append(f"기록한 감정 중에는 **{stats['emotion_counts'].index[0]}**이(가) 가장 많았어요.")
    if stats["skip_rate"] is not None:
        out.append(f"숙려를 거친 뒤 구매를 포기한 비율은 **{stats['skip_rate']:.0f}%** 예요.")
    if stats["desire_change"] is not None:
        direction = "낮아졌어요" if stats["desire_change"] < 0 else "높아졌어요" if stats["desire_change"] > 0 else "그대로였어요"
        out.append(f"숙려 전후 구매 욕구는 평균 **{stats['desire_change']:+.1f}점** ({direction}).")
    ct = stats["type_decisions"]
    if len(ct):
        best = ct["skip_rate"].idxmax()
        if ct.loc[best, "skip_rate"] > 0:
            out.append(f"**{best}** 유형에서 숙려 후 구매를 포기한 비율이 가장 높았어요 ({ct.loc[best, 'skip_rate']:.0f}%).")
    return out


def repeated_items(df: pd.DataFrame) -> pd.DataFrame:
    """같은 상품을 2번 이상 고민한 기록 (프리미엄 전용 화면에서 사용)"""
    grouped = df.groupby("product_name").agg(횟수=("id", "count"), 평균금액=("price", "mean"))
    grouped = grouped[grouped["횟수"] >= 2].sort_values("횟수", ascending=False)
    grouped["평균금액"] = grouped["평균금액"].round().astype(int)
    return grouped.reset_index().rename(columns={"product_name": "상품명"})


def build_ai_context(df: pd.DataFrame, stats: dict) -> str:
    """AI에게 보낼 요약 텍스트 (기록 전체가 아니라 통계 + 최근 15건만 보내 비용 절감)"""
    lines = [
        "[통계 요약]",
        f"- 총 소비 고민 횟수: {stats['total']}회 / 평균 고민 금액: {stats['avg_price']:,}원",
        "- 소비 유형별 횟수: " + ", ".join(f"{k} {v}회" for k, v in stats["type_counts"].items()),
    ]
    if len(stats["emotion_counts"]):
        lines.append("- 감정별 빈도: " + ", ".join(f"{k} {v}회" for k, v in stats["emotion_counts"].items()))
    if stats["skip_rate"] is not None:
        lines.append(f"- 숙려 후 구매 포기 비율: {stats['skip_rate']:.0f}% (결정 {stats['n_decided']}건)")
    if stats["desire_change"] is not None:
        lines.append(f"- 숙려 전후 구매 욕구 평균 변화: {stats['desire_change']:+.1f}점")
    ct = stats["type_decisions"]
    if len(ct):
        lines.append("- 유형별 구매 비율: " + ", ".join(f"{k} {ct.loc[k, 'buy_rate']:.0f}%" for k in ct.index))
    lines.append("")
    lines.append("[최근 기록 (최대 15건)]")
    for _, r in df.head(15).iterrows():
        result = DECISION_LABEL.get(r["decision"], "결정 전")
        emo = r["emotion"] if isinstance(r["emotion"], str) else "없음"
        reason = (r["reason"] or "")[:40]
        lines.append(f"- {r['created_at']:%Y-%m-%d} | {r['spend_type']} | {r['product_name']} | "
                     f"{int(r['price']):,}원 | 감정:{emo} | 결과:{result} | 이유:{reason}")
    return "\n".join(lines)
