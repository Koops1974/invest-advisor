import yfinance as yf
import pandas as pd
from datetime import datetime
import os

CSV_FILE = "portfolio_tracker.csv"

def load_portfolio():
    if not os.path.exists(CSV_FILE):
        return pd.DataFrame(columns=["Date", "Ticker", "Action", "Shares", "Price", "Total", "Notes"])
    return pd.read_csv(CSV_FILE)

def calculate_rsi(prices, period=14):
    delta = prices.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.fillna(50)
    rsi = rsi.replace([float('inf'), -float('inf')], 50)
    return rsi

def analyze_position(ticker, shares, avg_cost):
    try:
        data = yf.download(ticker, period="6mo", interval="1d", progress=False)
        if data.empty or len(data) < 50:
            return None
        
        close = data["Close"]
        if hasattr(close, 'squeeze'):
            close = close.squeeze()
        current_price = float(close.iloc[-1])
        
        ma50 = close.rolling(50).mean().iloc[-1]
        ma200 = close.rolling(200).mean().iloc[-1]
        rsi = float(calculate_rsi(close).iloc[-1])
        
        stock = yf.Ticker(ticker)
        info = stock.info
        pe = info.get("trailingPE")
        rev_growth = info.get("revenueGrowth")
        
        score = 0
        above_ma50 = current_price > ma50
        above_ma200 = current_price > ma200
        golden_cross = ma50 > ma200
        
        if above_ma50: score += 1
        if above_ma200: score += 1
        if golden_cross: score += 2
        if rsi < 30: score += 2
        if rsi > 70: score -= 2
        if pe and pe > 100: score -= 1
        if rev_growth and rev_growth < 0: score -= 1
        
        signal = "STRONG BUY" if score >= 4 else "BUY" if score >= 2 else "HOLD" if score >= 0 else "SELL"
        
        return {
            "shares": shares,
            "avg_cost": avg_cost,
            "current_price": current_price,
            "value": shares * current_price,
            "cost": shares * avg_cost,
            "pl": shares * (current_price - avg_cost),
            "pl_pct": ((current_price - avg_cost) / avg_cost) * 100,
            "ma50": ma50,
            "ma200": ma200,
            "rsi": rsi,
            "pe": pe,
            "signal": signal,
            "score": score,
        }
    except Exception as e:
        print(f"Error analyzing {ticker}: {e}")
        return None

def run_advisor():
    print("""
============================================================
           REMEMBER THESE 2 RULES
============================================================
   
   COLD: RSI UNDER 30  =  BUY! (cheap)
   HOT:  RSI OVER 70  =  SELL! (overpriced)
   
   Simple: COLD = BUY, HOT = SELL
============================================================
""")
    df = load_portfolio()
    if df.empty:
        print("No holdings. Edit portfolio_tracker.csv to add positions.")
        return

    holdings = {}
    for _, row in df.iterrows():
        ticker = row["Ticker"]
        shares = row["Shares"]
        action = row["Action"].upper()
        price = row["Price"]
        
        if ticker not in holdings:
            holdings[ticker] = {"shares": 0, "cost": 0}
        
        if action == "BUY":
            holdings[ticker]["shares"] += shares
            holdings[ticker]["cost"] += shares * price
        elif action == "SELL":
            holdings[ticker]["shares"] -= shares
            holdings[ticker]["cost"] -= shares * price

    print("\n" + "=" * 80)
    print("PORTFOLIO ADVISOR - YOUR HOLDINGS")
    print("=" * 80)
    print(f"{'Ticker':<8} | {'Shares':<7} | {'Cost':<9} | {'Value':<9} | {'P/L':<10} | {'RSI':<6} | {'Signal':<12} | {'Advice'}")
    print("-" * 80)

    total_value = 0
    total_cost = 0

    for ticker, data in holdings.items():
        shares = data["shares"]
        if shares <= 0:
            continue
        
        cost = data["cost"]
        avg_cost = cost / shares if shares > 0 else 0
        
        analysis = analyze_position(ticker, shares, avg_cost)
        if not analysis:
            continue

        pl_str = f"{analysis['pl']:+.2f} ({analysis['pl_pct']:+.1f}%)"
        
        color = "\033[92m" if analysis["pl"] >= 0 else "\033[91m"
        reset = "\033[0m"
        
        ticker_col = f"{ticker:<8}"
        shares_col = f"{shares:<7}"
        cost_col = f"${cost:<8.2f}"
        value_col = f"${analysis['value']:<8.2f}"
        pl_col = f"{color}{pl_str:<10}{reset}"
        rsi_col = f"{analysis['rsi']:<6.1f}"
        
        advice = ""
        if analysis["signal"] == "SELL":
            advice = "TAKE PROFIT / STOP LOSS"
        elif analysis["signal"] == "HOLD":
            if analysis["rsi"] > 70:
                advice = "CONSIDER TAKING PROFIT"
            elif analysis["rsi"] < 30:
                advice = "GOOD ENTRY POINT"
            else:
                advice = "HOLD &Monitor"
        else:
            advice = "STRONG POSITION - HOLD"
        
        print(f"{ticker_col} | {shares_col} | {cost_col} | {value_col} | {pl_col} | {rsi_col} | {analysis['signal']:<12} | {advice}")
        
        total_value += analysis["value"]
        total_cost += cost

    total_pl = total_value - total_cost
    total_pl_pct = (total_pl / total_cost * 100) if total_cost > 0 else 0

    print("-" * 80)
    print(f"{'TOTAL':<8} | {'':<7} | ${total_cost:<8.2f} | ${total_value:<8.2f} | {total_pl:+.2f} ({total_pl_pct:+.1f}%)")
    print("=" * 80)

    print("\n" + "=" * 80)
    print("RECOMMENDED ACTIONS")
    print("=" * 80)

    sell_recs = []
    hold_recs = []
    
    for ticker, data in holdings.items():
        shares = data["shares"]
        if shares <= 0:
            continue
        cost = data["cost"]
        avg_cost = cost / shares if shares > 0 else 0
        analysis = analyze_position(ticker, shares, avg_cost)
        if not analysis:
            continue
            
        if analysis["signal"] == "SELL":
            stop_loss = avg_cost * 0.90
            if analysis["current_price"] < stop_loss:
                sell_recs.append((ticker, "STOP LOSS - Sell 10% below cost", analysis["pl_pct"]))
            elif analysis["rsi"] > 70:
                sell_recs.append((ticker, "TAKE PROFIT - Overbought RSI", analysis["pl_pct"]))
        elif analysis["signal"] == "HOLD" and analysis["rsi"] > 65:
            sell_recs.append((ticker, "CONSIDER PROFIT - RSI high", analysis["pl_pct"]))
        elif analysis["signal"] in ["STRONG BUY", "BUY"]:
            hold_recs.append((ticker, "STRONG - Hold or buy more", analysis["pl_pct"]))

    if sell_recs:
        print("\nSELL ACTIONS:")
        for t, action, pl in sell_recs:
            print(f"  {t}: {action} ({pl:+.1f}% P/L)")
    else:
        print("\nNo sell recommendations.")

    if hold_recs:
        print("\nHOLD ACTIONS:")
        for t, action, pl in hold_recs:
            print(f"  {t}: {action} ({pl:+.1f}% P/L)")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    run_advisor()