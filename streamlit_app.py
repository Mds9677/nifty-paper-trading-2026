
import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(
    page_title="NIFTY SMART TRADER V3",
    page_icon="📈",
    layout="wide"
)

# SESSION DATA
if "balance" not in st.session_state:
    st.session_state.balance = 100000.0

if "trades" not in st.session_state:
    st.session_state.trades = []

if "open_trade" not in st.session_state:
    st.session_state.open_trade = None

if "used_signal" not in st.session_state:
    st.session_state.used_signal = None

st.title("📈 NIFTY SMART TRADER V3")
st.caption("CE + PE | 1 Minute | Paper Trading")

st.success("PAPER MODE - REAL ORDERS DISABLED")
st.warning(
    "Manual candle data only. "
    "This app does not show live market prices."
)

# SETTINGS
st.sidebar.header("Trading Settings")

starting_balance = st.sidebar.number_input(
    "Starting Balance (₹)",
    min_value=1000,
    value=100000,
    step=1000
)

quantity = st.sidebar.number_input(
    "Quantity (units)",
    min_value=1,
    value=1
)

if not st.session_state.trades and st.session_state.open_trade is None:
    st.session_state.balance = float(starting_balance)

# STRATEGY
def analyse(df, symbol):

    required = ["open", "high", "low", "close"]

    for col in required:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    df = df.dropna(subset=required).reset_index(drop=True)

    if len(df) < 4:
        return None

    for i in range(2, len(df)):

        first_green = df.iloc[i - 1]
        second_green = df.iloc[i]

        if not (
            first_green["close"] > first_green["open"]
            and second_green["close"] > second_green["open"]
        ):
            continue

        if second_green["close"] <= first_green["high"]:
            continue

        j = i - 2
        red_count = 0
        swing_low = float("inf")

        while j >= 0:
            candle = df.iloc[j]

            if candle["close"] < candle["open"]:
                red_count += 1
                swing_low = min(
                    swing_low,
                    float(candle["low"])
                )
                j -= 1
            else:
                break

        if red_count >= 2:

            entry = float(second_green["close"])
            sl = swing_low
            risk = entry - sl

            if risk <= 0:
                continue

            return {
                "symbol": symbol,
                "time": str(i),
                "entry": entry,
                "sl": sl,
                "target": entry + (risk * 2),
                "red": red_count,
                "index": i
            }

    return None


# MANUAL CANDLE INPUT
st.header("📊 Enter Candle Data")

st.info(
    "ஒவ்வொரு வரியிலும்: "
    "Open, High, Low, Close "
    "இந்த வரிசையில் விலைகளை உள்ளிடவும்."
)

example = """100,101,98,99
99,100,96,97
97,98,94,95
95,99,95,98
98,103,97,102"""

ce_text = st.text_area(
    "NIFTY CE Candles",
    value="",
    height=150,
    placeholder=example
)

pe_text = st.text_area(
    "NIFTY PE Candles",
    value="",
    height=150,
    placeholder=example
)


def make_data(text):
    rows = []

    for line in text.strip().splitlines():
        values = line.replace(",", " ").split()

        if len(values) != 4:
            continue

        try:
            rows.append([
                float(x) for x in values
            ])
        except ValueError:
            continue

    return pd.DataFrame(
        rows,
        columns=["open", "high", "low", "close"]
    )


ce_signal = None
pe_signal = None

if st.button("ANALYSE CE + PE", type="primary"):

    ce_data = make_data(ce_text)
    pe_data = make_data(pe_text)

    ce_signal = analyse(ce_data, "NIFTY CE")
    pe_signal = analyse(pe_data, "NIFTY PE")

    st.session_state.ce_signal = ce_signal
    st.session_state.pe_signal = pe_signal

if "ce_signal" in st.session_state:
    ce_signal = st.session_state.ce_signal
    pe_signal = st.session_state.pe_signal

# SIGNAL DISPLAY
st.divider()
st.header("🔔 BUY Signals")

col1, col2 = st.columns(2)

