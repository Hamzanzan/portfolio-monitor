"""streamlit run app.py"""

import plotly.express as px
import streamlit as st

import portfolio as pf

st.set_page_config(page_title="Portfolio", layout="wide")
cfg = pf.load_config()
positions = pf.load_positions(cfg)

with st.sidebar:
    days = st.slider("History (days)", 90, 1095, max(90, cfg.get("history_days", 365)), 15)
    if st.button("Refresh prices"):
        st.cache_data.clear()


def gain_loss(x):
    return "color: #16a34a" if x > 0 else "color: #dc2626" if x < 0 else ""


@st.cache_data(ttl=600, show_spinner="Loading prices…")
def prices(tickers, days):
    return pf.download_prices(tickers, days)


@st.cache_data(ttl=1800, show_spinner=False)
def news(query):
    try:
        return pf.google_news(query)
    except Exception:
        return []


raw = prices(tuple(positions["ticker"].unique()), days)
missing = [t for t in positions["ticker"].unique() if t not in raw or raw[t].isna().all()]
if missing:
    st.error(f"No prices for {', '.join(missing)}. Check the tickers in portfolio.yaml.")
    st.stop()

eurusd = raw["EURUSD=X"].iloc[-1]
px_eur = pf.to_eur(raw, positions)
h = pf.holdings(positions, px_eur, eurusd)
history = (px_eur[h["ticker"]] * h.set_index("ticker")["quantity"]).sum(axis=1)

st.title("Portfolio")
st.caption(f"Prices as of {raw.index[-1]:%d %b %Y} · values in EUR · EURUSD {eurusd:.4f}")

value, invested = h["value"].sum(), h["invested"].sum()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Value", f"€{value:,.2f}")
c2.metric("Invested (incl. fees)", f"€{invested:,.2f}")
def signed_eur(x):
    return f"{'+' if x >= 0 else '−'}€{abs(x):,.2f}"


c3.metric("P&L", signed_eur(value - invested), f"{value / invested - 1:+.2%}")
c4.metric(
    "1M change",
    signed_eur(history.iloc[-1] - history.iloc[-22]),
    f"{history.iloc[-1] / history.iloc[-22] - 1:+.2%}",
)

tab_holdings, tab_positions, tab_risk, tab_news = st.tabs(["Holdings", "Positions", "Risk", "News"])

with tab_positions:
    st.caption("Value of each position in € over the window. Dotted line: amount invested.")
    cols = st.columns(3)
    for i, (_, p) in enumerate(h.iterrows()):
        series = px_eur[p["ticker"]] * p["quantity"]
        color = "#16a34a" if p["pnl"] >= 0 else "#dc2626"
        fig = (
            px.line(series, labels={"value": "", "index": ""}, color_discrete_sequence=[color])
            .add_hline(y=p["invested"], line_dash="dot", line_color="gray")
            .update_layout(showlegend=False, height=220, margin=dict(l=0, r=0, t=10, b=0))
            .update_xaxes(title=None)
        )
        with cols[i % 3].container(border=True):
            st.markdown(
                f"**{p['name'].strip()}** · €{p['value']:,.2f} · "
                f":{'green' if p['pnl'] >= 0 else 'red'}[{p['pnl_pct']:+.1%}]"
            )
            st.plotly_chart(fig, width="stretch", key=p["ticker"])

with tab_holdings:
    table = h[["name", "quantity", "price_eur", "value", "weight", "pnl", "pnl_pct"]]
    table.columns = ["Holding", "Quantity", "Price €", "Value €", "Weight", "P&L €", "P&L %"]
    st.dataframe(
        table.style.format(
            {"Quantity": "{:.4f}", "Price €": "{:,.2f}", "Value €": "{:,.2f}",
             "Weight": "{:.1%}", "P&L €": "{:+,.2f}", "P&L %": "{:+.1%}"}
        ).map(gain_loss, subset=["P&L €", "P&L %"]),
        hide_index=True,
        width="stretch",
    )
    left, right = st.columns([1, 2])
    left.plotly_chart(
        px.pie(h, names="name", values="value", hole=0.55, title="Allocation"), width="stretch"
    )
    right.plotly_chart(
        px.line(history, title="Value of current holdings (€)", labels={"value": "", "index": ""})
        .update_layout(showlegend=False),
        width="stretch",
    )

with tab_risk:
    names = h.set_index("ticker")["name"]
    risk = pf.risk_table(px_eur, cfg.get("risk_free_rate_annual", 0.0)).rename(index=names)
    st.dataframe(
        risk.style.format("{:+.1%}", subset=["1M", "3M", "Max drawdown"])
        .format("{:.1%}", subset=["Volatility"])
        .format("{:.2f}", subset=["Sharpe"])
        .map(gain_loss, subset=["1M", "3M"]),
        width="stretch",
    )
    port_r = history.pct_change().dropna()
    st.caption(
        f"Portfolio volatility {port_r.std() * 252 ** 0.5:.1%} · "
        f"max drawdown {pf.max_drawdown(history):.1%} over the window · "
        "daily returns in EUR"
    )
    corr = px_eur.pct_change().corr().rename(index=names, columns=names)
    st.plotly_chart(
        px.imshow(corr, text_auto=".2f", zmin=-1, zmax=1, color_continuous_scale="RdBu",
                  title="Correlation of daily returns"),
        width="stretch",
    )

with tab_news:
    for _, p in h.iterrows():
        st.subheader(p["name"].strip())
        query = p["name"].strip() if p["asset_class"] == "Crypto" else f'"{p["name"].strip()}" stock'
        items = news(query)
        if not items:
            st.write("No headlines.")
        for item in items:
            st.markdown(f"- [{item['title']}]({item['url']}) · {item['date']:%d %b}")
