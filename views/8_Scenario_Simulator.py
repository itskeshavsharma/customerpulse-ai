import streamlit as st
from utils.navigation import render_header


def render():
    # Render Workspace Header Bar matching mockup
    render_header("Scenario Simulator")

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
    st.title("Scenario Simulator Model")
    st.write("Adjust marketing budgets, discount structures, and growth rates to preview simulated ARR and profit offsets.")

    # Simulation sliders in a premium card
    st.markdown('<div class="premium-card">', unsafe_allow_html=True)
    st.subheader("Simulation Parameter Inputs")

    marketing_pct = st.slider("Scale Marketing Budget (%)", -50, 100, 0, step=5, help="Simulates changes in customer acquisition volume.")
    discount_pct = st.slider("Average Product Discount (%)", 0, 50, 10, step=2, help="Simulates changes in average transactional value.")
    growth_rate = st.slider("Target Industry Growth Rate (%)", -10, 30, 4, step=1, help="Simulates macroeconomic trend lines.")

    st.markdown('</div>', unsafe_allow_html=True)

    # Math Simulation Calculations
    base_arr = 124500.00
    base_profit = 34860.00

    # Budget impact assumptions
    acquisition_factor = (marketing_pct / 100.0) * 0.45
    discount_factor = - (discount_pct / 100.0) * 0.75
    macro_factor = (growth_rate / 100.0) * 1.25

    simulated_arr = base_arr * (1.0 + acquisition_factor + discount_factor + macro_factor)
    simulated_profit = simulated_arr * 0.28

    # Display Side-by-Side Simulation Outputs
    col_arr, col_profit = st.columns(2)

    with col_arr:
        arr_delta = ((simulated_arr - base_arr) / base_arr) * 100
        st.markdown(
            f'<div class="premium-card" style="border-left: 4px solid #111111;">'
            f'<div style="font-size: 12px; color: #6B7280; text-transform: uppercase;">Simulated Annual Recurring Revenue (ARR)</div>'
            f'<div style="font-size: 32px; font-weight: 700; color: #111111; margin-top: 8px;">${simulated_arr:,.2f}</div>'
            f'<div style="font-size: 13px; font-weight: 600; color: {"#10B981" if arr_delta >= 0 else "#EF4444"}; margin-top: 4px;">{"+" if arr_delta >= 0 else ""}{arr_delta:.2f}% Change</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    with col_profit:
        profit_delta = ((simulated_profit - base_profit) / base_profit) * 100
        st.markdown(
            f'<div class="premium-card" style="border-left: 4px solid #6B7280;">'
            f'<div style="font-size: 12px; color: #6B7280; text-transform: uppercase;">Simulated Net Profit</div>'
            f'<div style="font-size: 32px; font-weight: 700; color: #111111; margin-top: 8px;">${simulated_profit:,.2f}</div>'
            f'<div style="font-size: 13px; font-weight: 600; color: {"#10B981" if profit_delta >= 0 else "#EF4444"}; margin-top: 4px;">{"+" if profit_delta >= 0 else ""}{profit_delta:.2f}% Change</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    # Scenario summary insight block
    st.subheader("Simulated Business Impacts")
    if arr_delta >= 0 and profit_delta >= 0:
        st.success("Targeted scenarios project positive revenue gains and structural margin health.")
    elif arr_delta >= 0 and profit_delta < 0:
        st.warning("Discount parameters are driving higher volumes, but thinning operational margins.")
    else:
        st.error("Simulated configurations yield an ARR contraction. Review parameters to balance growth targets.")
