
import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(
    page_title="NIFTY SMART TRADER V2",
    page_icon="📈",
    layout="wide"
)

# ---------------- SESSION DATA ----------------

if "balance" not in st.session_state:
    st.session_state.balance = 100000.0

if "trades" not in st.session_state:
    st.session_state.trades = []

if "open_trade" not in st.session_state:
    st.session_state.open_trade = None

if "used_signal" not in st.session_state:
    st.session_state.used_signal = None

# ---------------- HEADER ----------------

st.title("📈 NIFTY SMART TRADER V2")
st.caption("1 Minute | CE + PE | Paper Trading Only")

st.success("PAPER MODE - REAL ORDERS DISABLED")

# ---------------- SETTINGS ----------------

st.sidebar.header("Trading Settings")

balance = st.sidebar.number_input(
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

st.sidebar.info("Risk Reward: 1 : 2")

if not st.session_state.trades and st.session_state.open_trade is None:
    st.session_state.balance = float(balance)

# ---------------- STRATEGY ----------------

def analyse(df, symbol):

    df = df.copy()

    required = ["open", "high", "low", "close"]

    for col in required:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    df = df.dropna(subset=required).reset_index(drop=True)

    if len(df) < 4:
        return None

    signals = []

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

        if red_count < 2:
            continue

        entry = float(second_green["close"])
        sl = swing_low
        risk = entry - sl

        if risk <= 0:
            continue

        target = entry + (risk * 2)

        candle_time = (
            str(df.iloc[i]["time"])
            if "time" in df.columns
            else str(i)
        )

        signals.append({
            "symbol": symbol,
            "time": candle_time,
            "entry": entry,
            "sl": sl,
            "target": target,
            "red": red_count,
            "index": i
        })

    if not signals:
        return None

    return signals[-1]


# ---------------- CSV UPLOAD ----------------

st.header("📊 Market Data")

st.write(
    "Upload completed 1-minute option candles. "
    "CE and PE files can be uploaded separately."
)

ce_file = st.file_uploader(
    "NIFTY CE CSV",
    type=["csv"],
    key="ce_upload"
)

pe_file = st.file_uploader(
    "NIFTY PE CSV",
    type=["csv"],
    key="pe_upload"
)


def read_csv(file):

    df = pd.read_csv(file)

    df.columns = [
        str(c).strip().lower()
        for c in df.columns
    ]

    required = ["open", "high", "low", "close"]

    missing = [
        c for c in required if c not in df.columns
    ]

    if missing:
        raise ValueError(
            "Missing columns: " + ", ".join(missing)
        )

    return df


ce_signal = None
pe_signal = None

if ce_file:

    try:
        ce_data = read_csv(ce_file)
        ce_signal = analyse(ce_data, "NIFTY CE")

        st.success(
            f"CE candles loaded: {len(ce_data)}"
        )

    except Exception as e:
        st.error(f"CE Error: {e}")

if pe_file:

    try:
        pe_data = read_csv(pe_file)
        pe_signal = analyse(pe_data, "NIFTY PE")

        st.success(
            f"PE candles loaded: {len(pe_data)}"
        )

    except Exception as e:
        st.error(f"PE Error: {e}")


# ---------------- SIGNAL DISPLAY ----------------

st.divider()
st.header("🔔 BUY Signals")

col1, col2 = st.columns(2)

def show_signal(col, signal, name):

    with col:

        st.subheader(name)

        if signal:

            st.success("BUY SIGNAL")

            st.metric(
                "Entry",
                f"₹{signal['entry']:.2f}"
            )

            st.metric(
                "Stop Loss",
                f"₹{signal['sl']:.2f}"
            )

            st.metric(
                "Target",
                f"₹{signal['target']:.2f}"
            )

            st.write(
                f"Red candles: {signal['red']}"
            )

        else:

            st.warning("WAIT - NO SIGNAL")


show_signal(col1, ce_signal, "NIFTY CE")
show_signal(col2, pe_signal, "NIFTY PE")


# ---------------- PAPER BUY ----------------

st.divider()
st.header("🟢 Paper Trading")

if st.session_state.open_trade is None:

    available = []

    if ce_signal:
        available.append(ce_signal)

    if pe_signal:
        available.append(pe_signal)

    if available:

        labels = [
            f"{s['symbol']} | Entry ₹{s['entry']:.2f}"
            for s in available
        ]

        selected = st.selectbox(
            "Select Signal",
            range(len(available)),
            format_func=lambda x: labels[x]
        )

        signal = available[selected]

        if st.button(
            "BUY - PAPER TRADE",
            type="primary"
        ):

            signal_id = (
                signal["symbol"],
                signal["time"],
                signal["index"]
            )

            if signal_id == st.session_state.used_signal:

                st.error("This signal was already used.")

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
        st.info("Waiting for a valid CE or PE signal.")

else:

    trade = st.session_state.open_trade

    st.success("PAPER TRADE OPEN")

    st.write("Symbol:", trade["symbol"])
    st.write("Entry:", f"₹{trade['entry']:.2f}")
    st.write("Stop Loss:", f"₹{trade['sl']:.2f}")
    st.write("Target:", f"₹{trade['target']:.2f}")
    st.write("Quantity:", trade["quantity"])

    current_price = st.number_input(
        "Enter latest option price (₹)",
        min_value=0.0,
        value=float(trade["entry"]),
        step=0.05
    )

    unrealised = (
        current_price - trade["entry"]
    ) * trade["quantity"]

    st.metric(
        "Virtual Running P&L",
        f"₹{unrealised:.2f}"
    )

    if current_price <= trade["sl"]:

        st.error("Stop Loss Price Reached")

    elif current_price >= trade["target"]:

        st.success("Target Price Reached")

    if st.button("CLOSE PAPER TRADE"):

        pnl = (
            current_price - trade["entry"]
        ) * trade["quantity"]

        trade_record = {
            "Symbol": trade["symbol"],
            "Entry": trade["entry"],
            "Exit": current_price,
            "Quantity": trade["quantity"],
            "P&L": round(pnl, 2),
            "Result": "PROFIT" if pnl > 0 else "LOSS",
            "Date": trade["time"]
        }

        st.session_state.trades.append(
            trade_record
        )

        st.session_state.balance += pnl

        st.session_state.open_trade = None

        st.success(
            f"Trade closed. P&L: ₹{pnl:.2f}"
        )

        st.rerun()


# ---------------- DASHBOARD ----------------

st.divider()
st.header("💰 Paper Account")

c1, c2, c3 = st.columns(3)

c1.metric(
    "Virtual Balance",
    f"₹{st.session_state.balance:,.2f}"
)

total = sum(
    t["P&L"] for t in st.session_state.trades
)

c2.metric(
    "Total Realised P&L",
    f"₹{total:,.2f}"
)

c3.metric(
    "Completed Trades",
    len(st.session_state.trades)
)


# ---------------- TRADE HISTORY ----------------

st.divider()
st.header("📜 Trade History")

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
        "Download Trade History",
        history.to_csv(index=False),
        file_name="nifty_paper_history.csv",
        mime="text/csv"
    )

else:

    st.info("No completed trades yet.")


st.divider()

st.caption(
    "NIFTY SMART TRADER V2 | PAPER TRADING ONLY"
)
st.caption(
    "Prices and signals require valid uploaded candles. "
    "Session data may reset when the app restarts."
)

