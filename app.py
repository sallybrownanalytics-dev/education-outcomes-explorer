"""
Education Outcomes Explorer: an interactive Plotly Dash app showing
Key Stage 4 (GCSE) outcomes by English region over time.

Run with:  python app.py   then open http://127.0.0.1:8050
"""

from pathlib import Path

import plotly.graph_objects as go
from dash import Dash, Input, Output, dcc, html

from data_processing import (
    DISRUPTED_YEARS,
    MEASURES,
    build_commentary,
    prepare_data,
    summarise,
)

DATA_PATH = Path(__file__).parent / "data" / "ks4_performance.csv"

df, report = prepare_data(DATA_PATH)
available_measures = [m for m in MEASURES if m in df.columns]
areas = ["England"] + sorted(a for a in df["area"].unique() if a != "England")

ENGLAND_COLOUR = "#505a5f"
HIGHLIGHT_COLOUR = "#1d70b8"
MUTED_COLOUR = "#b1b4b6"
SERIES_COLOURS = ["#1d70b8", "#d4351c", "#00703c", "#f47738", "#4c2c92"]

app = Dash(__name__, title="Education Outcomes Explorer")


def kpi_card(label, value):
    return html.Div(
        [html.Div(label, className="kpi-label"), html.Div(value, className="kpi-value")],
        className="kpi-card",
    )


app.layout = html.Div(
    className="container",
    children=[
        html.H1("Education Outcomes Explorer"),
        html.P(
            "How GCSE outcomes at the end of Key Stage 4 compare across English regions, "
            "and how they have changed over time.",
            className="lede",
        ),
        html.Div(
            className="controls",
            children=[
                html.Div([
                    html.Label("Measure", htmlFor="measure"),
                    dcc.Dropdown(
                        id="measure",
                        options=[{"label": MEASURES[m], "value": m} for m in available_measures],
                        value=available_measures[0],
                        clearable=False,
                    ),
                ]),
                html.Div([
                    html.Label("Regions to compare", htmlFor="areas"),
                    dcc.Dropdown(
                        id="areas",
                        options=areas,
                        value=[a for a in ["North West"] if a in areas] or areas[1:2],
                        multi=True,
                    ),
                ]),
            ],
        ),
        html.Div(id="kpis", className="kpis"),
        html.P(id="commentary", className="commentary"),
        dcc.Graph(id="trend-chart"),
        dcc.Graph(id="ranking-chart"),
        html.Div(
            className="notes",
            children=[
                html.H2("About the data"),
                html.P(
                    "Source: Department for Education, Key Stage 4 performance, "
                    "Explore Education Statistics. State-funded schools, all pupils."
                ),
                html.P(
                    "Results in 2019/20 and 2020/21 were based on teacher-assessed grades, "
                    "and 2021/22 used transitional grading, so changes across those years "
                    "should be read with caution. These years are shaded on the trend chart. "
                    "2025/26 figures are provisional and will be revised in February 2027."
                ),
                html.P(
                    f"Validation: {report['rows_in']:,} rows read, {report['rows_out']} kept "
                    f"({report['areas']} areas, {report['years']})."
                ),
            ],
        ),
    ],
)


@app.callback(
    Output("kpis", "children"),
    Output("commentary", "children"),
    Output("trend-chart", "figure"),
    Output("ranking-chart", "figure"),
    Input("measure", "value"),
    Input("areas", "value"),
)
def update(measure, selected):
    selected = [a for a in (selected or []) if a != "England"]
    focus = selected[0] if selected else "England"
    label = MEASURES[measure]
    unit = "" if measure == "avg_att8" else "%"

    # KPI cards and commentary for the first selected region
    summary = summarise(df, focus, measure)
    if summary:
        gap = summary["gap_to_england"]
        kpis = [
            kpi_card(f"{focus}, {summary['latest_year']}", f"{summary['latest_value']:.1f}{unit}"),
            kpi_card(f"Change since {summary['first_year']}", f"{summary['change']:+.1f}"),
            kpi_card("Gap to England", f"{gap:+.1f}" if gap is not None and focus != "England" else "–"),
        ]
    else:
        kpis = []
    commentary = build_commentary(summary, measure)

    # Trend chart: England as a grey reference line, selected regions in colour
    trend = go.Figure()
    years = sorted(df["year"].unique())
    disrupted = [y for y in years if y in DISRUPTED_YEARS]
    if disrupted:
        # On a category axis each year sits at a whole number, so +/-0.5 covers the full band
        trend.add_vrect(
            x0=years.index(disrupted[0]) - 0.5, x1=years.index(disrupted[-1]) + 0.5,
            fillcolor="#f3f2f1", line_width=0, layer="below",
            annotation_text="Pandemic-affected grading", annotation_position="top left",
        )
    for i, area in enumerate(["England", *selected]):
        data = df[df["area"] == area].dropna(subset=[measure])
        is_england = area == "England"
        trend.add_trace(go.Scatter(
            x=data["year"], y=data[measure], name=area, mode="lines+markers",
            line=dict(
                color=ENGLAND_COLOUR if is_england else SERIES_COLOURS[(i - 1) % len(SERIES_COLOURS)],
                dash="dash" if is_england else "solid", width=2 if is_england else 3,
            ),
            hovertemplate=f"%{{x}}: %{{y:.1f}}{unit}<extra>{area}</extra>",
        ))
    trend.update_layout(
        title=f"{label} over time", template="simple_white", hovermode="x unified",
        xaxis=dict(type="category", categoryorder="array", categoryarray=years),
        yaxis_title=label, legend=dict(orientation="h", y=-0.2), margin=dict(t=60),
    )

    # Ranking chart: all regions in the latest year, selected ones highlighted
    latest_year = df.dropna(subset=[measure])["year_start"].max()
    latest = df[(df["year_start"] == latest_year) & (df["area"] != "England")]
    latest = latest.dropna(subset=[measure]).sort_values(measure)
    england_latest = df[(df["year_start"] == latest_year) & (df["area"] == "England")][measure]
    ranking = go.Figure(go.Bar(
        x=latest[measure], y=latest["area"], orientation="h",
        marker_color=[HIGHLIGHT_COLOUR if a in selected else MUTED_COLOUR for a in latest["area"]],
        hovertemplate=f"%{{y}}: %{{x:.1f}}{unit}<extra></extra>",
    ))
    if not england_latest.empty:
        ranking.add_vline(
            x=england_latest.iloc[0], line_dash="dash", line_color=ENGLAND_COLOUR,
            annotation_text=f"England {england_latest.iloc[0]:.1f}{unit}",
            annotation_position="top",
        )
    year_label = latest["year"].iloc[0] if len(latest) else ""
    ranking.update_layout(
        title=f"Regions ranked, {year_label}", template="simple_white",
        xaxis_title=label, margin=dict(l=160, t=80), height=440,
    )
    return kpis, commentary, trend, ranking


if __name__ == "__main__":
    app.run(debug=True)
