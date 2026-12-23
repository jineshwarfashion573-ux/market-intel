"use strict";
const PAGES=[["dashboard","Today"],["survey","5-min survey"],["news","Latest news"],["breaking","Yesterday & Breaking"],["briefing","Briefing"],["corporate","Announcements"],["india","Indian Market"],["global","Global"],["sectors","Sectors"],["watchlist","Watchlist"],["search","Search"],["settings","Settings"]];
const $=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl=u=>/^https?:\/\//i.test(u||"")?esc(u):"#";
const store={get(k,d){try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch{}}};
let D={latest:[],quotes:{},market:{},status:{},summary:{},companies:[],events:[],index:[],brief:{},radar:{},yday:[],movers:{},focus:{},survey:{},general:[]};
let watch=store.get("watch",[]);
let prefs=store.get("prefs",{theme:"light",look:3,widgets:false,notify:false,every:15,min:65,kinds:["critical","watchlist","rbi","policy","results","global"],quiet:false});
if(prefs.look!==3){if(prefs.look!==2)prefs.theme="light";prefs.look=3;delete prefs.order;store.set("prefs",prefs)}

const IST={timeZone:"Asia/Kolkata"};
const when=s=>s&&/T18:30:00(\+00:00|Z)$/.test(s)?new Date(s).toLocaleDateString("en-IN",{timeZone:"Asia/Kolkata",day:"2-digit",month:"short"}):s?new Date(s).toLocaleString("en-IN",{...IST,day:"2-digit",month:"short",hour:"2-digit",minute:"2-digit"})+" IST":"time not given";
const istDay=d=>new Date(d).toLocaleDateString("en-CA",IST);
const itemTime=i=>i.published||i.collected;
const newest=a=>[...a].sort((x,y)=>itemTime(y).localeCompare(itemTime(x)));
const has=(i,...c)=>c.some(x=>i.categories.includes(x));
// A watchlist entry is a listed company's symbol, or any word you typed (such as a company we do not list): its news is found by name.
const isSymbol=w=>D.companies.some(c=>c.symbol===w);
const wordRx=w=>new RegExp("(^|[^a-z0-9])"+w.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"([^a-z0-9]|$)","i");
let wordCache={};
const watched=i=>i.stocks.some(s=>s.basis==="named"&&watch.includes(s.symbol))||watch.some(w=>!isSymbol(w)&&(wordCache[w]??=wordRx(w)).test(i.title+" "+(i.summary||"")));
const GLOBAL=["International Markets","US Federal Reserve and Global Economic Events","Geopolitical Developments","Trade Tariffs and International Trade"];
const main=a=>a.filter(i=>!i.routine||watched(i));

const inSector=s=>D.companies.filter(c=>c.sector===s).sort((a,b)=>a.name.localeCompare(b.name));
const stockLinks=a=>a.map(c=>`<a class="tag" href="#/stock/${encodeURIComponent(c.symbol)}">${esc(c.name)}</a>`).join("");
function impactList(i){
  const named=i.stocks.filter(s=>s.basis==="named"),direct=i.stocks.map(s=>s.symbol);
  const exposed=i.stocks.filter(s=>s.basis!=="named");
  const groups=i.sectors.map(s=>[s,inSector(s).filter(c=>!direct.includes(c.symbol))]).filter(g=>g[1].length);
  const total=direct.length+groups.reduce((n,g)=>n+g[1].length,0);
  if(!total)return "";
  return `<details class="stocks"><summary>Stocks that could be impacted (${total})</summary>
  ${named.length?`<p><b>Named in the news</b><br>${stockLinks(named)}</p>`:""}
  ${exposed.length?`<p><b>Directly exposed, not named</b><br>${stockLinks(exposed)}</p>`:""}
  ${groups.map(([s,a])=>`<p><b>${esc(s)} sector</b><br>${stockLinks(a)}</p>`).join("")}
  <p class="note">Sector lists show who is in the sector. The effect can differ from company to company.</p></details>`;
}
function stamp(i){
  const t=itemTime(i);if(!t)return "";
  if(/T18:30:00(\+00:00|Z)$/.test(t))return `<div class="time">🕒 ${esc(when(t))}</div>`;
  const d=new Date(t),day=istDay(d),m=Math.max(0,Math.round((Date.now()-d)/6e4));
  const date=day===istDay(Date.now())?"Today":day===istDay(Date.now()-864e5)?"Yesterday":d.toLocaleDateString("en-IN",{...IST,day:"numeric",month:"short"});
  const ago=m<1?"just now":m<60?m+" min ago":m<1440?Math.floor(m/60)+" hr ago":Math.floor(m/1440)+" days ago";
  return `<div class="time">🕒 ${esc(date)}, ${esc(d.toLocaleTimeString("en-IN",{...IST,hour:"numeric",minute:"2-digit"}))} · ${ago}${i.published&&!i.date_is_seen?"":" (time we found it)"}</div>`;
}
// Where a named stock stands now, how it moved since the news, and what any estimate is based on.
const yearLine=s=>!s.high||!s.low?"":s.high>s.price*2.2?"1-year range not shown: the price history looks affected by a split or demerger.":`1-year range ${rs(s.low)} to ${rs(s.high)}. ${s.high>s.price*1.005?`To get back to its 1-year high it would have to rise ${((s.high/s.price-1)*100).toFixed(1)}%.`:"It is at its 1-year high."}`;
const rs=n=>"₹"+Number(n).toLocaleString("en-IN",{maximumFractionDigits:2});
function sinceNews(i,p){
  const t=itemTime(i);if(!t||!p.closes?.length)return "";
  const d=new Date(t),day=istDay(d),ist=new Date(d.toLocaleString("en-US",IST)),closed=ist.getHours()*60+ist.getMinutes()>=930;
  const before=p.closes.filter(c=>c[0]<day||(closed&&c[0]===day)),base=before[before.length-1];
  if(!base)return "";
  if(p.closes[p.closes.length-1][0]<=base[0])return "Since this news: the market has not traded yet.";
  return `Since this news: ${pct((p.price/base[1]-1)*100)} (was ${rs(base[1])})`;
}
function radar(i){
  const b=D.brief[i.id]||{},rows=[];
  for(const s of i.stocks.filter(s=>s.basis==="named").slice(0,3)){
    const p=D.radar.stocks?.[s.symbol];if(!p)continue;
    const l=[`<b>${esc(s.name)}</b> ${rs(p.price)}${p.day!=null?` ${pct(p.day)} today`:""} <span class="note">as of ${esc(when(p.at))}</span>`],since=sinceNews(i,p);
    if(since)l.push(since);
    if(yearLine(p))l.push(yearLine(p));
    if(b.target&&b.target_for===s.symbol)l.push(`Target quoted in this news: <b>${rs(b.target)}</b>${b.target_by?" by "+esc(b.target_by):""}, ${pct((b.target/p.price-1)*100)} from today's price.`);
    rows.push(`<div class="rstock">${l.join("<br>")}</div>`);
  }
  const why=(b.why?`<p><b>Why this is being said:</b> ${esc(b.why)}</p>`:"")+(b.basis?`<p><b>What the estimate is based on:</b> ${esc(b.basis)}</p>`:"");
  if(!rows.length&&!why)return "";
  return `<div class="radar">${rows.length?`<div class="rtitle">📡 Stock radar</div>${rows.join("")}`:""}${why}</div>`;
}

