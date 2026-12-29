
import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="NIFTY SMART TRADER", layout="wide")

# ---------------- SESSION STATE ----------------
defaults = {
    "balance": 100000.0,
    "trades": [],
    "open_trade": None,
    "signals": {},
    "selected_signal": None,
    "market_price": 0.0,
    "trade_counter": 0
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ---------------- STRATEGY ----------------
def parse_candles(raw):
    rows = []
    for line in raw.strip().splitlines():
        if not line.strip():
            continue
        values = [float(x.strip()) for x in line.split(",")]
        if len(values) != 4:
            raise ValueError("ஒவ்வொரு வரியிலும் Open,High,Low,Close இருக்க வேண்டும்.")
        o, h, l, c = values
        if h < max(o, c, l) or l > min(o, c, h):
            raise ValueError("Candle High / Low சரிபார்க்கவும்.")
        rows.append({
            "Open": o, "High": h, "Low": l, "Close": c
        })
    return pd.DataFrame(rows)


def analyse(df, symbol):
    if len(df) < 4:
        return None

    # கடைசி இரண்டு மெழுகுவர்த்திகள் பச்சையாக இருக்க வேண்டும்
    for second in range(len(df) - 1, 1, -1):
        first = second - 1

        c1 = df.iloc[first]
        c2 = df.iloc[second]

        if not (c1["Close"] > c1["Open"]):
            continue
        if not (c2["Close"] > c2["Open"]):
            continue
        if not (c2["Close"] > c1["High"]):
            continue

        # முதல் பச்சை candle-க்கு முன் தொடர்ச்சியான சிவப்பு candles
        red_start = first - 1
        while red_start >= 0:
            candle = df.iloc[red_start]
            if candle["Close"] < candle["Open"]:
                red_start -= 1
            else:
                break

        red_start += 1
        red_count = first - red_start

        if red_count < 2:
            continue

        red_candles = df.iloc[red_start:first]
        entry = float(c2["Close"])
        sl = float(red_candles["Low"].min())
        risk = entry - sl

        if risk <= 0:
            continue

        target = entry + (risk * 2)

        return {
            "symbol": symbol,
            "entry": entry,
            "sl": sl,
            "target": target,
            "risk": risk,
            "red_count": red_count
        }

    return None


# ---------------- HEADER ----------------
st.title("📈 NIFTY SMART TRADER")
st.caption("Manual Candle Input | BUY Signals | Paper Trading")

st.info(
    "இது Manual Testing App. Live Market Data அல்லது "
    "Dhan Order Connection இதில் இல்லை."
)

# ---------------- SETTINGS ----------------
st.sidebar.header("Settings")
quantity = st.sidebar.number_input(
    "Quantity (Units)",
    min_value=1,
    value=1,
    step=1
)

starting_balance = st.sidebar.number_input(
    "Starting Balance",
    min_value=1000.0,
    value=100000.0,
    step=1000.0
)

if st.sidebar.button("Reset Paper Account"):
    st.session_state.balance = float(starting_balance)
    st.session_state.trades = []
    st.session_state.open_trade = None
    st.session_state.signals = {}
    st.session_state.selected_signal = None
    st.session_state.market_price = 0.0
    st.rerun()


# ---------------- CANDLE INPUT ----------------
st.subheader("1. NIFTY Option Candles")

st.write("ஒவ்வொரு வரியிலும்: Open,High,Low,Close")

ce_text = st.text_area(
    "NIFTY CE Candles",
    height=150,
    placeholder="100,101,98,99\n99,100,96,97\n97,98,94,95\n95,99,95,98\n98,103,97,102"
)

pe_text = st.text_area(
    "NIFTY PE Candles",
    height=150,
    placeholder="100,101,98,99\n99,100,96,97\n97,98,94,95\n95,99,95,98\n98,103,97,102"
)

if st.button("ANALYSE CE + PE", type="primary"):
    try:
        ce_df = parse_candles(ce_text)
        pe_df = parse_candles(pe_text)

        ce_signal = analyse(ce_df, "CE")
        pe_signal = analyse(pe_df, "PE")

        st.session_state.signals = {
            "CE": ce_signal,
            "PE": pe_signal
        }

    except Exception as e:
        st.error(f"Input Error: {e}")


# ---------------- SIGNAL DISPLAY ----------------
if st.session_state.signals:
    st.subheader("2. BUY Signals")

    for symbol in ["CE", "PE"]:
        signal = st.session_state.signals.get(symbol)

        if signal:
            st.success(f"{symbol} BUY SIGNAL")
            a, b, c = st.columns(3)
            a.metric("Entry", f"₹{signal['entry']:.2f}")
            b.metric("Stop Loss", f"₹{signal['sl']:.2f}")
            c.metric("Target", f"₹{signal['target']:.2f}")

            st.write(
                f"Red Candles: {signal['red_count']} | "
                f"Risk: ₹{signal['risk']:.2f} | "
                "Risk Reward: 1:2"
            )
        else:
            st.warning(f"{symbol}: No BUY Signal")


# ---------------- OPEN PAPER TRADE ----------------
st.subheader("3. Paper Trading")

if st.session_state.open_trade is None:
    available = [
        s for s in ["CE", "PE"]
        if st.session_state.signals.get(s) is not None
    ]

    if available:
        selected = st.selectbox("Select Signal", available)

        if st.button("BUY - PAPER TRADE"):
            signal = st.session_state.signals[selected]

            st.session_state.trade_counter += 1
            st.session_state.open_trade = {
                "id": st.session_state.trade_counter,
                "symbol": selected,
                "entry": signal["entry"],
                "sl": signal["sl"],
                "target": signal["target"],
                "quantity": int(quantity),
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

            st.session_state.market_price = float(signal["entry"])
            st.rerun()

    else:
        st.info("முதலில் CE அல்லது PE BUY Signal உருவாக்குங்கள்.")


# ---------------- AUTO CLOSE ----------------
trade = st.session_state.open_trade

if trade is not None:
    st.divider()
    st.subheader("4. Open Paper Trade")

    st.write(f"Trade: {trade['symbol']}")
    st.write(f"Entry: ₹{trade['entry']:.2f}")
    st.write(f"Stop Loss: ₹{trade['sl']:.2f}")
    st.write(f"Target: ₹{trade['target']:.2f}")
    st.write(f"Quantity: {trade['quantity']}")

    current_price = st.number_input(
        "Current Option Price (Manual)",
        min_value=0.0,
        value=float(st.session_state.market_price),
        step=0.05,
        key="market_price"
    )

    # தானாகவே SL அல்லது Target அடைந்தால் Close
    exit_reason = None

    if current_price <= trade["sl"]:
        exit_reason = "STOP LOSS HIT"
    elif current_price >= trade["target"]:
        exit_reason = "TARGET HIT"

    if exit_reason:
        exit_price = float(current_price)
        pnl = (exit_price - trade["entry"]) * trade["quantity"]

        closed_trade = {
            **trade,
            "exit": exit_price,
            "pnl": pnl,
            "reason": exit_reason,
            "close_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        st.session_state.trades.append(closed_trade)
        st.session_state.balance += pnl
        st.session_state.open_trade = None

        st.session_state.last_closed = closed_trade
        st.rerun()

    else:
        pnl = (current_price - trade["entry"]) * trade["quantity"]

        st.metric("Running P&L", f"₹{pnl:.2f}")

        if st.button("CLOSE PAPER TRADE"):
            exit_price = float(current_price)
            pnl = (exit_price - trade["entry"]) * trade["quantity"]

            closed_trade = {
                **trade,
                "exit": exit_price,
                "pnl": pnl,
                "reason": "MANUAL CLOSE",
                "close_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

            st.session_state.trades.append(closed_trade)
            st.session_state.balance += pnl
            st.session_state.open_trade = None
            st.session_state.last_closed = closed_trade
            st.rerun()


# ---------------- LAST CLOSED TRADE ----------------
if st.session_state.get("last_closed"):
    closed = st.session_state.last_closed
    st.success(f"{closed['reason']} — Trade Automatically / Manually Closed")
    st.metric("Closed Trade P&L", f"₹{closed['pnl']:.2f}")


# ---------------- ACCOUNT SUMMARY ----------------
st.divider()
st.subheader("5. Account Summary")

total_pnl = sum(t["pnl"] for t in st.session_state.trades)

a, b, c = st.columns(3)
a.metric("Virtual Balance", f"₹{st.session_state.balance:.2f}")
b.metric("Total P&L", f"₹{total_pnl:.2f}")
c.metric("Completed Trades", len(st.session_state.trades))


# ---------------- TRADE HISTORY ----------------
st.subheader("6. Trade History")

if st.session_state.trades:
    history = pd.DataFrame(st.session_state.trades)
    st.dataframe(history, use_container_width=True)

    csv = history.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download Trade History",
        data=csv,
        file_name="nifty_trade_history.csv",
        mime="text/csv"
    )
else:
    st.info("இன்னும் Trade History இல்லை.")