def show_signal(col, signal, name):

    with col:
        st.subheader(name)

        if signal:
            st.success("BUY SIGNAL")

            st.metric("Entry", f"₹{signal['entry']:.2f}")
            st.metric("Stop Loss", f"₹{signal['sl']:.2f}")
            st.metric("Target", f"₹{signal['target']:.2f}")

            st.write("Red candles:", signal["red"])
        else:
            st.warning("WAIT - NO SIGNAL")

show_signal(col1, ce_signal, "NIFTY CE")
show_signal(col2, pe_signal, "NIFTY PE")

# PAPER TRADING
st.divider()
st.header("🟢 PAPER TRADING")

if st.session_state.open_trade is None:

    available = []

    if ce_signal:
        available.append(ce_signal)

    if pe_signal:
        available.append(pe_signal)

    if available:

        labels = [
            f"{s['symbol']} - ₹{s['entry']:.2f}"
            for s in available
        ]

        selected = st.selectbox(
            "Select BUY Signal",
            range(len(available)),
            format_func=lambda x: labels[x]
        )

        signal = available[selected]

        signal_id = (
            signal["symbol"],
            signal["time"],
            signal["index"]
        )

        if st.button("BUY - PAPER TRADE"):

            if signal_id == st.session_state.used_signal:
                st.error("Signal already used.")
            else:
                st.session_state.open_trade = {
                    "symbol": signal["symbol"],
                    "entry": signal["entry"],
                    "sl": signal["sl"],
                    "target": signal["target"],
                    "quantity": quantity,
                    "time": datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                }

                st.session_state.used_signal = signal_id
                st.rerun()

    else:
        st.info("No BUY signal. Enter candle data.")

else:

    trade = st.session_state.open_trade

    st.success("PAPER TRADE OPEN")

    st.write("Symbol:", trade["symbol"])
    st.write("Entry:", f"₹{trade['entry']:.2f}")
    st.write("Stop Loss:", f"₹{trade['sl']:.2f}")
    st.write("Target:", f"₹{trade['target']:.2f}")
    st.write("Quantity:", trade["quantity"])

    current_price = st.number_input(
        "Latest option price (manual)",
        min_value=0.0,
        value=float(trade["entry"]),
        step=0.05
    )

    pnl = (
        current_price - trade["entry"]
    ) * trade["quantity"]

    st.metric("Running P&L", f"₹{pnl:.2f}")

    if current_price <= trade["sl"]:
        st.error("STOP LOSS REACHED")

    elif current_price >= trade["target"]:
        st.success("TARGET REACHED")

    if st.button("CLOSE PAPER TRADE"):

        record = {
            "Symbol": trade["symbol"],
            "Entry": trade["entry"],
            "Exit": current_price,
            "Quantity": trade["quantity"],
            "P&L": round(pnl, 2),
            "Result": "PROFIT" if pnl > 0 else "LOSS",
            "Date": trade["time"]
        }

        st.session_state.trades.append(record)
        st.session_state.balance += pnl
        st.session_state.open_trade = None

        st.success("Trade Closed")
        st.rerun()

# ACCOUNT DASHBOARD
st.divider()
st.header("💰 PAPER ACCOUNT")

c1, c2, c3 = st.columns(3)

total = sum(
    t["P&L"] for t in st.session_state.trades
)

c1.metric(
    "Virtual Balance",
    f"₹{st.session_state.balance:,.2f}"
)

c2.metric(
    "Total P&L",
    f"₹{total:,.2f}"
)

c3.metric(
    "Completed Trades",
    len(st.session_state.trades)
)

# HISTORY
st.divider()
st.header("📜 TRADE HISTORY")

if st.session_state.trades:

    history = pd.DataFrame(
        st.session_state.trades
    )

    st.dataframe(
        history,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download History",
        history.to_csv(index=False),
        file_name="paper_history.csv",
        mime="text/csv"
    )

else:
    st.info("No completed trades yet.")

st.caption("NIFTY SMART TRADER V3 | PAPER TRADING ONLY")