// Listen: plays the Hinglish recording when there is one, otherwise the phone reads the headline.
const player=new Audio(),L={queue:[],id:null};
player.addEventListener("ended",()=>playNext());
function paintListen(){
  document.querySelectorAll("[data-listen]").forEach(b=>{const on=b.dataset.listen===L.id;b.classList.toggle("sel",on);b.textContent=on?"⏹ Stop":b.dataset.listen==="survey"||D.brief[b.dataset.listen]?.audio?"🔊 Listen in Hinglish":"🔊 Listen"});
  const all=$("#listenAll");if(all){all.classList.toggle("sel",!!L.id);all.textContent=L.id?"⏹ Stop listening":"🎧 Listen to all the news"}
}
function stopListen(){L.queue=[];L.id=null;player.pause();window.speechSynthesis?.cancel();paintListen()}
function speak(i){
  if(!window.speechSynthesis){playNext();return}
  const u=new SpeechSynthesisUtterance([i.ai_headline||i.title,i.summary].filter(Boolean).join(". ").slice(0,600));
  u.lang="en-IN";const v=speechSynthesis.getVoices().find(x=>/en[-_]IN/i.test(x.lang));if(v)u.voice=v;
  u.onend=()=>{if(L.id===i.id&&L.utter===u)playNext()};
  L.utter=u;speechSynthesis.speak(u);
}
function playClip(id,clip){
  player.pause();window.speechSynthesis?.cancel();L.utter=null;L.id=id;paintListen();
  player.src="data/"+clip;player.play().catch(()=>stopListen());
}
function playNext(){
  const i=L.queue.shift();
  player.pause();window.speechSynthesis?.cancel();L.utter=null;
  L.id=i?i.id:null;paintListen();
  if(!i)return;
  document.querySelector(`[data-listen="${CSS.escape(i.id)}"]`)?.closest(".card")?.scrollIntoView({block:"nearest"});
  const clip=D.brief[i.id]?.audio;
  if(!clip){speak(i);return}
  player.src="data/"+clip;
  player.play().catch(e=>{if(e.name!=="AbortError"&&L.id===i.id)speak(i)});
}
let shown=[];
function card(i){
  shown.push(i);
  const cls=i.impact, srcs=i.sources.map(s=>`<li><a href="${safeUrl(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.name)}</a> · ${esc(when(s.published))}<br><span class="note">${esc(s.title)}</span></li>`).join("");
  const stocks=i.stocks.map(s=>{const m=D.market.moves?.[s.symbol];
    return `<li><a href="#/stock/${encodeURIComponent(s.symbol)}">${esc(s.name)} (${esc(s.symbol)})</a> <span class="tag">${s.basis==="named"?"named":"sector exposure"}</span> ${esc(s.why)}${m?` <span class="note">Observed close ${esc(D.market.as_of)}: ${pct(m.change_pct)} (not necessarily caused by this)</span>`:""}</li>`}).join("");
  return `<article class="card ${esc(cls)} ${watched(i)?"watch":""}">
  ${/^https:/.test(i.image||"")?`<img class="pic" src="${safeUrl(i.image)}" alt="" loading="lazy" referrerpolicy="no-referrer">`:""}
  ${stamp(i)}
  <div class="meta"><b class="${i.level==="Critical"||i.level==="High"?"warn":""}">${esc(i.level)} ${i.score}</b> · <span class="${cls}-t">${esc(cls)}</span> · ${esc(i.status)}${watched(i)?' · <span class="warn">★ watchlist</span>':""}</div>
  <h3><a href="${safeUrl(i.url)}" target="_blank" rel="noopener noreferrer">${esc(i.ai_headline||i.title)}</a></h3>
  <div class="meta">${esc(i.sources[0].name)} · ${i.date_is_seen?"first indexed ":"published "}${esc(when(i.published))} · collected ${esc(when(i.collected))}${i.publishers>1?` · ${i.publishers} publishers`:""}</div>
  ${(i.flags||[]).map(f=>`<div class="warn">⚠ ${esc(f)}</div>`).join("")}
  <div>${i.sectors.map(s=>`<span class="tag">${esc(s)}</span>`).join("")}</div>
  ${radar(i)}
  <div class="lrow"><button data-listen="${esc(i.id)}">🔊 Listen</button></div>
  ${impactList(i)}
  <details><summary>Analysis and sources ${i.analysis_by==="ai"?"· AI-generated":"· automatic rules"}</summary>
  <p><b>What happened:</b> ${esc(i.what)}</p><p><b>Why it matters:</b> ${esc(i.why)}</p>
  <p><b>Potential impact:</b> <span class="${cls}-t">${esc(cls)}</span> · ${esc(i.horizon)} · confidence ${esc(i.confidence)}. This is an estimate, not an observed price move.</p>
  ${i.observed?`<p>${esc(i.observed)}</p>`:""}
  ${Object.keys(i.sector_views||{}).length?`<p><b>Sectors:</b> ${Object.entries(i.sector_views).map(([s,v])=>esc(s)+": "+esc(v)).join("; ")}</p>`:""}
  ${stocks?`<b>Potentially affected stocks</b><ul>${stocks}</ul>`:""}
  <p class="note">Score ${i.score}: ${Object.entries(i.breakdown||{}).map(([k,v])=>esc(k)+" "+v).join(", ")}. Relevance only, not a price forecast.</p>
  <b>Sources</b><ul>${srcs}</ul></details></article>`;
}
const cards=(a,n=60,empty="Nothing collected for this view.")=>a.length?`<div class="cards">${a.slice(0,n).map(card).join("")}</div>${a.length>n?`<p class="note">Showing ${n} of ${a.length}. Use Search to narrow.</p>`:""}`:`<p class="note">${empty}</p>`;
const sec=(t,h)=>`<h2>${t}</h2>${h}`;
const pct=v=>`<span class="${v>0?"up":v<0?"down":"flat"}">${v>0?"▲ +":v<0?"▼ ":""}${Number(v).toFixed(2)}%</span>`;

const OFFICIAL={"Nifty 50":"https://www.nseindia.com/","Sensex":"https://www.bseindia.com/","Bank Nifty":"https://www.nseindia.com/","India VIX":"https://www.nseindia.com/","GIFT Nifty":"https://www.nseix.com/","USD/INR":"https://www.rbi.org.in/","Gold":"https://www.mcxindia.com/","Crude Oil (Brent)":"https://fred.stlouisfed.org/series/DCOILBRENTEU"};
function tile(name){
  const q=D.quotes[name];
  if(!q)return `<div class="tile"><small>${name}</small><div class="v flat">—</div><small>Unavailable · <a href="${OFFICIAL[name]||"#"}" target="_blank" rel="noopener">check source</a></small></div>`;
  return `<div class="tile"><small>${name}</small><div class="v">${q.value.toLocaleString("en-IN")}</div>${pct(q.change_pct)}<br><small>${esc(q.delay)} · ${esc(q.as_of)}<br><a href="${safeUrl(q.url)}" target="_blank" rel="noopener">${esc(q.source)}</a></small></div>`;
}
const tiles=names=>`<div class="tiles">${names.map(tile).join("")}</div>`;
const WIDGETS=[["BSE:SENSEX","Sensex"],["FX_IDC:USDINR","USD/INR"],["OANDA:XAUUSD","Gold (USD)"],["TVC:UKOIL","Brent"]];
function widgetBox(){
  return prefs.widgets?sec("Live view by TradingView (may be delayed)",`<div class="tiles" style="grid-template-columns:repeat(auto-fill,minmax(260px,1fr))">${WIDGETS.map(w=>`<div class="tv tradingview-widget-container" data-s="${w[0]}"></div>`).join("")}</div>`)
  :`<p class="note"><button id="tvOn">Show live Sensex, gold, crude and USD/INR charts</button> Loads TradingView's free widgets (a third party sees your visit).</p>`;
}
function mountWidgets(){
  document.querySelectorAll(".tv").forEach(el=>{const s=document.createElement("script");s.src="https://s3.tradingview.com/external-embedding/embed-widget-mini-symbol-overview.js";s.async=true;
    s.textContent=JSON.stringify({symbol:el.dataset.s,width:"100%",height:126,dateRange:"1D",colorTheme:prefs.theme,isTransparent:true});el.appendChild(s)});
  $("#tvOn")?.addEventListener("click",()=>{prefs.widgets=true;store.set("prefs",prefs);render()});
}

function movers(){
  const m=D.market; if(!m.as_of)return `<p class="note">Gainers, losers and sector performance are unavailable. They need the optional NSE end-of-day source (see Settings).</p>`;
  const t=a=>`<table>${(a||[]).map(x=>`<tr><td><a href="#/stock/${encodeURIComponent(x.symbol)}">${esc(x.symbol)}</a></td><td>${x.close.toLocaleString("en-IN")}</td><td>${pct(x.change_pct)}</td></tr>`).join("")}</table>`;
  return `<p class="note">End of day ${esc(m.as_of)}, NSE files. Nifty 50 members.</p><div class="cards"><div class="card"><b>Top gainers</b>${t(m.gainers)}</div><div class="card"><b>Top losers</b>${t(m.losers)}</div><div class="card"><b>Sectors</b><table>${[...(m.sectors||[])].sort((a,b)=>b.change_pct-a.change_pct).map(s=>`<tr><td>${esc(s.name)}</td><td>${pct(s.change_pct)}</td></tr>`).join("")}</table></div></div>`;
}
function calendar(){
  const today=istDay(Date.now());
  const ev=D.events.filter(e=>e.date>=today).slice(0,6);
  const meets=newest(D.latest.filter(i=>i.sources.some(s=>s.id==="nse-brd")&&(watched(i)||i.stocks.length))).slice(0,8);
  return `<div class="card">${ev.map(e=>`<div><b>${esc(e.date)}</b> ${esc(e.title)} · <a href="${safeUrl(e.source)}" target="_blank" rel="noopener">source</a></div>`).join("")||"No upcoming events listed."}
  ${meets.length?`<p><b>Board meeting notices</b></p>${meets.map(i=>`<div><a href="${safeUrl(i.url)}" target="_blank" rel="noopener">${esc(i.title)}</a></div>`).join("")}`:""}</div>`;
}
function toWatch(list){
  const sectors={},stocks={};
  list.filter(i=>i.score>=50).forEach(i=>{i.sectors.forEach(s=>sectors[s]=(sectors[s]||0)+1);i.stocks.forEach(s=>stocks[s.symbol]=(stocks[s.symbol]||0)+(s.basis==="named"?2:1))});
  const top=o=>Object.entries(o).sort((a,b)=>b[1]-a[1]).slice(0,10);
  return `<div class="card"><b>Sectors:</b> ${top(sectors).map(([s])=>`<a class="tag" href="#/sectors/${encodeURIComponent(s)}">${esc(s)}</a>`).join("")||"none yet"}<br><b>Stocks:</b> ${top(stocks).map(([s])=>`<a class="tag" href="#/stock/${encodeURIComponent(s)}">${esc(s)}</a>`).join("")||"none yet"}</div>`;
}
function phase(){
  const p=new Date(new Date().toLocaleString("en-US",IST)),m=p.getHours()*60+p.getMinutes();
  if(p.getDay()%6===0)return "post";
  return m<555?"pre":m<=930?"live":"post";
}
function briefing(which){
  const day=D.latest.filter(i=>Date.now()-new Date(itemTime(i))<864e5*(new Date().getDay()%6===0?3:1));
  const top=main(day).slice().sort((a,b)=>b.score-a.score);
  const tabs=`<div class="row">${[["pre","Before open"],["live","Market hours"],["post","After close"]].map(([k,l])=>`<a href="#/briefing/${k}"><button ${k===which?'style="border-color:var(--watch)"':""}>${l}</button></a>`).join("")}</div>`+(D.summary.bullets?sec("AI-generated summary · "+esc(when(D.summary.at)),`<div class="card"><ul>${D.summary.bullets.map(b=>`<li>${esc(b.text)} <a href="${safeUrl(b.url)}" target="_blank" rel="noopener noreferrer">source</a></li>`).join("")}</ul></div>`):"");
  const list=(t,a,n=8)=>sec(t,cards(a,n));
  if(which==="pre")return tabs+sec("Overnight and Asia",tiles(["S&P 500","Dow Jones","Nasdaq","Nikkei 225","GIFT Nifty","Crude Oil (Brent)","Gold","USD/INR"]))+list("Major developments",top,10)+sec("Stocks and sectors to watch",toWatch(day))+sec("Scheduled events",calendar())+list("Global",top.filter(i=>has(i,...GLOBAL)),6);
  if(which==="live")return tabs+list("Breaking",newest(top.filter(i=>i.score>=60)))+list("Corporate announcements and filings",newest(top.filter(i=>has(i,"Corporate Announcements"))))+list("Government and regulators",newest(top.filter(i=>i.sources.some(s=>s.official)&&!has(i,"Corporate Announcements"))))+sec("Stock and sector moves",`<p class="note">Live intraday moves are not available from a free permitted source. See the last end-of-day table below.</p>`+movers());
  return tabs+sec("Closing summary",tiles(["Nifty 50","Sensex","Bank Nifty","India VIX"]))+movers()+list("FII / DII activity",top.filter(i=>has(i,"FII and DII Activity")),5)+list("Reported reasons behind market moves",top.filter(i=>has(i,"Sensex","Nifty 50","Bank Nifty","Indian Stock Market")),6)+list("Important news of the day",top,10)+sec("Events to watch",calendar());
}

