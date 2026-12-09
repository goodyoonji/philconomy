"""app.py - 필코노미(Philconomy) Streamlit 앱

실행: streamlit run app.py
"""
import html
import json

import pandas as pd
import streamlit as st

import ai_service
import analysis
import config
import database as db
import diagnosis
import subscription
import waiting

st.set_page_config(page_title="필코노미", page_icon="💙", layout="wide")


@st.cache_resource
def _init_db():
    db.init_db()
    return True


_init_db()

# ---------------------------------------------------------------- 스타일
st.markdown(
    """
<style>
.stApp {background:#F8FAFC;}
section[data-testid="stSidebar"] {background:#FFFFFF;border-right:1px solid #E5E7EB;}
.block-container {padding-top:2rem;max-width:1150px;}
.hero {background:linear-gradient(135deg,#2563EB 0%,#60A5FA 100%);color:#fff;padding:28px 32px;border-radius:20px;margin-bottom:18px;}
.hero h1 {color:#fff;margin:0 0 6px 0;font-size:2rem;}
.hero p {margin:0;opacity:.95;}
.card {background:#fff;border:1px solid #E5E7EB;border-radius:16px;padding:16px 20px;box-shadow:0 1px 3px rgba(15,23,42,.05);}
.stat-label {color:#6B7280;font-size:.85rem;}
.stat-value {color:#111827;font-size:1.6rem;font-weight:700;}
.stat-sub {color:#9CA3AF;font-size:.78rem;}
.badge {display:inline-block;padding:3px 10px;border-radius:999px;font-size:.8rem;font-weight:600;}
.badge-free {background:#E5E7EB;color:#374151;}
.badge-premium {background:#DBEAFE;color:#1D4ED8;}
.notice {background:#EFF6FF;border-left:4px solid #2563EB;padding:10px 14px;border-radius:8px;color:#1E3A8A;font-size:.88rem;}
</style>
""",
    unsafe_allow_html=True,
)

PAGES = ["🏠 홈", "🧾 구매 전 점검", "⏳ 구매 숙려", "📊 소비 패턴 분석", "🗂️ 소비 기록", "💎 프리미엄 구독"]
P_HOME, P_CHECK, P_WAIT, P_ANALYSIS, P_RECORDS, P_PREMIUM = PAGES

AI_NOTICE = ("🤖 AI 답변은 소비 결정을 돕는 **참고 정보**이며, 최종 구매 결정은 **사용자가 직접** 내려요. "
             "이 서비스는 생성형 AI를 활용하며, AI가 만든 결과에는 표시가 붙어요.")
CUSTOM_LABEL = "직접 입력"
DECISION_LABEL = {"buy": "구매함", "skip": "구매 안 함"}
STATUS_LABEL = {"checked": "숙려 전", "waiting": "숙려 중", "decided": "결정 완료"}


# ---------------------------------------------------------------- 도우미
def won(value) -> str:
    return f"{int(value):,}원"


def stat_card(label, value, sub=""):
    st.markdown(
        f'<div class="card"><div class="stat-label">{html.escape(str(label))}</div>'
        f'<div class="stat-value">{html.escape(str(value))}</div>'
        f'<div class="stat-sub">{html.escape(str(sub))}</div></div>',
        unsafe_allow_html=True,
    )


def goto(page):
    st.session_state["page"] = page


def plan_badge(status) -> str:
    if status["is_premium"]:
        return '<span class="badge badge-premium">💎 프리미엄</span>'
    return '<span class="badge badge-free">무료</span>'


def show_ai_result_label(source):
    if source == "ai":
        st.caption("🤖 AI가 생성한 구매 점검 결과예요 · 참고용")
    elif source == "sample":
        st.caption("시연용 샘플 데이터")
    else:
        st.caption("📝 기본 점검 결과 (AI를 사용하지 않은 규칙 기반 점검)")


