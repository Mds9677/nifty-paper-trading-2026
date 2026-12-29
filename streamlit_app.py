
import streamlit as st
import pandas as pd
from supabase import create_client
from datetime import datetime

# ---------------- PAGE SETTINGS ----------------

st.set_page_config(
    page_title="NIFTY SMART TRADER",
    page_icon="📈",
    layout="wide"
)

st.title("📈 NIFTY SMART TRADER")
st.caption("CE + PE BUY | Multiple Paper Trading | Supabase")

# ---------------- SUPABASE CONNECTION ----------------

try:
    SUPABASE_URL = st.secrets["SUPABASE_URL"]
    SUPABASE_KEY = st.secrets["SUPABASE_KEY"]
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    supabase.table("paper_trades").select("id").limit(1).execute()
    st.success("Database Connected Successfully")
except Exception as e:
    st.error(f"Database Connection Error: {e}")
    st.stop()


# ---------------- DATABASE FUNCTIONS ----------------

def get_open_trades():
    result = (
        supabase.table("paper_trades")
        .select("*")
        .eq("status", "OPEN")
        .order("id", desc=True)
        .execute()
    )
    return result.data or []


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
    existing = (
        supabase.table("paper_trades")
        .select("id")
        .eq("symbol", symbol)
        .eq("status", "OPEN")
        .execute()
    )

    if existing.data:
        raise Exception(f"{symbol} already has an OPEN trade.")

    supabase.table("paper_trades").insert({
        "symbol": symbol,
        "entry": float(entry),
        "sl": float(sl),
        "target": float(target),
        "quantity": int(quantity),
        "status": "OPEN"
    }).execute()


def close_trade(trade_id, exit_price, reason):
    trade_result = (
        supabase.table("paper_trades")
        .select("*")
        .eq("id", trade_id)
        .eq("status", "OPEN")
        .single()
        .execute()
    )

    trade = trade_result.data

    pnl = (
        float(exit_price) - float(trade["entry"])
    ) * int(trade["quantity"])

    supabase.table("paper_trades").update({
        "exit_price": float(exit_price),
        "pnl": float(pnl),
        "reason": reason,
        "status": "CLOSED",
        "close_time": datetime.now().astimezone().isoformat()
    }).eq("id", trade_id).eq("status", "OPEN").execute()

    return pnl


# ---------------- STRATEGY ANALYSIS ----------------

def analyze_candles(candle_text):

    candles = []

    for line in candle_text.strip().splitlines():
        if not line.strip():
            continue

        values = [float(x.strip()) for x in line.split(",")]

        if len(values) != 4:
            raise ValueError(
                "Each candle must have Open,High,Low,Close"
            )

        o, h, l, c = values

        if l > min(o, c) or h < max(o, c) or h < l:
            raise ValueError("Invalid OHLC candle values.")

        candles.append({
            "open": o,
            "high": h,
            "low": l,
            "close": c
        })

    if len(candles) < 4:
        return None

    first_green = candles[-2]
    second_green = candles[-1]

    # Last two candles must be green
    if not (
        first_green["close"] > first_green["open"]
        and second_green["close"] > second_green["open"]
    ):
        return None

    # Second green close must exceed first green high
    if second_green["close"] <= first_green["high"]:
        return None

    # Find continuous red candles before the two green candles
    red_candles = []
    index = len(candles) - 3

    while index >= 0:
        candle = candles[index]

        if candle["close"] < candle["open"]:
            red_candles.append(candle)
            index -= 1
        else:
            break

    if len(red_candles) < 2:
        return None

    entry = second_green["close"]
    sl = min(candle["low"] for candle in red_candles)

    risk = entry - sl

    if risk <= 0:
        return None

    target = entry + (risk * 2)

    return {
        "entry": entry,
        "sl": sl,
        "target": target
    }


# ---------------- OPEN TRADES ----------------

st.divider()
st.subheader("🟢 Open Paper Trades")

try:
    open_trades = get_open_trades()

    if not open_trades:
        st.info("No Open Trades")

    for trade in open_trades:

        trade_id = trade["id"]
        symbol = trade["symbol"]
        entry = float(trade["entry"])
        sl = float(trade["sl"])
        target = float(trade["target"])
        quantity = int(trade["quantity"])

        st.markdown(f"### 🟢 {symbol} | Trade #{trade_id}")

        col1, col2, col3 = st.columns(3)

        col1.metric("Entry", f"₹{entry:.2f}")
        col2.metric("Stop Loss", f"₹{sl:.2f}")
        col3.metric("Target", f"₹{target:.2f}")

        current_price = st.number_input(
            f"{symbol} Current Price",
            min_value=0.0,
            value=entry,
            step=0.05,
            format="%.2f",
            key=f"price_{trade_id}"
        )

        # Calculate unrealized P&L for this individual trade
        live_pnl = (current_price - entry) * quantity

        pnl_col1, pnl_col2 = st.columns(2)

        pnl_col1.metric(
            "Current P&L",
            f"₹{live_pnl:.2f}",
            delta=f"₹{live_pnl:.2f}"
        )

        pnl_col2.metric(
            "Quantity (Units)",
            str(quantity)
        )

        if st.button(
            f"Update {symbol} Trade #{trade_id}",
            key=f"update_{trade_id}"
        ):

            try:
                if current_price >= target:
                    closed_pnl = close_trade(
                        trade_id, current_price, "TARGET HIT"
                    )
                    st.success(
                        f"TARGET HIT! Trade Closed. P&L: ₹{closed_pnl:.2f}"
                    )

                elif current_price <= sl:
                    closed_pnl = close_trade(
                        trade_id, current_price, "STOP LOSS HIT"
                    )
                    st.warning(
                        f"STOP LOSS HIT! Trade Closed. P&L: ₹{closed_pnl:.2f}"
                    )

                else:
                    st.info(
                        f"Trade is still OPEN. Current P&L: ₹{live_pnl:.2f}"
                    )

            except Exception as e:
                st.error(f"Trade Update Error: {e}")

            st.rerun()

        st.divider()

except Exception as e:
    st.error(f"Open Trades Error: {e}")


# ---------------- NEW BUY SIGNAL ----------------

st.subheader("🔍 New BUY Signal")

symbol = st.selectbox(
    "Select Option",
    ["NIFTY CE", "NIFTY PE"]
)

candle_text = st.text_area(
    "Completed 1-minute candles (Open,High,Low,Close)",
    height=180,
    placeholder="100,101,98,99\n99,100,96,97\n97,98,94,95\n95,99,95,98\n98,103,97,102"
)

quantity = st.number_input(
    "Quantity (units)",
    min_value=1,
    value=1,
    step=1
)

if st.button("🔍 ANALYZE", use_container_width=True):

    try:
        signal = analyze_candles(candle_text)

        if signal:
            st.session_state["new_signal"] = signal
            st.session_state["new_signal_symbol"] = symbol
            st.success("BUY SIGNAL FOUND")
        else:
            st.session_state.pop("new_signal", None)
            st.session_state.pop("new_signal_symbol", None)
            st.warning("No BUY Signal Found")

    except Exception as e:
        st.error(f"Analysis Error: {e}")


# ---------------- PAPER TRADE ENTRY ----------------

if "new_signal" in st.session_state:

    signal = st.session_state["new_signal"]
    signal_symbol = st.session_state["new_signal_symbol"]

    st.subheader("📌 Paper Trade Entry")

    st.write(f"**Symbol:** {signal_symbol}")

    col1, col2, col3 = st.columns(3)

    col1.metric("Entry", f"₹{signal['entry']:.2f}")
    col2.metric("Stop Loss", f"₹{signal['sl']:.2f}")
    col3.metric("Target", f"₹{signal['target']:.2f}")

    if st.button("🟢 OPEN PAPER TRADE", use_container_width=True):

        try:
            save_open_trade(
                signal_symbol,
                signal["entry"],
                signal["sl"],
                signal["target"],
                quantity
            )

            st.success("Paper Trade Saved Successfully")

            st.session_state.pop("new_signal", None)
            st.session_state.pop("new_signal_symbol", None)

            st.rerun()

        except Exception as e:
            st.error(f"Trade Save Error: {e}")


# ---------------- ACCOUNT SUMMARY ----------------

st.divider()
st.subheader("💰 Account Summary")

try:
    history = get_trade_history()

    total_pnl = sum(
        float(t.get("pnl") or 0)
        for t in history
    )

    starting_balance = 100000.0
    account_balance = starting_balance + total_pnl

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Starting Balance",
        f"₹{starting_balance:,.2f}"
    )

    col2.metric(
        "Total Realized P&L",
        f"₹{total_pnl:,.2f}"
    )

    col3.metric(
        "Account Balance",
        f"₹{account_balance:,.2f}"
    )

except Exception as e:
    st.error(f"Account Summary Error: {e}")


# ---------------- TRADE HISTORY ----------------

st.divider()
st.subheader("📋 Trade History")

try:
    history = get_trade_history()

    if history:
        df = pd.DataFrame(history)

        display_columns = [
            "id",
            "symbol",
            "entry",
            "sl",
            "target",
            "quantity",
            "exit_price",
            "pnl",
            "reason",
            "trade_time",
            "close_time"
        ]

        available_columns = [
            c for c in display_columns if c in df.columns
        ]

        st.dataframe(
            df[available_columns],
            use_container_width=True,
            hide_index=True
        )

        csv = df[available_columns].to_csv(index=False).encode("utf-8")

        st.download_button(
            "⬇️ Download Trade History",
            data=csv,
            file_name="nifty_trade_history.csv",
            mime="text/csv"
        )

    else:
        st.info("No Closed Trades Yet")

except Exception as e:
    st.error(f"Trade History Error: {e}")