// Home screen: movers, and stocks with strong positive news. Ranked from news and prices, not a buy or sell call.
const NOT_ADVICE="Automatic reading of news and past price swings. Not a recommendation to buy or sell and not investment advice. Scenarios are possibilities, not predictions. Check the price with your broker before you act.";
function moverTable(a){
  return a?.length?`<table>${a.map(x=>`<tr><td><a href="#/stock/${encodeURIComponent(x.symbol)}">${esc(x.name)}</a></td><td>${rs(x.price)}</td><td>${pct(x.day)}</td></tr>`).join("")}</table>`:`<p class="note">None right now.</p>`;
}
// The daily survey: written like a head of research would, brief enough to read and recall in 5 minutes.
function surveyPage(){
  const s=D.survey;
  if(!s.headline)return `<h1>5-minute survey</h1><p class="note">The survey is written twice a day, after 6:30 am and after the market closes. It is not ready yet.</p>`;
  const tone={Positive:"up",Negative:"down",Mixed:"warn",Cautious:"warn"}[s.mood]||"flat";
  const names=["Nifty 50","Sensex","Bank Nifty","India VIX"].filter(n=>D.quotes[n]);
  return `<h1>${s.edition==="close"?"Closing survey":"Morning survey"}</h1><p class="note">${esc(when(s.at))} · about ${s.minutes} min read</p>`
  +(s.audio?`<div class="row"><button data-listen="survey">🔊 Listen in Hinglish</button></div>`:"")
  +`<div class="card"><b class="${tone}">${esc(s.mood)} tone</b><br><span class="big">${esc(s.headline)}</span></div>`
  +(names.length?tiles(names):"")
  +sec("Why the market moved",`<div class="card"><ul>${s.moved.map(m=>`<li>${esc(m.point)}${m.url?` <a href="${safeUrl(m.url)}" target="_blank" rel="noopener noreferrer">${esc(m.source)}</a>`:""}</li>`).join("")}</ul></div>`)
  +(s.global?sec("Global cues",`<div class="card">${esc(s.global)}</div>`):"")
  +(s.stocks.length?sec("Stocks in focus",s.stocks.map(x=>{const q=D.radar.stocks?.[x.symbol];return `<a class="card pick" href="#/stock/${encodeURIComponent(x.symbol)}"><b>${esc(x.name)}</b> ${q?`${rs(q.price)} ${q.day!=null?pct(q.day):""}`:""}<br>${esc(x.why)}<br><span class="down">Caution:</span> ${esc(x.caution)}</a>`}).join("")):"")
  +(s.watch.length?sec("What to watch",`<div class="card"><ul>${s.watch.map(w=>`<li>${esc(w)}</li>`).join("")}</ul></div>`):"")
  +sec("Remember these 5",`<div class="card remember"><ol>${s.remember.map(r=>`<li>${esc(r)}</li>`).join("")}</ol></div>`)
  +`<p class="note">AI-written from the day's news and prices. It explains and does not tell you what to buy or sell. ${NOT_ADVICE}</p>`;
}
function todayPage(){
  const m=D.movers,f=D.focus.picks||[];
  const when1=m.at?when(D.radar.at||m.at):"";
  return (D.survey.headline?`<a class="card pick" href="#/survey"><b>${D.survey.edition==="close"?"Closing survey":"Morning survey"} · ${D.survey.minutes} min read</b><br>${esc(D.survey.headline)}</a>`:"")+sec("Top gainers and losers",m.n?`<div class="cards"><div class="card"><b class="up">Top gainers</b>${moverTable(m.gainers)}</div><div class="card"><b class="down">Top losers</b>${moverTable(m.losers)}</div></div><p class="note">${m.n} large companies we track. Prices from ${esc(when1)}, can be delayed.</p>`:`<p class="note">Prices are not loaded yet. They appear after the next update.</p>`)
  +sec("Stocks in focus today",`<p class="note">Strong positive news in the last 2 days, ranked by how strong it is and how many publishers report it. Tap a stock to see the news behind it and what could happen next.</p>`
    +(f.length?`<div class="cards">${f.map(p=>{const s=D.radar.stocks?.[p.symbol],r=p.reasons[0];
      return `<a class="card pick" href="#/stock/${encodeURIComponent(p.symbol)}"><b>${esc(p.name)}</b> ${s?`${rs(s.price)} ${s.day!=null?pct(s.day):""}`:""}<br><span>${esc(r.title)}</span><br><small class="note">${esc(r.source)} · ${p.sources_count} publisher${p.sources_count>1?"s":""}${p.reasons.some(x=>x.official)?" · official filing":""}</small></a>`}).join("")}</div>`:`<p class="note">No stock has strong positive news right now.</p>`)
    +`<p class="note">${NOT_ADVICE}</p>`)
  +`<p><a class="tag" href="#/news">All the latest news →</a></p>`;
}
// Facts for and against, side by side. Plain rules on news and price data; there is no verdict.
function forAgainst(sym,p,s){
  const f=[],a=[],cut=Date.now()-1728e5;
  const neg=D.latest.filter(i=>i.impact==="Negative"&&!i.routine&&new Date(itemTime(i))>cut&&i.stocks.some(x=>x.symbol===sym&&x.basis==="named"));
  if(p){
    f.push(`${p.reasons.length} recent ${p.reasons.length>1?"stories report":"story reports"} good news, from ${p.sources_count} publisher${p.sources_count>1?"s":""}.`);
    if(p.reasons.some(r=>r.official))f.push("At least one story is an official company or exchange filing.");
    if(p.sources_count<2)a.push("Only one publisher reports this so far.");
  }
  if(neg.length)a.push(`${neg.length} negative ${neg.length>1?"stories":"story"} about it in the last 2 days: "${neg[0].title}".`);
  if(s){
    if(s.day!=null&&s.day>=5)a.push(`Already up ${s.day.toFixed(1)}% today, so the news may be priced in.`);
    else if(s.day!=null&&s.day>0&&p)f.push(`The price is up ${s.day.toFixed(1)}% today, which agrees with the news.`);
    if(s.day!=null&&s.day<=-1.5&&p)a.push(`The price is down ${Math.abs(s.day).toFixed(1)}% today despite the good news.`);
    if(s.chg1m!=null&&s.chg1m>=15)a.push(`Already up ${s.chg1m.toFixed(1)}% in the last month.`);
    if(s.chg1m!=null&&s.chg1m<=-10)a.push(`Down ${Math.abs(s.chg1m).toFixed(1)}% in the last month.`);
    if(s.chg5!=null&&s.chg5>=0&&s.chg5<8&&p)f.push(`Up ${s.chg5.toFixed(1)}% over the last 5 trading days, without a sharp run-up.`);
    if(s.high&&s.high<=s.price*2.2){
      const gap=(s.high/s.price-1)*100;
      if(gap<=3)a.push("Within 3% of its 1-year high.");
      else if(gap>=20)f.push(`${gap.toFixed(0)}% below its 1-year high, so there is distance to it.`);
    }
    if(s.vol&&s.vol*Math.sqrt(21)>=.12)a.push("Its price has been swinging widely (more than 12% a month), so surprises are common.");
  }
  if(!f.length&&!a.length)return "";
  const list=(t,c,x)=>`<div class="fa ${c}"><b>${t}</b>${x.length?`<ul>${x.map(y=>`<li>${esc(y)}</li>`).join("")}</ul>`:`<p class="note">Nothing found.</p>`}</div>`;
  return sec("For and against",`<div class="fagrid">${list("In its favour","up",f)}${list("Points of caution","down",a)}</div><p class="note">Facts only, from the news and prices above. There is no verdict: you decide how much each point matters. ${NOT_ADVICE}</p>`);
}
function stockFocus(sym){
  const s=D.radar.stocks?.[sym],p=(D.focus.picks||[]).find(x=>x.symbol===sym),sc=D.focus.scen?.[sym];
  if(!s&&!p)return "";
  let h="";
  if(s){
    const l=[`<b>${rs(s.price)}</b> ${s.day!=null?pct(s.day)+" today":""} <span class="note">as of ${esc(when(s.at))}, can be delayed</span>`];
    if(s.chg5!=null)l.push(`Last 5 trading days: ${pct(s.chg5)}${s.chg1m!=null?` · last month: ${pct(s.chg1m)}`:""}`);
    if(yearLine(s))l.push(yearLine(s));
    if(s.vol){const k=s.vol*Math.sqrt(21);l.push(`Typical swing over a month, going by the last 60 trading days: about ${rs(s.price*Math.exp(-k))} to ${rs(s.price*Math.exp(k))}. This only shows how much the price has been moving, not which way it will go.`)}
    h+=`<div class="card">${l.join("<br>")}</div>`;
  }
  if(p)h+=sec("The news behind it",p.reasons.map(r=>`<div class="card"><a href="${safeUrl(r.url)}" target="_blank" rel="noopener noreferrer"><b>${esc(r.title)}</b></a><br><small class="note">${esc(r.source)} · ${esc(when(r.published))}${r.official?" · official filing":""}${r.publishers>1?` · ${r.publishers} publishers`:""}</small>${r.summary?`<p>${esc(r.summary)}</p>`:""}</div>`).join(""));
  else h+=`<p class="note">Not in today's focus list: no strong positive news in the last 2 days.</p>`;
  h+=forAgainst(sym,p,s);
  if(sc)h+=sec("What could happen next",`<div class="card"><p><b class="up">Could go well</b><br>${esc(sc.bull||"Not enough in the news to say.")}</p><p><b>Most likely</b><br>${esc(sc.base)}</p><p><b class="down">Could go wrong</b><br>${esc(sc.bear||"Not enough in the news to say.")}</p>${sc.watch?`<p><b>What to watch</b><br>${esc(sc.watch)}</p>`:""}<p class="note">Written by AI from only the news above and the price facts. ${NOT_ADVICE}</p></div>`);
  else if(p)h+=`<p class="note">The next-step scenarios are not ready yet. They are written a few minutes after a stock enters the list.</p>`;
  return h;
}
function stockPage(sym){
  const c=D.companies.find(x=>x.symbol===sym)||{symbol:sym,name:sym};
  const mine=newest(D.history||D.latest).filter(i=>i.stocks.some(s=>s.symbol===sym&&s.basis==="named")||i.title.toLowerCase().startsWith(c.name.toLowerCase()));
  const src=(...ids)=>mine.filter(i=>i.sources.some(s=>ids.includes(s.id)));
  const text=r=>mine.filter(i=>r.test(i.title+" "+i.summary));
  const groups=[["Quarterly results, profit and revenue",mine.filter(i=>has(i,"Company Results and Earnings"))],["Management",text(/appoint|resign|\bCEO\b|\bCFO\b|chairman|managing director/i)],["Insider trading",src("nse-ins")],["Promoter holding and shareholding",src("nse-shp","nse-sast","nse-pledge")],["Dividends and corporate actions",mine.filter(i=>src("nse-act").includes(i)||/dividend|bonus|split|buyback|rights issue|record date/i.test(i.title))],["Regulatory",text(/sebi|penalty|probe|court|tribunal|usfda|regulator|show cause/i)],["Potential positives",mine.filter(i=>i.impact==="Positive")],["Potential negatives",mine.filter(i=>i.impact==="Negative")]];
  const deals=(D.market.deals||[]).filter(d=>d.symbol===sym);
  const on=watch.includes(sym);
  return `<div class="row"><h3 style="margin:0">${esc(c.name)} (${esc(sym)})</h3><button id="star" data-s="${esc(sym)}">${on?"★ In watchlist":"☆ Add to watchlist"}</button><button id="hist">Load 30 days of history</button></div>`
  +stockFocus(sym)
  +sec("Latest news",cards(mine,20,"No news for this company in the loaded period."))
  +sec("Bulk and block deals",deals.length?`<div class="card"><table>${deals.map(d=>`<tr><td>${esc(d.date)}</td><td>${esc(d.type)}</td><td>${esc(d.client)}</td><td>${esc(d.side)}</td><td>${esc(d.qty)} @ ${esc(d.price)}</td></tr>`).join("")}</table></div>`:`<p class="note">None loaded.</p>`)
  +groups.map(([t,a])=>`<details><summary>${t} (${a.length})</summary>${cards(a,15)}</details>`).join("");
}
let watchMsg="";
function companyFinder(){
  return `<div class="row"><input id="find" list="cos" placeholder="Add a stock: company name or symbol" autocomplete="off" style="flex:1 1 200px"><datalist id="cos">${D.companies.map(c=>`<option value="${esc(c.name)}">${esc(c.symbol)}</option>`).join("")}</datalist><button id="wadd" class="sel">Add</button></div>`;
}
function addWatch(text){
  const q=text.trim();if(!q)return;
  const {hit,maybe}=findCompanies(q.toLowerCase());
  if(maybe.length){watchMsg="Which one? "+maybe.map(c=>`<button data-wadd="${esc(c.symbol)}">${esc(c.name)}</button>`).join(" ");return}
  const item=hit?hit.symbol:q.slice(0,40);
  if(watch.some(w=>w.toLowerCase()===item.toLowerCase())){watchMsg=`${esc(hit?hit.name:q)} is already in your watchlist.`;return}
  watch=[...watch,item];
  watchMsg=hit?`Added ${esc(hit.name)}.`:`Added "${esc(q)}". It is not in our company list, so its news is found by searching for that word.`;
}
let F=store.get("filters",{});
function searchPage(){
  const opt=(id,label,list)=>`<select id="${id}"><option value="">${label}</option>${list.map(v=>`<option ${F[id]===v?"selected":""}>${esc(v)}</option>`).join("")}</select>`;
  const all=D.history||D.latest;
  const uniq=k=>[...new Set(all.flatMap(i=>i[k]))].sort();
  return `<div class="row"><input id="fq" type="search" list="cos" placeholder="Search a stock or any word, e.g. Infosys" autocomplete="off" style="flex:1 1 100%" value="${esc(F.fq||"")}"><datalist id="cos">${D.companies.map(c=>`<option value="${esc(c.name)}">${esc(c.symbol)}</option>`).join("")}</datalist><input id="fd" type="date" value="${esc(F.fd||"")}">${opt("fc","Category",uniq("categories"))}${opt("fs","Sector",uniq("sectors"))}${opt("fi","Impact",["Positive","Negative","Neutral","Uncertain"])}${opt("fl","Importance",["Critical","High","Medium","Low"])}<button id="hist">Search last 30 days</button></div><div id="results"></div><p class="note">Pick a date to load that day from history (${D.index.length} days stored).</p>`;
}
const namesOf=c=>[c.symbol,c.name,...(c.aliases||[])].map(n=>n.toLowerCase());
function findCompanies(q){
  if(q.length<2)return {hit:null,maybe:[]};
  const exact=D.companies.find(c=>c.symbol.toLowerCase()===q)||D.companies.find(c=>namesOf(c).includes(q));
  if(exact)return {hit:exact,maybe:[]};
  const maybe=q.length<3?[]:D.companies.filter(c=>namesOf(c).some(n=>n.startsWith(q)||n.includes(" "+q)));
  return maybe.length===1?{hit:maybe[0],maybe:[]}:{hit:null,maybe:maybe.slice(0,12)};
}
function about(i,c){
  if(i.stocks.some(s=>s.symbol===c.symbol&&s.basis==="named"))return true;
  const t=(i.title+" "+i.summary).toLowerCase(),n=c.name.toLowerCase();
  for(let p=t.indexOf(n);p>=0;p=t.indexOf(n,p+1))if(!/[a-z0-9]/.test((t[p-1]||" ")+(t[p+n.length]||" ")))return true;
  return false;
}
function results(){
  const q=(F.fq||"").trim().toLowerCase();
  const pool=(F.fd?D.dayItems||[]:D.history||D.latest).filter(i=>(!F.fc||i.categories.includes(F.fc))&&(!F.fs||i.sectors.includes(F.fs))&&(!F.fi||i.impact===F.fi)&&(!F.fl||i.level===F.fl));
  const {hit,maybe}=findCompanies(q);
  const more=t=>`<a class="tag" href="https://news.google.com/search?q=${encodeURIComponent(t+" share")}&hl=en-IN&gl=IN&ceid=IN:en" target="_blank" rel="noopener noreferrer">More news on Google News ↗</a>`;
  if(hit){
    setTimeout(paintListen);
    const mine=newest(pool.filter(i=>about(i,hit)));
    const rel=hit.sector?newest(main(pool.filter(i=>i.sectors.includes(hit.sector)&&!mine.includes(i)))):[];
    $("#results").innerHTML=`<div class="card"><b>${esc(hit.name)}</b> (${esc(hit.symbol)})${hit.sector?" · "+esc(hit.sector):""}<br><a class="tag" href="#/stock/${encodeURIComponent(hit.symbol)}">Open stock page</a>${more(hit.name)}</div>`
    +sec(`News about ${esc(hit.name)} (${mine.length})`,cards(mine,40,"Nothing about this company in the news collected so far. Try Google News above."))
    +(hit.sector?sec(`Related: ${esc(hit.sector)} sector news (${rel.length})`,cards(rel,20,"No other news for this sector.")):"");
    return;
  }
  const a=pool.filter(i=>!q||(i.title+" "+i.summary+" "+i.stocks.map(s=>s.symbol+" "+s.name).join(" ")).toLowerCase().includes(q));
  setTimeout(paintListen);
  $("#results").innerHTML=(maybe.length?`<p><b>Did you mean</b><br>${maybe.map(c=>`<button data-pick="${esc(c.symbol)}">${esc(c.name)}</button>`).join(" ")}</p>`:"")
  +(q?`<p>${more(F.fq.trim())}</p>`:"")+`<p class="note">${a.length} results</p>`+cards([...a].sort((x,y)=>y.score-x.score));
}
function settings(){
  const chk=(k,l)=>`<label class="tag"><input type="checkbox" data-kind="${k}" ${prefs.kinds.includes(k)?"checked":""}> ${l}</label>`;
  const s=D.status;
  return sec("Appearance",`<div class="row"><button id="theme">Switch to ${prefs.theme==="dark"?"light":"dark"}</button><button id="tv">${prefs.widgets?"Turn off":"Turn on"} TradingView widgets</button></div>`)
  +sec("Notifications (while the app is open)",`<div class="card"><div class="row"><button id="notif">${prefs.notify?"Turn off":"Turn on"}</button><label>Check every <select id="every">${[5,15,30,60].map(n=>`<option ${prefs.every===n?"selected":""}>${n}</option>`).join("")}</select> min</label><label>Minimum score <input id="min" type="number" min="0" max="100" value="${prefs.min}" style="width:80px"></label></div>${chk("critical","Critical")}${chk("watchlist","Watchlist")}${chk("rbi","RBI")}${chk("policy","Government policy")}${chk("results","Major results")}${chk("global","Global events")}<p class="note">For alerts when the app is closed, set up the free ntfy option described in the README.</p></div>`)
  +sec("Data health",`<div class="card">Last run: ${esc(when(s.last_run))}<br>Last successful collection: ${esc(when(s.last_success))}<br>AI: ${esc(s.ai||"—")}<br>Listen and stock radar: ${esc(s.brief||"—")}<br>Sources working: ${s.ok?.length??0} · failed: <span class="warn">${s.failed?.length??0}</span>
  <table>${(s.failed||[]).map(f=>`<tr><td class="warn">${esc(f.name)}</td><td class="note">${esc(f.error)}</td></tr>`).join("")}</table>
  <details><summary>Working sources</summary><table>${(s.ok||[]).map(f=>`<tr><td>${esc(f.name)}</td><td class="note">${f.entries} entries</td></tr>`).join("")}</table></details></div>`)
  +sec("About",`<p class="note">News belongs to its publishers; this app shows headlines, short feed snippets and links. Impact, sectors, stocks and scores are automated estimates and can be wrong. Not investment advice.</p>`);
}

