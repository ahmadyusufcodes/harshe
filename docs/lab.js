"use strict";
const $ = id => document.getElementById(id);
let prompts, state, current, filtered, selected, timer, dirty=false, capture, question;
let version=0, writing=Promise.resolve();
const msg = s => $("message").textContent=s;
const guard = fn => async (...args) => {
  try { await fn(...args); } catch(e) { msg(e.message); }
};
async function request(path, options) {
  const r=await fetch(path,options);
  if(!r.ok) throw Error(await r.text());
  return r;
}
const post = (path,body)=>request(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
const action = async body => (await post("/action",body)).json();
const ch = String.fromCodePoint;
const alphabet = {};
for(const [c,n] of Object.entries(HARSHE_CP_C)) alphabet[ch(n)]=({"ʔy":"ƴ","ʔ":"ʼ","ɽ":"r̃"})[c]||c;
for(const v of HARSHE_SHORT){
  alphabet[ch(HARSHE_CP_S[v])]=v;
  alphabet[ch(HARSHE_CP_L[v])]=v+v;
}
function latin(text){
  return text.replace(/([\uea00-\uea1f\uea40-\uea49])([\u0300-\u0302]?)/g,(_,c,t)=>{
    const name=alphabet[c];
    return name[0]+t+name.slice(1);
  }).normalize("NFC");
}
function spelling(){
  return toHarshe($("spelling").value.trim());
}
async function bokoOrHarshe(s){
  // Harshe pasted directly needs no lookup; plain/marked Boko goes through the
  // lexicon so untoned words get tone and length instead of a bare fallback.
  if(/[\uea00-\uea1f\uea40-\uea49]/.test(s))return toHarshe(s);
  const r=await request("/boko2harshe",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({text:s})});
  return (await r.json()).harshe;
}
function preview(){
  const s=spelling();
  $("script").textContent=s;
  const pattern=[];
  for(let i=0;i<s.length;i++){
    if(!/[\uea40-\uea49]/.test(s[i]))continue;
    if(/[\uea42\uea44]/.test(s[i]) && /\uea40[\u0300-\u0302]?$/.test(s.slice(0,i)) && !HARSHE_MARK[s[i+1]])continue;
    pattern.push(alphabet[s[i]]+" "+(HARSHE_MARK[s[i+1]]||"?"));
  }
  $("pattern").textContent=pattern.join("  ·  ")+(pattern.some(x=>x.includes("?"))?"   — Add missing tones":"");
  $("speak").disabled=!pattern.length;
  stopAudio($("model"));
}
function stopAudio(el){
  el.pause();
  if(el.src.startsWith("blob:")) URL.revokeObjectURL(el.src);
  el.removeAttribute("src");el.load();
}
function quiet(){document.querySelectorAll("audio").forEach(el=>el.pause());}
document.addEventListener("play",e=>document.querySelectorAll("audio").forEach(el=>{
  if(el!==e.target) el.pause();
}),true);
async function synth(text,el){
  quiet();
  const r=await post("/speak",{text,speed:1});
  const blob=await r.blob();
  if(el===$("model") && (capture || text!==spelling() || $("studio").hidden))return;
  stopAudio(el);
  el.src=URL.createObjectURL(blob);
  await el.play();
}
const review = p=>state.reviews[p.id]||{};
const problem = r=>r.rating==="Wrong"||r.issues?.length;
const takes = p=>state.takes.filter(t=>t.prompt===p.id);
function stats(){
  const reviews=Object.values(state.reviews);
  const mins=state.takes.reduce((s,t)=>s+t.stats.seconds,0)/60;
  $("stats").replaceChildren();
  for(const [k,v] of Object.entries({"Saved takes":state.takes.length,"Minutes":mins.toFixed(1),
    "Approved":reviews.filter(r=>r.approved).length,"Flagged":reviews.filter(problem).length,
    "Listening":`${state.correct}/${state.attempts}`})){
    const div=document.createElement("div"), n=document.createElement("strong");
    n.textContent=v;div.append(n,k);$("stats").append(div);
  }
}
function matches(p){
  const q=$("search").value.trim().toLowerCase(),r=review(p);
  if(q ? ![p.label,p.gloss,p.ipa,latin(r.text||p.text)].join(" ").toLowerCase().includes(q)
        : !["All groups",p.kind].includes($("group").value))return false;
  switch($("filter").value){
    case "Unrecorded":return !takes(p).length;
    case "Recorded":return takes(p).length>0;
    case "Needs correction":return problem(r);
    case "Approved":return r.approved;
    case "Held out":return r.holdout;
    default:return true;
  }
}
function list(){
  filtered=prompts.filter(matches);
  const pos=filtered.indexOf(current);
  $("count").textContent=`${pos+1} / ${filtered.length} prompts`;
  $("list").replaceChildren();
  const start=Math.max(0,pos-30);
  for(const p of filtered.slice(start,start+90)){
    const b=document.createElement("button"), sub=document.createElement("small");
    const r=review(p);
    b.textContent=(r.approved?"✓ ":problem(r)?"! ":takes(p).length?"● ":"")+p.label;
    sub.textContent=p.gloss||p.ipa||p.kind;
    b.append(sub);
    if(p===current)b.className="active";
    b.onclick=guard(()=>openPrompt(p));
    $("list").append(b);
  }
  const active=$("list").querySelector(".active");
  if(active)$("list").scrollTop=active.offsetTop-$("list").firstChild.offsetTop-90;
  $("next").disabled=$("prev").disabled=!filtered.length;
}
function save(approval){
  clearTimeout(timer);
  const task=writing.then(()=>persist(approval));
  writing=task.catch(()=>{});
  return task;
}
async function persist(approval){
  if(!current || (!dirty && approval===undefined))return;
  const revision=version;
  const p=current, text=spelling(), old=review(p);
  const body={op:"review",id:p.id,text,notes:$("notes").value,rating:$("rating").value,
    issues:Array.from($("issues").querySelectorAll(":checked"),i=>i.value),
    approved:approval===undefined?(text===old.text?old.approved||null:null):approval,
    holdout:$("holdout").checked};
  if(!text)throw Error("Restore the spelling before saving.");
  const data=await action(body);
  state.reviews[p.id]=data;
  if(p===current && revision===version){
    dirty=false;$("saved").textContent="Saved locally";badge();
  }
  list();stats();
}
function edit(){
  version++;
  dirty=true;$("saved").textContent="Saving…";clearTimeout(timer);
  timer=setTimeout(guard(()=>save()),400);
}
function badge(){
  const id=review(current).approved;
  $("badge").textContent=current.kind+(id?` · Approved #${id}`:" · Draft");
  $("revoke").hidden=!id;
}
async function openPrompt(p){
  if(capture)throw Error("Stop recording before moving on.");
  await save();
  current=p;localStorage.lastPrompt=p.id;history.replaceState(null,"","#"+p.id);
  const r=review(p);
  msg("");quiet();
  $("label").textContent=p.label;
  $("meaning").textContent=[p.gloss,p.ipa].filter(Boolean).join(" · ");
  $("spelling").value=latin(r.text||p.text);
  $("rating").value=r.rating||"Unrated";
  $("notes").value=r.notes||"";
  $("holdout").checked=!!r.holdout;
  $("issues").querySelectorAll("input").forEach(i=>i.checked=r.issues?.includes(i.value)||false);
  $("saved").textContent=r.text?"Saved locally":"";
  preview();badge();list();historyPanel(r.approved);
}
function historyPanel(id){
  const rows=takes(current);
  $("history").hidden=!rows.length;
  $("approve").disabled=!rows.length;
  const hz=rows.map(t=>t.stats.hz).filter(Boolean);
  $("summary").textContent=`${rows.length} takes`+(hz.length>1?` · Median pitch range ${Math.min(...hz)}–${Math.max(...hz)} Hz`:"");
  $("takes").replaceChildren();
  for(const t of rows)$("takes").add(new Option(`#${t.id} · ${t.speaker} · ${t.dialect} · ${t.stats.seconds}s`,t.id));
  if(id)$("takes").value=id;
  showTake();
}
const showTake=guard(async()=>{
  const id=selected=Number($("takes").value);
  stopAudio($("human"));
  if(!id)return;
  const t=state.takes.find(t=>t.id===id), s=t.stats;
  const path="/take/"+id;
  $("download").href=$("human").src=path;
  $("download").download=`harshe-${id}.wav`;
  $("metrics").textContent=`${s.rate} Hz · ${s.level} dBFS · ${s.silence}% quiet · Median pitch ${s.hz||"—"} Hz · F1/F2 ${s.f1||"—"}/${s.f2||"—"} Hz`;
  $("quality").textContent=s.warnings.join(" · ")||"Listen for noise and cut-off sounds before approving.";
  const [raw,spec]=await Promise.all([path,"/spectrum/"+id].map(async url=>(await request(url)).arrayBuffer()));
  if(selected!==id)return;
  const wav=new Int16Array(raw,44), bins=new Uint8Array(spec);
  const c=$("plot").getContext("2d");
  c.fillStyle="#102f2d";c.fillRect(0,0,1000,270);
  for(let x=0;x<500;x++){
    let peak=0;
    for(let i=Math.floor(x*wav.length/500);i<(x+1)*wav.length/500;i++)peak=Math.max(peak,Math.abs(wav[i])/32768);
    c.fillStyle="#89e5c2";c.fillRect(x*2,50-peak*49,2,1+peak*98);
    for(let y=0;y<125;y++){
      c.fillStyle=`rgba(158,221,222,${bins[x*125+y]/255})`;c.fillRect(x*2,245-y,2,1);
    }
  }
  c.fillStyle="#ffcb58";
  s.pitch.forEach((f,i)=>{if(f)c.fillRect(1000*(s.start+i*.01)/s.seconds,245-(f-65)*125/385,5,5);});
  c.fillStyle="white";c.font="16px system-ui";
  for(let i=0;i<5;i++)c.fillText((s.seconds*i/5).toFixed(2)+"s",i*200+4,265);
});

