
import streamlit as st
import pandas as pd
from datetime import datetime
from supabase import create_client

st.set_page_config(
    page_title="NIFTY SMART TRADER",
    page_icon="📈",
    layout="wide"
)

st.title("📈 NIFTY SMART TRADER")
st.caption("CE / PE BUY • Paper Trading • Supabase Database")

# ---------------- SUPABASE CONNECTION ----------------

try:
    supabase = create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"]
    )
    supabase.table("paper_trades").select("id").limit(1).execute()
    db_ok = True
except Exception as e:
    db_ok = False
    st.error(f"Database Connection Error: {e}")

if not db_ok:
    st.stop()

st.success("Database Connected Successfully")

# ---------------- DATABASE FUNCTIONS ----------------

def get_open_trade():
    result = (
        supabase.table("paper_trades")
        .select("*")
        .eq("status", "OPEN")
        .order("id", desc=True)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


def get_trade_history():
    result = (
        supabase.table("paper_trades")
        .select("*")
        .eq("status", "CLOSED")
        .order("id", desc=True)
        .execute()
    )
    return result.data or []


def save_open_trade(symbol, entry, sl, target, quantity):
    data = {
        "symbol": symbol,
        "entry": float(entry),
        "sl": float(sl),
        "target": float(target),
        "quantity": int(quantity),
        "status": "OPEN"
    }

    result = (
        supabase.table("paper_trades")
        .insert(data)
        .execute()
    )
    return result.data[0]


def close_trade(trade, exit_price, reason):
    pnl = (
        float(exit_price) - float(trade["entry"])
    ) * int(trade["quantity"])

    supabase.table("paper_trades").update({
        "exit_price": float(exit_price),
        "pnl": float(pnl),
        "reason": reason,
        "close_time": datetime.now().isoformat(),
        "status": "CLOSED"
    }).eq("id", trade["id"]).eq("status", "OPEN").execute()

    return pnl


# ---------------- STRATEGY ----------------

def analyse(candle_text):
    try:
        lines = [
            line.strip()
            for line in candle_text.strip().splitlines()
            if line.strip()
        ]

        candles = []

        for line in lines:
            values = [float(x.strip()) for x in line.split(",")]
            if len(values) != 4:
                return None

            o, h, l, c = values
            candles.append({
                "open": o,
                "high": h,
                "low": l,
                "close": c
            })

        if len(candles) < 4:
            return None

        # Find the latest completed candle pattern
        for i in range(len(candles) - 1, 2, -1):
            second_green = candles[i]
            first_green = candles[i - 1]

            if not (
                second_green["close"] > second_green["open"]
                and first_green["close"] > first_green["open"]
                and second_green["close"] > first_green["high"]
            ):
                continue

            j = i - 2
            red_lows = []

            while j >= 0 and candles[j]["close"] < candles[j]["open"]:
                red_lows.append(candles[j]["low"])
                j -= 1

            if len(red_lows) >= 2:
                entry = second_green["close"]
                sl = min(red_lows)
                risk = entry - sl

                if risk <= 0:
                    continue

                target = entry + (risk * 2)

                return {
                    "entry": entry,
                    "sl": sl,
                    "target": target
                }

        return None

    except Exception:
        return None


# ---------------- OPEN TRADE ----------------

open_trade = get_open_trade()

if open_trade:
    st.subheader("🟢 Open Paper Trade")

    c1, c2, c3 = st.columns(3)
    c1.metric("Symbol", open_trade["symbol"])
    c2.metric("Entry", f'₹{float(open_trade["entry"]):.2f}')
    c3.metric("Stop Loss", f'₹{float(open_trade["sl"]):.2f}')

    st.metric("Target", f'₹{float(open_trade["target"]):.2f}')

    current_price = st.number_input(
        "Current Price",
        min_value=0.0,
        value=float(open_trade["entry"]),
        step=0.05,
        key="current_price"
    )

    if st.button("Update Price"):
        entry = float(open_trade["entry"])
        sl = float(open_trade["sl"])
        target = float(open_trade["target"])

        reason = None
        exit_price = None

        if current_price >= target:
            reason = "TARGET HIT"
            exit_price = target

        elif current_price <= sl:
            reason = "STOP LOSS HIT"
            exit_price = sl

        if reason:
            pnl = close_trade(open_trade, exit_price, reason)

            if pnl >= 0:
                st.success(f"{reason} — Profit ₹{pnl:.2f}")
            else:
                st.error(f"{reason} — Loss ₹{pnl:.2f}")

            st.rerun()
        else:
            st.info("Trade is still OPEN")

else:
    st.info("No Open Paper Trade")

# ---------------- NEW SIGNAL ----------------

st.divider()
st.subheader("🔍 Candle Analysis")

symbol = st.selectbox("Select Option", ["NIFTY CE", "NIFTY PE"])

candle_text = st.text_area(
    "Enter completed 1-minute candles (Open,High,Low,Close)",
    height=160,
    placeholder="100,101,98,99\n99,100,96,97\n97,98,94,95\n95,99,95,98\n98,103,97,102"
)

quantity = st.number_input(
    "Quantity (units)",
    min_value=1,
    value=1,
    step=1
)

if st.button("Analyse"):
    signal = analyse(candle_text)

    if signal:
        st.session_state["signal"] = signal
        st.session_state["signal_symbol"] = symbol
        st.success("BUY SIGNAL FOUND")
        st.metric("Entry", f'₹{signal["entry"]:.2f}')
        st.metric("Stop Loss", f'₹{signal["sl"]:.2f}')
        st.metric("Target", f'₹{signal["target"]:.2f}')
    else:
        st.session_state.pop("signal", None)
        st.session_state.pop("signal_symbol", None)
        st.warning("No BUY Signal Found")

# ---------------- OPEN NEW PAPER TRADE ----------------

if "signal" in st.session_state and not open_trade:
    signal = st.session_state["signal"]

    st.subheader("Paper Trade Entry")

    st.write("Symbol:", st.session_state["signal_symbol"])
    st.write("Entry:", signal["entry"])
    st.write("SL:", signal["sl"])
    st.write("Target:", signal["target"])

    if st.button("Open Paper Trade"):
        try:
            saved = save_open_trade(
                st.session_state["signal_symbol"],
                signal["entry"],
                signal["sl"],
                signal["target"],
                quantity
            )

            st.session_state.pop("signal", None)
            st.session_state.pop("signal_symbol", None)

            st.success("Paper Trade Saved Successfully")
            st.rerun()

        except Exception as e:
            st.error(f"Trade Save Error: {e}")

# ---------------- ACCOUNT SUMMARY ----------------

st.divider()
st.subheader("💰 Account Summary")

history = get_trade_history()

total_pnl = sum(
    float(t.get("pnl") or 0)
    for t in history
)

starting_balance = 100000.0
balance = starting_balance + total_pnl

a, b, c = st.columns(3)
a.metric("Starting Balance", f"₹{starting_balance:,.2f}")
b.metric("Total P&L", f"₹{total_pnl:,.2f}")
c.metric("Account Balance", f"₹{balance:,.2f}")

# ---------------- TRADE HISTORY ----------------

st.divider()
st.subheader("📋 Trade History")

if history:
    df = pd.DataFrame(history)

    columns = [
        "id", "symbol", "entry", "sl", "target",
        "quantity", "exit_price", "pnl", "reason",
        "trade_time", "close_time"
    ]

    df = df[[c for c in columns if c in df.columns]]

    st.dataframe(df, use_container_width=True)

    csv = df.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Trade History",
        csv,
        "nifty_trade_history.csv",
        "text/csv"
    )
else:
    st.info("No Closed Trades Yet")
