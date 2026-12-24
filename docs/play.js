const $ = id => document.getElementById(id);
const text = $("text"), audio = document.querySelector("audio");
const glyph = {}, latin = {};
for (const [name, cp] of Object.entries({...HARSHE_CP_C, ...HARSHE_CP_S,
    ...HARSHE_SHORT.reduce((m,v)=>({...m,[v+v]:HARSHE_CP_L[v]}),{})})) {
  glyph[name] = String.fromCodePoint(cp);
  latin[glyph[name]] = ({"ɽ":"r̃","ʔy":"ƴ","ʔ":"ʼ"})[name] || name;
}
const mark = /[\u0300-\u0302]/;
const vowel = /[\uea40-\uea49]/;
let url, revision = 0;
const speakers=[];
fetch("/state").then(r=>r.json()).then(state=>{
  for (const t of state.takes){
    const r=state.reviews[t.prompt];
    if(r?.approved!==t.id||r.holdout||speakers.some(s=>s.speaker===t.speaker&&s.dialect===t.dialect))continue;
    speakers.push({speaker:t.speaker,dialect:t.dialect});
    $("voice").add(new Option(`${t.speaker} · ${t.dialect}`));
  }
});
$("study").onclick=async()=>{
  const response=await fetch("/action",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({op:"custom",text:text.value})});
  if(!response.ok){$("status").textContent=await response.text();return;}
  location.href="/lab#"+(await response.json()).id;
};
$("voice").onchange=update;
function update(){
  $("speed").disabled=$("voice").selectedIndex>0;
  revision++;
  audio.pause();
  audio.removeAttribute("src");
  audio.load();
  if(url) URL.revokeObjectURL(url);
  url = null;
  $("save").hidden = true;
  $("play").textContent = "▶ Play";
  let reading = "", missing = 0;
  for(let i=0; i<text.value.length; i++){
    const c = text.value[i], name = latin[c] || c;
    if(!vowel.test(c)){ reading += name; continue; }
    const tone = mark.test(text.value[i+1]) ? text.value[++i] : "";
    if(!tone && !(/[iu]/.test(name) && name.length===1 &&
        /\uea40[\u0300-\u0302]?$/.test(text.value.slice(0,i)))) missing++;
    reading += name[0]+tone+name.slice(1);
  }
  $("reading").textContent = reading.normalize("NFC");
  $("status").textContent = missing ? `${missing} unmarked · Voice will estimate pitch` :
    (reading ? "Single vowels are short. Double vowels are long." : "Tap a letter or paste Boko to begin.");
  if($("speed").disabled)$("status").textContent="Your voice · Exact approved phrases or joined words, at recorded speed.";
}
function insert(s){
  let a=text.selectionStart, b=text.selectionEnd;
  if(mark.test(s) && s.length===1){
    if(a && mark.test(text.value[a-1])) a--;
    if(!a || !vowel.test(text.value[a-1])){
      $("status").textContent="Place the cursor after a vowel first."; return;
    }
    if(mark.test(text.value[a])) b=Math.max(b,a+1);
  }
  if(text.value.length-b+a+s.length>240){
    $("status").textContent="Limit: 240 characters including tones."; return;
  }
  text.setRangeText(s,a,b,"end");
  update();
  text.focus();
}
function erase(){
  if(text.selectionStart===text.selectionEnd && text.selectionStart)
    text.selectionStart--;
  insert("");
}
function button(group,label,fn){
  const b=document.createElement("button");
  b.textContent=label;
  b.onclick=fn;
  $(group).append(b);
  return b;
}
for(const [label,s] of Object.entries({"Hello":"sànnú","Father":"bàabá","Aunt":"báabà",
  "Indigo":"báabáa","Compare":"bàabá, báabà, báabáa.","Truth":"gáskíyáa","Person":"mùtûm"})){
  button("examples",label,()=>{text.value=toHarshe(s);update();});
}
for(const [tone,label] of Object.entries({H:"High /",L:"Low —",F:"Falling \\"})){
  button("tones",label,()=>insert(String.fromCodePoint(HARSHE_TONE[tone]))).className="accent";
}
for(const s of [" ",",",".","?","!"]) button("edit",s===" "?"Space":s,()=>insert(s));
button("edit","⌫ Delete",erase);
let keys;
fetch("/keys.json").then(r=>r.json()).then(layout=>{
  keys=layout.layers;
  for(const [name,c] of Object.entries(glyph)){
    const key=button(vowel.test(c)?"vowels":"cons",latin[c],()=>insert(c));
    const g=document.createElement("span");
    g.textContent=c; g.setAttribute("aria-hidden","true");
    key.prepend(g);
    key.title=layout.mapping[name];
  }
});
text.onkeydown=e=>{
  if(e.ctrlKey||e.metaKey){
    if(e.key==="Enter"){e.preventDefault();$("play").click();}
    return;
  }
  if(e.key==="Backspace"){ e.preventDefault();erase();return; }
  if(!e.code || e.isComposing) return;
  const k=({Slash:"/",Minus:"-",Backslash:"\\"})[e.code] || e.code.replace(/^Key/,"").toLowerCase();
  const name=keys?.[e.altKey?"alt":e.shiftKey?"shift":"base"][k];
  if(name && Object.hasOwn(keys[e.altKey?"alt":e.shiftKey?"shift":"base"],k)){
    e.preventDefault();
    insert(glyph[name] || String.fromCodePoint(HARSHE_TONE[name.slice(-1)]));
  }
};
text.onpaste=e=>{e.preventDefault();insert(toHarshe(e.clipboardData.getData("text/plain")));};
text.oninput=()=>{
  const pos=text.selectionStart, before=toHarshe(text.value.slice(0,pos));
  text.value=before+toHarshe(text.value.slice(pos));
  text.setSelectionRange(before.length,before.length);
  update();
};
$("clear").onclick=()=>{text.value="";insert("");};

