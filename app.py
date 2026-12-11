
from flask import Flask, request, jsonify, render_template_string
import yfinance as yf
import pandas as pd
import numpy as np
import os
import requests
from datetime import datetime

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NILESH AI FOREX PRO ULTRA</title>
<script src="https://s3.tradingview.com/tv.js"></script>
<style>
*{box-sizing:border-box}
body{margin:0;background:#07111f;color:white;font-family:Arial}
header{background:#101e32;padding:18px;text-align:center}
h1{color:#00e5ff;font-size:23px;margin:0}
.sub{color:#9eb5ca;font-size:12px;margin-top:7px}
.container{padding:14px;max-width:950px;margin:auto}
.card{background:#122238;border:1px solid #263e59;
border-radius:13px;padding:16px;margin:13px 0}
label{display:block;margin:12px 0 6px;color:#9eb5ca}
select,input,button{width:100%;padding:13px;border-radius:8px;
border:0;font-size:15px;margin:5px 0}
select,input{background:#eaf2fa;color:#111}
button{background:#00bcd4;color:#00131a;font-weight:bold}
.result{white-space:pre-wrap;line-height:1.7;font-size:14px}
.green{color:#00e676}.red{color:#ff5252}.yellow{color:#ffca28}
#tvchart{height:430px}
.chatbox{height:230px;overflow:auto;background:#081522;
padding:10px;border-radius:8px;white-space:pre-wrap}
.small{font-size:12px;color:#9eb5ca}
</style>
</head>
<body>
<header>
<h1>⚡ NILESH AI</h1>
<div style="color:white;font-weight:bold">FOREX TRADING PRO ULTRA V2</div>
<div class="sub">SMC • ICT • Liquidity • Market Structure • AI Assistant</div>
</header>

<div class="container">

<div class="card">
<h3>📊 LIVE MARKET ANALYSIS</h3>

<label>Choose Market</label>
<select id="symbol">
<option value="GC=F">Gold XAUUSD</option>
<option value="SI=F">Silver XAGUSD</option>
<option value="EURUSD=X">EUR/USD</option>
<option value="GBPUSD=X">GBP/USD</option>
<option value="USDJPY=X">USD/JPY</option>
<option value="BTC-USD">Bitcoin</option>
<option value="ETH-USD">Ethereum</option>
</select>

<label>Timeframe</label>
<select id="tf">
<option value="5m">5 Minutes</option>
<option value="15m">15 Minutes</option>
<option value="1h">1 Hour</option>
<option value="4h">4 Hours (Synthetic)</option>
<option value="1d">Daily</option>
</select>

<button onclick="analyze()">⚡ ANALYZE MARKET</button>
<div id="analysis" class="result">Your market analysis will appear here.</div>
</div>

<div class="card">
<h3>📈 TRADINGVIEW CHART</h3>
<div id="tvchart"></div>
</div>

<div class="card">
<h3>🤖 NILESH AI FOREX CHAT</h3>
<div id="chatbox" class="chatbox">Namaste! Main NILESH AI hoon. Aap Forex, SMC, ICT aur trading ke sawal pooch sakte hain.</div>
<input id="question" placeholder="Ask your Forex question...">
<button onclick="sendChat()">SEND MESSAGE</button>
</div>

<div class="card">
<h3>🛡️ RISK MANAGEMENT</h3>
<div class="small">
• Har trade se pehle Stop Loss set karein.<br>
• Ek trade mein account ka 1% se zyada risk na lein.<br>
• Minimum Risk Reward 1:2 ka target rakhein.<br>
• Confirmation na mile to NO TRADE.<br>
• Pehle demo account par test karein.
</div>
</div>

<div class="small" style="text-align:center;padding:15px">
NILESH AI FOREX PRO ULTRA V2 | Educational Analysis Only
</div>
</div>

<script>
let currentSymbol = "GC=F";

function loadChart(){
let s=document.getElementById("symbol").value;
currentSymbol=s;

let tvSymbol={
"GC=F":"OANDA:XAUUSD",
"SI=F":"OANDA:XAGUSD",
"EURUSD=X":"OANDA:EURUSD",
"GBPUSD=X":"OANDA:GBPUSD",
"USDJPY=X":"OANDA:USDJPY",
"BTC-USD":"BINANCE:BTCUSDT",
"ETH-USD":"BINANCE:ETHUSDT"
}[s];

document.getElementById("tvchart").innerHTML="";
new TradingView.widget({
"autosize":true,
"symbol":tvSymbol,
"interval":"15",
"timezone":"Asia/Kolkata",
"theme":"dark",
"style":"1",
"locale":"en",
"container_id":"tvchart",
"allow_symbol_change":true
});
}

async function analyze(){
let box=document.getElementById("analysis");
box.innerText="⏳ Market data analysis running...";

let data={
symbol:document.getElementById("symbol").value,
timeframe:document.getElementById("tf").value
};

try{
let r=await fetch("/analyze",{
method:"POST",
headers:{"Content-Type":"application/json"},
body:JSON.stringify(data)
});
let j=await r.json();
box.innerText=j.result || j.error;
}catch(e){
box.innerText="Market analysis error. Please try again.";
}
}

async function sendChat(){
let q=document.getElementById("question").value;
if(!q)return;

let box=document.getElementById("chatbox");
box.innerText+="\\n\\nYOU: "+q+"\\nNILESH AI: Thinking...";

document.getElementById("question").value="";

try{
let r=await fetch("/chat",{
method:"POST",
headers:{"Content-Type":"application/json"},
body:JSON.stringify({message:q})
});
let j=await r.json();
box.innerText+="\\n"+(j.reply || j.error);
box.scrollTop=box.scrollHeight;
}catch(e){
box.innerText+="\\nConnection error.";
}
}

document.getElementById("symbol").addEventListener("change",loadChart);
loadChart();
</script>
</body>
</html>
"""

def get_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = -delta.clip(upper=0).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def analyze_market(symbol, timeframe):
    interval_map = {
        "5m": ("5m", "5d"),
        "15m": ("15m", "30d"),
        "1h": ("1h", "730d"),
        "4h": ("1h", "730d"),
        "1d": ("1d", "5y")
    }

    if timeframe not in interval_map:
        return "Invalid timeframe."

    interval, period = interval_map[timeframe]

    df = yf.download(
        symbol,
        period=period,
        interval=interval,
        progress=False,
        auto_adjust=True
    )

    if df.empty or len(df) < 60:
        return "Market data unavailable or insufficient. Try another timeframe."

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.dropna()

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    ema20 = close.ewm(span=20).mean()
    ema50 = close.ewm(span=50).mean()
    rsi = get_rsi(close)

    price = float(close.iloc[-1])
    e20 = float(ema20.iloc[-1])
    e50 = float(ema50.iloc[-1])
    rv = float(rsi.iloc[-1])

    recent_high = float(high.iloc[-21:-1].max())
    recent_low = float(low.iloc[-21:-1].min())

    previous_high = float(high.iloc[-2])
    previous_low = float(low.iloc[-2])

    current_high = float(high.iloc[-1])
    current_low = float(low.iloc[-1])
    current_close = float(close.iloc[-1])

    bullish_sweep = current_low < recent_low and current_close > recent_low
    bearish_sweep = current_high > recent_high and current_close < recent_high

    bullish_structure = price > e20 > e50
    bearish_structure = price < e20 < e50

    reasons = []

    if bullish_structure:
        reasons.append("EMA trend: BULLISH")
    elif bearish_structure:
        reasons.append("EMA trend: BEARISH")
    else:
        reasons.append("EMA trend: MIXED")

    if bullish_sweep:
        reasons.append("Liquidity: Possible sell-side liquidity sweep")
    elif bearish_sweep:
        reasons.append("Liquidity: Possible buy-side liquidity sweep")
    else:
        reasons.append("Liquidity: No clear sweep detected")

    if price > recent_high:
        reasons.append("Structure: Possible bullish breakout")
    elif price < recent_low:
        reasons.append("Structure: Possible bearish breakout")
    else:
        reasons.append("Structure: Price inside recent range")

    if len(df) >= 3:
        h2 = float(high.iloc[-2])
        l2 = float(low.iloc[-2])
        h3 = float(high.iloc[-3])
        l3 = float(low.iloc[-3])

        if current_low > h2 and l2 > h3:
            reasons.append("FVG: Possible bullish imbalance")
        elif current_high < l2 and h2 < l3:
            reasons.append("FVG: Possible bearish imbalance")
        else:
            reasons.append("FVG: No simple 3-candle gap detected")

    bullish_points = sum([
        bullish_structure,
        bullish_sweep,
        price > recent_high,
        45 < rv < 70
    ])

    bearish_points = sum([
        bearish_structure,
        bearish_sweep,
        price < recent_low,
        30 < rv < 55
    ])

    if bullish_points >= 3 and bullish_structure and (bullish_sweep or price > recent_high):
        signal = "BUY BIAS — WAIT FOR ENTRY CONFIRMATION"
    elif bearish_points >= 3 and bearish_structure and (bearish_sweep or price < recent_low):
        signal = "SELL BIAS — WAIT FOR ENTRY CONFIRMATION"
    else:
        signal = "NO TRADE — WAIT FOR CONFIRMATION"

    result = f"""
⚡ NILESH AI MARKET REPORT

Symbol: {symbol}
Timeframe: {timeframe}
Price: {price:.5f}

EMA 20: {e20:.5f}
EMA 50: {e50:.5f}
RSI 14: {rv:.2f}

Recent High: {recent_high:.5f}
Recent Low: {recent_low:.5f}

----------------------------
SMART MONEY ANALYSIS
----------------------------
{chr(10).join(reasons)}

----------------------------
FINAL MARKET BIAS
----------------------------
{signal}

Bullish score: {bullish_points}/4
Bearish score: {bearish_points}/4

IMPORTANT:
This is an automated basic technical scan,
not a confirmed institutional SMC/ICT setup.

Order Block, FVG and liquidity concepts need
manual chart confirmation. No guaranteed signal.
"""

    return result

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json(silent=True) or {}
    symbol = data.get("symbol", "GC=F")
    timeframe = data.get("timeframe", "15m")

    allowed = [
        "GC=F", "SI=F", "EURUSD=X",
        "GBPUSD=X", "USDJPY=X", "BTC-USD", "ETH-USD"
    ]

    if symbol not in allowed:
        return jsonify({"error": "Unsupported symbol"}), 400

    try:
        result = analyze_market(symbol, timeframe)
        return jsonify({"result": result})
    except Exception as e:
        return jsonify({"error": "Analysis error: " + str(e)}), 500

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "").strip()

    if not message:
        return jsonify({"reply": "Please enter a question."})

    api_key = os.environ.get("GROQ_API_KEY")

    if not api_key:
        return jsonify({
            "reply": "AI API key abhi connect nahi hai. Market analysis available hai. AI chat activate karne ke liye Groq API key connect karni hogi."
        })

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": "Bearer " + api_key,
                "Content-Type": "application/json"
            },
            json={
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {
                        "role": "system",
                        "content": """
You are NILESH AI FOREX TRADING PRO ULTRA.
You are an expert Forex education assistant.
Explain in simple Hindi, Marathi or English.
Teach SMC, ICT, liquidity, order blocks,
FVG, BOS, CHOCH, risk management and strategies.
Never promise guaranteed profits.
Never invent live prices or claim certainty.
Always explain risk and confirmation.
If setup is unclear, recommend NO TRADE.
"""
                    },
                    {"role": "user", "content": message}
                ],
                "temperature": 0.4,
                "max_tokens": 1200
            },
            timeout=40
        )

        response.raise_for_status()
        answer = response.json()["choices"][0]["message"]["content"]
        return jsonify({"reply": answer})

    except Exception:
        return jsonify({
            "reply": "AI service abhi available nahi hai. Thodi der baad try karein."
        })

@app.route("/health")
def health():
    return jsonify({
        "status": "online",
        "app": "NILESH AI FOREX PRO ULTRA V2",
        "time": datetime.utcnow().isoformat()
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
