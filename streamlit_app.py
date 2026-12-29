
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
st.caption("CE + PE BUY | Multiple Paper Trading | Supabase")

# ---------------- SUPABASE CONNECTION ----------------

try:
    supabase = create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"]
    )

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

    # Prevent duplicate open trade for same option
    existing = (
        supabase.table("paper_trades")
        .select("id")
        .eq("symbol", symbol)
        .eq("status", "OPEN")
        .limit(1)
        .execute()
    )

    if existing.data:
        raise Exception(
            f"{symbol} already has an open trade. Close it first."
        )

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

            values = [
                float(x.strip())
                for x in line.split(",")
            ]

            if len(values) != 4:
                return None

            o, h, l, c = values

            if h < max(o, c, l) or l > min(o, c, h):
                return None

            candles.append({
                "open": o,
                "high": h,
                "low": l,
                "close": c
            })

        if len(candles) < 4:
            return None

        # Find latest valid pattern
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

            while (
                j >= 0
                and candles[j]["close"] < candles[j]["open"]
            ):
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


# ---------------- OPEN CE + PE TRADES ----------------

st.divider()
st.subheader("🟢 Open Paper Trades")

open_trades = get_open_trades()

if open_trades:

    for trade in open_trades:

        trade_id = trade["id"]

        with st.container(border=True):

            st.markdown(
                f'### 🟢 {trade["symbol"]} | Trade #{trade_id}'
            )

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Entry",
                f'₹{float(trade["entry"]):.2f}'
            )

            c2.metric(
                "Stop Loss",
                f'₹{float(trade["sl"]):.2f}'
            )

            c3.metric(
                "Target",
                f'₹{float(trade["target"]):.2f}'
            )

            current_price = st.number_input(
                f'{trade["symbol"]} Current Price',
                min_value=0.0,
                value=float(trade["entry"]),
                step=0.05,
                key=f"price_{trade_id}"
            )

            if st.button(
                f'Update {trade["symbol"]}',
                key=f"update_{trade_id}"
            ):

                reason = None
                exit_price = None

                if current_price >= float(trade["target"]):

                    reason = "TARGET HIT"
                    exit_price = float(trade["target"])

                elif current_price <= float(trade["sl"]):

                    reason = "STOP LOSS HIT"
                    exit_price = float(trade["sl"])

                if reason:

                    pnl = close_trade(
                        trade,
                        exit_price,
                        reason
                    )

                    if pnl >= 0:
                        st.success(
                            f"{reason} | Profit ₹{pnl:.2f}"
                        )
                    else:
                        st.error(
                            f"{reason} | Loss ₹{pnl:.2f}"
                        )

                    st.rerun()

                else:
                    st.info("Trade is still OPEN")

else:
    st.info("No Open Paper Trades")


# ---------------- NEW CE / PE SIGNAL ----------------

st.divider()
st.subheader("🔍 New BUY Signal")

symbol = st.selectbox(
    "Select Option",
    ["NIFTY CE", "NIFTY PE"],
    key="new_symbol"
)

candle_text = st.text_area(
    "Completed 1-minute candles (Open,High,Low,Close)",
    height=160,
    placeholder=(
        "100,101,98,99\n"
        "99,100,96,97\n"
        "97,98,94,95\n"
        "95,99,95,98\n"
        "98,103,97,102"
    ),
    key="new_candles"
)

quantity = st.number_input(
    "Quantity (units)",
    min_value=1,
    value=1,
    step=1,
    key="new_quantity"
)


if st.button("Analyse", key="analyse_button"):

    signal = analyse(candle_text)

    if signal:

        st.session_state["new_signal"] = signal
        st.session_state["new_signal_symbol"] = symbol

        st.success("BUY SIGNAL FOUND")

    else:

        st.session_state.pop("new_signal", None)
        st.session_state.pop("new_signal_symbol", None)

        st.warning("No BUY Signal Found")


# ---------------- SIGNAL DETAILS + SAVE ----------------

if "new_signal" in st.session_state:

    signal = st.session_state["new_signal"]

    signal_symbol = st.session_state["new_signal_symbol"]

    st.subheader("Paper Trade Entry")

    st.write("Symbol:", signal_symbol)

    a, b, c = st.columns(3)

    a.metric(
        "Entry",
        f'₹{signal["entry"]:.2f}'
    )

    b.metric(
        "Stop Loss",
        f'₹{signal["sl"]:.2f}'
    )

    c.metric(
        "Target",
        f'₹{signal["target"]:.2f}'
    )

    if st.button(
        "Open Paper Trade",
        key="open_paper_trade_button"
    ):

        try:

            save_open_trade(
                signal_symbol,
                signal["entry"],
                signal["sl"],
                signal["target"],
                quantity
            )

            st.session_state.pop("new_signal", None)
            st.session_state.pop("new_signal_symbol", None)

            st.success(
                f"{signal_symbol} Saved Successfully"
            )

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

a.metric(
    "Starting Balance",
    f"₹{starting_balance:,.2f}"
)

b.metric(
    "Total P&L",
    f"₹{total_pnl:,.2f}"
)

c.metric(
    "Account Balance",
    f"₹{balance:,.2f}"
)


# ---------------- TRADE HISTORY ----------------

st.divider()
st.subheader("📋 Trade History")

if history:

    df = pd.DataFrame(history)

    columns = [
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

    df = df[
        [col for col in columns if col in df.columns]
    ]

    st.dataframe(
        df,
        use_container_width=True
    )

    csv = df.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Trade History",
        csv,
        "nifty_trade_history.csv",
        "text/csv"
    )

else:

    st.info("No Closed Trades Yet")
