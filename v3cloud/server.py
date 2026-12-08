import os, json, time, math, hmac, base64, re, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
VIEW=os.environ.get("VIEW_PASSWORD","")
KEY=os.environ.get("BRIDGE_KEY","")
lock=threading.Lock()
latest=None
NAMES=["Fair Value Gap","Order Block proxy","Liquidity Sweep","Structure Break","EMA Trend","Breakout","Support / Resistance","Session Scalping","ML Momentum","ML Swing"]
def parse(d):
    sym=d["symbol"]
    if not isinstance(sym,str) or not re.fullmatch(r"XAUUSD[A-Za-z0-9._-]{0,16}",sym,re.I): raise ValueError("XAUUSD only")
    bid,ask=float(d["bid"]),float(d["ask"])
    age=float(d["quote_age"])
    barage=float(d["bar_age"])
    if not all(math.isfinite(x) for x in (bid,ask,age,barage)) or not (0<bid<=ask and 0<=age<=30 and 300<=barage<=620): raise ValueError("Invalid or stale quote/candle")
    bars=d["bars"]
    if not isinstance(bars,list) or not 220<=len(bars)<=500: raise ValueError("Need 220-500 closed candles")
    out=[]
    for row in bars:
        if len(row)!=5: raise ValueError("Bad candle")
        t,o,h,l,c=map(float,row)
        if not all(math.isfinite(x) for x in (t,o,h,l,c)) or not (0<l<=min(o,c)<=max(o,c)<=h) or (out and t<=out[-1][0]): raise ValueError("Bad candle")
        out.append([t,o,h,l,c])
    return dict(symbol=sym,bid=bid,ask=ask,quote_age=age,bar_age=barage,bars=out)
def ema(c,n):
    x=sum(c[:n])/n
    for v in c[n:]: x+=(v-x)*2/(n+1)
    return x
def engines(b):
    a,p=b[-1],b[-3]; c=[x[4] for x in b]
    hi=max(x[2] for x in b[-21:-1]); lo=min(x[3] for x in b[-21:-1])
    up=a[4]>hi; dn=a[4]<lo
    f,s=ema(c,50),ema(c,200)
    atr=sum(max(b[i][2]-b[i][3],abs(b[i][2]-b[i-1][4]),abs(b[i][3]-b[i-1][4])) for i in range(len(b)-14,len(b)))/14
    def side(u,d): return "BULLISH" if u and not d else "BEARISH" if d and not u else "WATCHING"
    return [side(a[3]>p[2],a[2]<p[3]),side(up and any(x[4]<x[1] for x in b[-11:-1]),dn and any(x[4]>x[1] for x in b[-11:-1])),side(a[3]<lo<a[4],a[2]>hi>a[4]),side(a[4]>max(x[2] for x in b[-11:-1]),a[4]<min(x[3] for x in b[-11:-1])),side(a[4]>f>s,a[4]<f<s),side(up,dn),side(atr>0 and abs(a[3]-lo)<=.25*atr and a[4]>a[1],atr>0 and abs(a[2]-hi)<=.25*atr and a[4]<a[1]),"SITS OUT","SITS OUT","SITS OUT"]
def status():
    with lock: item=latest
    result=dict(connected=False,decision="WAIT",reason="Awaiting fresh MT5 data; no validated strategy.",names=NAMES,states=["OFFLINE"]*7+["SITS OUT"]*3)
    if item:
        data,received=item
        elapsed=time.monotonic()-received
        if elapsed<=20 and data["quote_age"]+elapsed<=30:
            result.update(data,connected=True,quote_age=round(data["quote_age"]+elapsed,1),states=engines(data["bars"]),reason="Live broker data received. Research engines unverified; trade signal blocked.")
    return result
