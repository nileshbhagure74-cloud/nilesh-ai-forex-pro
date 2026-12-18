import os
import requests
import yfinance as yf
import pandas as pd
import numpy as np

from flask import Flask, request, jsonify, render_template_string
from datetime import datetime

app = Flask(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = "openai/gpt-oss-120b"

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


def get_market_data(symbol, timeframe):

    if symbol not in SYMBOLS:
        raise ValueError("Invalid market symbol")

    interval, period = TIMEFRAMES.get(
        timeframe, ("15m", "5d")
    )

    ticker = yf.Ticker(SYMBOLS[symbol]["data"])

    df = ticker.history(
        period=period,
        interval=interval,
        auto_adjust=False
    )

    if df.empty:
        raise ValueError(
            "Market data unavailable. Please try again."
        )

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
        raise ValueError("Not enough candle data")

    return df


def calculate_rsi(close, period=14):

    delta = close.diff()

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

    df = get_market_data(symbol, timeframe)

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    df["EMA20"] = close.ewm(span=20).mean()
    df["EMA50"] = close.ewm(span=50).mean()
    df["RSI"] = calculate_rsi(close)

    last = df.iloc[-1]

    price = float(last["Close"])
    ema20 = float(last["EMA20"])
    ema50 = float(last["EMA50"])
    rsi = float(last["RSI"])

    atr = float(
        (high - low).rolling(14).mean().iloc[-1]
    )

    if not np.isfinite(atr) or atr <= 0:
        raise ValueError("ATR unavailable")

    trend = (
        "BULLISH" if ema20 > ema50
        else "BEARISH" if ema20 < ema50
        else "NEUTRAL"
    )

    # Approximate liquidity and structure levels
    recent_high = float(high.iloc[-21:-1].max())
    recent_low = float(low.iloc[-21:-1].min())

    bullish_sweep = (
        float(last["Low"]) < recent_low
        and price > recent_low
    )

    bearish_sweep = (
        float(last["High"]) > recent_high
        and price < recent_high
    )

    bullish_bos = price > recent_high
    bearish_bos = price < recent_low

    bullish_fvg = (
        float(low.iloc[-1]) > float(high.iloc[-3])
    )

    bearish_fvg = (
        float(high.iloc[-1]) < float(low.iloc[-3])
    )

    # Higher timeframe confirmation
    htf = get_market_data(symbol, "4h")

    htf_ema20 = htf["Close"].ewm(
        span=20
    ).mean().iloc[-1]

    htf_ema50 = htf["Close"].ewm(
        span=50
    ).mean().iloc[-1]

    htf_trend = (
        "BULLISH" if htf_ema20 > htf_ema50
        else "BEARISH" if htf_ema20 < htf_ema50
        else "NEUTRAL"
    )

    buy_score = 0
    sell_score = 0

    if trend == "BULLISH":
        buy_score += 1

    if trend == "BEARISH":
        sell_score += 1

    if htf_trend == "BULLISH":
        buy_score += 1

    if htf_trend == "BEARISH":
        sell_score += 1

    if bullish_sweep:
        buy_score += 1

    if bearish_sweep:
        sell_score += 1

    if bullish_bos:
        buy_score += 1

    if bearish_bos:
        sell_score += 1

    if bullish_fvg:
        buy_score += 1

    if bearish_fvg:
        sell_score += 1

    if 50 < rsi < 70:
        buy_score += 1

    if 30 < rsi < 50:
        sell_score += 1

    signal = "NO TRADE"
    confidence = 0

    # Strict signal filter
    if (
        trend == "BULLISH"
        and htf_trend == "BULLISH"
        and bullish_sweep
        and bullish_bos
        and 50 < rsi < 70
    ):
        signal = "BUY"
        confidence = 75

    elif (
        trend == "BEARISH"
        and htf_trend == "BEARISH"
        and bearish_sweep
        and bearish_bos
        and 30 < rsi < 50
    ):
        signal = "SELL"
        confidence = 75

    entry = price
    sl = None
    tp1 = None
    tp2 = None

    if signal == "BUY":
        sl = price - atr * 1.5
        tp1 = price + atr * 1.5
        tp2 = price + atr * 2.5

    elif signal == "SELL":
        sl = price + atr * 1.5
        tp1 = price - atr * 1.5
        tp2 = price - atr * 2.5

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
        "bullish_sweep": bool(bullish_sweep),
        "bearish_sweep": bool(bearish_sweep),
        "bullish_bos": bool(bullish_bos),
        "bearish_bos": bool(bearish_bos),
        "bullish_fvg": bool(bullish_fvg),
        "bearish_fvg": bool(bearish_fvg),
        "buy_score": buy_score,
        "sell_score": sell_score,
        "signal": signal,
        "confidence": confidence,
        "entry": round(entry, 5),
        "stop_loss": round(sl, 5) if sl is not None else None,
        "target1": round(tp1, 5) if tp1 is not None else None,
        "target2": round(tp2, 5) if tp2 is not None else None,
        "updated": datetime.utcnow().strftime(
            "%Y-%m-%d %H:%M UTC"
        ),
        "data_note": (
            "Gold and Silver use futures proxies. "
            "4H is synthetic from 1H candles. "
            "SMC signals are approximations."
        )
        }
    # ==========================================
