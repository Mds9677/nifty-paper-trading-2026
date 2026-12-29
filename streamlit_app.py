
import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from supabase import create_client


# =========================================================
# PAGE SETTINGS
# =========================================================

st.set_page_config(
    page_title="NIFTY SMART TRADER",
    page_icon="📈",
    layout="wide"
)

st.title("📈 NIFTY SMART TRADER")
st.caption("CE / PE BUY • Paper Trading • Supabase Database")


# =========================================================
# SUPABASE CONNECTION
# =========================================================

@st.cache_resource
def get_supabase_client():
    supabase_url = st.secrets["SUPABASE_URL"]
    supabase_key = st.secrets["SUPABASE_KEY"]
    return create_client(supabase_url, supabase_key)


try:
    supabase = get_supabase_client()
    st.success("🟢 Database Connected Successfully")
except Exception as e:
    st.error(f"Database Connection Error: {e}")
    st.stop()


# =========================================================
# DATABASE FUNCTIONS
# =========================================================

def get_open_trades():
    response = (
        supabase.table("paper_trades")
        .select("*")
        .eq("status", "OPEN")
        .order("id", desc=True)
        .execute()
    )
    return response.data or []


# Get ALL trades: OPEN + CLOSED
def get_trade_history():
    response = (
        supabase.table("paper_trades")
        .select("*")
        .order("id", desc=True)
        .execute()
    )
    return response.data or []


def save_open_trade(symbol, entry, sl, target, quantity):

    existing = (
        supabase.table("paper_trades")
        .select("id")
        .eq("symbol", symbol)
        .eq("status", "OPEN")
        .execute()
    )

    if existing.data:
        return False, f"{symbol} trade ஏற்கனவே OPEN-ல் உள்ளது."

    trade_data = {
        "symbol": symbol,
        "entry": float(entry),
        "sl": float(sl),
        "target": float(target),
        "quantity": int(quantity),
        "status": "OPEN"
    }

    supabase.table("paper_trades").insert(
        trade_data
    ).execute()

    return True, f"{symbol} BUY Trade Saved Successfully."


def close_trade(trade_id, exit_price, reason):

    trade_response = (
        supabase.table("paper_trades")
        .select("*")
        .eq("id", trade_id)
        .eq("status", "OPEN")
        .execute()
    )

    if not trade_response.data:
        return False, "Open Trade கிடைக்கவில்லை."

    trade = trade_response.data[0]

    entry = float(trade["entry"])
    quantity = int(trade["quantity"])
    exit_price = float(exit_price)

    pnl = (exit_price - entry) * quantity

    update_data = {
        "exit_price": exit_price,
        "pnl": pnl,
        "reason": reason,
        "status": "CLOSED",
        "close_time": datetime.now(timezone.utc).isoformat()
    }

    supabase.table("paper_trades").update(
        update_data
    ).eq("id", trade_id).execute()

    return True, f"Trade Closed. P&L: ₹{pnl:,.2f}"


# =========================================================
# CANDLE ANALYSIS
# =========================================================

def analyze_candles(candle_text):

    candles = []

    try:
        lines = candle_text.strip().splitlines()

        for line in lines:

            if not line.strip():
                continue

            values = [
                float(x.strip())
                for x in line.split(",")
            ]

            if len(values) != 4:
                return None, "ஒவ்வொரு வரியிலும் Open,High,Low,Close கொடுக்கவும்."

            o, h, l, c = values

            if h < max(o, c, l) or l > min(o, c, h):
                return None, "Candle OHLC values சரிபார்க்கவும்."

            candles.append({
                "open": o,
                "high": h,
                "low": l,
                "close": c
            })

    except ValueError:
        return None, "Candle values சரியாக இல்லை. எண்களை மட்டும் கொடுக்கவும்."

    if len(candles) < 4:
        return None, "குறைந்தது 4 candles தேவை."

    last_index = len(candles) - 1

    second_green = candles[last_index]
    first_green = candles[last_index - 1]

    # Last two candles must be green
    if not (
        second_green["close"] > second_green["open"]
        and first_green["close"] > first_green["open"]
    ):
        return None, "BUY Signal இல்லை. கடைசி இரண்டு candles Green ஆக இருக்க வேண்டும்."

    # Second green close must be above first green high
    if second_green["close"] <= first_green["high"]:
        return None, "BUY Signal இல்லை. இரண்டாவது Green candle close, முதல் Green high-க்கு மேல் இல்லை."

    # Find consecutive red candles before the two green candles
    red_candles = []
    index = last_index - 2

    while index >= 0:

        candle = candles[index]

        if candle["close"] < candle["open"]:
            red_candles.append(candle)
            index -= 1
        else:
            break

    if len(red_candles) < 2:
        return None, "BUY Signal இல்லை. குறைந்தது 2 தொடர்ச்சியான Red candles தேவை."

    entry = second_green["close"]

    swing_low = min(
        candle["low"] for candle in red_candles
    )

    risk = entry - swing_low

    if risk <= 0:
        return None, "Stop Loss சரியாக இல்லை."

    target = entry + (risk * 2)

    return {
        "entry": entry,
        "sl": swing_low,
        "target": target,
        "red_count": len(red_candles),
        "risk": risk
    }, "BUY Signal கிடைத்துள்ளது."


