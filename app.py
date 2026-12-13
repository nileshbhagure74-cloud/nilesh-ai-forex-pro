import os
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import yfinance as yf
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

SYMBOLS = {
    "GC=F": {"name": "Gold (Futures Proxy)", "tv": "COMEX:GC1!"},
    "SI=F": {"name": "Silver (Futures Proxy)", "tv": "COMEX:SI1!"},
    "EURUSD=X": {"name": "EUR/USD", "tv": "OANDA:EURUSD"},
    "GBPUSD=X": {"name": "GBP/USD", "tv": "OANDA:GBPUSD"},
    "USDJPY=X": {"name": "USD/JPY", "tv": "OANDA:USDJPY"},
    "AUDUSD=X": {"name": "AUD/USD", "tv": "OANDA:AUDUSD"},
    "USDCHF=X": {"name": "USD/CHF", "tv": "OANDA:USDCHF"},
    "USDCAD=X": {"name": "USD/CAD", "tv": "OANDA:USDCAD"},
    "BTC-USD": {"name": "Bitcoin", "tv": "BINANCE:BTCUSDT"},
    "ETH-USD": {"name": "Ethereum", "tv": "BINANCE:ETHUSDT"},
}

TIMEFRAMES = {
    "5m": ("5m", "5d"),
    "15m": ("15m", "30d"),
    "1h": ("1h", "730d"),
    "4h": ("1h", "730d"),
    "1d": ("1d", "5y"),
}

HTML = r"""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NILESH AI FOREX TRADING PRO ULTRA V4</title>
<script src="https://s3.tradingview.com/tv.js"></script>

<style>
body{
margin:0;
background:#080d18;
color:white;
font-family:Arial;
}
.wrap{
max-width:1100px;
margin:auto;
padding:15px;
}
.card{
background:#111b2c;
border:1px solid #24334c;
border-radius:15px;
padding:15px;
margin-top:12px;
}
h1{font-size:22px}
select,button{
width:100%;
padding:13px;
margin-top:8px;
border-radius:9px;
background:#0a1423;
color:white;
border:1px solid #344866;
font-size:15px;
}
button{
background:#1768d2;
font-weight:bold;
}
.secondary{background:#26364e}
.grid{
display:grid;
grid-template-columns:repeat(auto-fit,minmax(230px,1fr));
gap:12px;
}
.signal{
font-size:27px;
font-weight:bold;
}
.buy{color:#20d39a}
.sell{color:#ff647c}
.wait{color:#ffc857}
.stat{
font-size:20px;
font-weight:bold;
margin-top:5px;
}
.small{
font-size:12px;
color:#9eacc2;
line-height:1.5;
}
#tvchart{
height:380px;
margin-top:10px;
}
#report{
white-space:pre-wrap;
line-height:1.6;
}
.alert{
padding:10px;
border-bottom:1px solid #24334c;
}
</style>
</head>

<body>
<div class="wrap">

<div class="card">
<h1>⚡ NILESH AI FOREX TRADING PRO ULTRA V4</h1>
<div class="small">
SMC • ICT • Liquidity • Market Structure • Trade Alerts
</div>
<p id="status">Scanner stopped</p>
</div>

<div class="grid">

<div class="card">

<label>SELECT MARKET</label>

<select id="symbol">
{% for s,item in symbols.items() %}
<option value="{{s}}">{{item.name}}</option>
{% endfor %}
</select>

<label>TIMEFRAME</label>

<select id="timeframe">
<option value="5m">5 Minutes</option>
<option value="15m" selected>15 Minutes</option>
<option value="1h">1 Hour</option>
<option value="4h">4 Hours (Synthetic)</option>
<option value="1d">1 Day</option>
</select>

<button id="analyzeBtn" onclick="analyzeNow()">
⚡ ANALYZE MARKET
</button>

<button class="secondary" onclick="startScanner()">
▶ START AUTO SCANNER
</button>

<button class="secondary" onclick="stopScanner()">
■ STOP SCANNER
</button>

<button class="secondary" onclick="enableNotifications()">
🔔 ENABLE NOTIFICATIONS
</button>

<button class="secondary" onclick="testAlarm()">
🔊 TEST ALARM
</button>

<p class="small">
Keep this page open for automatic scanning and sound alerts.
</p>

</div>

<div class="card">

<h3>LIVE MARKET RESULT</h3>

<div id="signal" class="signal wait">
WAIT / NO TRADE
</div>

<div class="small">Latest available price</div>
<div id="price" class="stat">—</div>

<div class="grid">
<div>
<div class="small">Confidence</div>
<div id="confidence" class="stat">—</div>
</div>

<div>
<div class="small">Risk Reward</div>
<div id="rr" class="stat">—</div>
</div>
</div>

<p id="updated" class="small">Not analyzed</p>

</div>

<div class="card">

<h3>TRADE SETUP</h3>

<div class="grid">
<div>Entry <div id="entry" class="stat">—</div></div>
<div>Stop Loss <div id="sl" class="stat">—</div></div>
<div>Target 1 <div id="tp1" class="stat">—</div></div>
<div>Target 2 <div id="tp2" class="stat">—</div></div>
</div>

<p id="reason" class="small"></p>

</div>
</div>

<div class="card">
<h3>📊 TRADINGVIEW LIVE CHART</h3>
<div id="tvchart"></div>
</div>

<div class="grid">

<div class="card">
<h3>MARKET ANALYSIS REPORT</h3>
<div id="report">Press Analyze Market.</div>
</div>

<div class="card">
<h3>🔔 NOTIFICATION HISTORY</h3>
<div id="alerts">No alerts yet.</div>
</div>

</div>

<div class="card small">
Educational screening tool only. Market data may be delayed.
SMC/ICT calculations are simplified approximations.
No automatic orders are placed. Test on a demo account first.
No profit is guaranteed.
</div>

</div>

<script>

const tvMap = {{ tv_map|tojson }};

let scannerTimer = null;
let lastAlertKey = "";
let audioCtx = null;

function loadChart(){

let s = document.getElementById("symbol").value;

document.getElementById("tvchart").innerHTML = "";

if(typeof TradingView === "undefined"){
document.getElementById("tvchart").innerText =
"TradingView chart could not load.";
return;
}

new TradingView.widget({
autosize:true,
symbol:tvMap[s] ||  "OANDA:XAUUSD",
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

function fmt(v){

if(v===null || v===undefined || v===""){
return "—";
}

return Number(v).toLocaleString(
undefined,
{maximumFractionDigits:5}
);

}

function beep(){

try{

audioCtx = audioCtx ||
new (window.AudioContext || window.webkitAudioContext)();

if(audioCtx.state==="suspended"){
audioCtx.resume();
}

[0,1,2].forEach((n)=>{

let o = audioCtx.createOscillator();
let g = audioCtx.createGain();

o.connect(g);
g.connect(audioCtx.destination);

o.frequency.value = n===1 ? 880 : 660;

g.gain.setValueAtTime(
0.0001,
audioCtx.currentTime+n*0.22
);

g.gain.exponentialRampToValueAtTime(
0.22,
audioCtx.currentTime+n*0.22+0.02
);

g.gain.exponentialRampToValueAtTime(
0.0001,
audioCtx.currentTime+n*0.22+0.18
);

o.start(audioCtx.currentTime+n*0.22);
o.stop(audioCtx.currentTime+n*0.22+0.2);

});

}catch(e){

console.log("Sound unavailable",e);

}

}

function testAlarm(){

beep();
addAlert("TEST ALARM","Alarm is working.");

}

async function enableNotifications(){

if(!("Notification" in window)){
alert("Browser does not support notifications.");
return;
}

let p = await Notification.requestPermission();

alert(
p==="granted"
?"Notifications enabled."
:"Permission not granted."
);

}

function addAlert(title,body){

let box = document.getElementById("alerts");

if(box.innerText==="No alerts yet."){
box.innerHTML="";
}

let d = document.createElement("div");

d.className="alert";

d.innerHTML =
"<b>"+title+"</b><br>"+
body+"<br>"+
new Date().toLocaleString();

box.prepend(d);

if(box.children.length>30){
box.lastChild.remove();
}

if(
"Notification" in window &&
Notification.permission==="granted"
){

try{
new Notification(title,{body:body});
}catch(e){}

}

}

function renderResult(d){

let sig = d.signal || "NO TRADE";

let el = document.getElementById("signal");

el.textContent=sig;

el.className="signal "+
(sig==="BUY"?"buy":
sig==="SELL"?"sell":"wait");

document.getElementById("price").textContent=fmt(d.price);

document.getElementById("confidence").textContent=
(d.confidence ?? "—")+"%";

document.getElementById("rr").textContent=d.rr || "—";

document.getElementById("entry").textContent=fmt(d.entry);

document.getElementById("sl").textContent=fmt(d.stop_loss);

document.getElementById("tp1").textContent=fmt(d.tp1);

document.getElementById("tp2").textContent=fmt(d.tp2);

document.getElementById("reason").textContent=d.reason || "";

document.getElementById("updated").textContent=
"Updated: "+(d.updated || new Date().toLocaleString());

document.getElementById("report").textContent=d.report || "";

if(sig==="BUY" || sig==="SELL"){

const key=[d.symbol,d.timeframe,sig,d.entry].join("|");

if(key!==lastAlertKey){

lastAlertKey=key;

beep();

addAlert(
sig+" SETUP: "+d.market_name,
"Entry "+fmt(d.entry)+
" | SL "+fmt(d.stop_loss)+
" | TP1 "+fmt(d.tp1)+
" | TP2 "+fmt(d.tp2)
);

}

}

}

async function analyzeNow(){

const btn=document.getElementById("analyzeBtn");

btn.disabled=true;
btn.textContent="ANALYZING...";

try{

const r=await fetch("/api/analyze",{

method:"POST",

headers:{
"Content-Type":"application/json"
},

body:JSON.stringify({

symbol:document.getElementById("symbol").value,

timeframe:document.getElementById("timeframe").value

})

});

const j=await r.json();

if(!r.ok){
throw new Error(j.error || "Analysis failed");
}

renderResult(j);

}catch(e){

document.getElementById("report").textContent=
"ERROR: "+e.message;

}finally{

btn.disabled=false;
btn.textContent="⚡ ANALYZE MARKET";

}

}

function startScanner(){

if(scannerTimer){
clearInterval(scannerTimer);
}

document.getElementById("status").textContent=
"Scanner running • checks every 60 seconds";

analyzeNow();

scannerTimer=setInterval(analyzeNow,60000);

}

function stopScanner(){

if(scannerTimer){
clearInterval(scannerTimer);
}

scannerTimer=null;

document.getElementById("status").textContent=
"Scanner stopped";

}

</script>
</body>
</html>
"""


def fetch_data(symbol, timeframe):

    interval, period = TIMEFRAMES[timeframe]

    df = yf.download(
        symbol,
        period=period,
        interval=interval,
        progress=False,
        auto_adjust=True,
        threads=False
    )

    if df is None or df.empty:
        raise RuntimeError(
            "Market data unavailable. Yahoo Finance may be delayed."
        )

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    needed = ["Open", "High", "Low", "Close"]

    if not all(c in df.columns for c in needed):
        raise RuntimeError("Market data is missing OHLC columns.")

    df = df[needed].dropna().copy()

    if timeframe == "4h":

        df = df.resample("4h").agg({
            "Open":"first",
            "High":"max",
            "Low":"min",
            "Close":"last"
        }).dropna()

    if len(df) < 60:
        raise RuntimeError("Not enough candles for analysis.")

    return df


def ema(series, span):

    return series.ewm(
        span=span,
        adjust=False
    ).mean()


def rsi(series, period=14):

    delta = series.diff()

    gain = delta.clip(lower=0).ewm(
        alpha=1/period,
        adjust=False
    ).mean()

    loss = (-delta.clip(upper=0)).ewm(
        alpha=1/period,
        adjust=False
    ).mean()

    rs = gain / loss.replace(0, np.nan)

    return (100 - 100/(1+rs)).fillna(50)


def analyze_frame(df):

    c = df["Close"]
    h = df["High"]
    l = df["Low"]

    e20 = float(ema(c,20).iloc[-1])
    e50 = float(ema(c,50).iloc[-1])

    rv = float(rsi(c).iloc[-1])
    price = float(c.iloc[-1])

    ranges = pd.concat([
        h-l,
        (h-c.shift()).abs(),
        (l-c.shift()).abs()
    ],axis=1)

    atr = float(
        ranges.max(axis=1).rolling(14).mean().iloc[-1]
    )

    if not np.isfinite(atr) or atr <= 0:
        atr = max(price*0.001,0.0001)

    prior_high = float(h.iloc[-21:-1].max())
    prior_low = float(l.iloc[-21:-1].min())

    recent_high = float(h.iloc[-6:-1].max())
    recent_low = float(l.iloc[-6:-1].min())

    sweep_low = float(l.iloc[-1]) < prior_low and price > prior_low
    sweep_high = float(h.iloc[-1]) > prior_high and price < prior_high

    bos_up = price > recent_high
    bos_down = price < recent_low

    bull_fvg = float(l.iloc[-1]) > float(h.iloc[-3])
    bear_fvg = float(h.iloc[-1]) < float(l.iloc[-3])

    trend = (
        "BULLISH"
        if e20 > e50 and price > e20
        else "BEARISH"
        if e20 < e50 and price < e20
        else "MIXED"
    )

    bull_score = sum([
        trend == "BULLISH",
        rv > 50 and rv < 72,
        sweep_low,
        bos_up,
        bull_fvg
    ])

    bear_score = sum([
        trend == "BEARISH",
        rv < 50 and rv > 28,
        sweep_high,
        bos_down,
        bear_fvg
    ])

    return {
        "price":price,
        "ema20":e20,
        "ema50":e50,
        "rsi":rv,
        "atr":atr,
        "trend":trend,
        "sweep_low":bool(sweep_low),
        "sweep_high":bool(sweep_high),
        "bos_up":bool(bos_up),
        "bos_down":bool(bos_down),
        "bull_fvg":bool(bull_fvg),
        "bear_fvg":bool(bear_fvg),
        "bull_score":int(bull_score),
        "bear_score":int(bear_score)
    }


def make_analysis(symbol,timeframe):

    df = fetch_data(symbol,timeframe)

    x = analyze_frame(df)

    htf_tf = (
        "1h" if timeframe in ("5m","15m")
        else "1d"
    )

    htf = analyze_frame(fetch_data(symbol,htf_tf))

    price = x["price"]
    atr = x["atr"]

    signal = "NO TRADE"

    entry = None
    sl = None
    tp1 = None
    tp2 = None

    confidence = 0
    rr = "—"

    buy_confirm = (
        x["bull_score"] >= 4
        and x["trend"] == "BULLISH"
        and htf["trend"] == "BULLISH"
        and (x["sweep_low"] or x["bos_up"])
    )

    sell_confirm = (
        x["bear_score"] >= 4
        and x["trend"] == "BEARISH"
        and htf["trend"] == "BEARISH"
        and (x["sweep_high"] or x["bos_down"])
    )

    if buy_confirm and not sell_confirm:

        signal = "BUY"

        entry = price
        sl = price - 1.5*atr
        tp1 = price + 2*atr
        tp2 = price + 3*atr

        confidence = min(95,68+3*x["bull_score"])
        rr = "1:1.33 / 1:2.00"

    elif sell_confirm and not buy_confirm:

        signal = "SELL"

        entry = price
        sl = price + 1.5*atr
        tp1 = price - 2*atr
        tp2 = price - 3*atr

        confidence = min(95,68+3*x["bear_score"])
        rr = "1:1.33 / 1:2.00"

    else:

        confidence = min(
            65,
            35+max(x["bull_score"],x["bear_score"])*6
        )

    why = []

    why.append("Current trend: "+x["trend"])

    why.append(
        "Higher timeframe trend: "+htf["trend"]
    )

    why.append(
        "Liquidity sweep: "+
        ("LOW" if x["sweep_low"]
         else "HIGH" if x["sweep_high"]
         else "NOT DETECTED")
    )

    why.append(
        "Structure: "+
        ("BULLISH BOS" if x["bos_up"]
         else "BEARISH BOS" if x["bos_down"]
         else "NOT DETECTED")
    )

    why.append(
        "FVG: "+
        ("BULLISH" if x["bull_fvg"]
         else "BEARISH" if x["bear_fvg"]
         else "NOT DETECTED")
    )

    why.append(
        f"Bull score: {x['bull_score']}/5"
    )

    why.append(
        f"Bear score: {x['bear_score']}/5"
    )

    if signal == "NO TRADE":
        why.append("Confirmation conditions are not aligned.")

    report = (
        f"Market: {SYMBOLS[symbol]['name']}\n"
        f"Symbol: {symbol}\n"
        f"Timeframe: {timeframe}\n"
        f"Price: {price:.6f}\n"
        f"EMA20: {x['ema20']:.6f}\n"
        f"EMA50: {x['ema50']:.6f}\n"
        f"RSI14: {x['rsi']:.2f}\n"
        f"Current trend: {x['trend']}\n"
        f"Higher timeframe trend: {htf['trend']}\n"
        + "\n".join(why)
    )

    return {
        "symbol":symbol,
        "market_name":SYMBOLS[symbol]["name"],
        "timeframe":timeframe,
        "signal":signal,
        "price":price,
        "entry":entry,
        "stop_loss":sl,
        "tp1":tp1,
        "tp2":tp2,
        "confidence":confidence,
        "rr":rr,
        "reason":" | ".join(why),
        "report":report,
        "updated":datetime.now(
            timezone.utc
        ).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    }


@app.route("/")
def home():

    tv_map = {
        s:v["tv"]
        for s,v in SYMBOLS.items()
    }

    return render_template_string(
        HTML,
        symbols=SYMBOLS,
        tv_map=tv_map
    )


@app.route("/api/analyze",methods=["POST"])
def api_analyze():

    data = request.get_json(silent=True) or {}

    symbol = data.get("symbol","GC=F")
    timeframe = data.get("timeframe","15m")

    if symbol not in SYMBOLS or timeframe not in TIMEFRAMES:
        return jsonify(error="Invalid market or timeframe."),400

    try:

        return jsonify(
            make_analysis(symbol,timeframe)
        )

    except Exception as e:

        app.logger.exception("Analysis failed")

        return jsonify(error=str(e)),503


@app.route("/health")
def health():

    return jsonify(
        status="ok",
        app="NILESH AI FOREX TRADING PRO ULTRA V4"
    )


if __name__ == "__main__":

    port = int(os.environ.get("PORT","5000"))

    app.run(
        host="0.0.0.0",
        port=port
    )
