import streamlit as st
from utils.navigation import render_header


def render():
    # Render Workspace Header Bar matching mockup
    render_header("Reports Export")

    # Title and Subtitle Row with Right-Aligned button
    col_title, col_hist_btn = st.columns([8, 2])
    with col_title:
        st.markdown(
            '<h1 style="font-size: 26px; font-weight: 700; color: #111111; margin-top: 10px; margin-bottom: 4px;">Reports Export Hub</h1>'
            '<p style="font-size: 13px; color: #6B7280; margin-bottom: 24px;">Create and export professional reports, catalogs, and snapshots for stakeholders.</p>',
            unsafe_allow_html=True
        )
    with col_hist_btn:
        st.markdown("<div style='margin-top: 16px;'></div>", unsafe_allow_html=True)
        if st.button("Export History", key="export_history_top_btn", use_container_width=True):
            st.info("Export history log loaded.")

    # Section Subtitle
    st.markdown('<h3 style="font-size: 15px; font-weight: 700; color: #111111; margin-bottom: 16px;">Choose Export Type</h3>', unsafe_allow_html=True)

    # 3 Column cards representing choose export type
    col_pdf, col_excel, col_snap = st.columns(3)

    with col_pdf:
        st.markdown(
            '<div class="premium-card" style="min-height: 280px; display:flex; flex-direction:column; justify-content:space-between;">'
            '<div>'
            '  <div class="premium-icon-box">'
            '    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#111111" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-file-text"><path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>'
            '  </div>'
            '  <h4 style="font-size: 15px; font-weight: 700; color: #111111; margin-top: 10px; margin-bottom: 6px;">Executive PDF Report</h4>'
            '  <p style="font-size: 12px; color: #6B7280; line-height: 1.4;">Comprehensive audit report with KPIs, insights, anomalies, and trend analysis.</p>'
            '  <ul class="checkmark-list">'
            '    <li>KPI Summary</li>'
            '    <li>Trend Charts</li>'
            '    <li>Anomaly Log</li>'
            '    <li>AI Insights</li>'
            '  </ul>'
            '</div>'
            '</div>',
            unsafe_allow_html=True
        )
        st.markdown("<div style='margin-top: 12px;'></div>", unsafe_allow_html=True)
        if st.button("Generate PDF Report", key="btn_pdf_mockup", use_container_width=True):
            st.success("PDF Compiled!")

    with col_excel:
        st.markdown(
            '<div class="premium-card" style="min-height: 280px; display:flex; flex-direction:column; justify-content:space-between;">'
            '<div>'
            '  <div class="premium-icon-box">'
            '    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#111111" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-table-properties"><path d="M12 3v18"/><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/></svg>'
            '  </div>'
            '  <h4 style="font-size: 15px; font-weight: 700; color: #111111; margin-top: 10px; margin-bottom: 6px;">Cleaned Excel Catalog</h4>'
            '  <p style="font-size: 12px; color: #6B7280; line-height: 1.4;">Full cleaned dataset with profiling metadata, data dictionary, and quality scores.</p>'
            '  <ul class="checkmark-list">'
            '    <li>Cleaned Data</li>'
            '    <li>Data Dictionary</li>'
            '    <li>Quality Report</li>'
            '    <li>Profiling Metadata</li>'
            '  </ul>'
            '</div>'
            '</div>',
            unsafe_allow_html=True
        )
        st.markdown("<div style='margin-top: 12px;'></div>", unsafe_allow_html=True)
        st.markdown('<div class="secondary-btn-mock">', unsafe_allow_html=True)
        if st.button("Export Excel Catalog", key="btn_excel_mockup", use_container_width=True):
            st.success("Excel Catalog Exported!")
        st.markdown('</div>', unsafe_allow_html=True)

    with col_snap:
        st.markdown(
            '<div class="premium-card" style="min-height: 280px; display:flex; flex-direction:column; justify-content:space-between;">'
            '<div>'
            '  <div class="premium-icon-box">'
            '    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#111111" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-camera"><path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/></svg>'
            '  </div>'
            '  <h4 style="font-size: 15px; font-weight: 700; color: #111111; margin-top: 10px; margin-bottom: 6px;">Dashboard Snapshot</h4>'
            '  <p style="font-size: 12px; color: #6B7280; line-height: 1.4;">High-resolution snapshot of dashboards and key metrics cards.</p>'
            '  <ul class="checkmark-list">'
            '    <li>Dashboard View</li>'
            '    <li>KPI Cards</li>'
            '    <li>Charts Snapshot</li>'
            '    <li>Summary Overview</li>'
            '  </ul>'
            '</div>'
            '</div>',
            unsafe_allow_html=True
        )
        st.markdown("<div style='margin-top: 12px;'></div>", unsafe_allow_html=True)
        st.markdown('<div class="secondary-btn-mock">', unsafe_allow_html=True)
        if st.button("Capture Snapshot", key="btn_snap_mockup", use_container_width=True):
            st.success("Snapshot PNG Captured!")
        st.markdown('</div>', unsafe_allow_html=True)

    # Recent Exports table section
    st.markdown("<div style='margin-top: 36px;'></div>", unsafe_allow_html=True)
    col_tbl_title, col_view_all = st.columns([8, 2])
    with col_tbl_title:
        st.markdown('<h3 style="font-size: 15px; font-weight: 700; color: #111111; margin-bottom: 0;">Recent Exports</h3>', unsafe_allow_html=True)
    with col_view_all:
        st.markdown('<div style="text-align: right; font-size: 12px; font-weight: 600; color: #6B7280; cursor: pointer; margin-top: 4px;">View All ➔</div>', unsafe_allow_html=True)

    # Renders mockup table with custom Status badges
    st.markdown(
        '<div style="margin-top: 12px;">'
        '  <div data-testid="stTable">'
        '    <table>'
        '      <thead>'
        '        <tr>'
        '          <th>Report Name</th>'
        '          <th>Type</th>'
        '          <th>Created On</th>'
        '          <th>Created By</th>'
        '          <th>Status</th>'
        '          <th>Action</th>'
        '        </tr>'
        '      </thead>'
        '      <tbody>'
        '        <tr>'
        '          <td>Executive_Report_Q2_2026.pdf</td>'
        '          <td>PDF Report</td>'
        '          <td>06 Jul 2026, 02:10 PM</td>'
        '          <td>Keshav Sharma</td>'
        '          <td><span class="status-badge status-completed">Completed</span></td>'
        '          <td>Download</td>'
        '        </tr>'
        '        <tr>'
        '          <td>Cleaned_Data_Catalog_Q2.xlsx</td>'
        '          <td>Excel Catalog</td>'
        '          <td>06 Jul 2026, 01:42 PM</td>'
        '          <td>Keshav Sharma</td>'
        '          <td><span class="status-badge status-completed">Completed</span></td>'
        '          <td>Download</td>'
        '        </tr>'
        '        <tr>'
        '          <td>Dashboard_Snapshot_Q2.png</td>'
        '          <td>Snapshot</td>'
        '          <td>06 Jul 2026, 01:15 PM</td>'
        '          <td>Keshav Sharma</td>'
        '          <td><span class="status-badge status-completed">Completed</span></td>'
        '          <td>Download</td>'
        '        </tr>'
        '      </tbody>'
        '    </table>'
        '  </div>'
        '</div>',
        unsafe_allow_html=True
    )