# =========================================================
# SIGNAL ANALYSIS
# =========================================================

st.divider()
st.subheader("🔍 BUY Signal Analysis")

quantity = st.number_input(
    "Quantity (Units)",
    min_value=1,
    value=1,
    step=1
)

col1, col2 = st.columns(2)


# =========================================================
# CE SIGNAL
# =========================================================

with col1:

    st.subheader("🟢 NIFTY CE")

    ce_candles = st.text_area(
        "CE 1-Minute Candles (Open,High,Low,Close)",
        height=180,
        key="ce_candles",
        placeholder="100,101,98,99\n99,100,96,97\n97,98,94,95\n95,99,95,98\n98,103,97,102"
    )

    if st.button("ANALYZE CE", use_container_width=True):

        result, message = analyze_candles(ce_candles)

        if result:

            st.success("CE BUY SIGNAL")

            st.metric("Entry Price", f"₹{result['entry']:.2f}")
            st.metric("Stop Loss", f"₹{result['sl']:.2f}")
            st.metric("Target", f"₹{result['target']:.2f}")

            st.info(
                f"Red Candles: {result['red_count']} | "
                f"Risk: ₹{result['risk']:.2f}"
            )

            st.session_state["ce_signal"] = result

        else:
            st.warning(message)
            st.session_state.pop("ce_signal", None)

    if "ce_signal" in st.session_state:

        if st.button("BUY CE PAPER TRADE", use_container_width=True):

            signal = st.session_state["ce_signal"]

            try:
                success, message = save_open_trade(
                    "CE",
                    signal["entry"],
                    signal["sl"],
                    signal["target"],
                    quantity
                )

                if success:
                    st.success(message)
                    st.rerun()
                else:
                    st.warning(message)

            except Exception as e:
                st.error(f"CE Save Error: {e}")


# =========================================================
# PE SIGNAL
# =========================================================

with col2:

    st.subheader("🔴 NIFTY PE")

    pe_candles = st.text_area(
        "PE 1-Minute Candles (Open,High,Low,Close)",
        height=180,
        key="pe_candles",
        placeholder="200,201,198,199\n199,200,196,197\n197,198,194,195\n195,199,195,198\n198,203,197,202"
    )

    if st.button("ANALYZE PE", use_container_width=True):

        result, message = analyze_candles(pe_candles)

        if result:

            st.success("PE BUY SIGNAL")

            st.metric("Entry Price", f"₹{result['entry']:.2f}")
            st.metric("Stop Loss", f"₹{result['sl']:.2f}")
            st.metric("Target", f"₹{result['target']:.2f}")

            st.info(
                f"Red Candles: {result['red_count']} | "
                f"Risk: ₹{result['risk']:.2f}"
            )

            st.session_state["pe_signal"] = result

        else:
            st.warning(message)
            st.session_state.pop("pe_signal", None)

    if "pe_signal" in st.session_state:

        if st.button("BUY PE PAPER TRADE", use_container_width=True):

            signal = st.session_state["pe_signal"]

            try:
                success, message = save_open_trade(
                    "PE",
                    signal["entry"],
                    signal["sl"],
                    signal["target"],
                    quantity
                )

                if success:
                    st.success(message)
                    st.rerun()
                else:
                    st.warning(message)

            except Exception as e:
                st.error(f"PE Save Error: {e}")


# =========================================================
# OPEN TRADES
# =========================================================

st.divider()
st.subheader("📊 Open Trades")

