import os
import requests
import yfinance as yf
import pandas as pd
import numpy as np

from flask import Flask, render_template_string, request, jsonify
from datetime import datetime

app = Flask(__name__)

SYMBOLS = {
    "XAUUSD": {
        "name": "Gold XAUUSD",
        "data": "GC=F",
        "tv": "OANDA:XAUUSD"
    },
    "XAGUSD": {
        "name": "Silver XAGUSD",
        "data": "SI=F",
        "tv": "OANDA:XAGUSD"
    },
    "EURUSD": {
        "name": "EUR/USD",
        "data": "EURUSD=X",
        "tv": "OANDA:EURUSD"
    },
    "GBPUSD": {
        "name": "GBP/USD",
        "data": "GBPUSD=X",
        "tv": "OANDA:GBPUSD"
    },
    "USDJPY": {
        "name": "USD/JPY",
        "data": "JPY=X",
        "tv": "OANDA:USDJPY"
    },
    "BTCUSD": {
        "name": "Bitcoin",
        "data": "BTC-USD",
        "tv": "BINANCE:BTCUSDT"
    },
    "ETHUSD": {
        "name": "Ethereum",
        "data": "ETH-USD",
        "tv": "BINANCE:ETHUSDT"
    }
}

TIMEFRAMES = {
    "5m": ("5m", "5d"),
    "15m": ("15m", "5d"),
    "1h": ("1h", "1mo"),
    "4h": ("1h", "3mo")
}


def get_data(symbol, timeframe):
    config = SYMBOLS.get(symbol)
    if not config:
        raise ValueError("Invalid symbol")

    interval, period = TIMEFRAMES.get(
        timeframe, ("15m", "5d")
    )

    ticker = yf.Ticker(config["data"])

    df = ticker.history(
        period=period,
        interval=interval,
        auto_adjust=False
    )

    if df.empty:
        raise ValueError("Market data unavailable")

    df = df.dropna()

    if timeframe == "4h":
        df = df.resample("4h").agg({
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum"
        }).dropna()

    if len(df) < 55:
        raise ValueError("Not enough candles")

    return df


def calculate_rsi(series, period=14):
    delta = series.diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / period,
        adjust=False
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / period,
        adjust=False
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    return 100 - (100 / (1 + rs))


def analyze_market(symbol, timeframe):
    df = get_data(symbol, timeframe)

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    df["EMA20"] = close.ewm(span=20).mean()
    df["EMA50"] = close.ewm(span=50).mean()
    df["RSI"] = calculate_rsi(close)

    previous = df.iloc[-2]
    last = df.iloc[-1]

    price = float(last["Close"])
    ema20 = float(last["EMA20"])
    ema50 = float(last["EMA50"])
    rsi = float(last["RSI"])

    atr = float(
        (df["High"] - df["Low"]).rolling(14).mean().iloc[-1]
    )

    if not np.isfinite(atr) or atr <= 0:
        raise ValueError("ATR calculation unavailable")

    # Basic trend
    if ema20 > ema50:
        trend = "BULLISH"
    elif ema20 < ema50:
        trend = "BEARISH"
    else:
        trend = "NEUTRAL"

    # Recent liquidity levels
    recent_high = float(high.iloc[-21:-1].max())
    recent_low = float(low.iloc[-21:-1].min())

    # Approximate liquidity sweep
    bullish_sweep = (
        float(last["Low"]) < recent_low
        and price > recent_low
    )

    bearish_sweep = (
        float(last["High"]) > recent_high
        and price < recent_high
    )

    # Approximate market structure
    bullish_bos = price > recent_high
    bearish_bos = price < recent_low

    # Simple FVG approximation
    bullish_fvg = (
        len(df) >= 3
        and float(df["Low"].iloc[-1])
        > float(df["High"].iloc[-3])
    )

    bearish_fvg = (
        len(df) >= 3
        and float(df["High"].iloc[-1])
        < float(df["Low"].iloc[-3])
    )

    # HTF direction: 4h is synthetic from 1h candles
    htf = get_data(symbol, "4h")
    htf_ema20 = htf["Close"].ewm(span=20).mean().iloc[-1]
    htf_ema50 = htf["Close"].ewm(span=50).mean().iloc[-1]

    if htf_ema20 > htf_ema50:
        htf_trend = "BULLISH"
    elif htf_ema20 < htf_ema50:
        htf_trend = "BEARISH"
    else:
        htf_trend = "NEUTRAL"

    bullish_points = 0
    bearish_points = 0

    if trend == "BULLISH":
        bullish_points += 1

    if trend == "BEARISH":
        bearish_points += 1

    if htf_trend == "BULLISH":
        bullish_points += 1

    if htf_trend == "BEARISH":
        bearish_points += 1

    if bullish_sweep:
        bullish_points += 1

    if bearish_sweep:
        bearish_points += 1

    if bullish_bos:
        bullish_points += 1

    if bearish_bos:
        bearish_points += 1

    if bullish_fvg:
        bullish_points += 1

    if bearish_fvg:
        bearish_points += 1

    if rsi > 50 and rsi < 70:
        bullish_points += 1

    if rsi < 50 and rsi > 30:
        bearish_points += 1

    signal = "NO TRADE"
    confidence = 0

    # Strict confirmation filter
    if (
        bullish_points >= 5
        and trend == "BULLISH"
        and htf_trend == "BULLISH"
        and bullish_sweep
        and bullish_bos
        and rsi > 50
        and rsi < 70
    ):
        signal = "BUY"
        confidence = min(95, 65 + bullish_points * 5)

    elif (
        bearish_points >= 5
        and trend == "BEARISH"
        and htf_trend == "BEARISH"
        and bearish_sweep
        and bearish_bos
        and rsi < 50
        and rsi > 30
    ):
        signal = "SELL"
        confidence = min(95, 65 + bearish_points * 5)

    entry = price
    stop_loss = None
    target1 = None
    target2 = None

    if signal == "BUY":
        stop_loss = price - (atr * 1.5)
        target1 = price + (atr * 1.5)
        target2 = price + (atr * 2.5)

    elif signal == "SELL":
        stop_loss = price + (atr * 1.5)
        target1 = price - (atr * 1.5)
        target2 = price - (atr * 2.5)

    return {
        "symbol": symbol,
        "name": SYMBOLS[symbol]["name"],
        "timeframe": timeframe,
        "price": round(price, 5),
        "ema20": round(ema20, 5),
        "ema50": round(ema50, 5),
        "rsi": round(rsi, 2),
        "atr": round(atr, 5),
        "trend": trend,
        "htf_trend": htf_trend,
        "bullish_sweep": bullish_sweep,
        "bearish_sweep": bearish_sweep,
        "bullish_bos": bullish_bos,
        "bearish_bos": bearish_bos,
        "bullish_fvg": bullish_fvg,
        "bearish_fvg": bearish_fvg,
        "bullish_points": bullish_points,
        "bearish_points": bearish_points,
        "signal": signal,
        "confidence": confidence,
        "entry": round(entry, 5),
        "stop_loss": round(stop_loss, 5) if stop_loss is not None else None,
        "target1": round(target1, 5) if target1 is not None else None,
        "target2": round(target2, 5) if target2 is not None else None,
        "updated": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
        "note": (
            "4H direction is synthetic, calculated from 1H data."
        )
    }


HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NILESH AI FOREX PRO ULTRA V5</title>

<script src="https://s3.tradingview.com/tv.js"></script>

<style>
body {
    margin:0;
    background:#080d19;
    color:white;
    font-family:Arial;
}

header {
    background:#111b30;
    padding:18px;
    text-align:center;
}

h1 {
    color:#00e5ff;
    font-size:22px;
}

.container {
    padding:15px;
    max-width:850px;
    margin:auto;
}

.card {
    background:#111b30;
    padding:16px;
    border-radius:12px;
    margin-bottom:15px;
}

select,button,input {
    width:100%;
    padding:13px;
    margin-top:10px;
    border-radius:8px;
    border:none;
    font-size:15px;
}

button {
    background:#00c8ff;
    color:#00101b;
    font-weight:bold;
}

#tvchart {
    height:390px;
    width:100%;
}