def wait_selector(key, default_minutes):
    """숙려 시간 선택 (추천값이 기본 선택, 직접 입력 가능). 선택한 시간(분)을 반환."""
    labels = list(waiting.WAIT_OPTIONS.keys()) + [CUSTOM_LABEL]
    default_label = next((l for l, m in waiting.WAIT_OPTIONS.items() if m == default_minutes), labels[3])
    choice = st.radio("숙려 시간", labels, index=labels.index(default_label),
                      horizontal=True, key=f"{key}_choice")
    if choice == CUSTOM_LABEL:
        hours = st.number_input("직접 입력 (시간)", min_value=1, max_value=336, value=12,
                                step=1, key=f"{key}_hours")
        return int(hours) * 60
    return waiting.WAIT_OPTIONS[choice]


# ---------------------------------------------------------------- 사이드바

def render_sidebar() -> int:
    st.sidebar.markdown("## 💙 필코노미")
    st.sidebar.caption("구매 전 한 번 더, 합리적인 소비 결정")

    if "participant_code" not in st.session_state:
        with st.sidebar.form("participant_login"):
            code = st.text_input("개인 참여 코드", placeholder="참여 코드를 입력하세요")
            submitted = st.form_submit_button("입장")

        if submitted:
            code = code.strip().upper()
            if len(code) < 4:
                st.sidebar.warning("참여 코드를 4자 이상 입력해 주세요.")
            else:
                st.session_state["participant_code"] = code
                st.rerun()

        st.info("개인 참여 코드를 입력하면 서비스를 이용할 수 있어요.")
        st.stop()

    user_id = db.get_or_create_user(
        "participant_" + st.session_state["participant_code"]
    )

    st.sidebar.success("개인 사용자로 접속 중")
    if st.sidebar.button("다른 참여 코드로 전환"):
        del st.session_state["participant_code"]
        st.rerun()

    if "page" not in st.session_state:
        st.session_state["page"] = P_HOME

    st.sidebar.radio("메뉴", PAGES, key="page")

    status = subscription.get_status(user_id)
    st.sidebar.markdown("---")
    st.sidebar.markdown(plan_badge(status), unsafe_allow_html=True)

    if status["is_premium"]:
        st.sidebar.caption("AI 질문·답변 무제한")
    else:
        st.sidebar.progress(
            status["remaining"] / status["limit"]
            if status["limit"] else 0.0
        )
        st.sidebar.caption(
            f"AI 남은 횟수 {status['remaining']} / {status['limit']}"
        )

        if status["remaining"] == 0 and status["next_reset_at"]:
            st.sidebar.caption(
                f"다음 사용 가능: {status['next_reset_at']:%m/%d %H:%M}"
            )

    return user_id



# ---------------------------------------------------------------- 1. 홈
def page_home(user_id):
    status = subscription.get_status(user_id)
    st.markdown(
        '<div class="hero"><h1>필코노미 Philconomy</h1>'
        "<p>구매 전 점검 → 숙려 → 최종 결정 → 기록 누적 → 소비 패턴 분석.<br>"
        "모든 소비를 막는 게 아니라, 후회할 소비를 한 번 더 고민하도록 돕는 서비스예요.</p></div>",
        unsafe_allow_html=True,
    )

    df = analysis.load_df(user_id)
    stats = analysis.compute_stats(df) if not df.empty else None

    st.subheader("내 소비 현황")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        stat_card("총 소비 고민", f"{stats['total']}회" if stats else "0회")
    with c2:
        stat_card("평균 고민 금액", won(stats["avg_price"]) if stats else "-")
    with c3:
        stat_card("숙려 중인 상품", f"{stats['n_waiting']}개" if stats else "0개")
    with c4:
        rate = stats["skip_rate"] if stats else None
        stat_card("숙려 후 포기 비율", f"{rate:.0f}%" if rate is not None else "-", "구매하지 않기를 선택한 비율")

    st.write("")
    c1, c2 = st.columns([1, 1])
    with c1:
        st.markdown('<div class="card"><b>구독 상태</b></div>', unsafe_allow_html=True)
        st.markdown(plan_badge(status), unsafe_allow_html=True)
        if status["is_premium"]:
            st.write("AI 질문·답변을 **횟수 제한 없이** 이용할 수 있어요.")
        else:
            st.write(f"AI 사용 {status['used']}회 / 남은 횟수 **{status['remaining']}회** (총 {status['limit']}회)")
            if status["remaining"] == 0 and status["next_reset_at"]:
                st.warning(f"다음 AI 사용 가능 시각: {status['next_reset_at']:%Y-%m-%d %H:%M}")
        st.button("구독 상태 보기", on_click=goto, args=(P_PREMIUM,), key="home_to_premium")
    with c2:
        st.markdown('<div class="card"><b>AI 사용 안내</b></div>', unsafe_allow_html=True)
        st.write("")
        st.markdown(f'<div class="notice">{AI_NOTICE}</div>', unsafe_allow_html=True)

    st.subheader("주요 기능")
    f1, f2, f3 = st.columns(3)
    with f1:
        st.markdown('<div class="card"><b>🧾 소비 유형별 구매 전 점검</b><br>'
                    "구매 상황에 맞는 질문에 답하고 AI 조언을 받아 보세요.</div>", unsafe_allow_html=True)
        st.button("구매 전 점검 시작", on_click=goto, args=(P_CHECK,), key="home_check")
    with f2:
        st.markdown('<div class="card"><b>⏳ 구매 숙려기간</b><br>'
                    "금액과 유형에 맞는 숙려 시간을 두고, 마지막에 직접 결정해요.</div>", unsafe_allow_html=True)
        st.button("숙려 중인 상품 보기", on_click=goto, args=(P_WAIT,), key="home_wait")
    with f3:
        st.markdown('<div class="card"><b>📊 소비 패턴 분석</b><br>'
                    "기록이 쌓이면 나의 소비 습관과 개선 방향을 알려드려요.</div>", unsafe_allow_html=True)
        st.button("소비 패턴 보기", on_click=goto, args=(P_ANALYSIS,), key="home_analysis")


# ---------------------------------------------------------------- 2. 구매 전 점검
def _reset_check_form():
    for key in list(st.session_state.keys()):
        if key.startswith(("chk_", "ans_")):
            del st.session_state[key]
    st.session_state.pop("current_record", None)
    st.session_state.pop("check_notice", None)


def page_check(user_id):
    st.header("🧾 구매 전 점검")
    st.markdown(f'<div class="notice">{AI_NOTICE}</div>', unsafe_allow_html=True)
    st.write("")

    spend_type = st.radio("① 어떤 상황에서 사고 싶으신가요?", diagnosis.SPEND_TYPES,
                          captions=diagnosis.TYPE_DESCRIPTIONS, key="chk_type")

    st.markdown("**② 구매 정보를 입력해 주세요**")
    c1, c2 = st.columns(2)
    product_name = c1.text_input("상품명", key="chk_name", placeholder="예: 무선 이어폰")
    price = c2.number_input("가격 (원)", min_value=0, value=0, step=1000, key="chk_price")
    reason = st.text_area("구매하려는 이유", key="chk_reason", height=80,
                          placeholder="왜 사고 싶은지 편하게 적어 주세요.")
    c3, c4 = st.columns(2)
    emotion = c3.selectbox("현재 감정 상태 (선택 사항)", diagnosis.EMOTIONS, key="chk_emotion")
    desire_before = c4.slider("지금 이 물건을 사고 싶은 정도 (1~10)", 1, 10, 7, key="chk_desire")

    st.markdown(f"**③ '{spend_type}' 유형 맞춤 질문**")
    type_idx = diagnosis.SPEND_TYPES.index(spend_type)
    qa = []
    for i, question in enumerate(diagnosis.get_questions(spend_type)):
        answer = st.text_area(question, key=f"ans_{type_idx}_{i}", height=70)
        qa.append((question, answer))

    if st.button("④ 구매 전 점검 받기", type="primary"):
        if not product_name.strip() or price <= 0 or not reason.strip():
            st.warning("상품명, 가격(1원 이상), 구매 이유를 모두 입력해 주세요.")
        else:
            info = {"product_name": product_name.strip(), "price": int(price), "spend_type": spend_type,
                    "reason": reason.strip(), "emotion": None if emotion == diagnosis.EMOTION_NONE else emotion,
                    "desire_before": desire_before}
            with st.spinner("구매 전 점검 중이에요..."):
                result = subscription.run_ai(user_id, ai_service.generate_advice, info, qa)
            if result["status"] == "ok":
                advice, source = result["result"], "ai"
            else:
                advice = diagnosis.basic_advice(spend_type, info["product_name"], info["price"], qa)
                source = "basic"
            answers = [{"question": q, "answer": a.strip()} for q, a in qa]
            record_id = db.create_record(user_id, info["product_name"], info["price"], spend_type,
                                         info["reason"], info["emotion"], answers, advice, source, desire_before)
            st.session_state["current_record"] = record_id
            st.session_state["check_notice"] = (result["status"], result["message"])
            st.rerun()

    # ---- 점검 결과 + 숙려 시작
    record_id = st.session_state.get("current_record")
    record = db.get_record(record_id) if record_id else None
    if not record or record["user_id"] != user_id:
        return

    st.markdown("---")
    st.subheader("점검 결과")
    notice = st.session_state.get("check_notice")
    if notice and notice[0] == "blocked":
        st.error(notice[1])
        st.button("💎 프리미엄 구독 안내 보기", on_click=goto, args=(P_PREMIUM,), key="blocked_to_premium")
        st.info("AI 조언은 사용할 수 없지만, 기본 점검과 숙려 기능은 그대로 이용할 수 있어요.")
    elif notice and notice[0] in ("error", "no_key"):
        st.warning(notice[1] + " 대신 기본 점검 결과를 보여드려요.")
    with st.container(border=True):
        show_ai_result_label(record["advice_source"])
        st.markdown(record["ai_advice"])

    if record["status"] == "checked":
        st.subheader("⏳ 구매 숙려 시작하기")
        rec_minutes, why = diagnosis.recommend_wait_minutes(record["price"], record["spend_type"])
        st.caption(f"추천: **{waiting.format_minutes(rec_minutes)}** · {why} 직접 바꿔도 좋아요.")
        minutes = wait_selector(f"start_{record['id']}", rec_minutes)
        if st.button("이 시간으로 숙려 시작", type="primary", key=f"start_btn_{record['id']}"):
            waiting.start_wait(record["id"], minutes)
            st.rerun()
    elif record["status"] == "waiting":
        st.success(f"숙려가 시작되었어요! 종료 시각: {record['wait_end']}")
        c1, c2 = st.columns(2)
        c1.button("⏳ 숙려 중인 상품 보기", on_click=goto, args=(P_WAIT,), key="chk_to_wait")
        c2.button("➕ 새로운 점검 시작", on_click=_reset_check_form, key="chk_new")
    else:
        st.button("➕ 새로운 점검 시작", on_click=_reset_check_form, key="chk_new2")


