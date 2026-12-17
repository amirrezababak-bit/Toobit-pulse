
import requests
import statistics

BASE = "https://api.toobit.com"
TIMEOUT = 10


def api_get(path, params=None):
    url = BASE + path
    response = requests.get(
        url,
        params=params or {},
        timeout=TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def get_list(data):
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ["data", "list", "symbols", "tickers"]:
            if isinstance(data.get(key), list):
                return data[key]

    return []


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def get_tickers(market):

    if market == "SPOT":
        path = "/quote/v1/ticker/24hr"
    else:
        path = "/quote/v1/contract/ticker/24hr"

    return get_list(api_get(path))


def get_candles(market, symbol):

    if market == "SPOT":
        path = "/quote/v1/klines"
    else:
        path = "/quote/v1/contract/klines"

    return api_get(
        path,
        {
            "symbol": symbol,
            "interval": "5m",
            "limit": 30
        }
    )


def analyze(market, symbol):

    raw = get_candles(market, symbol)

    candles = []

    for item in raw:

        if isinstance(item, list) and len(item) >= 6:

            candles.append({
                "high": number(item[2]),
                "low": number(item[3]),
                "close": number(item[4]),
                "volume": number(item[5])
            })

        elif isinstance(item, dict):

            candles.append({
                "high": number(item.get("h")),
                "low": number(item.get("l")),
                "close": number(item.get("c")),
                "volume": number(item.get("v"))
            })

    if len(candles) < 10:
        return None

    # Exclude current incomplete candle
    candles = candles[:-1]

    last = candles[-1]
    previous = candles[-4:-1]
    history = candles[-10:-1]

    avg_volume = statistics.mean(
        [c["volume"] for c in history]
    )

    if avg_volume <= 0:
        return None

    volume_ratio = last["volume"] / avg_volume

    old_price = candles[-4]["close"]

    if old_price <= 0:
        return None

    change = (
        last["close"] / old_price - 1
    ) * 100

    resistance = max(
        c["high"] for c in candles[-7:-1]
    )

    support = min(
        c["low"] for c in candles[-7:-1]
    )

    score = 0
    reasons = []

    direction = "WATCH"

    if volume_ratio >= 3:
        score += 25
        reasons.append("حجم بسیار غیرعادی")

    elif volume_ratio >= 2:
        score += 18
        reasons.append("افزایش حجم")

    elif volume_ratio >= 1.5:
        score += 10
        reasons.append("افزایش نسبی حجم")

    if abs(change) >= 0.5:
        score += 10
        reasons.append("افزایش نوسان")

    if last["close"] > resistance and change > 0:
        score += 25
        direction = "LONG WATCH"
        reasons.append("شکست مقاومت")

    elif last["close"] < support and change < 0:
        score += 25
        direction = "SHORT WATCH"
        reasons.append("شکست حمایت")

    if volume_ratio >= 2 and abs(change) >= 0.5:
        score += 10

    return {
        "market": market,
        "symbol": symbol,
        "direction": direction,
        "score": min(score, 100),
        "price": last["close"],
        "price_change_15m": round(change, 3),
        "volume_ratio": round(volume_ratio, 2),
        "oi_change_pct": "Unavailable",
        "funding_pct": None,
        "status": "نیازمند بررسی و تأیید",
        "reasons": "، ".join(reasons)
    }


def scan_once(mode="هر دو", top_n=40):

    markets = []

    if mode in ["هر دو", "SPOT"]:
        markets.append(("SPOT", get_tickers("SPOT")))

    if mode in ["هر دو", "FUTURES"]:
        markets.append(("FUTURES", get_tickers("FUTURES")))

    results = []

    for market, tickers in markets:

        def volume(item):
            return number(
                item.get("qv")
                or item.get("quoteVolume")
                or item.get("turnover")
            )

        tickers = sorted(
            tickers,
            key=volume,
            reverse=True
        )

        checked = 0

        for ticker in tickers:

            if checked >= top_n:
                break

            symbol = (
                ticker.get("s")
                or ticker.get("symbol")
            )

            if not symbol:
                continue

            if market == "SPOT":
                if not symbol.endswith("USDT"):
                    continue

            checked += 1

            try:
                result = analyze(market, symbol)

                if result:
                    results.append(result)

            except Exception:
                continue

    return sorted(
        results,
        key=lambda x: x["score"],
        reverse=True
    )


def send_telegram(token, chat_id, item):

    url = (
        "https://api.telegram.org/"
        f"bot{token}/sendMessage"
    )

    message = (
        f'⚡ Toobit Pulse\n'
        f'{item["direction"]}\n'
        f'{item["symbol"]}\n'
        f'امتیاز: {item["score"]}/100\n'
        f'تغییر ۱۵ دقیقه: {item["price_change_15m"]}%\n'
        f'نسبت حجم: {item["volume_ratio"]}x\n'
        f'دلایل: {item["reasons"]}\n'
        f'وضعیت: {item["status"]}\n'
        f'هشدار تحلیلی، نه توصیه معاملاتی.'
    )

    try:

        response = requests.post(
            url,
            json={
                "chat_id": chat_id,
                "text": message
            },
            timeout=10
        )

        response.raise_for_status()

        return True, "Sent"

    except Exception as error:

        return False, str(error)