.green {color:#00e676}
.red {color:#ff5252}
.yellow {color:#ffd740}

.result {
    font-size:22px;
    font-weight:bold;
}

.small {
    color:#aab8d0;
    font-size:13px;
}

#alerts {
    max-height:180px;
    overflow:auto;
}

</style>
</head>

<body>

<header>
<h1>⚡ NILESH AI</h1>
<div>FOREX TRADING PRO ULTRA V5</div>
<div class="small">
SMC • ICT • Liquidity • Market Structure
</div>
</header>

<div class="container">

<div class="card">
<h3>📊 MARKET SELECTION</h3>

<label>Choose Market</label>
<select id="symbol">
{% for key,item in symbols.items() %}
<option value="{{key}}">{{item.name}}</option>
{% endfor %}
</select>

<label>Timeframe</label>
<select id="timeframe">
<option value="5m">5 Minutes</option>
<option value="15m" selected>15 Minutes</option>
<option value="1h">1 Hour</option>
<option value="4h">4 Hours (Synthetic)</option>
</select>

<button onclick="analyze()">⚡ ANALYZE MARKET</button>
<button onclick="enableAlerts()">🔔 ENABLE SOUND & NOTIFICATIONS</button>
</div>

<div class="card">
<h3>📈 TRADINGVIEW LIVE CHART</h3>
<div id="tvchart"></div>
</div>

<div class="card">
<h3>⚡ AI MARKET REPORT</h3>
<div id="report">Select market and press Analyze Market.</div>
</div>

<div class="card">
<h3>🔍 AUTO SCANNER</h3>
<button onclick="toggleScanner()" id="scanButton">
START AUTO SCANNER
</button>
<p id="scannerStatus" class="small">
Scanner stopped.
</p>
</div>

<div class="card">
<h3>🔔 IN-APP ALERT HISTORY</h3>
<div id="alerts">No alerts yet.</div>
</div>

<div class="card">
<h3>🤖 NILESH AI CHAT</h3>
<input id="question" placeholder="Ask about Forex market...">
<button onclick="askAI()">SEND MESSAGE</button>
<div id="chatAnswer" class="small"></div>
</div>

<div class="card small">
Educational analysis only. Not financial advice.
No automatic trades are placed.
Market data may be delayed or unavailable.
Always verify prices with your broker.
</div>

</div>

<script>

const tvMap = {{ tv_map|tojson }};

let scannerTimer = null;
let lastAlertKey = "";
let audioCtx = null;
let notificationsEnabled = false;

function loadChart() {
    const s = document.getElementById("symbol").value;

    document.getElementById("tvchart").innerHTML = "";

    if (typeof TradingView === "undefined") {
        document.getElementById("tvchart").innerText =
            "TradingView chart could not load.";
        return;
    }

    new TradingView.widget({
        autosize:true,
        symbol:tvMap[s],
        interval:"15",
        timezone:"Asia/Kolkata",
        theme:"dark",
        style:"1",
        locale:"en",
        container_id:"tvchart",
        allow_symbol_change:false
    });
}

document.getElementById("symbol")
.addEventListener("change", loadChart);

loadChart();


async function analyze() {
    const symbol = document.getElementById("symbol").value;
    const timeframe = document.getElementById("timeframe").value;

    const box = document.getElementById("report");

    box.innerHTML = "⏳ Analyzing market...";

    try {
        const response = await fetch(
            `/api/analyze?symbol=${symbol}&timeframe=${timeframe}`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Analysis failed");
        }

        showReport(data);
        checkSignal(data);

    } catch(error) {
        box.innerHTML = "❌ " + error.message;
    }
}


function showReport(d) {

    let color = "yellow";

    if(d.signal === "BUY") color = "green";
    if(d.signal === "SELL") color = "red";

    document.getElementById("report").innerHTML = `

    <div class="result ${color}">
    ${d.signal}
    </div>

    <hr>

    <p>Market: ${d.name}</p>
    <p>Timeframe: ${d.timeframe}</p>
    <p>Price: ${d.price}</p>

    <p>EMA 20: ${d.ema20}</p>
    <p>EMA 50: ${d.ema50}</p>
    <p>RSI: ${d.rsi}</p>

    <hr>

    <p>Market Trend: ${d.trend}</p>
    <p>HTF Trend: ${d.htf_trend}</p>

    <p>Liquidity Sweep Bullish:
    ${d.bullish_sweep}</p>

    <p>Liquidity Sweep Bearish:
    ${d.bearish_sweep}</p>

    <p>BOS Bullish: ${d.bullish_bos}</p>
    <p>BOS Bearish: ${d.bearish_bos}</p>

    <p>FVG Bullish: ${d.bullish_fvg}</p>
    <p>FVG Bearish: ${d.bearish_fvg}</p>

    <hr>

    <p>BUY Score: ${d.bullish_points}</p>
    <p>SELL Score: ${d.bearish_points}</p>

    <p>Confidence: ${d.confidence}%</p>

    <hr>

    <p>Entry: ${d.entry}</p>
    <p>Stop Loss: ${d.stop_loss ?? "N/A"}</p>
    <p>Target 1: ${d.target1 ?? "N/A"}</p>
    <p>Target 2: ${d.target2 ?? "N/A"}</p>

    <hr>
    <p class="small">${d.note}</p>
    <p class="small">Updated: ${d.updated}</p>
    `;
}


function enableAlerts() {
    notificationsEnabled = true;

    if ("Notification" in window) {
        Notification.requestPermission();
    }

    try {
        audioCtx = new (window.AudioContext ||
                        window.webkitAudioContext)();

        audioCtx.resume();

        beep();
    } catch(e) {}

    alert("Alerts enabled. Keep this app open.");
}


function beep() {
    if(!audioCtx) return;

    const oscillator = audioCtx.createOscillator();
    const gain = audioCtx.createGain();

    oscillator.connect(gain);
    gain.connect(audioCtx.destination);

    oscillator.frequency.value = 880;
    gain.gain.value = 0.15;

    oscillator.start();

    setTimeout(() => oscillator.stop(), 500);
}


function checkSignal(d) {

    if(d.signal === "NO TRADE") return;

    const key = d.symbol + d.timeframe +
                d.signal + d.updated;

    if(key === lastAlertKey) return;

    lastAlertKey = key;

    const message =
        d.signal + " " + d.name +
        " Entry: " + d.entry +
        " SL: " + d.stop_loss;

    addAlert(message);

    if(notificationsEnabled) {

        beep();

        if("Notification" in window &&
           Notification.permission === "granted") {

            new Notification("NILESH AI ALERT", {
                body:message
            });
        }
    }
}


function addAlert(message) {

    const box = document.getElementById("alerts");

    if(box.innerText === "No alerts yet.") {
        box.innerHTML = "";
    }

    const item = document.createElement("p");
    item.innerText = "🔔 " + message;

    box.prepend(item);
}


function toggleScanner() {

    if(scannerTimer) {
        clearInterval(scannerTimer);
        scannerTimer = null;

        document.getElementById("scanButton").innerText =
            "START AUTO SCANNER";

        document.getElementById("scannerStatus").innerText =
            "Scanner stopped.";

        return;
    }

    analyze();

    scannerTimer = setInterval(analyze, 60000);

    document.getElementById("scanButton").innerText =
        "STOP AUTO SCANNER";

    document.getElementById("scannerStatus").innerText =
        "Scanner running. Checking every 60 seconds.";
}


async function askAI() {

    const question =
        document.getElementById("question").value;

    const answer =
        document.getElementById("chatAnswer");

    answer.innerText = "Thinking...";

    try {
        const response = await fetch("/api/chat", {
            method:"POST",
            headers:{"Content-Type":"application/json"},
            body:JSON.stringify({question})
        });

        const data = await response.json();

        answer.innerText = data.answer || data.error;

    } catch(e) {
        answer.innerText = "AI service unavailable.";
    }
}

</script>
</body>
</html>
"""


@app.route("/")
def home():
    tv_map = {
        key: value["tv"]
        for key, value in SYMBOLS.items()
    }

    return render_template_string(
        HTML,
        symbols=SYMBOLS,
        tv_map=tv_map
    )


@app.route("/health")
def health():
    return jsonify({"status": "ok", "version": "V5"})


@app.route("/api/analyze")
def api_analyze():
    symbol = request.args.get("symbol", "XAUUSD")
    timeframe = request.args.get("timeframe", "15m")

    try:
        result = analyze_market(symbol, timeframe)
        return jsonify(result)

    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()

    if not question:
        return jsonify({"error": "Please enter a question."}), 400

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        return jsonify({
            "answer": "Groq API key is not configured in Render."
        })

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are NILESH AI, a Forex education "
                            "assistant. Answer in Hindi, Marathi "
                            "or English according to the user. "
                            "Explain trading risks. Never promise "
                            "profit or invent live market prices. "
                            "Do not claim to place trades."
                        )
                    },
                    {"role": "user", "content": question}
                ],
                "temperature": 0.4,
                "max_tokens": 700
            },
            timeout=30
        )

        response.raise_for_status()

        answer = response.json()["choices"][0]["message"]["content"]

        return jsonify({"answer": answer})

    except Exception:
        return jsonify({
            "error": "AI service unavailable. Check Groq API settings."
        }), 503


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )
