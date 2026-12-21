// Harshe transliteration (Boko -> Harshe PUA), shared by docs/demo.html.
// Mirrors tools/translit.py; tested against it by tests/test_demo_js.py.
const HARSHE_CONS = ["ʔ","b","ɓ","c","d","ɗ","f","g","gw","gy","h","j","k","kw","ky","ƙ","ƙw","ƙy","l","m","n","p","r","ɽ","s","sh","t","ts","w","y","ʔy","z"];
const HARSHE_SHORT = ["a","e","i","o","u"];
const HARSHE_CP_C = {}, HARSHE_CP_S = {}, HARSHE_CP_L = {};
HARSHE_CONS.forEach((c, i) => HARSHE_CP_C[c] = 0xEA00 + i);
HARSHE_SHORT.forEach((v, i) => { HARSHE_CP_S[v] = 0xEA40 + i; HARSHE_CP_L[v] = 0xEA45 + i; });
const HARSHE_TONE = {"H": 0x0301, "L": 0x0300, "F": 0x0302};
const HARSHE_MARK = {"\u0301": "H", "\u0300": "L", "\u0302": "F"};
const HARSHE_BOKO = {
  "sh": "sh", "ts": "ts", "kw": "kw", "gw": "gw", "ƙw": "ƙw", "ky": "ky", "gy": "gy",
  "ƙy": "ƙy", "'y": "ʔy", "ʼy": "ʔy", "ƴ": "ʔy", "b'": "ɓ", "d'": "ɗ", "k'": "ƙ",
  "ɓ": "ɓ", "ɗ": "ɗ", "ƙ": "ƙ", "c": "c", "j": "j", "z": "z", "s": "s", "f": "f",
  "h": "h", "g": "g", "k": "k", "l": "l", "m": "m", "n": "n", "p": "p", "r": "r",
  "r̃": "ɽ", "ɽ": "ɽ", "w": "w", "y": "y", "t": "t", "d": "d", "b": "b",
  "'": "ʔ", "’": "ʔ", "ʼ": "ʔ", "ʔ": "ʔ"
};

function toHarshe(text) {
  text = text.normalize("NFD").toLowerCase();
  let toks = [], i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (HARSHE_MARK[ch]) { toks.push(["T", HARSHE_MARK[ch]]); i++; continue; }
    if (ch === "\u0304" || ch === "\u02D0") { toks.push(["LEN"]); i++; continue; }
    if (HARSHE_SHORT.includes(ch)) { toks.push(["V", ch]); i++; continue; }
    let hit = false;
    for (const ln of [3, 2, 1]) {
      const cand = text.slice(i, i + ln);
      if (HARSHE_BOKO[cand]) { toks.push(["C", HARSHE_BOKO[cand]]); i += ln; hit = true; break; }
    }
    if (!hit) { toks.push(["O", ch]); i++; }
  }
  let out = [], j = 0;
  const isV = t => t && t[0] === "V";
  while (j < toks.length) {
    const t = toks[j], n1 = toks[j + 1], n2 = toks[j + 2];
    if (isV(t)) {
      if (n1 && n1[0] === "V" && n1[1] === t[1]) { out.push(["VL", t[1]]); j += 2; continue; }
      if (n1 && n1[0] === "T" && n2 && n2[0] === "V" && n2[1] === t[1]) { out.push(["VL", t[1], n1[1]]); j += 3; continue; }
      if (n1 && n1[0] === "LEN") { out.push(["VL", t[1]]); j += 2; continue; }
      if (n1 && n1[0] === "T" && n2 && n2[0] === "LEN") { out.push(["VL", t[1], n1[1]]); j += 3; continue; }
    }
    out.push(t); j++;
  }
  let s = "";
  for (const t of out) {
    if (t[0] === "C") s += String.fromCodePoint(HARSHE_CP_C[t[1]]);
    else if (t[0] === "V") s += String.fromCodePoint(HARSHE_CP_S[t[1]]);
    else if (t[0] === "VL") { s += String.fromCodePoint(HARSHE_CP_L[t[1]]); if (t.length > 2) s += String.fromCodePoint(HARSHE_TONE[t[2]]); }
    else if (t[0] === "T") s += String.fromCodePoint(HARSHE_TONE[t[1]]);
    else if (t[0] === "O") s += t[1];
  }
  return s;
}

if (typeof module !== "undefined") module.exports = {toHarshe};