# ---------------------------------------------------------------- 3. 구매 숙려
@st.fragment(run_every=5)
def wait_item(record_id):
    """숙려 항목 카드 (5초마다 자동 갱신되어 남은 시간이 줄어들어요)"""
    rec = db.get_record(record_id)
    if rec is None or rec["status"] == "decided":
        return

    with st.container(border=True):
        st.markdown(f"**{rec['product_name']}** · {won(rec['price'])} · {rec['spend_type']}")
        with st.expander("점검 결과 다시 보기"):
            show_ai_result_label(rec["advice_source"])
            st.markdown(rec["ai_advice"])

        # (1) 점검만 하고 아직 숙려를 시작하지 않은 경우
        if rec["status"] == "checked":
            rec_minutes, why = diagnosis.recommend_wait_minutes(rec["price"], rec["spend_type"])
            st.caption(f"추천 숙려 시간: **{waiting.format_minutes(rec_minutes)}** · {why}")
            minutes = wait_selector(f"w_start_{rec['id']}", rec_minutes)
            if st.button("숙려 시작", type="primary", key=f"w_start_btn_{rec['id']}"):
                waiting.start_wait(rec["id"], minutes)
                st.rerun()
            return

        # (2) 숙려 중
        remain = waiting.remaining(rec)
        if remain.total_seconds() > 0:
            st.progress(waiting.progress_ratio(rec))
            m1, m2 = st.columns(2)
            m1.metric("남은 숙려 시간", waiting.format_remaining(remain))
            m2.metric("숙려 종료 시각", f"{rec['wait_end'][5:16]}")
            st.caption(f"설정한 숙려 시간: {waiting.format_minutes(rec['wait_minutes'])}"
                       f" · 기다리는 동안 구매 욕구가 어떻게 변하는지 지켜보세요.")
            return

        # (3) 숙려 종료 → 최종 결정
        st.success("숙려 시간이 끝났어요! 이제 최종 결정을 내려 보세요. 결정은 AI가 아니라 직접 하는 거예요.")
        st.caption(f"점검 당시 구매 욕구: {rec['desire_before']}/10")
        desire_after = st.slider("지금 이 물건을 사고 싶은 정도 (1~10)", 1, 10,
                                 int(rec["desire_before"] or 5), key=f"after_{rec['id']}")
        b1, b2, b3 = st.columns(3)
        if b1.button("🛒 구매하기", key=f"buy_{rec['id']}", use_container_width=True):
            waiting.decide(rec["id"], "buy", desire_after)
            st.rerun()
        if b2.button("🙅 구매하지 않기", key=f"skip_{rec['id']}", use_container_width=True):
            waiting.decide(rec["id"], "skip", desire_after)
            st.rerun()
        with b3:
            more_label = st.selectbox("더 고민할 시간", list(waiting.WAIT_OPTIONS.keys()), index=2,
                                      key=f"more_sel_{rec['id']}", label_visibility="collapsed")
            if st.button("🤔 조금 더 고민하기", key=f"more_{rec['id']}", use_container_width=True):
                waiting.extend(rec["id"], waiting.WAIT_OPTIONS[more_label])
                st.rerun()