function wavBlob(blocks,rate){
  const n=blocks.reduce((sum,b)=>sum+b.length,0);
  const data=new DataView(new ArrayBuffer(44+n*2));
  const string=(i,s)=>[...s].forEach((c,j)=>data.setUint8(i+j,c.charCodeAt(0)));
  const u32=(i,x)=>data.setUint32(i,x,true),u16=(i,x)=>data.setUint16(i,x,true);
  string(0,"RIFF");u32(4,36+2*n);string(8,"WAVEfmt ");u32(16,16);u16(20,1);u16(22,1);
  u32(24,rate);u32(28,2*rate);u16(32,2);u16(34,16);string(36,"data");u32(40,n*2);
  let i=44;
  for(const b of blocks)for(const x of b){data.setInt16(i,Math.max(-32768,Math.min(32767,Math.round(x*32768))),true);i+=2;}
  return new Blob([data],{type:"audio/wav"});
}
function lock(on){
  for(const el of document.querySelectorAll("aside,nav,article section:not(:nth-child(2)),#history,#speaker,#dialect"))el.inert=on;
}
async function record(){
  const speaker=$("speaker").value.trim(),dialect=$("dialect").value.trim();
  if(!speaker||!dialect)throw Error("Enter your speaker alias and dialect before recording.");
  localStorage.speaker=speaker;localStorage.dialect=dialect;
  quiet();lock(true);msg("");$("record").disabled=true;
  let ctx,stream;
  try{
    ctx=new AudioContext();
    await ctx.resume();
    await ctx.audioWorklet.addModule("/mic.js");
    stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:false,
      autoGainControl:false,noiseSuppression:false}});
    const node=new AudioWorkletNode(ctx,"capture");
    const blocks=[];
    let n=0;
    capture={ctx,stream,blocks,node,query:new URLSearchParams({id:current.id,speaker,dialect})};
    node.port.onmessage=({data})=>{
      blocks.push(data);n+=data.length;
      if(blocks.length%16===0){
        $("meter").value=Math.max(...data.map(Math.abs));
        $("time").textContent=`Recording · ${(n/ctx.sampleRate).toFixed(1)} s`;
      }
      if(n>=60*ctx.sampleRate) $("record").click();
    };
    ctx.createMediaStreamSource(stream).connect(node).connect(ctx.destination);
    $("record").textContent="■ Stop & save";
  }catch(e){
    stream?.getTracks().forEach(t=>t.stop());await ctx?.close();capture=null;lock(false);
    throw Error("Microphone unavailable. Allow access in the browser. "+e.message);
  }finally{$("record").disabled=false;}
}
async function stop(){
  const {ctx,stream,node,blocks,query}=capture;
  node.port.onmessage=null;node.disconnect();stream.getTracks().forEach(t=>t.stop());
  $("record").disabled=true;$("meter").value=0;$("time").textContent="Analyzing…";
  const blob=wavBlob(blocks,ctx.sampleRate);
  try{
    await ctx.close();
    const id=await (await request("/record?"+query,{method:"POST",body:blob})).json();
    state=await (await request("/state")).json();
    stats();list();historyPanel(id);
    msg(`Take #${id} saved locally. Play it back before approval.`);
  }catch(e){
    const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="unsaved.wav";a.click();
    throw Error("Save failed. A WAV download was requested. "+e.message);
  }finally{
    capture=null;lock(false);$("record").disabled=false;$("record").textContent="● Record";$("time").textContent="60 s max";
  }
}
async function move(delta){
  const index=filtered.indexOf(current);
  const next=filtered[index<0 ? 0 : (index+delta+filtered.length)%filtered.length];
  if(next)await openPrompt(next);
}
async function init(){
  [prompts,state]=await Promise.all(["/catalogue","/state"].map(async path=>(await request(path)).json()));
  $("speaker").value=localStorage.speaker||"Speaker 1";$("dialect").value=localStorage.dialect||"";
  for(const group of new Set([...prompts.map(p=>p.kind),"Custom","All groups"]))$("group").add(new Option(group));
  for(const issue of ["Tone","Length","Consonant","Missing sound","Rhythm","Voice","Transcription"]){
    const label=document.createElement("label"),box=document.createElement("input");
    box.type="checkbox";box.value=issue;label.append(box,issue);$("issues").append(label);
  }
  for(const [g,name] of [...Object.entries(alphabet),["́","High"],["̀","Low"],["̂","Fall"]]){
    const b=document.createElement("button"),span=document.createElement("span");
    span.textContent=g;b.append(span,name);
    b.onclick=()=>{
      const el=$("spelling");el.setRangeText(HARSHE_MARK[g]?g:name,el.selectionStart,el.selectionEnd,"end");
      el.focus();el.oninput();
    };
    $("keys").append(b);
    if(HARSHE_MARK[g]||["ɓ","ɗ","ƙ","ƴ","ʼ","r̃"].includes(name)){
      const key=document.createElement("button");key.textContent=name;
      key.onclick=()=>{
        const el=$("answer");el.setRangeText(HARSHE_MARK[g]?g:name,el.selectionStart,el.selectionEnd,"end");el.focus();
      };
      $("quizKeys").append(key);
    }
  }
  stats();
  const p=prompts.find(p=>p.id===(location.hash.slice(1)||localStorage.lastPrompt))||prompts[0];
  $("group").value=p.kind;await openPrompt(p);
  $("group").onchange=guard(async()=>{
    $("search").value="";$("filter").selectedIndex=0;list();if(filtered.length)await openPrompt(filtered[0]);
  });
  $("search").oninput=$("filter").onchange=list;
  $("prev").onclick=guard(()=>move(-1));$("next").onclick=$("advance").onclick=guard(()=>move(1));
  $("spelling").oninput=()=>{preview();edit();};
  for(const id of ["rating","issues","notes","holdout"])$(id).oninput=edit;
  $("takes").onchange=showTake;
  $("delete").onclick=guard(async()=>{
    if(!selected||!confirm(`Delete take #${selected} from this computer?`))return;
    await save();
    await action({op:"delete",id:current.id,take:selected});
    state=await (await request("/state")).json();
    stats();list();historyPanel();msg("Take deleted.");
  });
  $("approve").onclick=guard(async()=>{await save(selected);msg(`Take #${selected} approved for export.`);});
  $("revoke").onclick=guard(async()=>{await save(null);msg("Approval removed. Recording retained.");});
  $("new").onclick=guard(async()=>{
    const s=prompt("Enter a word or sentence in Boko or Harshe");
    if(!s)return;
    const p=await action({op:"custom",text:await bokoOrHarshe(s)});
    if(!prompts.some(q=>q.id===p.id))prompts.unshift(p);
    $("search").value="";$("filter").selectedIndex=0;$("group").value="Custom";
    await openPrompt(prompts.find(q=>q.id===p.id));
  });
  $("record").onclick=guard(()=>capture?stop():record());
  $("speak").onclick=guard(()=>synth(spelling(),$("model")));
  $("quiz").onclick=guard(async()=>{
    await save();quiet();msg("");$("guide").hidden=$("studio").hidden=true;$("test").hidden=false;
  });
  $("source").onchange=()=>{
    stopAudio($("blind"));$("check").disabled=true;
    $("result").textContent=$("answer").value="";
  };
  $("guide").textContent="Start with the seven starter words. Listen, record three takes, check the spelling and approve your best take. Use the playground voice menu to hear approved readings.";
  $("back").onclick=()=>{quiet();msg("");$("guide").hidden=$("studio").hidden=false;$("test").hidden=true;};
  $("question").onclick=guard(async()=>{
    const native=$("source").selectedIndex;
    const pool=prompts.filter(p=>native?review(p).approved:p.kind==="Starter");
    if(!pool.length)throw Error("Approve a recording first.");
    msg("");$("result").textContent=$("answer").value="";$("check").disabled=true;
    question=pool[Math.floor(Math.random()*pool.length)];
    const r=review(question);
    if(native){stopAudio($("blind"));$("blind").src="/take/"+r.approved;await $("blind").play();}
    else await synth(r.text||question.text,$("blind"));
    $("check").disabled=false;
  });
  $("check").onclick=guard(async()=>{
    const typed=$("answer").value.trim();
    if(!typed)return;
    const answer=await bokoOrHarshe(typed);
    if(!answer)return;
    $("check").disabled=true;
    const {expected}=await action({op:"listen",id:question.id,answer});
    state.attempts++;if(answer===expected)state.correct++;
    $("result").textContent=(answer===expected?"Correct! ":"Compare: ")+latin(expected)+" · Your answer: "+latin(answer);
    stats();
  });
  $("coverageBtn").onclick=guard(openCoverage);
  $("coverageBack").onclick=()=>{
    $("coverage").hidden=true;$("guide").hidden=$("studio").hidden=false;msg("");
  };
  $("covView").onchange=renderSegments;
}

let coverageData=null;
async function openCoverage(){
  await save();
  coverageData=await (await request("/coverage")).json();
  $("guide").hidden=$("studio").hidden=$("test").hidden=true;
  $("coverage").hidden=false;
  renderCoverage();
}
function _bar(ratio){
  const px=Math.round(Math.max(1,Math.min(1,ratio))*120);
  const span=document.createElement("span");
  span.className="fill";span.style.width=px+"px";
  if(ratio<0.25)span.style.background="#b7452a";
  else if(ratio<0.6)span.style.background="#d3832d";
  return span;
}
function _segmentLabel(label){
  // "C:ɓ" -> "ɓ", "V:aː" -> "aː". Keep the prefix for a tooltip.
  const [kind,name]=label.split(":",2);
  return {name,kind};
}
function _row(cells,opts={}){
  const tr=document.createElement("tr");
  if(opts.className)tr.className=opts.className;
  for(const cell of cells){
    const td=document.createElement(opts.header?"th":"td");
    if(typeof cell==="string"||typeof cell==="number")td.textContent=cell;
    else if(cell instanceof Node)td.append(cell);
    else if(Array.isArray(cell))td.append(...cell);
    tr.append(td);
  }
  return tr;
}
function renderCoverage(){
  const c=coverageData;
  const t=c.totals;
  const frag=document.createElement("div");
  for(const [k,v] of Object.entries({
    "Prompts in catalogue":t.prompts,
    "Takes recorded":t.takes,
    "Approved":t.approved,
    "Minutes recorded":(t.seconds/60).toFixed(1),
  })){
    const div=document.createElement("div"),n=document.createElement("strong");
    n.textContent=v;div.append(n," ",k);div.style="padding-right:22px";
    frag.append(div);
  }
  $("covTotals").replaceChildren(frag);

  const dialects=$("covDialects");
  dialects.replaceChildren(_row(["Dialect","Takes","Approved","Minutes"],{header:true}));
  for(const d of c.dialects){
    dialects.append(_row([d.name,d.takes,d.approved,(d.seconds/60).toFixed(1)]));
  }
  if(!c.dialects.length){
    dialects.append(_row(["No recordings yet.","","",""]));
  }

  const speakers=$("covSpeakers");
  speakers.replaceChildren(_row(["Speaker","Takes","Approved","Minutes"],{header:true}));
  for(const s of c.speakers){
    speakers.append(_row([s.name,s.takes,s.approved,(s.seconds/60).toFixed(1)]));
  }
  if(!c.speakers.length){
    speakers.append(_row(["No recordings yet.","","",""]));
  }

  const tones=$("covTones");
  tones.replaceChildren(_row(["Tone","Target in catalogue","Approved","% covered"],{header:true}));
  for(const row of c.tones){
    const pct=row.target?row.approved/row.target:0;
    tones.append(_row([
      {H:"High (́)",L:"Low (̀)",F:"Fall (̂)"}[row.label]||row.label,
      row.target,row.approved,
      [_bar(pct),` ${(pct*100).toFixed(1)}%`]
    ],{className:pct<0.25?"under":pct>0.75?"done":""}));
  }

  renderSegments();
}
function renderSegments(){
  const c=coverageData;
  const seg=$("covSegments");
  const view=$("covView").value;
  const rows=c.segments.map(r=>({
    ...r,
    ratio:r.target?r.approved/r.target:0,
    ...(_segmentLabel(r.label)),
  }));
  let picked;
  if(view==="under")picked=rows.slice().sort((a,b)=>a.ratio-b.ratio||b.target-a.target).slice(0,25);
  else if(view==="over")picked=rows.slice().sort((a,b)=>b.ratio-a.ratio).slice(0,25);
  else picked=rows;
  seg.replaceChildren(_row(["Segment","Kind","Target","Approved","% covered"],{header:true}));
  for(const r of picked){
    const cls=r.ratio<0.25?"under":r.ratio>0.75?"done":"";
    seg.append(_row([
      r.name,r.kind==="C"?"Consonant":"Vowel",r.target,r.approved,
      [_bar(r.ratio),` ${(r.ratio*100).toFixed(1)}%`]
    ],{className:cls}));
  }
}
window.onbeforeunload=e=>{if(capture||dirty){e.preventDefault();e.returnValue="";}};
guard(init)();