# NILESH AI V6 - PART 2
# GROQ AI CHAT + MARKET API
# ==========================================

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def ask_groq(question, market_data=None):

    if not GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY missing in Render Environment."
        )

    system_prompt = """
You are NILESH AI, a professional Forex market
education and technical analysis assistant.

LANGUAGES:
- Hindi
- Marathi
- English

TRADING KNOWLEDGE:
- Smart Money Concepts (SMC)
- ICT concepts
- Liquidity sweep
- Buy-side liquidity
- Sell-side liquidity
- BOS
- CHoCH
- Fair Value Gap
- Order Blocks
- Premium and Discount
- Market Structure
- Risk Management
- Multi Timeframe Analysis

IMPORTANT RULES:

1. Analyze only the market data supplied to you.
2. Never invent live prices or candle information.
3. Never guarantee profits.
4. Never force BUY or SELL signals.
5. If confirmation is missing, say NO TRADE.
6. Explain why a trade is or is not ready.
7. Explain what confirmation is still required.
8. Always discuss Stop Loss and risk.
9. Never claim that you placed a trade.
10. Clearly distinguish actual data from assumptions.

When the user asks whether to trade, explain:

- Current market trend
- Higher timeframe direction
- Liquidity sweep
- BOS and CHoCH evidence
- FVG evidence
- RSI and EMA
- BUY or SELL conditions
- Entry trigger
- Stop Loss
- Target 1
- Target 2
- Reasons to wait

If exact entry confirmation is missing,
recommend waiting rather than guessing.

You are an educational analysis assistant.
You are not a financial advisor.
"""

    if market_data is None:
        market_context = (
            "No current market data supplied. "
            "Do not invent prices. Ask the user "
            "to run Analyze Market first."
        )
    else:
        market_context = (
            "CURRENT MARKET ANALYSIS DATA:\n"
            + str(market_data)
        )

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": (
                    market_context
                    + "\n\nUSER QUESTION:\n"
                    + question
                )
            }
        ],
        "temperature": 0.4,
        "max_completion_tokens": 1200
    }

    response = requests.post(
        GROQ_URL,
        headers={
            "Authorization": "Bearer " + GROQ_API_KEY,
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=45
    )

    if response.status_code != 200:
        try:
            error_data = response.json()
            error_message = error_data.get(
                "error", {}
            ).get("message", "Groq API request failed.")
        except Exception:
            error_message = "Groq API request failed."

        raise RuntimeError(
            "Groq API Error: " + str(error_message)[:400]
        )

    result = response.json()

    answer = (
        result.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
    )

    if not answer:
        raise RuntimeError(
            "AI returned an empty response."
        )

    return answer


@app.route("/health")
def health():

    return jsonify({
        "status": "ok",
        "version": "NILESH AI V6",
        "ai_key_configured": bool(GROQ_API_KEY)
    })


@app.route("/api/analyze")
def api_analyze():

    symbol = request.args.get(
        "symbol", "XAUUSD"
    )

    timeframe = request.args.get(
        "timeframe", "15m"
    )

    try:

        result = analyze_market(
            symbol,
            timeframe
        )

        return jsonify(result)

    except Exception as error:

        app.logger.exception(
            "Market analysis failed"
        )

        return jsonify({
            "error": str(error)
        }), 400


@app.route("/api/chat", methods=["POST"])
def api_chat():

    data = request.get_json(
        silent=True
    ) or {}

    question = str(
        data.get("question", "")
    ).strip()

    symbol = str(
        data.get("symbol", "XAUUSD")
    )

    timeframe = str(
        data.get("timeframe", "15m")
    )

    if not question:

        return jsonify({
            "error": "Please enter your question."
        }), 400

    if len(question) > 2000:

        return jsonify({
            "error": "Question is too long. Maximum 2000 characters."
        }), 400

    if symbol not in SYMBOLS:

        return jsonify({
            "error": "Invalid market selection."
        }), 400

    if timeframe not in TIMEFRAMES:

        return jsonify({
            "error": "Invalid timeframe."
        }), 400

    try:

        # Fetch current market data for AI
        market_data = analyze_market(
            symbol,
            timeframe
        )

        # Send question and market report to Groq
        answer = ask_groq(
            question,
            market_data
        )

        return jsonify({
            "success": True,
            "answer": answer,
            "market": symbol,
            "timeframe": timeframe,
            "market_signal": market_data["signal"],
            "updated": market_data["updated"]
        })

    except RuntimeError as error:

        app.logger.exception(
            "AI service error"
        )

        return jsonify({
            "success": False,
            "error": str(error)
        }), 503

    except Exception as error:

        app.logger.exception(
            "AI chat failed"
        )

        return jsonify({
            "success": False,
            "error": (
                "Market data or AI service unavailable: "
                + str(error)[:250]
            )
        }), 503
        # ==========================================
# NILESH AI V6 - PART 3
# WEBSITE + TRADINGVIEW + ALERTS + CHAT
# ==========================================

HTML = """
<!DOCTYPE html>
<html>
<head>

<meta name="viewport" content="width=device-width, initial-scale=1">

<title>NILESH AI FOREX TRADING PRO ULTRA V6</title>

<script src="https://s3.tradingview.com/tv.js"></script>

<style>

body {
    margin:0;
    background:#080d19;
    color:white;
    font-family:Arial,sans-serif;
}

header {
    background:#111b30;
    padding:18px;
    text-align:center;
}

h1 {
    color:#00e5ff;
}

.container {
    max-width:900px;
    margin:auto;
    padding:14px;
}

.card {
    background:#111b30;
    padding:16px;
    border-radius:12px;
    margin-bottom:15px;
}

select,input,button {
    width:100%;
    padding:13px;
    margin-top:10px;
    border-radius:8px;
    border:none;
    box-sizing:border-box;
    font-size:15px;
}

button {
    background:#00c8ff;
    color:#00101b;
    font-weight:bold;
    cursor:pointer;
}

#tvchart {
    height:400px;
    width:100%;
}

.result {
    font-size:25px;
    font-weight:bold;
}

.green {color:#00e676;}
.red {color:#ff5252;}
.yellow {color:#ffd740;}

.small {
    color:#aab8d0;
    font-size:13px;
}

.chatbox {
    background:#080d19;
    padding:12px;
    border-radius:8px;
    min-height:100px;
    white-space:pre-wrap;
    overflow-wrap:anywhere;
}

</style>

</head>

<body>

<header>

<h1>⚡ NILESH AI</h1>

<h3>FOREX TRADING PRO ULTRA V6</h3>

<div class="small">
SMC • ICT • LIQUIDITY • AI MARKET ANALYSIS
</div>

</header>


<div class="container">


<div class="card">

<h3>📊 MARKET SELECTION</h3>

<label>Choose Market</label>

<select id="symbol">

{% for key,item in symbols.items() %}

<option value="{{key}}">
{{item.name}}
</option>

{% endfor %}

</select>


<label>Timeframe</label>

<select id="timeframe">

<option value="5m">5 Minutes</option>

<option value="15m" selected>15 Minutes</option>

<option value="1h">1 Hour</option>

<option value="4h">4 Hours Synthetic</option>

</select>


<button onclick="analyze()">
⚡ ANALYZE MARKET
</button>


<button onclick="enableAlerts()">
🔔 ENABLE SOUND & NOTIFICATIONS
</button>

</div>



<div class="card">

<h3>📈 TRADINGVIEW CHART</h3>

<div id="tvchart"></div>

</div>



<div class="card">

<h3>⚡ MARKET ANALYSIS REPORT</h3>

<div id="report">
Select market and press Analyze Market.
</div>

</div>



<div class="card">

<h3>🔍 AUTO SCANNER</h3>

<button id="scanButton" onclick="toggleScanner()">
START AUTO SCANNER
</button>

<p id="scannerStatus" class="small">
Scanner stopped.
</p>

</div>



<div class="card">

<h3>🤖 NILESH AI CHATBOT</h3>

<p class="small">
Ask questions about the selected market.
</p>

<input
id="question"
placeholder="Gold mein BUY kab lena chahiye?"
>

<button onclick="askAI()">
SEND MESSAGE
</button>

<br><br>

<div id="chatAnswer" class="chatbox">
Namaste! Main NILESH AI hoon.
Market select karke apna sawal poochhiye.
</div>

</div>



<div class="card">

<h3>🔔 ALERT HISTORY</h3>

<div id="alerts">
No alerts yet.
</div>

</div>



<div class="card small">

Educational market analysis only.

No guaranteed profit.

Market data may be delayed.

Always verify prices with your broker.

No automatic trades are placed.

</div>


</div>


<script>

const tvMap = {{ tv_map|tojson }};

let scannerTimer = null;

let lastAlertKey = "";

let audioCtx = null;

let notificationsEnabled = false;


function loadChart() {

    const symbol =
        document.getElementById("symbol").value;

    document.getElementById("tvchart").innerHTML = "";

    if(typeof TradingView === "undefined") {

        document.getElementById("tvchart").innerText =
            "TradingView could not load.";

        return;
    }

    new TradingView.widget({

        autosize:true,

        symbol:tvMap[symbol],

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
.addEventListener("change",loadChart);

loadChart();



async function analyze() {

    const symbol =
        document.getElementById("symbol").value;

    const timeframe =
        document.getElementById("timeframe").value;

    const report =
        document.getElementById("report");

    report.innerText = "Analyzing market...";

    try {

        const response = await fetch(
            `/api/analyze?symbol=${encodeURIComponent(symbol)}&timeframe=${encodeURIComponent(timeframe)}`
        );

        const data = await response.json();

        if(!response.ok) {
            throw new Error(data.error || "Analysis failed");
        }

        showReport(data);

        checkSignal(data);

    }

    catch(error) {

        report.innerText = "Error: " + error.message;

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

    <p>EMA20: ${d.ema20}</p>

    <p>EMA50: ${d.ema50}</p>

    <p>RSI: ${d.rsi}</p>

    <hr>

    <p>Trend: ${d.trend}</p>

    <p>Higher Timeframe: ${d.htf_trend}</p>

    <p>Bullish Sweep: ${d.bullish_sweep}</p>

    <p>Bearish Sweep: ${d.bearish_sweep}</p>

    <p>Bullish BOS: ${d.bullish_bos}</p>

    <p>Bearish BOS: ${d.bearish_bos}</p>

    <p>Bullish FVG: ${d.bullish_fvg}</p>

    <p>Bearish FVG: ${d.bearish_fvg}</p>

    <hr>

    <p>BUY Score: ${d.buy_score}</p>

    <p>SELL Score: ${d.sell_score}</p>

    <p>Confidence: ${d.confidence}%</p>

    <hr>

    <p>Entry: ${d.entry}</p>

    <p>Stop Loss: ${d.stop_loss ?? "N/A"}</p>

    <p>Target 1: ${d.target1 ?? "N/A"}</p>

    <p>Target 2: ${d.target2 ?? "N/A"}</p>

    <hr>

    <p class="small">${d.data_note}</p>

    <p class="small">Updated: ${d.updated}</p>

    `;

}



function enableAlerts() {

    notificationsEnabled = true;

    if("Notification" in window) {

        Notification.requestPermission();

    }

    try {

        audioCtx = new (
            window.AudioContext ||
            window.webkitAudioContext
        )();

        audioCtx.resume();

        beep();

    }

    catch(error) {}

    alert("Sound alerts enabled. Keep this page open.");

}



function beep() {

    if(!audioCtx) return;

    const oscillator =
        audioCtx.createOscillator();

    const gain =
        audioCtx.createGain();

    oscillator.connect(gain);

    gain.connect(audioCtx.destination);

    oscillator.frequency.value = 880;

    gain.gain.value = 0.15;

    oscillator.start();

    setTimeout(() => {

        oscillator.stop();

    },500);

}



function checkSignal(d) {

    if(d.signal === "NO TRADE") return;

    const key =
        d.symbol + "_" +
        d.timeframe + "_" +
        d.signal + "_" +
        d.updated;

    if(key === lastAlertKey) return;

    lastAlertKey = key;

    const message =
        d.signal + " " +
        d.name +
        " Entry: " + d.entry +
        " SL: " + d.stop_loss;

    addAlert(message);

    if(notificationsEnabled) {

        beep();

        if(
            "Notification" in window &&
            Notification.permission === "granted"
        ) {

            new Notification(
                "NILESH AI TRADE ALERT",
                {body:message}
            );

        }

    }

}



function addAlert(message) {

    const box =
        document.getElementById("alerts");

    if(box.innerText === "No alerts yet.") {

        box.innerHTML = "";

    }

    const item =
        document.createElement("p");

    item.innerText = "🔔 " + message;

    box.prepend(item);

}



function toggleScanner() {

    if(scannerTimer) {

        clearInterval(scannerTimer);

        scannerTimer = null;

        document.getElementById("scanButton")
        .innerText = "START AUTO SCANNER";

        document.getElementById("scannerStatus")
        .innerText = "Scanner stopped.";

        return;

    }

    analyze();

    scannerTimer = setInterval(
        analyze,
        60000
    );

    document.getElementById("scanButton")
    .innerText = "STOP AUTO SCANNER";

    document.getElementById("scannerStatus")
    .innerText = "Scanning every 60 seconds. Keep page open.";

}



async function askAI() {

    const question =
        document.getElementById("question").value.trim();

    const answer =
        document.getElementById("chatAnswer");

    const symbol =
        document.getElementById("symbol").value;

    const timeframe =
        document.getElementById("timeframe").value;

    if(!question) {

        answer.innerText = "Please enter your question.";

        return;

    }

    answer.innerText =
        "NILESH AI is analyzing market data...";

    try {

        const response = await fetch(
            "/api/chat",
            {
                method:"POST",

                headers:{
                    "Content-Type":"application/json"
                },

                body:JSON.stringify({

                    question:question,

                    symbol:symbol,

                    timeframe:timeframe

                })

            }
        );

        const data = await response.json();

        if(!response.ok) {

            throw new Error(
                data.error || "AI service unavailable"
            );

        }

        answer.innerText = data.answer;

    }

    catch(error) {

        answer.innerText =
            "AI Error: " + error.message;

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
    