def page_wait(user_id):
    st.header("⏳ 구매 숙려")
    st.caption("숙려 시간은 저장되어 있어서 새로고침하거나 다시 접속해도 초기화되지 않아요.")
    items = waiting.list_pending(user_id)
    if not items:
        st.info("지금 숙려 중인 상품이 없어요. 구매 전 점검에서 숙려를 시작해 보세요.")
        st.button("🧾 구매 전 점검하러 가기", on_click=goto, args=(P_CHECK,), key="wait_empty_to_check")
        return
    for item in items:
        wait_item(item["id"])


# ---------------------------------------------------------------- 4. 소비 패턴 분석
def page_analysis(user_id):
    st.header("📊 소비 패턴 분석")
    df = analysis.load_df(user_id)
    if df.empty:
        st.info("아직 소비 기록이 없어요. 구매 전 점검을 시작하면 기록이 쌓여요.")
        c1, c2 = st.columns(2)
        c1.button("🧾 구매 전 점검하러 가기", on_click=goto, args=(P_CHECK,), key="an_to_check")
        if c2.button("시연용 샘플 데이터 넣기", key="an_sample"):
            db.insert_sample_data(user_id)
            st.rerun()
        return

    stats = analysis.compute_stats(df)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        stat_card("총 소비 고민 횟수", f"{stats['total']}회")
    with c2:
        stat_card("평균 고민 금액", won(stats["avg_price"]))
    with c3:
        rate = stats["skip_rate"]
        stat_card("숙려 후 구매 포기 비율", f"{rate:.0f}%" if rate is not None else "-",
                  f"결정 완료 {stats['n_decided']}건 기준")
    with c4:
        change = stats["desire_change"]
        stat_card("숙려 전후 구매 욕구 변화", f"{change:+.1f}점" if change is not None else "-", "1~10점 평균 변화")

    st.write("")
    g1, g2 = st.columns(2)
    g1.plotly_chart(analysis.fig_type_pie(stats), use_container_width=True)
    g2.plotly_chart(analysis.fig_monthly(df), use_container_width=True)
    g3, g4 = st.columns(2)
    if len(stats["type_decisions"]):
        g3.plotly_chart(analysis.fig_decision_by_type(stats), use_container_width=True)
    else:
        g3.info("최종 결정을 내린 기록이 생기면 유형별 구매 결정 비율이 표시돼요.")
    if len(stats["emotion_counts"]):
        g4.plotly_chart(analysis.fig_emotion(stats), use_container_width=True)
    else:
        g4.info("감정을 기록하면 감정별 소비 빈도가 표시돼요.")

    st.subheader("📌 통계로 보는 나의 소비")
    for line in analysis.rule_based_insights(df, stats):
        st.markdown(f"- {line}")

    # ---- AI 소비 패턴 분석
    st.subheader("🤖 AI 소비 패턴 분석")
    st.markdown(f'<div class="notice">{AI_NOTICE}</div>', unsafe_allow_html=True)
    st.write("")
    min_records = config.MIN_RECORDS_FOR_AI_ANALYSIS
    if stats["total"] < min_records:
        st.info(f"AI 분석을 하려면 소비 기록이 더 필요해요. (현재 {stats['total']}건 / 필요 {min_records}건) "
                "기록이 부족한 상태에서는 억지로 분석 결과를 만들지 않아요.")
        if st.button("시연용 샘플 데이터 넣기", key="an_sample2"):
            db.insert_sample_data(user_id)
            st.rerun()
    else:
        sig = analysis.signature(df)
        cached = db.get_cached_analysis(user_id)
        has_fresh_cache = bool(cached and cached["signature"] == sig)
        if has_fresh_cache:
            with st.container(border=True):
                st.caption(f"🤖 AI가 생성한 분석이에요 · 참고용 · {cached['created_at'][:16]}")
                st.markdown(cached["content"])
            st.caption("기록이 바뀌지 않아 저장된 분석을 보여드렸어요. (AI 사용량이 차감되지 않아요)")
        label = "다시 분석하기 (AI 1회 사용)" if has_fresh_cache else "AI 소비 패턴 분석 실행 (AI 1회 사용)"
        if st.button(label, type="primary", key="run_ai_analysis"):
            context = analysis.build_ai_context(df, stats)
            with st.spinner("AI가 소비 패턴을 분석하고 있어요..."):
                result = subscription.run_ai(user_id, ai_service.generate_pattern_analysis, context)
            if result["status"] == "ok":
                db.save_cached_analysis(user_id, sig, result["result"])
                st.rerun()
            elif result["status"] == "blocked":
                st.error(result["message"])
                st.button("💎 프리미엄 구독 안내 보기", on_click=goto, args=(P_PREMIUM,), key="an_to_premium")
            else:
                st.warning(result["message"])

    # ---- 프리미엄 전용 영역
    st.subheader("💎 반복적인 충동 소비 분석")
    if subscription.get_status(user_id)["is_premium"]:
        rep = analysis.repeated_items(df)
        if rep.empty:
            st.write("같은 상품을 반복해서 고민한 기록은 아직 없어요.")
        else:
            st.write("같은 상품을 여러 번 고민했어요. 정말 필요한지 한 번 더 점검해 보세요.")
            st.dataframe(rep, use_container_width=True, hide_index=True)
    else:
        st.info("프리미엄에서는 반복적으로 고민한 상품 분석을 볼 수 있어요.")
        st.button("프리미엄 기능 보기", on_click=goto, args=(P_PREMIUM,), key="an_premium_teaser")


