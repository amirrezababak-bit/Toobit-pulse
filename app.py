
import os
import time
import pandas as pd
import streamlit as st

from scanner import scan_once, send_telegram

st.set_page_config(
    page_title="Toobit Pulse",
    page_icon="⚡",
    layout="wide"
)

st.title("⚡ Toobit Pulse")
st.caption("Crypto Pump & Dump Scanner | Toobit")

# Settings
with st.sidebar:
    st.header("تنظیمات اسکن")

    market = st.selectbox(
        "نوع بازار",
        ["هر دو", "SPOT", "FUTURES"]
    )

    min_score = st.slider(
        "حداقل امتیاز سیگنال",
        0, 100, 65
    )

    top_n = st.slider(
        "تعداد ارزهای بررسی‌شونده",
        10, 100, 40
    )

    st.divider()
    st.subheader("تنظیمات تلگرام")

    telegram_on = st.checkbox(
        "فعال‌سازی هشدار تلگرام"
    )

    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

    if not token or not chat_id:
        st.warning("اطلاعات اتصال تلگرام هنوز تنظیم نشده است.")

# Session state
if "results" not in st.session_state:
    st.session_state.results = []

if "last_scan" not in st.session_state:
    st.session_state.last_scan = None

if "sent_alerts" not in st.session_state:
    st.session_state.sent_alerts = set()

# Dashboard metrics
a, b, c = st.columns(3)

a.metric("بازار انتخابی", market)
b.metric("حداقل امتیاز", min_score)
c.metric("تعداد کاندیدا", len(st.session_state.results))

st.divider()

# Scan button
if st.button("🔍 شروع اسکن بازار", type="primary", use_container_width=True):

    with st.spinner("در حال بررسی بازار توبیت..."):

        try:
            results = scan_once(
                mode=market,
                top_n=top_n
            )

            st.session_state.results = results
            st.session_state.last_scan = time.strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            st.success("اسکن با موفقیت انجام شد.")

            # Telegram alerts
            if telegram_on and token and chat_id:

                for item in results:

                    key = (
                        item["market"],
                        item["symbol"],
                        item["direction"]
                    )

                    if (
                        item["score"] >= min_score
                        and key not in st.session_state.sent_alerts
                    ):

                        success, message = send_telegram(
                            token,
                            chat_id,
                            item
                        )

                        if success:
                            st.session_state.sent_alerts.add(key)

        except Exception as error:
            st.error(f"خطا در اسکن بازار: {error}")

# Results
results = st.session_state.results

if results:

    st.caption(
        f"آخرین اسکن: {st.session_state.last_scan}"
    )

    df = pd.DataFrame(results)

    df = df[
        df["score"] >= min_score
    ].sort_values(
        "score",
        ascending=False
    )

    st.subheader("🚀 ارزهای مستعد حرکت")

    if len(df):

        columns = [
            "market",
            "symbol",
            "direction",
            "score",
            "price_change_15m",
            "volume_ratio",
            "status"
        ]

        st.dataframe(
            df[columns],
            use_container_width=True,
            hide_index=True
        )

        st.subheader("جزئیات سیگنال‌ها")

        for _, item in df.iterrows():

            with st.expander(
                f'{item["symbol"]} | {item["direction"]} | {item["score"]}/100'
            ):

                st.write("بازار:", item["market"])
                st.write("قیمت:", item["price"])
                st.write(
                    "تغییر قیمت ۱۵ دقیقه:",
                    item["price_change_15m"], "%"
                )
                st.write(
                    "نسبت حجم:",
                    item["volume_ratio"], "x"
                )
                st.write(
                    "دلایل:",
                    item["reasons"]
                )
                st.write(
                    "وضعیت:",
                    item["status"]
                )

    else:
        st.info("در این اسکن سیگنال مناسبی پیدا نشد.")

else:

    st.info(
        "برای شروع، دکمه شروع اسکن بازار را انتخاب کن."
    )

st.divider()

st.caption(
    "Toobit Pulse | نسخه آزمایشی | "
    "این ابزار صرفاً تحلیل بازار انجام می‌دهد و سفارش معاملاتی ارسال نمی‌کند."
)
