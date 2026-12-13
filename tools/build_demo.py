"""Build demo/index.html from the root index.html (re-run after any change to the main app).
Usage: python3 tools/build_demo.py   (paths are relative to this file: tools/ sits in the repo root)"""
import re, pathlib
ROOT=pathlib.Path(__file__).resolve().parent.parent
s=(ROOT/"index.html").read_text()
BASE="https://rumblintum.github.io/workout-form-guide/demo/"
def rep(a,b,cnt=1):
    global s
    n=s.count(a); assert n==cnt, (a[:70], n); s=s.replace(a,b)

# 1) storage isolation: every key literal gets the demo prefix + a hard guard in the store
n=s.count('"wfg:'); assert n>=10, n
s=s.replace('"wfg:','"wfg-demo-')
assert '"wfg:' not in s and "'wfg:" not in s
# 1a) generic profiles only: the public demo never shows the app's default profile names
m=re.findall(r'^const DEFAULT_PROFILES=\[.*\];$', s, re.M)
assert len(m)==1 and s.count("DEFAULT_PROFILES=")==1, "DEFAULT_PROFILES must be one single-line constant"
APP_NAMES=re.findall(r'name:"([^"\\]*)"', m[0]); assert len(APP_NAMES)>=1, m[0]
DEMO_PROFILES='const DEFAULT_PROFILES=[{id:"main",name:"You"},{id:"p1",name:"Partner"},{id:"p2",name:"Kid"}];'
s=s.replace(m[0],DEMO_PROFILES)
rep('''const store = {
  get(k){ try{''','''const DEMO_PREFIX="wfg-demo-";
const okKey=k=>typeof k==="string"&&k.indexOf(DEMO_PREFIX)===0;   // the demo never touches the real app's keys
const store = {
  get(k){ if(!okKey(k)) return null; try{''')
rep('''  set(k,v){ try{''','''  set(k,v){ if(!okKey(k)) return false; try{''')
rep('''  del(k){ try{''','''  del(k){ if(!okKey(k)) return; try{''')

# 1b) cross-device sync is NEVER available in the demo, whatever the main app's config says:
#     replace the whole config block so no code path can load supabase-js or construct a client.
a=s.index('const SUPABASE_URL = "'); b=s.index('/* ============ end SYNC CONFIG ============ */')
assert 0<a<b and s.count('const SYNC_ENABLED')==1
s=s[:a]+'''const SUPABASE_URL = "";
const SUPABASE_ANON_KEY = "";
const SUPABASE_JS = "";
const SUPABASE_JS_SRI = "";
const SYNC_URL = "", SYNC_KEY = "";
const SYNC_ENABLED = false;   /* demo build: sync forced off by build_demo.py (no network, no sync library) */
'''+s[b:]
assert s.count("const SYNC_ENABLED = false;")==1 and "supabase-js" not in s and "supabase.co" not in s and "vendor/" not in s
rep('''function syncLoad(){
  if(!SYNC_ENABLED) return Promise.reject(new Error("sync off"));''','''function syncLoad(){
  return Promise.reject(new Error("sync off"));   /* demo build */''')

# 2) day chooser instead of rotation lock; no 2-week ramp in the demo
rep('''function nextDay(){ const last=lastDone();''','''function nextDay(){ const pk0=store.get(pk("wfg-demo-pick")); if(has(PLANS.home,pk0)) return pk0; const last=lastDone();''')
rep('''function rampActive(){ const f=store.get(pk("wfg-demo-firstStart")); return !f || dayDiff(f,today()) < RAMP_DAYS; }''',
    '''function rampActive(){ return false; } /* demo: always full sets */''')
rep('''  store.del(pkFor(pid,"wfg-demo-current")); pickMode=null;
  go("#/done");''','''  store.del(pkFor(pid,"wfg-demo-current")); store.del(pkFor(pid,"wfg-demo-pick")); pickMode=null;
  go("#/done");''')