HTML="""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WKTRADE AI V3.0</title><style>
*{box-sizing:border-box}body{background:#080f19;color:#e4edf8;font:15px system-ui;margin:0}main{max-width:1100px;margin:auto;padding:22px}h1{font-size:24px;letter-spacing:.04em}h2{font-size:14px;letter-spacing:.08em;text-transform:uppercase;color:#a7b7c9}span{color:#60e3c1}small,p{color:#9eafc3}.stats,.layout{display:grid;gap:12px}.stats{grid-template-columns:repeat(auto-fit,minmax(140px,1fr))}.layout{grid-template-columns:1fr 1fr;margin-top:14px}.panel,.stat{background:#111c2a;border:1px solid #26374b;border-radius:14px;padding:15px}.stat b{display:block;margin-top:10px;font-size:22px}.wait{color:#f7c574}svg{width:100%;height:auto}canvas{width:100%;height:260px}.line{display:flex;justify-content:space-between;gap:12px;padding:11px 0;border-bottom:1px solid #26374b;font-size:13px}footer{margin-top:16px;font-size:12px;color:#9eafc3}@media(max-width:700px){main{padding:12px}.layout{grid-template-columns:1fr}}
</style></head><body><main><h1>WKTRADE <span>AI V3.0</span></h1><p>PRIVATE RESEARCH DESK / MT5 · GOLD · M5 · MANUAL ONLY</p><div class="stats"><div class="stat"><small>MT5 connection</small><b id="connection">OFFLINE</b></div><div class="stat"><small>Bid / Ask</small><b id="quote">—</b></div><div class="stat"><small>Decision</small><b class="wait">WAIT</b></div><div class="stat"><small>Historical win rate</small><b>Unverified</b></div></div><p id="reason">Waiting for MT5</p><div class="layout"><section class="panel"><h2>AI Core</h2><svg id="core" viewBox="0 0 420 420"></svg></section><section class="panel"><h2>Independent engines</h2><div id="engines"></div></section></div><section class="panel" style="margin-top:14px"><h2>Closed M5 candles · broker feed</h2><canvas id="chart" width="1000" height="320"></canvas><small id="fresh">No live prices</small></section><footer>Research only. No orders, account credentials or trade execution. Seven experimental rules; three pending engines. Not Smart Trader Pro parity.</footer></main><script>
const el=id=>document.getElementById(id),ns="http://www.w3.org/2000/svg";
function node(tag,attrs,txt){let e=document.createElementNS(ns,tag);for(let k in attrs)e.setAttribute(k,attrs[k]);if(txt)e.textContent=txt;el("core").appendChild(e)}
const color=s=>s==="BULLISH"?"#60e3c1":s==="BEARISH"?"#fa8181":s==="WATCHING"?"#e9c16a":"#697b91";
function render(d){el("connection").textContent=d.connected?"LIVE":"OFFLINE";el("quote").textContent=d.connected?d.bid+" / "+d.ask:"—";el("reason").textContent=d.reason;el("fresh").textContent=d.connected?"Quote age "+d.quote_age+" seconds · "+d.symbol+" · broker time":"No fresh broker prices";el("core").replaceChildren();el("engines").replaceChildren();for(let i=0;i<10;i++){let x=210+145*Math.sin(i*Math.PI/5),y=210-145*Math.cos(i*Math.PI/5),s=d.states[i],c=color(s);node("line",{x1:210,y1:210,x2:x,y2:y,stroke:c,"stroke-dasharray":"4 5"});node("circle",{cx:x,cy:y,r:29,fill:"#172638",stroke:c});node("text",{x:x,y:y+4,"text-anchor":"middle",fill:c,"font-size":12},"WK"+String(i+1).padStart(2,"0"));let r=document.createElement("div");r.className="line";let a=document.createElement("div"),b=document.createElement("div");a.textContent=d.names[i];b.textContent=s;b.style.color=c;r.append(a,b);el("engines").append(r)}node("circle",{cx:210,cy:210,r:65,fill:"#102c34",stroke:"#60e3c1"});node("text",{x:210,y:204,"text-anchor":"middle",fill:"#60e3c1","font-size":16},"AI CORE");node("text",{x:210,y:228,"text-anchor":"middle",fill:"#f7c574","font-size":14},"WAIT");let cv=el("chart"),ctx=cv.getContext("2d"),w=cv.width,h=cv.height;ctx.clearRect(0,0,w,h);if(!d.connected){ctx.fillStyle="#9eafc3";ctx.font="22px system-ui";ctx.fillText("Awaiting live MT5 data",20,45);return}let b=d.bars.slice(-100),min=Math.min(...b.map(x=>x[3])),max=Math.max(...b.map(x=>x[2])),step=(w-30)/b.length,Y=v=>15+(max-v)/(max-min||1)*(h-30);b.forEach((r,i)=>{let x=15+i*step;ctx.strokeStyle=ctx.fillStyle=r[4]>=r[1]?"#60e3c1":"#fa8181";ctx.beginPath();ctx.moveTo(x,Y(r[2]));ctx.lineTo(x,Y(r[3]));ctx.stroke();ctx.fillRect(x-step*.3,Math.min(Y(r[1]),Y(r[4])),step*.6,Math.max(1,Math.abs(Y(r[1])-Y(r[4]))))})}
async function poll(){try{let r=await fetch("/api/status",{cache:"no-store"});if(!r.ok)throw Error();render(await r.json())}catch(e){el("connection").textContent="OFFLINE";el("quote").textContent="—";el("reason").textContent="Website connection interrupted";el("fresh").textContent="No fresh broker prices";el("core").replaceChildren();el("engines").replaceChildren();let c=el("chart");c.getContext("2d").clearRect(0,0,c.width,c.height)}finally{setTimeout(poll,5000)}}poll();
</script></body></html>"""
class Handler(BaseHTTPRequestHandler):
    def send(self,code,body,typ="application/json",challenge=False):
        if isinstance(body,str): body=body.encode()
        self.send_response(code);self.send_header("Content-Type",typ);self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Content-Length",str(len(body)))
        if challenge:self.send_header("WWW-Authenticate",'Basic realm="WKTRADE private desk"')
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if self.path=="/health":return self.send(200,'{"ok":true}')
        want="Basic "+base64.b64encode(("wktrade:"+VIEW).encode()).decode()
        if not VIEW or not hmac.compare_digest(self.headers.get("Authorization",""),want):return self.send(401,"Authentication required","text/plain",True)
        if self.path=="/":return self.send(200,HTML,"text/html; charset=utf-8")
        if self.path=="/api/status":return self.send(200,json.dumps(status(),allow_nan=False))
        self.send(404,"{}")
    def do_POST(self):
        global latest
        if self.path!="/api/mt5":return self.send(404,"{}")
        if not KEY or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+KEY):return self.send(401,"{}")
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=100000:raise ValueError()
            d=parse(json.loads(self.rfile.read(n)))
            with lock:latest=(d,time.monotonic())
        except (ValueError,TypeError,KeyError,OverflowError):return self.send(400,'{"error":"invalid or stale market data"}')
        self.send(200,'{"ok":true}')
    def log_message(self,*args):pass
if __name__=="__main__":ThreadingHTTPServer(("0.0.0.0",int(os.environ.get("PORT","10000"))),Handler).serve_forever()
