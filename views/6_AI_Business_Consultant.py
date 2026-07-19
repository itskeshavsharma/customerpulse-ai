import streamlit as st
from utils.navigation import render_header
from services.analytics_service import generate_synthetic_analytics_data
from utils.logger import logger


def render():
    # Render Workspace Header Bar matching mockup
    render_header("AI Business Consultant")

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
    st.title("AI Business Consultant")
    st.write("Interact with the decision-support chatbot to query business metrics, diagnostic indicators, and simulation impacts.")

    # Predefined prompt suggestions as premium visual selectors
    st.subheader("Suggested Queries")
    col_p1, col_p2, col_p3 = st.columns(3)

    with col_p1:
        st.markdown('<div class="secondary-btn-mock">', unsafe_allow_html=True)
        if st.button("Summarize corporate revenue metrics", key="prompt_btn_1", use_container_width=True):
            st.session_state["consultant_input"] = "Provide a summary of corporate revenue trends and sales performance."
        st.markdown('</div>', unsafe_allow_html=True)

    with col_p2:
        st.markdown('<div class="secondary-btn-mock">', unsafe_allow_html=True)
        if st.button("Audit client retention levels", key="prompt_btn_2", use_container_width=True):
            st.session_state["consultant_input"] = "Explain our customer retention rates and identify core segments at risk."
        st.markdown('</div>', unsafe_allow_html=True)

    with col_p3:
        st.markdown('<div class="secondary-btn-mock">', unsafe_allow_html=True)
        if st.button("Recommend action on high-churn segments", key="prompt_btn_3", use_container_width=True):
            st.session_state["consultant_input"] = "What are the recommended actions to optimize retention for champions vs. at-risk clients?"
        st.markdown('</div>', unsafe_allow_html=True)

    # Chat conversation log state
    if "consultant_chat_history" not in st.session_state:
        st.session_state["consultant_chat_history"] = []

    # Text area input
    user_query = st.text_input(
        "Query the Consultant",
        value=st.session_state.get("consultant_input", ""),
        placeholder="Ask a question about sales, churn risk, or simulation impacts...",
        key="consultant_query_text"
    )

    if st.button("Send Query", key="send_consultant_query"):
        if user_query:
            # Save query to history
            st.session_state["consultant_chat_history"].append({"role": "user", "text": user_query})

            # Simple rule-based mock answers based on backend metrics logic
            df = generate_synthetic_analytics_data()
            revenue_val = df["Revenue"].sum() if "Revenue" in df.columns else 124500
            customers_val = df["Customer_ID"].nunique() if "Customer_ID" in df.columns else 1420

            reply = ""
            q = user_query.lower()
            if "revenue" in q or "sales" in q:
                reply = f"Total revenue in dataset is currently ${revenue_val:,.2f}. Performance trends show positive growth lines, led by the Cloud computing segment."
            elif "retention" in q or "churn" in q or "risk" in q:
                reply = "Customer retention rate is currently 92.4%. Churn is concentrated in the Hibernating segment. We recommend loyalty promotions for these accounts."
            else:
                reply = f"The dataset features {customers_val} unique clients across regional centers. I can assist in modeling campaign scenarios to optimize ARR."

            st.session_state["consultant_chat_history"].append({"role": "assistant", "text": reply})
            st.session_state["consultant_input"] = ""  # Clear value
            st.rerun()

    # Render Chat Log styled with minimal light enterprise cards
    if st.session_state["consultant_chat_history"]:
        st.subheader("Conversation Thread")
        for chat in st.session_state["consultant_chat_history"]:
            role_label = "User" if chat["role"] == "user" else "Assistant"
            border_color = "#E5E7EB" if chat["role"] == "user" else "#111111"
            bg_color = "#FFFFFF" if chat["role"] == "user" else "#F9FAFB"
            st.markdown(
                f'<div class="premium-card" style="border-left: 4px solid {border_color}; background-color: {bg_color}; padding: 18px 24px; margin-bottom: 12px;">'
                f'<div style="font-size: 11px; color:#6B7280; font-weight:700; text-transform:uppercase; letter-spacing:0.05em; margin-bottom: 6px;">{role_label}</div>'
                f'<div style="font-size: 13px; color:#111111; line-height: 1.5; font-weight:500;">{chat["text"]}</div>'
                f'</div>',
                unsafe_allow_html=True
            )

        if st.button("Clear Conversation History", key="clear_consultant_history"):
            st.session_state["consultant_chat_history"] = []
            st.rerun()
