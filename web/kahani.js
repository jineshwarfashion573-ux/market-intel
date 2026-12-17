"use strict";
// Market Kahani: the day's news told as short stories, with a quiz, a streak and a Nifty guess.
const K={index:[],days:{},nifty:{},key:"",step:0,pick:null,talk:false};
const SAMPLE=[{id:"sample",title:"IT stocks kyun gir rahe hain?",sample:true,symbols:["TCS","INFY"],url:"",source:"",headline:"",
scenes:[
{big:"-8%",small:"IT stocks, 6 din mein",text:"Kal ek ladka chai peene aaya. Chehra utra hua. Bola: “Gupta ji, TCS, Infosys liye the. Chhe din se gir rahe hain. Aisa kyun?”",say:"कल एक लड़का चाय पीने आया। चेहरा उतरा हुआ। बोला, गुप्ता जी, टीसीएस, इनफ़ोसिस लिए थे। छह दिन से गिर रहे हैं। ऐसा क्यों?"},
{big:"$100",small:"company ki kamai",text:"Maine kaha beta, TCS kamaati hai dollar mein, aur salary deti hai rupaye mein. Ye baat samajh le, aadha khel samajh gaya.",say:"मैंने कहा बेटा, टीसीएस कमाती है डॉलर में, और सैलरी देती है रुपये में। ये बात समझ ले, आधा खेल समझ गया।"},
{big:"₹9,000",small:"agar dollar = ₹90 (example)",text:"Maan le dollar 90 rupaye ka hai. America wale ne $100 diye, toh TCS ke haath aaye ₹9,000. Sab khush.",say:"मान ले डॉलर नब्बे रुपये का है। अमेरिका वाले ने सौ डॉलर दिए, तो टीसीएस के हाथ आए नौ हज़ार रुपये। सब खुश।"},
{big:"₹8,500",small:"agar dollar = ₹85 (example)",text:"Ab rupaya mazboot hua, dollar 85 ka. Kaam wahi, client wahi, $100 wahi. Lekin haath aaye ₹8,500. Bina galti ke ₹500 gaayab!",say:"अब रुपया मज़बूत हुआ, डॉलर पचासी का। काम वही, क्लाइंट वही, सौ डॉलर वही। लेकिन हाथ आए साढ़े आठ हज़ार। बिना ग़लती के पाँच सौ रुपये ग़ायब!"},
{big:"3 aur",small:"maar",text:"Upar se America ke client kharcha rok rahe hain, H-1B wale log mehenge ho sakte hain, aur Jefferies ne sector ko downgrade kar diya. Isliye sab saath mein gire.",say:"ऊपर से अमेरिका के क्लाइंट ख़र्चा रोक रहे हैं, एच वन बी वाले लोग महँगे हो सकते हैं, और जेफ़रीज़ ने सेक्टर को डाउनग्रेड कर दिया। इसलिए सब साथ में गिरे।"},
{big:"Yaad rakh",small:"ek line",text:"Beta, ek line yaad rakh: rupaya upar, toh IT pe pressure.",say:"बेटा, एक लाइन याद रख। रुपया ऊपर, तो आईटी पे प्रेशर।"}],
gains:["Jo companies import karti hain"],loses:["TCS, Infosys jaise IT exporters"],watch:"Agle results mein dekhna ki naye deals aa rahe hain ya nahi.",
quiz:{q:"Agar kal rupaya bahut kamzor ho jaaye, dollar ₹95 ka, toh TCS ke liye?",options:["Achha, har dollar pe zyada rupaye","Bura, har dollar pe kam rupaye","Koi farak nahi"],answer:0,explain:"$100 ab ₹9,500 ban jaate hain. Kaam wahi, kamai zyada."}}];

const GUPTA=`<g><path d="M110 260 Q110 205 170 205 Q230 205 230 260Z" fill="#1D9E75"/>
<circle cx="170" cy="168" r="48" fill="#E0A27A"/>
<path d="M122 154 Q125 112 170 112 Q215 112 218 154 Q195 138 170 138 Q145 138 122 154Z" fill="#2C2C2C"/>
<g fill="none" stroke="#2C2C2C" stroke-width="3"><circle cx="151" cy="166" r="14"/><circle cx="189" cy="166" r="14"/><path d="M165 166H175"/></g>
<circle cx="151" cy="167" r="5" fill="#2C2C2C"/><circle cx="189" cy="167" r="5" fill="#2C2C2C"/>
<path d="M141 195 Q156 183 170 193 Q184 183 199 195 Q184 202 170 197 Q156 202 141 195Z" fill="#2C2C2C"/>
<path class="ksmile" d="M156 204 Q170 214 184 204" fill="none" stroke="#712B13" stroke-width="3" stroke-linecap="round"/><ellipse class="kmouth" cx="170" cy="207" rx="12" ry="7" fill="#712B13"/></g>
<rect y="250" width="340" height="80" fill="#993C1D"/><rect y="244" width="340" height="14" fill="#712B13"/>
<path d="M62 244v-30q0-14 22-14t22 14v30z" fill="#B3B3B3"/><path d="M104 220l22-14" stroke="#878787" stroke-width="7" stroke-linecap="round"/>
<g fill="#FAC775" stroke="#633806" stroke-width="2"><path d="M248 214h20l-3 30h-14z"/><path d="M276 214h20l-3 30h-14z"/></g>
<text x="170" y="295" text-anchor="middle" fill="#FAEEDA" font-size="16" font-weight="600">Gupta ji ki chai</text>`;

async function kahaniLoad(){
  [K.index,K.nifty]=await Promise.all([load("kahani/index.json",K.index),load("kahani/nifty.json",K.nifty)]);
  const dates=K.index.slice(-10);
  const got=await Promise.all(dates.map(d=>load(`kahani/${d}.json`,K.days[d]||[])));
  dates.forEach((d,i)=>K.days[d]=got[i]);
}
const kToday=()=>istDay(Date.now());
const kShift=(d,n)=>new Date(Date.parse(d)+n*864e5).toISOString().slice(0,10);
const kDate=d=>new Date(d+"T12:00:00+05:30").toLocaleDateString("en-IN",{...IST,day:"numeric",month:"short"});
const kLatest=()=>K.index.length?K.index[K.index.length-1]:"sample";
const kStories=d=>d==="sample"?SAMPLE:K.days[d]||[];
function kSorted(d){
  const rank=s=>s.id==="recap"?0:s.symbols?.some(x=>watch.includes(x))?1:2;
  return [...kStories(d)].sort((a,b)=>rank(a)-rank(b));
}
function kStreak(){
  const days=new Set(store.get("kdays",[]));
  let d=kToday(),n=0;
  if(!days.has(d))d=kShift(d,-1);
  while(days.has(d)){n++;d=kShift(d,-1)}
  return n;
}
function kBeforeOpen(){
  const p=new Date(new Date().toLocaleString("en-US",IST));
  return p.getDay()%6!==0&&p.getHours()*60+p.getMinutes()<555;
}

