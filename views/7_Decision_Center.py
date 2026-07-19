import streamlit as st
from utils.navigation import render_header
from database.connection import SessionLocal
from models.decision import Decision
from utils.logger import logger


def render():
    # Render Workspace Header Bar matching mockup
    render_header("Decision Center")

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
    st.title("Decision Center Workspace")
    st.write("Audit AI prescriptive suggestions, log implementation targets, and review decision histories.")

    # Define static mock recommendations representing SaaS intelligence cards
    recs = [
        {
            "id": 1,
            "title": "Optimize VIP Loyalty Retention Campaign",
            "priority": "high",
            "problem": "High churn risk (82.4%) flagged inside the 'At Risk' customer cohort.",
            "reason": "Zero transactions logged across segment accounts in the last 45 days.",
            "impact": "Projected ARR contraction of $24,500 if client accounts lapse.",
            "action": "Launch targeted loyalty campaign offering 15% discount triggers.",
        },
        {
            "id": 2,
            "title": "Adjust Regional Software Pricing Tier",
            "priority": "medium",
            "problem": "Decreasing sales volumes detected across North American category segments.",
            "reason": "Average customer acquisition costs exceeded price sensitivity limits.",
            "impact": "8% drop in quarterly Software product vertical sales volumes.",
            "action": "Scale down prices by 5% and bundle cloud computing resources.",
        },
        {
            "id": 3,
            "title": "Scale Cloud Compute Storage Capacity",
            "priority": "low",
            "problem": "Fabric Pro nodes transaction capacity approaching warning boundaries.",
            "reason": "Increased computational requests logged during peak European hours.",
            "impact": "API query latency risks exceeding SLA agreements.",
            "action": "Provision additional server clusters in EU-West datacenter nodes.",
        }
    ]

    st.subheader("Prescriptive AI Recommendation Cards")

    # Render each recommendation inside a premium card container
    for rec in recs:
        st.markdown('<div class="premium-card">', unsafe_allow_html=True)
        p_class = f"priority-{rec['priority']}"
        st.markdown(
            f'<div style="position: relative; margin-bottom: 16px;">'
            f'<div class="decision-priority-tag {p_class}" style="position: absolute; top: 0; right: 0;">{rec["priority"]} priority</div>'
            f'<h3 style="font-size: 18px; font-weight: 700; color: #111111; margin-top: 0; margin-bottom: 16px; padding-right: 100px;">{rec["title"]}</h3>'
            f'<p style="font-size:13px; margin-bottom: 8px;"><strong style="color:#EF4444;">Problem:</strong> <span style="color:#4B5563;">{rec["problem"]}</span></p>'
            f'<p style="font-size:13px; margin-bottom: 8px;"><strong style="color:#D97706;">Reason:</strong> <span style="color:#4B5563;">{rec["reason"]}</span></p>'
            f'<p style="font-size:13px; margin-bottom: 8px;"><strong style="color:#111111;">Impact:</strong> <span style="color:#4B5563;">{rec["impact"]}</span></p>'
            f'<p style="font-size:13px; margin-bottom: 0;"><strong style="color:#111111;">Recommended Action:</strong> <span style="color:#111111; font-weight: 500;">{rec["action"]}</span></p>'
            f'</div>',
            unsafe_allow_html=True
        )

        # Render operational actions inside the card container
        col_app, col_rej, col_rate = st.columns([1, 1, 2])
        with col_app:
            if st.button(f"Approve Action #{rec['id']}", use_container_width=True, key=f"app_btn_{rec['id']}"):
                try:
                    db = SessionLocal()
                    new_dec = Decision(
                        dataset_id=1,
                        recommendation_text=rec["title"],
                        status="Approved",
                        feedback_rating=5
                    )
                    db.add(new_dec)
                    db.commit()
                    db.close()
                    st.success(f"Action Approved: {rec['title']}")
                except Exception as e:
                    st.error(f"Error logging approval: {str(e)}")

        with col_rej:
            st.markdown('<div class="secondary-btn-mock">', unsafe_allow_html=True)
            if st.button(f"Reject Action #{rec['id']}", use_container_width=True, key=f"rej_btn_{rec['id']}"):
                try:
                    db = SessionLocal()
                    new_dec = Decision(
                        dataset_id=1,
                        recommendation_text=rec["title"],
                        status="Rejected",
                        feedback_rating=1
                    )
                    db.add(new_dec)
                    db.commit()
                    db.close()
                    st.warning(f"Action Rejected: {rec['title']}")
                except Exception as e:
                    st.error(f"Error logging rejection: {str(e)}")
            st.markdown('</div>', unsafe_allow_html=True)

        with col_rate:
            rating = st.slider("Rate AI helpfulness", 1, 5, 5, key=f"rating_slider_{rec['id']}")
        st.markdown('</div>', unsafe_allow_html=True)

    # Historic logged decisions audit table inside premium card
    st.subheader("Logged Decisions Audit Ledger")
    st.markdown('<div class="premium-card">', unsafe_allow_html=True)
    try:
        db = SessionLocal()
        logged_decisions = db.query(Decision).order_by(Decision.id.desc()).limit(10).all()

        if logged_decisions:
            dec_data = []
            for dec in logged_decisions:
                dec_data.append({
                    "Action Target": dec.recommendation_text,
                    "Workflow Status": dec.status,
                    "Feedback Score": f"{dec.feedback_rating} out of 5",
                    "Log Timestamp": dec.logged_at.strftime('%Y-%m-%d %H:%M')
                })
            st.table(dec_data)
        else:
            st.info("No approved actions recorded in the SQLite audit logs.")
        db.close()
    except Exception as e:
        pass
    st.markdown('</div>', unsafe_allow_html=True)
