
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="NIFTY SMART TRADER",
    page_icon="📈",
    layout="wide"
)

st.title("📈 NIFTY SMART TRADER")
st.subheader("Paper Trading - V15 Strategy")
st.warning("PAPER MODE ONLY - No real broker orders")

st.sidebar.header("Trading Settings")
quantity = st.sidebar.number_input(
    "Quantity",
    min_value=1,
    value=1,
    step=1
)
risk_reward = st.sidebar.selectbox(
    "Risk Reward",
    ["1:2"],
    index=0
)

st.sidebar.success("Trading Mode: PAPER")


def load_data(file):
    df = pd.read_csv(file)
    df.columns = [
        str(c).strip().lower() for c in df.columns
    ]

    required = ["open", "high", "low", "close"]

    for col in required:
        if col not in df.columns:
            raise ValueError(
                f"CSV missing column: {col}"
            )

    for col in required:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    df = df.dropna(
        subset=required
    ).reset_index(drop=True)

    return df


def calculate_trades(df, symbol):
    trades = []

    for i in range(2, len(df)):

        first_green = df.iloc[i - 1]
        second_green = df.iloc[i]

        # Both green candles
        if not (
            first_green["close"] > first_green["open"]
            and second_green["close"] > second_green["open"]
        ):
            continue

        # Second green closes above first green high
        if second_green["close"] <= first_green["high"]:
            continue

        # Count consecutive red candles
        j = i - 2
        red_count = 0
        swing_low = float("inf")

        while j >= 0:
            candle = df.iloc[j]

            if candle["close"] < candle["open"]:
                red_count += 1
                swing_low = min(
                    swing_low,
                    candle["low"]
                )
                j -= 1
            else:
                break

        if red_count < 2:
            continue

        entry = float(second_green["close"])
        sl = float(swing_low)
        risk = entry - sl

        if risk <= 0:
            continue

        target = entry + (risk * 2)

        exit_price = None
        exit_type = "OPEN"
        exit_index = None

        # Check only candles after entry
        for k in range(i + 1, len(df)):
            candle = df.iloc[k]

            hit_sl = candle["low"] <= sl
            hit_target = candle["high"] >= target

            # Conservative assumption:
            # If both hit in same candle, SL first
            if hit_sl:
                exit_price = sl
                exit_type = "SL"
                exit_index = k
                break

            if hit_target:
                exit_price = target
                exit_type = "TARGET"
                exit_index = k
                break

        if exit_price is None:
            exit_price = float(df.iloc[-1]["close"])

        pnl = (exit_price - entry) * quantity

        trades.append({
            "Symbol": symbol,
            "Entry Candle": i,
            "Red Candles": red_count,
            "Entry": round(entry, 2),
            "Stop Loss": round(sl, 2),
            "Target": round(target, 2),
            "Exit": round(exit_price, 2),
            "Result": exit_type,
            "P&L": round(pnl, 2)
        })

    return trades


st.header("Upload 1-Minute Option Candles")

st.info(
    "Upload separate CE and PE CSV files. "
    "Use completed 1-minute option candles."
)

ce_file = st.file_uploader(
    "Upload NIFTY CE CSV",
    type=["csv"],
    key="ce"
)

pe_file = st.file_uploader(
    "Upload NIFTY PE CSV",
    type=["csv"],
    key="pe"
)

all_trades = []

if ce_file is not None:
    try:
        ce_data = load_data(ce_file)
        st.success(
            f"CE candles loaded: {len(ce_data)}"
        )
        all_trades += calculate_trades(
            ce_data, "NIFTY CE"
        )
    except Exception as e:
        st.error(f"CE Error: {e}")

if pe_file is not None:
    try:
        pe_data = load_data(pe_file)
        st.success(
            f"PE candles loaded: {len(pe_data)}"
        )
        all_trades += calculate_trades(
            pe_data, "NIFTY PE"
        )
    except Exception as e:
        st.error(f"PE Error: {e}")

st.divider()
st.header("Paper Trading Results")

if all_trades:
    results = pd.DataFrame(all_trades)

    st.dataframe(
        results,
        use_container_width=True,
        hide_index=True
    )

    total_pnl = results["P&L"].sum()
    total_trades = len(results)
    wins = len(
        results[results["Result"] == "TARGET"]
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Total Trades", total_trades)
    c2.metric("Target Hits", wins)
    c3.metric("Paper P&L", f"₹{total_pnl:.2f}")

    st.download_button(
        "Download Trade History",
        results.to_csv(index=False),
        file_name="paper_trade_history.csv",
        mime="text/csv"
    )

else:
    st.info(
        "No signals yet. Upload CE or PE candle CSV "
        "to test the strategy."
    )

st.divider()

st.caption(
    "NIFTY SMART TRADER | PAPER TRADING V1 | "
    "No real orders are placed."
)