function kRow(d,s){
  const done=store.get("kdone",{})[d+"~"+s.id];
  return `<a class="card krow" href="#/kahani/${encodeURIComponent(d+"~"+s.id)}"><span class="kplay">${done?"✓":"▶"}</span><span><b>${esc(s.title)}</b>${s.format?`<br><small class="note">${esc(s.format)}</small>`:""}${s.symbols?.some(x=>watch.includes(x))?'<br><small class="warn">★ Aapka stock</small>':""}${s.id==="recap"?'<br><small class="warn">Poore hafte ka recap</small>':""}</span></a>`;
}
function kGuess(){
  const g=store.get("kguess",{}),t=kToday(),word=x=>x==="up"?"▲ Upar":"▼ Neeche";
  let h="";
  if(g[t]&&!K.nifty[t])h+=`<p>Aaj tumne bola: <b>${word(g[t])}</b>. Shaam ko result dekhna.</p>`;
  else if(!g[t]&&kBeforeOpen())h+=`<p>Aaj Nifty kahan band hoga? 9:15 se pehle batao.</p><div class="row"><button data-kguess="up">▲ Upar</button><button data-kguess="down">▼ Neeche</button></div>`;
  else if(!g[t])h+=`<p class="note">Guess subah 9:15 se pehle khulta hai, Monday se Friday.</p>`;
  const settled=Object.keys(g).filter(d=>K.nifty[d]).sort();
  if(settled.length){
    const ok=d=>(K.nifty[d].change>=0?"up":"down")===g[d],d=settled[settled.length-1];
    h+=`<p>${esc(kDate(d))}: tumne bola <b>${word(g[d])}</b>, Nifty ${pct(K.nifty[d].change)}. ${ok(d)?'<b class="up">Sahi!</b>':'<b class="down">Galat.</b>'}<br><span class="note">Ab tak ${settled.filter(ok).length} sahi, ${settled.length} mein se.</span></p>`;
  }
  return sec("Guess the market",`<div class="card">${h}</div>`);
}
function kReview(){
  const done=store.get("kdone",{}),asked=store.get("kasked",{}),out=[];
  for(const back of [3,7]){
    const d=kShift(kToday(),-back);
    for(const s of kStories(d)){
      const k=d+"~"+s.id;
      if(done[k]&&!asked[k+"@"+back]){out.push(`<div class="card"><small class="note">${back} din pehle: ${esc(s.title)}</small><p><b>${esc(s.quiz.q)}</b></p><div class="kopts">${s.quiz.options.map((o,i)=>`<button data-kreview="${esc(k+"@"+back)}" data-right="${i===s.quiz.answer?1:""}">${esc(o)}</button>`).join("")}</div></div>`);break}
    }
  }
  return out.length?sec("Yaad hai?",out.join("")):"";
}
function kHome(){
  const d=kLatest(),all=kSorted(d),n=kStreak();
  const head=`<h1>Market Kahani</h1><p class="kstreak">${n?`🔥 <b>${n} din</b> lagataar`:"🔥 Ek kahani dekho, streak shuru karo"}</p>`;
  const intro=d==="sample"?`<p class="note">Ye sample kahani hai. Roz ki nayi kahaniyan tab aayengi jab free Gemini key lag jaayegi.</p>`:"";
  const past=K.index.slice(0,-1).reverse().filter(x=>kStories(x).length);
  return head+intro+sec(d==="sample"?"Sample":d===kToday()?"Aaj ki 3 kahaniyan":"Kahaniyan, "+esc(kDate(d)),all.slice(0,3).map(s=>kRow(d,s)).join(""))
    +(all.length>3?sec("Aur bhi",all.slice(3).map(s=>kRow(d,s)).join("")):"")
    +kReview()+kGuess()
    +(past.length?sec("Pichhle din",past.map(x=>`<details><summary>${esc(kDate(x))}</summary>${kSorted(x).map(s=>kRow(x,s)).join("")}</details>`).join("")):"");
}
function kPlayer(key){
  const [d,id]=key.split("~"),s=kStories(d).find(x=>x.id===id);
  if(!s)return `<p class="note">Ye kahani nahi mili. <a href="#/kahani">Wapas</a></p>`;
  if(K.key!==key){K.key=key;K.step=0;K.pick=null;K.auto=false}
  const N=s.scenes.length,last=N+1,i=Math.min(K.step,last);
  let big,small,body;
  if(i<N){({big,small}=s.scenes[i]);body=`<p class="kcap">${s.scenes[i].text.split(/\s+/).map(w=>`<span>${esc(w)}</span>`).join(" ")}</p>`}
  else if(i===N){big="Matlab?";small="tumhare paise ke liye";
    const li=(t,c,a)=>a.length?`<p><b class="${c}">${t}</b><br>${a.map(esc).join("<br>")}</p>`:"";
    body=li("Fayda ho sakta hai","up",s.gains)+li("Nuksaan ho sakta hai","down",s.loses)+(s.watch?`<p><b>Aage kya dekhna</b><br>${esc(s.watch)}</p>`:"");}
  else{big="Quiz";small="ab tum batao";
    const q=s.quiz,p=K.pick;
    body=`<p><b>${esc(q.q)}</b></p><div class="kopts">${q.options.map((o,n)=>`<button data-kpick="${n}" class="${p===null?"":n===q.answer&&p===q.answer?"right":n===p?"wrong":""}">${esc(o)}</button>`).join("")}</div>`
      +(p===null?"":p===q.answer?`<p><b class="up">Shabaash!</b> ${esc(q.explain)}</p>`:`<p><b class="down">Arre nahi beta.</b> Phir se try karo.</p>`);
    if(p===q.answer){const next=kSorted(d).find(x=>x.id!==id&&!store.get("kdone",{})[d+"~"+x.id]);
      body+=`<div class="row">${next?`<a class="kbtn" href="#/kahani/${encodeURIComponent(d+"~"+next.id)}">Agli kahani →</a>`:""}<a class="kbtn" href="#/kahani">${next?"Bas itna":"Ho gaya. Kal phir aana"}</a></div>`}
  }
  const size=String(big).length>6?38:48;
  return `<div class="kstage${K.auto?" kvideo":""}${K.auto&&!kAudio.paused?" talking":""}"><div class="kbar">${Array.from({length:last+1},(_,n)=>`<i class="${n<=i?"on":""}"></i>`).join("")}</div>
  <svg viewBox="0 0 340 330" role="img" aria-label="Gupta ji" font-family="system-ui,sans-serif"><rect x="30" y="18" width="280" height="96" rx="10" fill="#FFFDF7" stroke="#712B13" stroke-width="2"/>
  <text class="kbig" x="170" y="74" text-anchor="middle" font-size="${size}" font-weight="600" fill="${/^-/.test(big)?"#A32D2D":"#712B13"}">${esc(big)}</text><text x="170" y="99" text-anchor="middle" font-size="${String(small).length>34?10:13}" fill="#993C1D">${esc(small)}</text>${GUPTA}</svg>
  <div class="ktext">${body}</div></div>
  ${i<N?`<div class="kctl"><button data-kvideo class="kvbtn">${K.auto?"⏸ Roko":"▶ 60 sec video dekho"}</button></div>`:""}
  <div class="kctl"><button data-kgo="-1" aria-label="Pichhla">←</button><button data-ktalk>${K.talk?"🔊 Voice on":"🔈 Suno"}</button>${i<last?`<button data-kgo="1" class="sel">Aage →</button>`:`<button data-kgo="restart">Phir se</button>`}</div>
  <p class="note kfoot">${s.url?`Asli news: <a href="${safeUrl(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.headline)}</a> (${esc(s.source)}). `:""}Kahani AI ne likhi hai aur galat ho sakti hai. Investment advice nahi hai.</p>`;
}
function kahaniView(arg){return arg?kPlayer(arg):kHome()}
function kahaniBanner(){
  const s=kSorted(kLatest())[0];if(!s)return "";
  const n=kStreak();
  return `<a class="card krow kbanner" href="#/kahani"><span class="kplay">▶</span><span><b>Aaj ki Market Kahani</b>${n?` · 🔥 ${n}`:""}<br><small>${esc(s.title)}</small></span></a>`;
}

