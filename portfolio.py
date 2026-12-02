"""Prices, currency conversion and portfolio calculations."""

import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
import yfinance as yf

ROOT = Path(__file__).resolve().parent
EUR_LISTINGS = (".PA", ".AS", ".DE", ".MI", ".MC", ".BR")


def load_config():
    path = ROOT / "portfolio.yaml"
    if not path.exists():
        path = ROOT / "portfolio.example.yaml"
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_positions(cfg):
    rows = []
    for p in cfg["positions"]:
        ccy = p.get("currency") or ("EUR" if p["ticker"].endswith(EUR_LISTINGS) else "USD")
        rows.append(
            {
                "name": p["name"],
                "ticker": p["ticker"],
                "asset_class": p.get("asset_class", ""),
                "quantity": float(p["quantity"]),
                "cost_basis": float(p["cost_basis"]),
                "currency": ccy,
                "cost_currency": p.get("cost_currency", ccy),
                "fees": float(p.get("entry_fees", 0)) + float(p.get("entry_taxes", 0)),
            }
        )
    return pd.DataFrame(rows)


def download_prices(tickers, days):
    """Daily closes for the tickers plus EURUSD, on a weekday grid.

    Crypto trades at weekends; keeping weekdays only (and carrying the last
    price forward) lines it up with the equities, so weekend moves show on Monday.
    """
    start = (pd.Timestamp.today() - pd.Timedelta(days=days)).date()
    data = yf.download(
        list(tickers) + ["EURUSD=X"], start=start, auto_adjust=True, progress=False
    )["Close"]
    return data.asfreq("B").ffill().dropna()


def to_eur(prices, positions):
    fx = prices["EURUSD=X"]
    out = {}
    for _, p in positions.drop_duplicates("ticker").iterrows():
        px = prices[p["ticker"]]
        out[p["ticker"]] = px / fx if p["currency"] == "USD" else px
    return pd.DataFrame(out)


def holdings(positions, prices_eur, eurusd):
    h = positions.copy()
    h["price_eur"] = h["ticker"].map(prices_eur.iloc[-1])
    h["value"] = h["quantity"] * h["price_eur"]
    cost = h["quantity"] * h["cost_basis"]
    h["invested"] = np.where(h["cost_currency"] == "USD", cost / eurusd, cost) + h["fees"]
    h["pnl"] = h["value"] - h["invested"]
    h["pnl_pct"] = h["pnl"] / h["invested"]
    h["weight"] = h["value"] / h["value"].sum()
    return h.sort_values("value", ascending=False)


def max_drawdown(prices):
    return (prices / prices.cummax() - 1).min()


def risk_table(prices_eur, risk_free):
    r = prices_eur.pct_change().dropna(how="all")
    vol = r.std() * np.sqrt(252)
    return pd.DataFrame(
        {
            "1M": prices_eur.iloc[-1] / prices_eur.iloc[-22] - 1,
            "3M": prices_eur.iloc[-1] / prices_eur.iloc[-64] - 1,
            "Volatility": vol,
            "Sharpe": (r.mean() * 252 - risk_free) / vol,
            "Max drawdown": max_drawdown(prices_eur),
        }
    )


def google_news(query, limit=5):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"}
    )
    req = urllib.request.Request(url, headers={"User-Agent": "portfolio-monitor"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        root = ET.fromstring(resp.read())
    items = []
    for item in root.iter("item"):
        items.append(
            {
                "title": item.findtext("title", ""),
                "url": item.findtext("link", ""),
                "date": parsedate_to_datetime(item.findtext("pubDate")),
            }
        )
    return sorted(items, key=lambda x: x["date"], reverse=True)[:limit]