const listenAll=`<div class="row"><button id="listenAll">🎧 Listen to all the news</button></div>`;
function view(page,arg){
  const L=main(D.latest), byTime=newest(L);
  switch(page){
    case "breaking":{const now=arg==="now",t=(k,l)=>`<a href="#/breaking/${k}"><button class="${(k==="now")===now?"sel":""}">${l}</button></a>`;
      return `<div class="row">${t("yesterday","Yesterday's news")}${t("now","Breaking news")}</div>`+listenAll
      +(now?sec("Breaking news",cards(byTime.filter(i=>i.score>=55))):sec("Yesterday's news",cards(newest(main(D.yday.length?D.yday:D.latest.filter(i=>istDay(itemTime(i))===istDay(Date.now()-864e5)))).filter(i=>!/^(nse|bse)-/.test(i.sources[0].id)),60,"No news stored for yesterday.")))}
    case "india":return listenAll+sec("General news from India",cards(newest(D.general.filter(i=>!i.world)),60,"General news is not loaded yet. It appears after the next update."))
      +sec("Indian markets",tiles(["Nifty 50","Sensex","Bank Nifty","India VIX"]))+sec("Markets and economy news",cards(byTime.filter(i=>!has(i,...GLOBAL)),20));
    case "global":{const T=[["all","All"],["travel","Travel & visas","Travel and Visas"],["climate","Climate","Climate and Environment"],["crisis","Crisis & conflict","Crisis and Conflict"],["health","Health","Health Outbreaks"]],cur=T.find(t=>t[0]===arg)||T[0];
      const world=newest(D.general.filter(i=>i.world&&(!cur[2]||i.categories.includes(cur[2]))));
      return `<div class="row">${T.map(t=>`<a href="#/global/${t[0]}"><button class="${t===cur?"sel":""}">${t[1]}</button></a>`).join("")}</div>`+listenAll
      +sec("World news that matters to Indians",cards(world,60,"Nothing in this topic right now."))
      +(cur===T[0]?sec("Global markets",tiles(["S&P 500","Dow Jones","Nasdaq","Nikkei 225"]))+sec("Global markets and economy news",cards(byTime.filter(i=>has(i,...GLOBAL)),20)):"");}
    case "sectors":{const all={};L.forEach(i=>i.sectors.forEach(s=>(all[s]??=[]).push(i)));
      if(arg)return `<a href="#/sectors">← All sectors</a>`+sec(`${esc(arg)} stocks (${inSector(arg).length})`,`<div class="card">${stockLinks(inSector(arg))||"No companies listed for this sector."}</div>`)+sec(esc(arg)+" news",cards(all[arg]||[]));
      return sec("Balance of potential impact in recent news (not price performance)",`<div class="tiles">${Object.entries(all).sort((a,b)=>b[1].length-a[1].length).map(([s,a])=>{const p=a.filter(i=>i.impact==="Positive").length,n=a.filter(i=>i.impact==="Negative").length;return `<a class="tile" href="#/sectors/${encodeURIComponent(s)}"><b>${esc(s)}</b><br><span class="up">${p} positive</span> · <span class="down">${n} negative</span><br><small>${a.length} stories</small></a>`}).join("")||'<p class="note">No sector news yet.</p>'}</div>`)+sec("End-of-day sector performance",movers())}
    case "watchlist":{const pool=D.history||D.latest,mine=newest(pool.filter(watched)),msg=watchMsg;watchMsg="";
      return companyFinder()+(msg?`<p class="note">${msg}</p>`:"")
      +`<div class="row">${watch.map(s=>{const q=D.radar.stocks?.[s],c=D.companies.find(x=>x.symbol===s);return `<span class="tag wchip">${isSymbol(s)?`<a href="#/stock/${encodeURIComponent(s)}">${esc(c.name)}</a>`:`<b>${esc(s)}</b>`}${q?` ${rs(q.price)} ${q.day!=null?pct(q.day):""}`:""} <button data-rm="${esc(s)}" aria-label="Remove ${esc(s)}">×</button></span>`}).join("")||'<span class="note">Nothing added yet. Type a company name or symbol above and tap Add.</span>'}</div>`
      +(watch.length?sec(`News about your stocks (${mine.length})`,cards(mine,80,"No news about your stocks in the "+(D.history?"last 30 days":"last 3 days")+". Tap the button below to look further back.")+(D.history?"":`<p><button id="hist">Look back 30 days</button></p>`)):"");}
    case "stock":return stockPage(arg);
    case "corporate":return sec("Corporate announcements and filings",cards(newest(D.latest.filter(i=>has(i,"Corporate Announcements","Company Results and Earnings"))),80));
    case "briefing":return briefing(arg||phase());
    case "search":return searchPage();
    case "settings":return settings();
    case "survey":return surveyPage();
    case "news":{const list=byTime.filter(i=>!/^(nse|bse)-/.test(i.sources[0].id));
      return `<h1>Latest news</h1>${listenAll}`+cards(list,40,"No news yet. The first collection run has not happened.");}
    default:{const list=[];
      const todayText=new Date().toLocaleDateString("en-IN",{...IST,weekday:"long",day:"numeric",month:"long"});
      const avail=["Nifty 50","Sensex","Bank Nifty","India VIX","GIFT Nifty","USD/INR","Gold","Crude Oil (Brent)"].filter(n=>D.quotes[n]);
      return `<h1>${esc(todayText)}</h1>`+todayPage()
      +sec("Markets",avail.length?tiles(avail):`<p class="note">No free price source is switched on (see Settings).</p>`)+widgetBox()+sec("Coming up",calendar());}
  }
}
function render(){
  const [,hashPage,raw]=location.hash.split("/"),page=hashPage||"dashboard"; let arg;try{arg=raw&&decodeURIComponent(raw)}catch{}
  document.documentElement.dataset.theme=prefs.theme;
  $("#nav").innerHTML=PAGES.map(([k,l])=>`<a href="#/${k}" class="${k===page?"on":""}">${l}</a>`).join("");
  shown=[];$("#view").innerHTML=view(page,arg); mountWidgets();
  if(page==="search"){results();
    ["fq","fd","fc","fs","fi","fl"].forEach(id=>$("#"+id).addEventListener(id==="fq"?"input":"change",async e=>{F[id]=e.target.value;store.set("filters",F);if(id==="fd")D.dayItems=e.target.value&&D.index.includes(e.target.value)?await load("archive/"+e.target.value+".json",[]):[];results()}));
    if(F.fd&&!D.dayItems&&D.index.includes(F.fd))load("archive/"+F.fd+".json",[]).then(a=>{D.dayItems=a;results()});}
  const s=D.status.last_success, stale=s&&Date.now()-new Date(s)>36e5*2;
  paintListen();
  $("#fresh").innerHTML=s?`<span class="${stale?"warn":""}">${stale?"STALE · ":""}Updated ${esc(when(s))}</span>${D.status.failed?.length?`<br>${D.status.failed.length} sources failed`:""}`:"No collection run yet";
}
document.addEventListener("error",e=>{if(e.target.classList?.contains("pic"))e.target.remove()},true);
document.addEventListener("click",async e=>{
  const t=e.target.closest("button"); if(!t)return;
  if(t.id==="reload"){reloadNews(t);return}
  if(t.dataset.listen==="survey"){if(L.id==="survey")stopListen();else{L.queue=[];playClip("survey",D.survey.audio)}return}
  if(t.dataset.listen){const id=t.dataset.listen,i=shown.find(x=>x.id===id);if(L.id===id)stopListen();else if(i){L.queue=[i];playNext()}return}
  if(t.id==="listenAll"){if(L.id)stopListen();else{L.queue=shown.slice(0,40);playNext()}return}
  const save=()=>{store.set("watch",watch);store.set("prefs",prefs)};
  if(t.id==="wadd"){addWatch($("#find").value);store.set("watch",watch);render();return}
  if(t.dataset.wadd){addWatch(t.dataset.wadd);store.set("watch",watch);render();return}
  if(t.dataset.pick){F.fq=t.dataset.pick;store.set("filters",F);$("#fq").value=F.fq;results();return}
  if(t.id==="star"){const s=t.dataset.s;watch=watch.includes(s)?watch.filter(x=>x!==s):[...watch,s]}
  else if(t.dataset.rm)watch=watch.filter(x=>x!==t.dataset.rm);
  else if(t.id==="hist"){t.textContent="Loading…";D.history=(await Promise.all(D.index.slice(-30).map(d=>load("archive/"+d+".json",[])))).flat();F.fd="";D.dayItems=null}
  else if(t.id==="theme")prefs.theme=prefs.theme==="dark"?"light":"dark";
  else if(t.id==="tv")prefs.widgets=!prefs.widgets;
  else if(t.id==="notif"){if(!prefs.notify){if(!("Notification" in window)||await Notification.requestPermission()!=="granted"){alert("Notifications are not available or were not allowed. On iPhone, add the app to the Home Screen first.");return}store.set("seen",D.latest.map(i=>i.id))}prefs.notify=!prefs.notify;schedule()}
  else return;
  save();render();
});
document.addEventListener("keydown",e=>{if(e.key==="Enter"&&e.target.id==="find"){addWatch(e.target.value);store.set("watch",watch);render()}});
document.addEventListener("change",e=>{
  if(e.target.dataset.kind)prefs.kinds=e.target.checked?[...prefs.kinds,e.target.dataset.kind]:prefs.kinds.filter(k=>k!==e.target.dataset.kind);
  else if(e.target.id==="every"){prefs.every=+e.target.value;schedule()}
  else if(e.target.id==="min")prefs.min=+e.target.value;
  else return;
  store.set("prefs",prefs);
});

