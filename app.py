import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
import yfinance as yf
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

SYMBOLS = {
    "GC=F": "Gold XAUUSD (Futures Proxy)",
    "SI=F": "Silver XAGUSD (Futures Proxy)",
    "EURUSD=X": "EUR/USD",
    "GBPUSD=X": "GBP/USD",
    "USDJPY=X": "USD/JPY",
    "AUDUSD=X": "AUD/USD",
    "USDCHF=X": "USD/CHF",
    "USDCAD=X": "USD/CAD",
    "BTC-USD": "Bitcoin",
    "ETH-USD": "Ethereum"
}

TIMEFRAMES = {
    "5m": ("5m", "5d"),
    "15m": ("15m", "30d"),
    "1h": ("1h", "730d"),
    "4h": ("1h", "730d"),
    "1d": ("1d", "5y")
}

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NILESH AI FOREX PRO ULTRA V3</title>
<script src="https://s3.tradingview.com/tv.js"></script>

<style>
*{box-sizing:border-box}
body{margin:0;background:#07111f;color:white;font-family:Arial}
header{text-align:center;background:#10243b;padding:20px}
h1{color:#00e5ff}
main{max-width:950px;margin:auto;padding:12px}
.card{background:#102238;padding:16px;border-radius:13px;margin:14px 0}
h2{color:#00d9ee;font-size:19px}
select,input,button{width:100%;padding:13px;margin:6px 0;border-radius:8px;border:0;font-size:15px}
select,input{background:#edf4fa;color:#111}
button{background:#00c7dc;color:#00131a;font-weight:bold}
.out{white-space:pre-wrap;line-height:1.6;font-size:14px}
#tvchart{height:420px}
.chat{height:220px;overflow:auto;background:#071522;padding:12px;white-space:pre-wrap}
.note{font-size:12px;color:#a9bfd3;line-height:1.5}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
@media(max-width:600px){.grid{grid-template-columns:1fr}}
</style>
</head>

<body>

<header>
<h1>⚡ NILESH AI</h1>
<b>FOREX TRADING PRO ULTRA V3</b>
<p>SMC • ICT • Liquidity • Market Structure • AI</p>
</header>

<main>

<div class="card">
<h2>📊 MARKET ANALYSIS</h2>

<label>Choose Market</label>
<select id="symbol">
{% for s,n in symbols.items() %}
<option value="{{s}}">{{n}}</option>
{% endfor %}
</select>

<label>Timeframe</label>
<select id="tf">
<option value="5m">5 Minutes</option>
<option value="15m">15 Minutes</option>
<option value="1h">1 Hour</option>
<option value="4h">4 Hours Synthetic</option>
<option value="1d">Daily</option>
</select>

<button onclick="analyze()">⚡ ANALYZE MARKET</button>
<div id="analysis" class="out">Analysis will appear here.</div>
</div>

<div class="card">
<h2>📈 TRADINGVIEW CHART</h2>
<div id="tvchart"></div>
</div>

<div class="card">
<h2>🔎 MARKET SCANNER</h2>
<button onclick="scan()">SCAN MARKETS</button>
<div id="scanner" class="out"></div>
</div>

<div class="card">
<h2>🧮 RISK CALCULATOR</h2>
<input id="balance" type="number" value="1000" placeholder="Account Balance">
<input id="riskpct" type="number" value="1" placeholder="Risk Percentage">
<button onclick="riskCalc()">CALCULATE RISK</button>
<div id="riskout" class="out"></div>
</div>

<div class="card">
<h2>🤖 NILESH AI FOREX CHAT</h2>
<div class="chat" id="chatlog">
Namaste! Main NILESH AI hoon.
Aap Forex, SMC, ICT aur trading ke sawal pooch sakte hain.
</div>

<input id="question" placeholder="Ask your Forex question">
<button onclick="sendChat()">SEND MESSAGE</button>
</div>

<div class="card">
<h2>📒 TRADE JOURNAL</h2>
<input id="jpair" placeholder="Currency Pair">
<select id="jresult">
<option>WIN</option>
<option>LOSS</option>
<option>BREAKEVEN</option>
</select>
<input id="jnotes" placeholder="Trade Notes">
<button onclick="addTrade()">SAVE TRADE</button>
<div id="journal" class="out"></div>
</div>

<div class="card note">
<b>IMPORTANT:</b>
This application is for educational analysis.
No guaranteed profits.
Always verify market data and chart confirmations.
Use demo trading before risking real money.
</div>

</main>

<script>

let journal=[];

const tvMap={
"GC=F":"COMEX:GC1!",
"SI=F":"COMEX:SI1!",
"EURUSD=X":"OANDA:EURUSD",
"GBPUSD=X":"OANDA:GBPUSD",
"USDJPY=X":"OANDA:USDJPY",
"AUDUSD=X":"OANDA:AUDUSD",
"USDCHF=X":"OANDA:USDCHF",
"USDCAD=X":"OANDA:USDCAD",
"BTC-USD":"BINANCE:BTCUSDT",
"ETH-USD":"BINANCE:ETHUSDT"
};

function loadChart(){

let s=document.getElementById("symbol").value;

document.getElementById("tvchart").innerHTML="";

new TradingView.widget({
autosize:true,
symbol:tvMap[s],
interval:"15",
timezone:"Asia/Kolkata",
theme:"dark",
style:"1",
locale:"en",
container_id:"tvchart",
allow_symbol_change:false,
});

}

document.getElementById("symbol").addEventListener("change",loadChart);

loadChart();

async function analyze(){

let box=document.getElementById("analysis");

box.innerText="Analysing market...";

try{

let r=await fetch("/analyze",{
method:"POST",
headers:{"Content-Type":"application/json"},
body:JSON.stringify({
symbol:document.getElementById("symbol").value,
timeframe:document.getElementById("tf").value
})
});

let j=await r.json();

box.innerText=j.result||j.error;

}catch(e){

box.innerText="Connection error";

}

}

async function scan(){

let box=document.getElementById("scanner");

box.innerText="Scanning...";

let r=await fetch("/scan");

let j=await r.json();

box.innerText=j.result||j.error;

}

async function sendChat(){

let q=document.getElementById("question").value.trim();

if(!q)return;

let box=document.getElementById("chatlog");

box.innerText+="\\n\\nYOU: "+q+"\\nNILESH AI: Thinking...";

document.getElementById("question").value="";

try{

let r=await fetch("/chat",{
method:"POST",
headers:{"Content-Type":"application/json"},
body:JSON.stringify({message:q})
});

let j=await r.json();

box.innerText+="\\n"+(j.reply||j.error);

box.scrollTop=box.scrollHeight;

}catch(e){

box.innerText+="\\nConnection error";

}

}

function riskCalc(){

let b=Number(document.getElementById("balance").value);

let p=Number(document.getElementById("riskpct").value);

if(b<=0||p<=0||p>5){

document.getElementById("riskout").innerText="Enter valid values. Risk must be 0.1% to 5%.";

return;

}

document.getElementById("riskout").innerText=
"Maximum risk amount: "+(b*p/100).toFixed(2);

}

function addTrade(){

let pair=document.getElementById("jpair").value;

if(!pair)return;

journal.push(
pair+" | "+
document.getElementById("jresult").value+" | "+
document.getElementById("jnotes").value
);

document.getElementById("journal").innerText=journal.join("\\n");

}

</script>

</body>
</html>
"""


def get_data(symbol, timeframe):

    interval, period = TIMEFRAMES[timeframe]

    df = yf.download(
        symbol,
        period=period,
        interval=interval,
        progress=False,
        auto_adjust=True
    )

    if df.empty:
        raise ValueError("Market data unavailable.")

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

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
        raise ValueError("Not enough market candles.")

    return df


def market_analysis(symbol, timeframe):

    df = get_data(symbol, timeframe)

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    ema20 = close.ewm(span=20).mean()
    ema50 = close.ewm(span=50).mean()

    delta = close.diff()

    gain = delta.clip(lower=0).rolling(14).mean()
    loss = -delta.clip(upper=0).rolling(14).mean()

    rs = gain / loss.replace(0, np.nan)

    rsi = float((100-(100/(1+rs))).iloc[-1])

    price = float(close.iloc[-1])
    e20 = float(ema20.iloc[-1])
    e50 = float(ema50.iloc[-1])

    recent_high = float(high.iloc[-21:-1].max())
    recent_low = float(low.iloc[-21:-1].min())

    current_high = float(high.iloc[-1])
    current_low = float(low.iloc[-1])
    current_close = float(close.iloc[-1])

    bullish_sweep = (
        current_low < recent_low and
        current_close > recent_low
    )

    bearish_sweep = (
        current_high > recent_high and
        current_close < recent_high
    )

    bullish_bos = current_close > recent_high
    bearish_bos = current_close < recent_low

    bullish_fvg = float(low.iloc[-1]) > float(high.iloc[-3])
    bearish_fvg = float(high.iloc[-1]) < float(low.iloc[-3])

    bullish_trend = price > e20 > e50
    bearish_trend = price < e20 < e50

    bullish_score = sum([
        bullish_trend,
        bullish_sweep,
        bullish_bos,
        bullish_fvg,
        50 < rsi < 70
    ])

    bearish_score = sum([
        bearish_trend,
        bearish_sweep,
        bearish_bos,
        bearish_fvg,
        30 < rsi < 50
    ])

    signal = "NO TRADE — WAIT FOR CONFIRMATION"

    if (
        bullish_score >= 4 and
        bullish_trend and
        (bullish_sweep or bullish_bos)
    ):

        signal = "BULLISH BIAS — WAIT FOR ENTRY CONFIRMATION"

    elif (
        bearish_score >= 4 and
        bearish_trend and
        (bearish_sweep or bearish_bos)
    ):

        signal = "BEARISH BIAS — WAIT FOR ENTRY CONFIRMATION"

    report = f"""
⚡ NILESH AI MARKET REPORT

Symbol: {symbol}
Timeframe: {timeframe}

Last Available Price: {price:.5f}

EMA 20: {e20:.5f}
EMA 50: {e50:.5f}
RSI 14: {rsi:.2f}

Recent High: {recent_high:.5f}
Recent Low: {recent_low:.5f}

------------------------
SMC / ICT SCREEN
------------------------

Trend: {"BULLISH" if bullish_trend else "BEARISH" if bearish_trend else "MIXED"}

Liquidity:
{"Possible Sell-side Sweep" if bullish_sweep else "Possible Buy-side Sweep" if bearish_sweep else "No clear sweep"}

Structure:
{"Possible Bullish BOS" if bullish_bos else "Possible Bearish BOS" if bearish_bos else "No breakout"}

FVG:
{"Possible Bullish FVG" if bullish_fvg else "Possible Bearish FVG" if bearish_fvg else "Not detected"}

Bullish Score: {bullish_score}/5
Bearish Score: {bearish_score}/5

------------------------
FINAL MARKET BIAS
------------------------

{signal}

This is a simplified technical screening.
It is not a confirmed institutional SMC/ICT setup.
No guaranteed trading signal.
"""

    return report


@app.route("/")
def home():

    return render_template_string(
        HTML,
        symbols=SYMBOLS
    )


@app.route("/analyze", methods=["POST"])
def analyze():

    data = request.get_json(silent=True) or {}

    symbol = data.get("symbol", "GC=F")
    timeframe = data.get("timeframe", "15m")

    if symbol not in SYMBOLS or timeframe not in TIMEFRAMES:

        return jsonify(error="Invalid market or timeframe"), 400

    try:

        result = market_analysis(symbol, timeframe)

        return jsonify(result=result)

    except Exception as e:

        app.logger.exception("Analysis error")

        return jsonify(error=str(e)), 500


@app.route("/scan")
def scan():

    results = []

    for symbol in [
        "EURUSD=X",
        "GBPUSD=X",
        "USDJPY=X",
        "GC=F"
    ]:

        try:

            result = market_analysis(symbol, "1h")

            bias = result.split("FINAL MARKET BIAS")[-1].strip()

            results.append(symbol + ": " + bias)

        except Exception:

            results.append(symbol + ": DATA UNAVAILABLE")

    return jsonify(
        result="MARKET SCANNER\\n\\n" + "\\n\\n".join(results)
    )


@app.route("/chat", methods=["POST"])
def chat():

    data = request.get_json(silent=True) or {}

    message = str(data.get("message", "")).strip()

    if not message:

        return jsonify(reply="Please enter a question.")

    api_key = os.environ.get("GROQ_API_KEY", "").strip()

    if not api_key:

        return jsonify(
            reply="GROQ_API_KEY missing. Add it in Render Environment."
        )

    model = os.environ.get(
        "GROQ_MODEL",
        "openai/gpt-oss-120b"
    )

    try:

        response = requests.post(

            "https://api.groq.com/openai/v1/chat/completions",

            headers={
                "Authorization": "Bearer " + api_key,
                "Content-Type": "application/json"
            },

            json={

                "model": model,

                "messages": [

                    {
                        "role": "system",

                        "content": """
You are NILESH AI FOREX TRADING ASSISTANT.

Teach Forex, SMC, ICT, liquidity, BOS, CHOCH,
FVG, Order Blocks, risk management and trading psychology.

Reply in Hindi, Marathi or English according to the user.

Explain chart analysis step by step.

Never invent live market prices.
Never promise guaranteed profit.
Never claim to see a chart unless image/data is supplied.
Never force BUY or SELL.
If confirmation is weak, recommend NO TRADE.

Explain that all trading involves risk.
"""
                    },

                    {
                        "role": "user",
                        "content": message
                    }

                ],

                "temperature": 0.3,
                "max_tokens": 1200

            },

            timeout=45

        )

        if not response.ok:

            app.logger.error(
                "Groq error: %s",
                response.text[:1000]
            )

            return jsonify(
                reply="Groq API error. Check Render logs, API key, model and account limits."
            )

        result = response.json()

        answer = result["choices"][0]["message"]["content"]

        return jsonify(reply=answer)

    except requests.RequestException:

        app.logger.exception("Groq connection failed")

        return jsonify(
            reply="AI connection failed. Please try again."
        )


@app.route("/health")
def health():

    return jsonify({

        "status": "online",

        "app": "NILESH AI FOREX PRO ULTRA V3",

        "time": datetime.now(timezone.utc).isoformat()

    })


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )
