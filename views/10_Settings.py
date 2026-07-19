import streamlit as st
from utils.navigation import render_header


def render():
    # Render Workspace Header Bar matching mockup
    render_header("System Settings")

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
    st.title("System Configurations")
    st.write("Manage model contamination parameters, configure local databases, and update secure API endpoints.")

    # Premium Card Layout for Configuration Sections
    st.markdown('<div class="premium-card">', unsafe_allow_html=True)
    st.subheader("Database & Storage Engine Settings")
    db_url = st.text_input("SQLite Database Connection String", value="sqlite:///./decision_pulse.db", key="db_conn_input")
    pool_size = st.number_input("DB Connection Pool Size", min_value=5, max_value=100, value=20, key="db_pool_input")
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="premium-card">', unsafe_allow_html=True)
    st.subheader("AI Copilot & Model Hyperparameters")
    copilot_model = st.selectbox(
        "Large Language Model Target API",
        ["gpt-4o-mini", "claude-3-5-sonnet", "gemini-1.5-pro", "local-llama-3"],
        key="llm_model_select"
    )
    temp = st.slider("Temperature (Creativity Coefficient)", 0.0, 1.0, 0.2, step=0.1, key="llm_temp_slider")
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="premium-card">', unsafe_allow_html=True)
    st.subheader("Automated Clean Pipes Thresholds")
    outlier_threshold = st.slider("Anomaly Contamination Coefficient", 0.01, 0.25, 0.05, step=0.01, key="anomaly_coef_slider")
    impute_nulls_default = st.selectbox("Default Null Imputation Value", ["median", "mean", "zero"], key="null_impute_select")
    st.markdown('</div>', unsafe_allow_html=True)

    # Save settings trigger
    st.markdown("<div style='margin-top: 16px;'></div>", unsafe_allow_html=True)
    if st.button("Save Configurations Profile", use_container_width=True):
        st.success("Platform settings profile successfully synchronized with cache.")