async function load(f,d){try{const r=await fetch("data/"+f,{cache:"no-cache"});return r.ok?await r.json():d}catch{return d}}
async function refresh(){
  const keys=["latest","quotes","market","status","summary","companies","events","index","brief","radar","movers","focus","survey","general"];
  const [got,yday]=await Promise.all([Promise.all(keys.map(k=>load(k+".json",D[k]))),load(`archive/${istDay(Date.now()-864e5)}.json`,D.yday)]);
  D.yday=yday;
  keys.forEach((k,i)=>D[k]=got[i]);
}
async function reloadNews(t){
  t.disabled=true;t.textContent="Loading…";
  let msg="✓ Up to date";
  try{
    const r=await fetch("data/status.json?t="+Date.now(),{cache:"no-store"});
    if(!r.ok)throw 0;
    const before=D.status.last_success;
    await refresh();render();
    if(D.status.last_success!==before)msg="✓ New news";
  }catch{msg="No internet"}
  t.textContent=msg;
  setTimeout(()=>{t.disabled=false;t.textContent="↻ Refresh"},2500);
}
function wants(i){
  const k=prefs.kinds,big=i.score>=prefs.min;
  return (k.includes("critical")&&i.level==="Critical")||(big&&k.includes("watchlist")&&watched(i))||(big&&k.includes("rbi")&&i.sources.some(s=>s.id.startsWith("rbi")))||(big&&k.includes("policy")&&has(i,"Government Policies and Budget"))||(big&&k.includes("results")&&has(i,"Company Results and Earnings"))||(big&&k.includes("global")&&has(i,...GLOBAL));
}
async function notifyNew(){
  if(!prefs.notify||Notification.permission!=="granted")return;
  const seen=new Set(store.get("seen",[])),reg=await navigator.serviceWorker?.ready;
  D.latest.filter(i=>!seen.has(i.id)&&wants(i)).slice(0,3).forEach(i=>reg?.showNotification(`${i.level} · ${i.impact}`,{body:i.title,tag:i.id,data:i.url}));
  store.set("seen",D.latest.map(i=>i.id));
}
let timer;
function schedule(){clearInterval(timer);timer=setInterval(async()=>{await refresh();await notifyNew();if(!L.id&&!/INPUT|SELECT/.test(document.activeElement?.tagName)&&!document.querySelector("details[open]"))render()},prefs.every*6e4)}
window.addEventListener("hashchange",()=>{stopListen();render();scrollTo(0,0)});

