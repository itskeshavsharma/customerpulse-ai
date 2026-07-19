import plotly.graph_objects as go

def get_base_plotly_layout(title="Chart Title"):
    layout = go.Layout(
        title=title,
        paper_bgcolor="#121824",
        plot_bgcolor="#090D16",
        font=dict(color="#E2E8F0"),
        xaxis=dict(gridcolor="#1E293B"),
        yaxis=dict(gridcolor="#1E293B")
    )
    return layout
