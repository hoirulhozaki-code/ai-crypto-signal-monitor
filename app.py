
import os
import time
import requests
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

BASE = os.getenv(
    "BINANCE_BASE_URL",
    "https://data-api.binance.vision"
)

QUOTE = os.getenv("QUOTE_ASSET", "JPY")
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT = os.getenv("TELEGRAM_CHAT_ID", "")

st.set_page_config(
    page_title="AI Crypto Monitor",
    page_icon="📈",
    layout="wide"
)

st.title("📈 AI Crypto Signal Monitor")
st.caption("Binance Japan | Bahasa Indonesia")

st.info(
    "Mode simulasi. Tidak ada transaksi otomatis."
)

def api(path, params=None):
    r = requests.get(
        BASE + path,
        params=params,
        timeout=15
    )
    r.raise_for_status()
    return r.json()

def get_symbols():
    data = api("/api/v3/exchangeInfo")

    return [
        x["symbol"]
        for x in data["symbols"]
        if x.get("status") == "TRADING"
        and x.get("quoteAsset") == QUOTE
        and x.get("isSpotTradingAllowed", False)
    ]

def get_candles(symbol, interval):
    raw = api(
        "/api/v3/klines",
        {
            "symbol": symbol,
            "interval": interval,
            "limit": 100
        }
    )

    df = pd.DataFrame(raw, columns=[
        "time", "open", "high", "low", "close",
        "volume", "close_time", "qvolume",
        "trades", "tb", "tq", "ignore"
    ])

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col])

    return df.iloc[:-1].copy()

def analyze(df):
    d = df.copy()

    d["ema9"] = d.close.ewm(span=9).mean()
    d["ema21"] = d.close.ewm(span=21).mean()
    d["ema50"] = d.close.ewm(span=50).mean()

    delta = d.close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14).mean()
    loss = -delta.clip(upper=0).ewm(alpha=1/14).mean()

    rs = gain / loss.replace(0, float("nan"))
    d["rsi"] = 100 - 100 / (1 + rs)

    last = d.iloc[-1]

    score = 0

    if last.close > last.ema50:
        score += 2

    if last.ema9 > last.ema21:
        score += 2

    if 50 <= last.rsi <= 68:
        score += 2

    if score >= 5:
        signal = "BUY"
    elif last.close < last.ema50:
        signal = "SELL"
    else:
        signal = "WAIT"

    return {
        "Sinyal": signal,
        "Harga": round(float(last.close), 6),
        "RSI": round(float(last.rsi), 2),
        "Skor": score
    }

if st.button("🔍 MULAI SCAN CRYPTO"):
    try:
        with st.spinner("Memindai pasar..."):
            symbols = get_symbols()
            tickers = api("/api/v3/ticker/24hr")

            volume_map = {
                x["symbol"]: float(x["quoteVolume"])
                for x in tickers
            }

            symbols = sorted(
                symbols,
                key=lambda x: volume_map.get(x, 0),
                reverse=True
            )[:20]

            results = []

            for symbol in symbols:
                try:
                    h1 = analyze(get_candles(symbol, "1h"))
                    m15 = analyze(get_candles(symbol, "15m"))

                    if h1["Sinyal"] == "BUY" and m15["Sinyal"] == "BUY":
                        signal = "BUY"
                    elif h1["Sinyal"] == "SELL" and m15["Sinyal"] == "SELL":
                        signal = "SELL"
                    else:
                        signal = "WAIT"

                    results.append({
                        "Coin": symbol,
                        "Sinyal": signal,
                        "Harga": m15["Harga"],
                        "RSI": m15["RSI"],
                        "Skor": m15["Skor"]
                    })

                    if signal == "BUY" and TOKEN and CHAT:
                        requests.post(
                            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                            json={
                                "chat_id": CHAT,
                                "text": (
                                    f"🟢 BUY SIMULASI\n"
                                    f"Coin: {symbol}\n"
                                    f"Harga: {m15['Harga']}\n"
                                    f"RSI: {m15['RSI']}"
                                )
                            },
                            timeout=10
                        )

                except Exception:
                    continue

                time.sleep(0.15)

        if results:
            df = pd.DataFrame(results)

            st.metric(
                "Peluang BUY",
                int((df["Sinyal"] == "BUY").sum())
            )

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.warning("Belum ada coin yang berhasil dianalisis.")

    except Exception as e:
        st.error(f"Terjadi kesalahan: {e}")

st.caption(
    "AI Crypto Monitor v1.0 | Simulasi | "
    "Sinyal bukan jaminan keuntungan."
)

if st.button("🔍 MULAI SCAN CRYPTO"):
    st.info("Memulai pemindaian pasar crypto...")

    try:
        symbols = get_symbols()

        st.write(f"Jumlah pasangan ditemukan: {len(symbols)}")

        results = []

        for symbol in symbols[:20]:
            try:
                df = get_candles(symbol, "15m")
                result = analyze(df)

                results.append({
                    "Coin": symbol,
                    "Sinyal": result["Sinyal"],
                    "Harga": result["Harga"],
                    "RSI": result["RSI"],
                    "Skor": result["Skor"]
                })

            except Exception as error:
                st.write(f"Gagal membaca {symbol}: {error}")

        if results:
            st.dataframe(
                pd.DataFrame(results),
                use_container_width=True
            )
        else:
            st.warning("Belum ada data coin yang berhasil dibaca.")

    except Exception as error:
        st.error(f"Scanner error: {error}")