// Self-update: when a new version of the app is published, open copies reload themselves at a quiet moment.
let appCode=null,updateReady=false,lastCheck=0;
async function readAppCode(){
  const files=await Promise.all(["index.html","app.js","style.css","sw.js"].map(async f=>{
    const r=await fetch(f+"?t="+Date.now(),{cache:"no-store"});if(!r.ok)throw 0;return r.text()}));
  return files.join("\n");
}
function applyUpdate(){
  if(!updateReady||L.id||/INPUT|SELECT|TEXTAREA/.test(document.activeElement?.tagName))return;
  location.reload();
}
async function checkUpdate(){
  if(document.hidden||Date.now()-lastCheck<6e4)return;
  lastCheck=Date.now();
  try{const c=await readAppCode();if(appCode===null)appCode=c;else if(c!==appCode)updateReady=true}catch{return}
  applyUpdate();
}
checkUpdate();
setInterval(()=>{checkUpdate();applyUpdate()},3e5);
document.addEventListener("visibilitychange",()=>{if(!document.hidden){checkUpdate();applyUpdate()}});
window.addEventListener("hashchange",applyUpdate);
if("serviceWorker" in navigator)navigator.serviceWorker.register("sw.js").catch(()=>{});
refresh().then(()=>{render();schedule()});
