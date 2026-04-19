import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import webbrowser
import http.server
import socketserver
import os

PORT = 8000
TECH = ["NVDA", "MSFT", "PLTR", "GOOGL", "META"]
OTHER = ["JPM", "V", "UNH", "XOM", "TLT"]

def get_fundamentals(ticker):
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        return {
            "pe": info.get("trailingPE"),
            "rev_growth": info.get("revenueGrowth"),
        }
    except:
        return {"pe": None, "rev_growth": None}

def analyze(ticker, sector):
    data = yf.download(ticker, period="1y", interval="1d", progress=False)
    if len(data) < 60:
        return None
    close = data["Close"].squeeze()
    ma50 = close.rolling(50).mean().iloc[-1]
    ma200 = close.rolling(200).mean().iloc[-1]
    rsi = float(((close.diff().where(close.diff() > 0, 0).rolling(14).mean() /
                (-close.diff().where(close.diff() < 0, 0)).rolling(14).mean()) *
               100).iloc[-1])
    price = float(close.iloc[-1])
    fund = get_fundamentals(ticker)

    score = 0
    if price > ma50: score += 1
    if price > ma200: score += 1
    if ma50 > ma200: score += 2
    if rsi < 30: score += 2
    if rsi > 70: score -= 2
    if fund["pe"] and fund["pe"] > 100: score -= 1
    if fund["rev_growth"] and fund["rev_growth"] < 0: score -= 1

    signal = "STRONG BUY" if score >= 4 else "BUY" if score >= 2 else "HOLD" if score >= 0 else "SELL"
    return {
        "ticker": ticker, "sector": sector, "price": price,
        "ma50": ma50, "ma200": ma200, "rsi": rsi,
        "pe": fund["pe"], "rev_growth": fund["rev_growth"],
        "score": score, "signal": signal
    }

def generate_html(data):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rows = ""
    for d in data:
        color = "#22c55e" if "BUY" in d["signal"] else "#ef4444" if d["signal"] == "SELL" else "#eab308"
        rows += f"""
        <tr>
            <td>{d['ticker']}</td>
            <td>{d['sector']}</td>
            <td>${d['price']:.2f}</td>
            <td>{d['rsi']:.1f}</td>
            <td>${d['ma50']:.2f}</td>
            <td>${d['ma200']:.2f}</td>
            <td>{f"{d['pe']:.1f}" if d['pe'] else 'N/A'}</td>
            <td style="color:{color};font-weight:bold">{d['signal']}</td>
            <td>{d['score']}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Investment Advisor</title>
<style>
    *{{margin:0;padding:0;box-sizing:border-box}}
    body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0f172a;color:#fff;padding:20px}}
    h1{{margin-bottom:10px}}
    .updated{{color:#94a3b8;font-size:14px;margin-bottom:20px}}
    table{{width:100%;border-collapse:collapse;background:#1e293b;border-radius:8px;overflow:hidden}}
    th{{background:#334155;padding:12px;text-align:left;font-size:14px}}
    td{{padding:12px;border-bottom:1px solid #334155;font-size:14px}}
    tr:hover{{background:#273449}}
    .summary{{display:flex;gap:20px;margin:20px 0}}
    .card{{background:#1e293b;padding:20px;border-radius:8px;flex:1}}
    .card h3{{color:#94a3b8;font-size:12px;margin-bottom:5px}}
    .card .value{{font-size:24px;font-weight:bold}}
    button{{background:#3b82f6;color:#fff;padding:10px 20px;border:none;border-radius:6px;cursor:pointer;font-size:14px}}
    button:hover{{background:#2563eb}}
    @media(max-width:700px){{table{{font-size:12px}}th,td{{padding:8px}}}}
</style></head>
<body>
    <h1>Investment Advisor</h1>
    <p class="updated">Updated: {timestamp}</p>
    <div class="summary">
        <div class="card"><h3>TECH SIGNALS</h3><div class="value">{sum(1 for d in data if d['sector']=='TECH' and 'BUY' in d['signal'])}</div></div>
        <div class="card"><h3>OTHER SIGNALS</h3><div class="value">{sum(1 for d in data if d['sector']=='OTHER' and 'BUY' in d['signal'])}</div></div>
        <div class="card"><h3>BUY SIGNALS</h3><div class="value">{sum(1 for d in data if 'BUY' in d['signal'])}</div></div>
    </div>
    <table>
        <tr><th>Ticker</th><th>Sector</th><th>Price</th><th>RSI</th><th>MA50</th><th>MA200</th><th>P/E</th><th>Signal</th><th>Score</th></tr>
        {rows}
    </table>
    <br><button onclick="location.reload()">Refresh Data</button>
</body></html>"""
    return html

def main():
    data = []
    for t in TECH:
        a = analyze(t, "TECH")
        if a: data.append(a)
    for t in OTHER:
        a = analyze(t, "OTHER")
        if a: data.append(a)
    data.sort(key=lambda x: x["score"], reverse=True)

    html = generate_html(data)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)

    path = os.path.abspath("index.html")
    webbrowser.open(f"file://{path}")
    print(f"Opened index.html - {len(data)} stocks analyzed")

if __name__ == "__main__":
    main()