// Boko -> Harshe with the server-side lexicon (tools/boko2harshe.py).
let bokoData=null;
function _cell(value){
  const td=document.createElement("td");
  td.textContent=value;
  return td;
}
function _recombine(){
  return bokoData.tokens.map(t=>t.harshe).join("");
}
function renderBoko(){
  $("bokoHarshe").textContent=_recombine();
  const words=bokoData.tokens.filter(t=>t.tag!=="passthrough").length;
  $("bokoConfidence").textContent=`Average confidence ${bokoData.confidence.toFixed(2)} · ${words} word${words===1?"":"s"}`;
  const body=$("bokoTokens");
  body.replaceChildren();
  bokoData.tokens.forEach((t,index)=>{
    if(t.tag==="passthrough")return;
    const tr=document.createElement("tr");
    tr.className=t.tag==="fallback"?"fallback":t.alternates.length?"ambiguous":"";
    const harshe=document.createElement("td");
    const glyph=document.createElement("span");
    glyph.className="glyph";glyph.lang="ha";glyph.textContent=t.harshe;
    harshe.append(glyph," ",t.latin);
    const meaning=document.createElement("td");
    meaning.textContent=t.gloss||"—";
    for(const alt of t.alternates){
      const b=document.createElement("button");
      b.type="button";b.className="alt";
      b.textContent=`Use ${alt.latin}${alt.gloss?" ("+alt.gloss+")":""}`;
      b.onclick=()=>{
        const previous={harshe:t.harshe,latin:t.latin,gloss:t.gloss};
        const others=t.alternates.filter(a=>a.harshe!==alt.harshe);
        bokoData.tokens[index]={...t,harshe:alt.harshe,latin:alt.latin,gloss:alt.gloss,
          alternates:[previous,...others]};
        renderBoko();
      };
      meaning.append(document.createElement("br"),b);
    }
    tr.append(_cell(t.source),harshe,_cell(t.confidence.toFixed(2)),_cell(t.tag),meaning);
    body.append(tr);
  });
  $("bokoResult").hidden=false;
}
async function transcribeBoko(){
  const input=$("boko").value.trim();
  if(!input){
    $("bokoStatus").textContent="Type some Boko first.";
    $("bokoResult").hidden=true;bokoData=null;
    return;
  }
  $("bokoStatus").textContent="Transcribing…";
  try{
    const response=await fetch("/boko2harshe",{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify({text:input})});
    if(!response.ok)throw Error(await response.text());
    bokoData=await response.json();
    $("bokoStatus").textContent="";
    renderBoko();
  }catch(e){$("bokoStatus").textContent=e.message;}
}
$("transcribe").onclick=transcribeBoko;
$("bokoClear").onclick=()=>{
  $("boko").value="";$("bokoStatus").textContent="";
  bokoData=null;$("bokoResult").hidden=true;$("boko").focus();
};
$("useBoko").onclick=()=>{
  if(!bokoData)return;
  text.value=_recombine();
  update();
  $("bokoStatus").textContent="Copied to the Harshe editor.";
  text.focus();text.scrollIntoView({block:"center"});
};
$("boko").onkeydown=e=>{
  if((e.ctrlKey||e.metaKey)&&e.key==="Enter"){e.preventDefault();transcribeBoko();}
};
$("copy").onclick=async()=>{
  try{await navigator.clipboard.writeText(text.value);$("status").textContent="Copied Harshe text.";}
  catch{text.select();$("status").textContent="Use Copy to copy the selected text.";}
};
$("speed").onchange=update;
audio.onpause=()=>{$("play").textContent="▶ Play";};
audio.onplaying=()=>{$("play").textContent="Pause";};
$("play").onclick=async()=>{
  if(!audio.paused){audio.pause();return;}
  const current=revision;
  try{
    if(!url){
      $("play").disabled=true;
      $("play").textContent="Preparing…";
      const speaker=speakers[$("voice").selectedIndex-1];
      const response=await fetch(speaker?"/recorded":"/speak",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({text:text.value,speed:$("speed").value,...speaker})});
      if(!response.ok) throw Error(await response.text());
      const blob=await response.blob();
      if(current!==revision)return;
      url=URL.createObjectURL(blob);
      audio.src=$("save").href=url;
      $("save").hidden=false;
    }
    await audio.play();
  }catch(e){if(current===revision)$("status").textContent=e.message;}
  finally{
    $("play").disabled=false;
    if(audio.paused)$("play").textContent="▶ Play";
  }
};
text.value=toHarshe("sànnú, háusá.");
update();