const kAudio=new Audio();
kAudio.addEventListener("playing",()=>{if(K.auto)document.querySelector(".kstage")?.classList.add("talking")});
kAudio.addEventListener("pause",()=>document.querySelector(".kstage")?.classList.remove("talking"));
kAudio.addEventListener("timeupdate",()=>{
  const w=document.querySelectorAll(".kvideo .kcap span");if(!w.length||!kAudio.duration)return;
  const n=Math.ceil(kAudio.currentTime/kAudio.duration*w.length);
  w.forEach((x,i)=>x.classList.toggle("said",i<n));
});
kAudio.addEventListener("ended",kSceneDone);
function kSceneDone(){
  if(!K.auto)return;
  const [d,id]=K.key.split("~"),s=kStories(d).find(x=>x.id===id);
  K.step++;
  if(!s||K.step>=s.scenes.length)K.auto=false;
  render();if(K.auto)kSpeak();
}
function kStop(){kAudio.pause();document.querySelector(".kstage")?.classList.remove("talking");window.speechSynthesis?.cancel()}
function kDeviceVoice(c){
  if(!window.speechSynthesis)return;
  const u=new SpeechSynthesisUtterance((c.say||c.text).replace(/\[[a-z ]+\]/gi,""));u.lang="hi-IN";u.pitch=.7;
  const hi=speechSynthesis.getVoices().filter(x=>/^hi/i.test(x.lang)),v=hi.find(x=>/madhur|hemant|\bmale/i.test(x.name))||hi[0];
  if(v)u.voice=v;
  u.onstart=()=>{if(K.auto)document.querySelector(".kstage")?.classList.add("talking")};
  u.onend=()=>{if(K.auto)kSceneDone()};
  speechSynthesis.speak(u);
}
function kSpeak(){
  kStop();
  if(!K.talk&&!K.auto)return;
  const [d,id]=K.key.split("~"),s=kStories(d).find(x=>x.id===id),c=s?.scenes[K.step];
  if(!c)return;
  if(!c.audio){kDeviceVoice(c);return}
  kAudio.src="data/"+c.audio;
  kAudio.play().catch(e=>{if(e.name!=="AbortError"&&e.name!=="NotAllowedError")kDeviceVoice(c)});
}
document.addEventListener("click",e=>{
  const t=e.target.closest("button");if(!t)return;
  const x=t.dataset;
  if("kvideo" in x){
    if(K.auto){K.auto=false;kStop()}else{K.auto=true;K.step=0;K.pick=null}
    render();if(K.auto)kSpeak();
  }
  else if(x.kgo){K.auto=false;K.step=x.kgo==="restart"?0:Math.max(0,K.step+ +x.kgo);K.pick=null;render();kSpeak()}
  else if("ktalk" in x){K.talk=!K.talk;render();kSpeak()}
  else if(x.kpick){
    K.pick=+x.kpick;
    const [d,id]=K.key.split("~"),s=kStories(d).find(y=>y.id===id);
    if(s&&K.pick===s.quiz.answer){
      store.set("kdone",{...store.get("kdone",{}),[K.key]:1});
      const days=store.get("kdays",[]),today=kToday();
      if(!days.includes(today))store.set("kdays",[...days,today].slice(-400));
    }
    render();
  }
  else if(x.kguess){
    if(kBeforeOpen())store.set("kguess",{...store.get("kguess",{}),[kToday()]:x.kguess});
    render();
  }
  else if(x.kreview){
    if(x.right){t.classList.add("right");store.set("kasked",{...store.get("kasked",{}),[x.kreview]:1});t.textContent+="  ✓ Yaad hai!"}
    else t.classList.add("wrong");
  }
});
window.addEventListener("hashchange",()=>{K.auto=false;kStop();K.key=""});