# ---------------------------------------------------------------- 5. 소비 기록
def page_records(user_id):
    st.header("🗂️ 소비 기록")
    rows = db.list_records(user_id)
    if not rows:
        st.info("아직 소비 기록이 없어요.")
        if st.button("시연용 샘플 데이터 넣기", key="rec_sample"):
            db.insert_sample_data(user_id)
            st.rerun()
        return

    table = pd.DataFrame([{
        "날짜": r["created_at"][:16],
        "상품명": r["product_name"],
        "소비 유형": r["spend_type"],
        "가격": won(r["price"]),
        "감정": r["emotion"] or "-",
        "숙려": waiting.format_minutes(r["wait_minutes"]) if r["wait_minutes"] else "-",
        "최종 상태": DECISION_LABEL.get(r["decision"]) or STATUS_LABEL.get(r["status"], r["status"]),
    } for r in rows])
    st.dataframe(table, use_container_width=True, hide_index=True)

    labels = {r["id"]: f"{r['created_at'][:10]} | {r['product_name']} | {won(r['price'])}" for r in rows}
    selected = st.selectbox("상세 보기 / 삭제할 기록 선택", list(labels.keys()), format_func=labels.get)
    rec = db.get_record(selected)
    with st.expander("선택한 기록 상세 보기", expanded=False):
        st.write(f"**구매 이유**: {rec['reason'] or '-'}")
        st.write(f"**구매 욕구**: 점검 시 {rec['desire_before'] or '-'}/10 → 숙려 후 {rec['desire_after'] or '-'}/10")
        answers = json.loads(rec["answers"]) if rec["answers"] else []
        for a in answers:
            st.write(f"- {a['question']} → {a['answer'] or '(답변 없음)'}")
        show_ai_result_label(rec["advice_source"])
        st.markdown(rec["ai_advice"] or "")

    confirm = st.checkbox("정말 삭제할까요? 삭제한 기록은 통계와 소비 패턴 분석에서도 제외돼요.")
    if st.button("선택한 기록 삭제", disabled=not confirm, key="delete_record"):
        db.delete_record(selected, user_id)
        if st.session_state.get("current_record") == selected:
            st.session_state.pop("current_record", None)
        st.rerun()