# 2b) demo home: two short lines + chooser + Start (plus the required not-medical-advice footer)
a=s.index("function viewHome(){"); b=s.index("function exBody(")
s=s[:a]+'''function viewHome(){
  const s=current(); const day=s?s.day:nextDay();
  app.innerHTML='<div class="home">'+
    '<h1 class="demo-h">3-days a Week Strength Training Tracker</h1>'+
    '<p class="demo-tag">Select Home for dumbbell only workout or Gym for full gym equipment workout</p>'+
    '<p class="demo-sub">Pick a day, tap Start, and check off each set.</p>'+
    (s?'':'<div class="chooser" role="group" aria-label="Choose a day">'+["A","B","C"].map(d=>'<button data-day="'+d+'" aria-pressed="'+(d===day)+'"'+(d===day?' class="on"':'')+'>Day '+dayLabel(d)+'</button>').join("")+'</div>')+
    profileRow()+modePill(s)+startBtn(s)+
    (s?'<button class="linkbtn small" id="restartBtn">Start this workout over</button>':'')+
    '<div class="links"><a href="#/history" id="historyLink">History</a> · <a href="#/progress" id="progressLink">Progress</a>'+FOOT+'</div></div>';
  wireModeStart(s); wireProfileRow();
  app.querySelectorAll("[data-day]").forEach(b=>b.onclick=()=>{ store.set(pk("wfg-demo-pick"),b.dataset.day); render(); });
  if(s) $("restartBtn").onclick=()=>{ if(confirm("Clear the checked sets and start this workout over?")){ cancelRest(false); store.del(s.key); store.del(pk("wfg-demo-current")); pickMode=null; render(); } };
}

'''+s[b:]
s=s.replace(".home .brand{",".demo-h{font-size:clamp(24px,6vw,34px);line-height:1.2;margin:0 0 8px;max-width:560px}\n.demo-tag{margin:0 0 12px;max-width:560px;color:var(--muted);font-size:16px;line-height:1.35}\n.demo-sub{margin:0 0 22px;color:var(--muted);font-size:18px}\n.home .brand{",1)

# 3) banner + reset (clears only demo keys)
rep('''<body>
<div id="app"></div>''','''<body>
<div class="demo-banner" id="demoBanner"><span>Demo · 3-day dumbbell strength plan with form guides</span><button id="resetDemo" class="demo-reset">Reset demo</button></div>
<div id="app"></div>''')
rep('''window.addEventListener("hashchange",()=>{ render(); window.scrollTo(0,0); });''','''window.addEventListener("hashchange",()=>{ render(); window.scrollTo(0,0); });
$("resetDemo").onclick=()=>{ hideRest(); stopHold();
  try{ const ks=[]; for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i); if(okKey(k)) ks.push(k); } ks.forEach(k=>localStorage.removeItem(k)); }catch(e){}
  if(location.hash&&location.hash!=="#/") location.hash="#/"; else render(); window.scrollTo(0,0); };''')
rep('''.home{min-height:calc(100vh - 40px);''','''.demo-banner{display:flex;align-items:center;justify-content:center;gap:10px;flex-wrap:wrap;background:#0f172a;color:#e2e8f0;font-size:13px;line-height:1.3;padding:calc(6px + env(safe-area-inset-top)) 12px 6px;text-align:center}
.demo-reset{background:none;border:0;color:#93c5fd;text-decoration:underline;font-size:13px;padding:4px 2px}
.chooser{display:flex;gap:8px;margin:0 0 14px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:5px}
.chooser button{min-width:84px;height:46px;border:0;border-radius:10px;background:none;font-weight:700;font-size:16px}
.chooser button.on{background:var(--accent);color:#fff}
.home{min-height:calc(100vh - 70px);''')
rep('''.home .brand{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin-bottom:28px}''',
    '''.home .brand{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin-bottom:18px}''')
# sticky workout top bar stays at the very top once the banner scrolls away (unchanged)

# 4) title / link-preview tags
rep('''<meta name="apple-mobile-web-app-title" content="Workout">''','''<meta name="apple-mobile-web-app-title" content="Workout Demo">''')
rep('''<title>Workout Form Guide</title>''',f'''<title>Workout Form Guide — Demo</title>
<meta name="description" content="A simple 3-day dumbbell strength plan with animated form guides, set tracking and a rest timer.">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Workout Form Guide">
<meta property="og:title" content="Workout Form Guide — Demo">
<meta property="og:description" content="A simple 3-day dumbbell strength plan with animated form guides, set tracking and a rest timer.">
<meta property="og:url" content="{BASE}">
<meta property="og:image" content="{BASE}og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Workout Form Guide demo: stick-figure exercise animations">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Workout Form Guide — Demo">
<meta name="twitter:description" content="A simple 3-day dumbbell strength plan with animated form guides, set tracking and a rest timer.">
<meta name="twitter:image" content="{BASE}og-image.png">''')
# the demo shows only the generic profiles; none of the app's default names survive (as a string literal, or as a
# word for names of 2+ characters; a 1-letter name is only checked as a literal)
dp=re.findall(r'^const DEFAULT_PROFILES=\[.*\];$', s, re.M)
assert dp==[DEMO_PROFILES], dp
for nm in APP_NAMES:
    if nm in ("You","Partner","Kid"): continue
    assert '"'+nm+'"' not in s and "'"+nm+"'" not in s, ("app profile name in the demo", nm)
    if len(nm)>=2: assert not re.search(r"(?<![\w-])"+re.escape(nm)+r"(?![\w-])", s), ("app profile name in the demo", nm)
assert "sb_publishable" not in s and "supabase.co" not in s and '"wfg:' not in s
(ROOT/"demo").mkdir(exist_ok=True)
(ROOT/"demo"/"index.html").write_text(s)
print("demo built", len(s), "bytes; remaining 'wfg:' literals:", s.count('wfg:'))
