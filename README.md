# Portfolio monitor

A small Streamlit dashboard for a personal multi-currency portfolio: value and P&L in EUR,
allocation, per-asset risk, correlations and recent headlines.

## Run

```
pip install -r requirements.txt
cp portfolio.example.yaml portfolio.yaml   # then enter your positions
streamlit run app.py
```

`portfolio.yaml` is git-ignored so real positions stay local. Without it the app uses the
example file.

## How the numbers are built

- Daily closes from Yahoo Finance, plus EURUSD to convert USD-listed assets into EUR.
- Everything sits on a weekday calendar. Crypto trades at weekends, so its weekend moves
  show on Monday instead of creating artificial zero-return days for the equities.
- Invested amount = quantity × cost basis + fees and taxes. USD cost bases are converted at
  today's EURUSD, so P&L reflects the asset's move rather than FX since purchase.
- Volatility and Sharpe are annualised from daily EUR returns over the chosen window
  (default one year). "Value of current holdings" applies today's quantities to past prices.
- Headlines come from the Google News RSS feed for each holding.

## Files

```
portfolio.py              data, currency conversion and calculations
app.py                    Streamlit page
portfolio.example.yaml    position format
```