try:

    open_trades = get_open_trades()

    if not open_trades:

        st.info("தற்போது Open Trades எதுவும் இல்லை.")

    else:

        for trade in open_trades:

            trade_id = trade["id"]
            symbol = trade["symbol"]

            entry = float(trade["entry"])
            sl = float(trade["sl"])
            target = float(trade["target"])
            qty = int(trade["quantity"])

            with st.container(border=True):

                st.markdown(f"### {symbol} — Trade #{trade_id}")

                c1, c2, c3 = st.columns(3)

                c1.metric("Entry", f"₹{entry:.2f}")
                c2.metric("Stop Loss", f"₹{sl:.2f}")
                c3.metric("Target", f"₹{target:.2f}")

                st.caption(f"Quantity: {qty} Units")

                current_price = st.number_input(
                    f"{symbol} Current Price",
                    min_value=0.0,
                    value=entry,
                    step=0.05,
                    key=f"price_{trade_id}"
                )

                open_pnl = (
                    current_price - entry
                ) * qty

                st.metric(
                    "Current Open P&L",
                    f"₹{open_pnl:,.2f}",
                    delta=f"₹{open_pnl:,.2f}"
                )

                if st.button(
                    f"UPDATE / CHECK {symbol} #{trade_id}",
                    key=f"update_{trade_id}",
                    use_container_width=True
                ):

                    if current_price <= 0:
                        st.warning("Current Price சரியாக உள்ளிடவும்.")

                    elif current_price <= sl:

                        success, message = close_trade(
                            trade_id,
                            current_price,
                            "STOP LOSS"
                        )

                        if success:
                            st.warning(message)
                            st.rerun()
                        else:
                            st.error(message)

                    elif current_price >= target:

                        success, message = close_trade(
                            trade_id,
                            current_price,
                            "TARGET"
                        )

                        if success:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)

                    else:
                        st.info("Trade இன்னும் OPEN-ல் உள்ளது.")

                if st.button(
                    f"MANUAL CLOSE {symbol} #{trade_id}",
                    key=f"manual_close_{trade_id}",
                    use_container_width=True
                ):

                    if current_price <= 0:
                        st.warning("Current Price சரியாக உள்ளிடவும்.")
                    else:
                        success, message = close_trade(
                            trade_id,
                            current_price,
                            "MANUAL CLOSE"
                        )

                        if success:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)

except Exception as e:
    st.error(f"Open Trades Error: {e}")


# =========================================================
# ACCOUNT SUMMARY
# =========================================================

st.divider()
st.subheader("💰 Account Summary")

try:

    all_trades = get_trade_history()
    open_trades_summary = get_open_trades()

    # Only CLOSED trades count as Realized P&L
    realized_pnl = sum(
        float(trade.get("pnl") or 0)
        for trade in all_trades
        if trade.get("status") == "CLOSED"
    )

    # Calculate Open P&L
    open_pnl = 0.0

    for trade in open_trades_summary:

        trade_id = trade["id"]
        entry = float(trade["entry"])
        qty = int(trade["quantity"])

        current_price = float(
            st.session_state.get(
                f"price_{trade_id}",
                entry
            )
        )

        open_pnl += (
            current_price - entry
        ) * qty

    total_pnl = realized_pnl + open_pnl

    starting_balance = 100000.0
    live_balance = starting_balance + total_pnl

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Starting Balance",
        f"₹{starting_balance:,.2f}"
    )

    col2.metric(
        "Realized P&L",
        f"₹{realized_pnl:,.2f}"
    )

    col3.metric(
        "Open P&L",
        f"₹{open_pnl:,.2f}"
    )

    col4, col5 = st.columns(2)

    col4.metric(
        "Total P&L",
        f"₹{total_pnl:,.2f}"
    )

    col5.metric(
        "Live Account Balance",
        f"₹{live_balance:,.2f}"
    )

except Exception as e:
    st.error(f"Account Summary Error: {e}")


# =========================================================
# COMPLETE TRADE HISTORY - OPEN + CLOSED
# =========================================================

st.divider()
st.subheader("📜 Complete Trade History")

try:

    all_trades = get_trade_history()

    if all_trades:

        history_df = pd.DataFrame(all_trades)

        # Display readable status
        if "status" in history_df.columns:

            history_df["Trade Status"] = history_df["status"].apply(
                lambda x: "🟢 OPEN" if x == "OPEN" else "🔴 CLOSED"
            )

        display_columns = [
            "id",
            "Trade Status",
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
            column for column in display_columns
            if column in history_df.columns
        ]

        st.dataframe(
            history_df[available_columns],
            use_container_width=True,
            hide_index=True
        )

        st.caption(f"Total Trades: {len(all_trades)}")

        # Trade count summary
        open_count = sum(
            1 for trade in all_trades
            if trade.get("status") == "OPEN"
        )

        closed_count = sum(
            1 for trade in all_trades
            if trade.get("status") == "CLOSED"
        )

        count1, count2 = st.columns(2)

        count1.metric("Open Trades", open_count)
        count2.metric("Closed Trades", closed_count)

    else:
        st.info("Trade History காலியாக உள்ளது.")

except Exception as e:
    st.error(f"Trade History Error: {e}")


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.caption(
    "NIFTY SMART TRADER | Paper Trading Only | "
    "Manual Candle Input and Manual Price Update"
)
