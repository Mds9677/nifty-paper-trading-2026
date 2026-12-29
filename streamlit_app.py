
import streamlit as st
import pandas as pd
from datetime import datetime
from supabase import create_client

st.set_page_config(page_title="NIFTY SMART TRADER", layout="wide")

# SUPABASE CONNECTION
try:
    supabase = create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"]
    )
    connection_ok = True
except Exception as e:
    connection_ok = False
    st.error("Database Connection Error")
    st.code(str(e))

if not connection_ok:
    st.stop()

# SESSION STATE
if "open_trade" not in st.session_state:
    st.session_state.open_trade = None

if "signals" not in st.session_state:
    st.session_state.signals = {}

if "trade_counter" not in st.session_state:
    st.session_state.trade_counter = 0


# DATABASE HISTORY
def get_history():
    result = (
        supabase.table("paper_trades")
        .select("*")
        .order("id", desc=True)
        .execute()
    )
    return result.data or []


def save_trade(trade, exit_price, reason):
    pnl = (exit_price - trade["entry"]) * trade["quantity"]

    record = {
        "symbol": trade["symbol"],
        "entry": trade["entry"],
        "sl": trade["sl"],
        "target": trade["target"],
        "quantity": trade["quantity"],
        "exit_price": exit_price,
        "pnl": pnl,
        "reason": reason,
        "close_time": datetime.now().astimezone().isoformat()
    }

    supabase.table("paper_trades").insert(record).execute()
    return pnl


# CANDLE INPUT
def parse_candles(raw):
    rows = []

    for line in raw.strip().splitlines():
        if not line.strip():
            continue

        values = [float(x.strip()) for x in line.split(",")]

        if len(values) != 4:
            raise ValueError("Use Open,High,Low,Close format")

        o, h, l, c = values

        if h < max(o, c, l) or l > min(o, c, h):
            raise ValueError("Invalid candle High/Low")

        rows.append({
            "Open": o,
            "High": h,
            "Low": l,
            "Close": c
        })

    return pd.DataFrame(rows)


# BUY STRATEGY
def analyse(df, symbol):
    if len(df) < 4:
        return None

    for second in range(len(df) - 1, 1, -1):
        first = second - 1

        c1 = df.iloc[first]
        c2 = df.iloc[second]

        if c1["Close"] <= c1["Open"]:
            continue

        if c2["Close"] <= c2["Open"]:
            continue

        if c2["Close"] <= c1["High"]:
            continue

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

        return {
            "symbol": symbol,
            "entry": entry,
            "sl": sl,
            "target": entry + (risk * 2),
            "risk": risk,
            "red_count": red_count
        }

    return None


# HEADER
st.title("📈 NIFTY SMART TRADER")
st.caption("BUY Signals | Paper Trading | Supabase Database")

st.success("Database Connected Successfully")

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

# CANDLE INPUT
st.subheader("1. Option Candles")
st.write("ஒவ்வொரு வரியிலும் Open,High,Low,Close கொடுக்கவும்.")

ce_text = st.text_area(
    "NIFTY CE Candles",
    height=130,
    placeholder="100,101,98,99\n99,100,96,97\n97,98,94,95\n95,99,95,98\n98,103,97,102"
)

pe_text = st.text_area(
    "NIFTY PE Candles",
    height=130,
    placeholder="100,101,98,99\n99,100,96,97\n97,98,94,95\n95,99,95,98\n98,103,97,102"
)

if st.button("ANALYSE CE + PE", type="primary"):
    try:
        ce_df = parse_candles(ce_text)
        pe_df = parse_candles(pe_text)

        st.session_state.signals = {
            "CE": analyse(ce_df, "CE"),
            "PE": analyse(pe_df, "PE")
        }

    except Exception as e:
        st.error(f"Input Error: {e}")


# SIGNAL DISPLAY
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
                f"Risk: ₹{signal['risk']:.2f} | RR: 1:2"
            )
        else:
            st.warning(f"{symbol}: No BUY Signal")


# PAPER TRADE ENTRY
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
                "quantity": int(quantity)
            }

            st.rerun()
    else:
        st.info("முதலில் BUY Signal உருவாக்குங்கள்.")


# OPEN TRADE AND AUTO CLOSE
trade = st.session_state.open_trade

if trade is not None:
    st.divider()
    st.subheader("4. Open Paper Trade")

    st.write(f"Symbol: {trade['symbol']}")
    st.write(f"Entry: ₹{trade['entry']:.2f}")
    st.write(f"Stop Loss: ₹{trade['sl']:.2f}")
    st.write(f"Target: ₹{trade['target']:.2f}")
    st.write(f"Quantity: {trade['quantity']}")

    current_price = st.number_input(
        "Current Option Price (Manual)",
        min_value=0.0,
        value=float(trade["entry"]),
        step=0.05,
        key=f"price_{trade['id']}"
    )

    reason = None

    if current_price <= trade["sl"]:
        reason = "STOP LOSS HIT"
    elif current_price >= trade["target"]:
        reason = "TARGET HIT"

    if reason:
        try:
            pnl = save_trade(trade, float(current_price), reason)

            st.session_state.open_trade = None
            st.session_state.last_closed = {
                "reason": reason,
                "pnl": pnl
            }

            st.rerun()

        except Exception as e:
            st.error(f"Trade Save Error: {e}")

    else:
        pnl = (
            current_price - trade["entry"]
        ) * trade["quantity"]

        st.metric("Running P&L", f"₹{pnl:.2f}")

        if st.button("CLOSE PAPER TRADE"):
            try:
                pnl = save_trade(
                    trade,
                    float(current_price),
                    "MANUAL CLOSE"
                )

                st.session_state.open_trade = None
                st.session_state.last_closed = {
                    "reason": "MANUAL CLOSE",
                    "pnl": pnl
                }

                st.rerun()

            except Exception as e:
                st.error(f"Trade Save Error: {e}")


# LAST CLOSED TRADE
if st.session_state.get("last_closed"):
    closed = st.session_state.last_closed
    st.success(closed["reason"])
    st.metric("Closed Trade P&L", f"₹{closed['pnl']:.2f}")


# ACCOUNT SUMMARY AND HISTORY
st.divider()
st.subheader("5. Account Summary")

try:
    history = get_history()

    total_pnl = sum(float(t["pnl"]) for t in history)
    balance = starting_balance + total_pnl

    a, b, c = st.columns(3)
    a.metric("Virtual Balance", f"₹{balance:.2f}")
    b.metric("Total P&L", f"₹{total_pnl:.2f}")
    c.metric("Completed Trades", len(history))

    st.subheader("6. Trade History")

    if history:
        df_history = pd.DataFrame(history)
        st.dataframe(df_history, use_container_width=True)

        st.download_button(
            "Download Trade History",
            df_history.to_csv(index=False).encode("utf-8"),
            "nifty_trade_history.csv",
            "text/csv"
        )
    else:
        st.info("இன்னும் Trade History இல்லை.")

except Exception as e:
    st.error(f"Database Read Error: {e}")