# ---------------------------------------------------------------- 6. 프리미엄 구독
def page_premium(user_id):
    st.header("💎 프리미엄 구독")
    status = subscription.get_status(user_id)

    with st.container(border=True):
        st.markdown(f"**현재 구독 상태** {plan_badge(status)}", unsafe_allow_html=True)
        if status["is_premium"]:
            st.write("프리미엄 사용 중 · AI 질문·답변을 횟수 제한 없이 이용할 수 있어요.")
        else:
            st.write(f"무료 사용 중 · AI 사용 {status['used']}회 / 남은 횟수 **{status['remaining']}회**"
                     f" (총 {status['limit']}회, 마지막 사용 후 {config.AI_RESET_HOURS}시간이 지나면 초기화)")
            if status["remaining"] == 0:
                st.warning(subscription.limit_message(status))

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown("### 무료")
            st.markdown("- 기본 구매 전 점검\n- 제한된 AI 질문 및 답변\n- 일정 시간 이후 AI 사용량 초기화\n- 기본 소비 기록 및 통계")
    with c2:
        with st.container(border=True):
            st.markdown("### 💎 프리미엄")
            st.markdown("- **AI 질문 및 답변 무제한 이용**\n- 장기 소비 분석 리포트 *(향후 제공 예정)*\n"
                        "- 개인별 맞춤형 소비 개선 제안\n- 반복적인 충동 소비 유형 분석\n"
                        "- 소비 목표 설정 및 달성률 관리 *(향후 제공 예정)*")

    st.write("")
    b1, b2 = st.columns(2)
    if status["is_premium"]:
        if b1.button("무료 플랜으로 전환 (테스트)", key="to_free"):
            subscription.payment.cancel(user_id)
            st.rerun()
    else:
        if b1.button("💎 프리미엄 체험 시작 (테스트 결제 없음)", type="primary", key="to_premium_btn"):
            subscription.payment.subscribe(user_id)
            st.rerun()
    st.caption("MVP에서는 실제 결제 없이 구독 상태만 전환해요. 실제 결제는 subscription.py 의 PaymentProvider 에 연동할 수 있어요.")

    with st.expander("🛠 개발자용 테스트 도구 (시연/검증용)"):
        st.write(f"AI 모드: **{'데모(Mock)' if config.AI_MOCK_MODE else ('API 연결' if config.GEMINI_API_KEY else 'API Key 없음')}**"
                 f" · 무료 한도 {config.FREE_AI_LIMIT}회 · 초기화 {config.AI_RESET_HOURS}시간")
        t1, t2, t3 = st.columns(3)
        if t1.button("AI 사용량 즉시 초기화", key="dbg_reset"):
            subscription.debug_reset_usage(user_id)
            st.rerun()
        if t2.button(f"마지막 사용 시각을 {config.AI_RESET_HOURS}시간 앞으로 당기기", key="dbg_shift"):
            if not subscription.debug_shift_last_used(user_id, config.AI_RESET_HOURS):
                st.warning("아직 AI 사용 기록이 없어요.")
            else:
                st.rerun()
        if t3.button("시연용 샘플 데이터 추가", key="dbg_sample"):
            n = db.insert_sample_data(user_id)
            st.success(f"샘플 기록 {n}건을 추가했어요.")


# ---------------------------------------------------------------- 실행
def main():
    user_id = render_sidebar()
    page = st.session_state["page"]
    if page == P_HOME:
        page_home(user_id)
    elif page == P_CHECK:
        page_check(user_id)
    elif page == P_WAIT:
        page_wait(user_id)
    elif page == P_ANALYSIS:
        page_analysis(user_id)
    elif page == P_RECORDS:
        page_records(user_id)
    else:
        page_premium(user_id)


main()
