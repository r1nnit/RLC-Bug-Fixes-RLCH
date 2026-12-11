"""RLC Bug Fixes (r1nnit) - the fixes that live inside RL Career Hub's app.asar.

Each fix adds code between /*RLCBF>*/ and /*<RLCBF*/ markers and never changes or removes a
character of the game's own code, so taking the markers out gives back the original file exactly.

A fix is only applied when the code it fixes is found exactly as it is in 0.2.0-beta.38. If the
devs change or fix that code, the fix stands down by itself.

How the asar is changed: the patched files are added at the end of the archive and the header
points to them. The game's original bytes stay where they were, so the uninstaller can put the
original archive back byte for byte from the saved header (see install.py).
"""
import hashlib
import json
import re
import struct

BEGIN = "/*RLCBF>*/"
END = "/*<RLCBF*/"
MARK_RE = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
BLOCK = 4 * 1024 * 1024


# ---------------------------------------------------------------- asar
def read_header(path):
    with open(path, "rb") as f:
        head = f.read(16)
        _four, hsize = struct.unpack("<II", head[:8])
        f.seek(8)
        hbytes = f.read(hsize)
    ln = struct.unpack("<I", hbytes[4:8])[0]
    header = json.loads(hbytes[8:8 + ln].decode("utf-8"))
    return header, hbytes, 8 + hsize


def build_header_bytes(header):
    j = json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    pad = (4 - len(j) % 4) % 4
    payload = struct.pack("<I", len(j)) + j + b"\0" * pad
    return struct.pack("<I", len(payload)) + payload


def entry(header, rel):
    node = header
    for part in rel.split("/"):
        node = node.get("files", {}).get(part)
        if node is None:
            return None
    return node


def read_file(path, header, base, rel):
    e = entry(header, rel)
    if not e or "offset" not in e:
        return None
    with open(path, "rb") as f:
        f.seek(base + int(e["offset"]))
        return f.read(int(e["size"]))


def integrity(data):
    blocks = [hashlib.sha256(data[i:i + BLOCK]).hexdigest() for i in range(0, max(len(data), 1), BLOCK)]
    return {"algorithm": "SHA256", "hash": hashlib.sha256(data).hexdigest(), "blockSize": BLOCK, "blocks": blocks}


def write_patched(src, dst, changes):
    """Copy the asar src to dst with the files in `changes` ({rel: bytes}) replaced.
    The new contents are appended after the original data; returns the original data length."""
    header, hbytes, base = read_header(src)
    with open(src, "rb") as f:
        f.seek(0, 2)
        total = f.tell()
    data_len = total - base
    end = data_len
    for rel, content in changes.items():
        e = entry(header, rel)
        e["offset"] = str(end)
        e["size"] = len(content)
        e["integrity"] = integrity(content)
        end += len(content)
    new_h = build_header_bytes(header)
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        fo.write(struct.pack("<II", 4, len(new_h)))
        fo.write(new_h)
        fi.seek(base)
        while True:
            chunk = fi.read(8 * 1024 * 1024)
            if not chunk:
                break
            fo.write(chunk)
        for content in changes.values():
            fo.write(content)
    return data_len


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_marks(text):
    return MARK_RE.sub("", text)


# ---------------------------------------------------------------- fix: next season
SEASON_FILE = "engine/league.js"
SEASON_HELPER = BEGIN + "\n" + (
    "function __rlcbfSeason(s){try{if(!s||!Array.isArray(s.players))return;let n=0;"
    "for(let i=s.players.length-1;i>=0;i--){if(!s.players[i]){s.players.splice(i,1);n++;}}"
    "const t=emptyStats();for(const p of s.players){if(p.retired)continue;"
    "for(const f of['season','career']){if(!p[f]||typeof p[f]!=='object'){p[f]=emptyStats();n++;}"
    "else for(const k of Object.keys(t))if(typeof p[f][k]!=='number')p[f][k]=0;}}"
    "if(n)console.log('[rlc bug fixes] next season: repaired '+n+' player stat block(s) so the season can start');"
    "}catch(e){console.log('[rlc bug fixes] next season fix: '+(e&&e.message));}}" + "\n" + END)


def patch_season(text):
    """Before startNextSeason runs, give any player with no season or career stats an empty set.
    The game's MVP loop reads player.season.mvps and crashes on a player without stats."""
    if BEGIN in text:
        return None, "already patched"
    m = list(re.finditer(r"function startNextSeason\((_0x[0-9a-f]+),_0x[0-9a-f]+\)\{", text))
    if len(m) != 1:
        return None, "startNextSeason not found (the game code changed)"
    tail = text[m[0].end():m[0].end() + 3000]
    if "['season']['mvps']>" not in tail or "function emptyStats(" not in text:
        return None, "the season code is different from beta 38 (maybe the devs fixed it)"
    arg = m[0].group(1)
    at = m[0].end()
    call = BEGIN + "__rlcbfSeason(" + arg + ");" + END
    out = text[:at] + call + text[at:] + SEASON_HELPER
    return out, "applied"


# ---------------------------------------------------------------- fix: Epic sign-in hand-off
EPIC_FILE = "setup/game-launch.js"
EPIC_HELPER = BEGIN + r"""
function __rlcbfEpicAsk(){try{globalThis.__rlcbfEpic={asked:Date.now(),last:Date.now(),answered:0};console.log('[rlc bug fixes] Epic: asked Epic to start Rocket League');}catch(e){}}
function __rlcbfEpicAnswered(){try{const g=globalThis.__rlcbfEpic;if(!g)return;g.answered=g.last=Date.now();console.log('[rlc bug fixes] Epic: Epic answered after '+((g.answered-g.asked)/1000).toFixed(1)+' s');}catch(e){}}
async function __rlcbfEpicKill(){try{
 if(process.platform!=='win32')return;
 const g=globalThis.__rlcbfEpic||(globalThis.__rlcbfEpic={asked:Date.now(),last:Date.now(),answered:Date.now()});
 const t0=Date.now();g.closing=t0;g.last=t0;
 console.log('[rlc bug fixes] Epic: hub has the sign-in (from '+(g.via||'Launch.log')+') '+((t0-g.asked)/1000).toFixed(1)+' s after asking Epic; closing Epic\'s copy');
 const cp=require('child_process');
 const run=(cmd,args,ms)=>new Promise(r=>{const a=Date.now();cp.execFile(cmd,args,{windowsHide:true,timeout:ms,encoding:'utf8'},(e,o,er)=>r({code:e?(e.killed?'timed out':(e.code!==undefined?e.code:e.message)):0,out:String((o||'')+' '+(er||'')).replace(/\s+/g,' ').trim().slice(0,200),s:((Date.now()-a)/1000).toFixed(1)}));});
 const alive=async()=>{const r=await run('tasklist',['/FI','IMAGENAME eq RocketLeague.exe','/NH'],15000);if(r.code!==0)return null;return /RocketLeague\.exe/i.test(r.out);};
 const say=v=>v===null?'unknown (the Windows process check did not answer)':(v?'STILL OPEN':'closed');
 let r=await run('taskkill',['/F','/IM','RocketLeague.exe'],15000);
 console.log('[rlc bug fixes] Epic: taskkill result '+r.code+' in '+r.s+' s: '+r.out);
 await new Promise(z=>setTimeout(z,1500));
 const a1=await alive();
 if(a1!==false){
  r=await run('powershell.exe',['-NoProfile','-NonInteractive','-Command','Stop-Process -Name RocketLeague -Force -ErrorAction Stop'],20000);
  console.log('[rlc bug fixes] Epic: game '+(a1===null?'may still be open':'still open')+', Stop-Process result '+r.code+' in '+r.s+' s: '+r.out);
  await new Promise(z=>setTimeout(z,1500));
  console.log('[rlc bug fixes] Epic: after both tries Epic\'s copy is '+say(await alive()));
 } else console.log('[rlc bug fixes] Epic: Epic\'s copy is closed');
 g.last=Date.now();
}catch(e){console.log('[rlc bug fixes] Epic: closing Epic\'s copy: '+(e&&e.message));}}
function __rlcbfEpicClosed(){try{const g=globalThis.__rlcbfEpic;if(!g)return;const n=Date.now();console.log('[rlc bug fixes] Epic: starting the hub\'s own copy'+(g.closing?' '+((n-g.closing)/1000).toFixed(1)+' s after closing began':''));g.last=n;g.closing=0;}catch(e){}}
function __rlcbfEpicAuth(p){try{
 if(globalThis.__rlcbfEpic)globalThis.__rlcbfEpic.last=Date.now();
 if(process.platform!=='win32'||String(require('path').basename(String(p||''))).toLowerCase()!=='launch.log')return null;
 const st=__rlcbfEpicAuth.st||(__rlcbfEpicAuth.st={});const now=Date.now();
 if(!st.start||now-st.last>20000){
  if(st.proc){try{st.proc.kill();}catch(e){}}
  st.start=now;st.found=null;st.proc=null;
  console.log('[rlc bug fixes] Epic sign-in: watching for the game Epic starts');
  const ps="$t=(Get-Date).AddSeconds(-10);$end=(Get-Date).AddSeconds(150);$seen=0;"+
   "while((Get-Date) -lt $end){"+
   "$all=@(Get-CimInstance Win32_Process -Filter \"Name='RocketLeague.exe'\" -ErrorAction SilentlyContinue);"+
   "if($all.Count -gt 0 -and $seen -eq 0){$seen=1;[Console]::Error.WriteLine('seen '+$all.Count+' cmd='+[bool]($all[0].CommandLine))};"+
   "$p=$all|Where-Object{$_.CreationDate -ge $t -and $_.CommandLine -match '-AUTH_PASSWORD=' -and $_.CommandLine -notmatch '(^|\\s)-rlbot(\\s|$)'}|Select-Object -First 1;"+
   "if($p -and $p.ExecutablePath){[Console]::Out.WriteLine($p.ExecutablePath+\"`t\"+$p.CommandLine);exit};"+
   "Start-Sleep -Milliseconds 150}";
  let out='',err='';
  const c=require('child_process').spawn('powershell.exe',['-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-EncodedCommand',Buffer.from(ps,'utf16le').toString('base64')],{windowsHide:true,stdio:['ignore','pipe','pipe']});
  st.proc=c;const mine=st.start;
  c.stdout.on('data',d=>{out+=d;});c.stderr.on('data',d=>{err+=d;});
  c.on('error',e=>{console.log('[rlc bug fixes] Epic sign-in: could not start PowerShell: '+(e&&e.message));});
  c.on('close',code=>{if(st.start!==mine)return;st.proc=null;const line=out.split(/\r?\n/).find(l=>l.includes('\t'));
   if(!line){console.log('[rlc bug fixes] Epic sign-in: did not get the sign-in from the game (code '+code+') '+String(err).replace(/\s+/g,' ').slice(0,300));return;}
   const i=line.indexOf('\t');const exe=line.slice(0,i).trim();let cmd=line.slice(i+1).trim();
   if(cmd.startsWith('"')){const q=cmd.indexOf('"',1);cmd=q>0?cmd.slice(q+1):'';}
   else if(cmd.toLowerCase().startsWith(exe.toLowerCase()))cmd=cmd.slice(exe.length);
   else cmd=cmd.replace(/^\S+/,'');
   cmd=cmd.trim();if(exe&&/-AUTH_PASSWORD=/.test(cmd)){st.found={exe:exe,auth:cmd};
    console.log('[rlc bug fixes] Epic sign-in: read the game\'s sign-in from its process after '+((Date.now()-mine)/1000).toFixed(1)+' s');}});
 }
 st.last=now;
 if(st.found){const f=st.found;st.found=null;st.start=0;if(globalThis.__rlcbfEpic)globalThis.__rlcbfEpic.via='its process';return f;}
}catch(e){console.log('[rlc bug fixes] Epic sign-in: '+(e&&e.message));}return null;}
""" + END


def patch_epic(text):
    """The hub hands Epic's one-time sign-in code from Epic's own copy of the game to the copy it
    starts for RLBot. It reads the code from Launch.log, which the game writes late on some PCs, so
    Epic's copy has already used the code when the hub's copy starts (EOS_Auth_ExchangeCodeNotFound:
    stuck on 'Press any button', drills never load). This reads the code from the game's process
    command line as soon as it starts, so the hub can close Epic's copy before it signs in. It runs
    in the hub's wait loop itself, so it also works when the hub could not clear the old Launch.log."""
    if BEGIN in text:
        return None, "already patched"
    m = list(re.finditer(r"(_0x[0-9a-f]+)=(_0x[0-9a-f]+)&&readPathAndAuth\((_0x[0-9a-f]+)\);", text))
    if len(m) != 1 or "launchEpicToMenu" not in text or "epicapp=Sugar" not in text:
        return None, "the Epic launch code is different from beta 38"
    x, _ok, p = m[0].group(1), m[0].group(2), m[0].group(3)
    at = m[0].start()
    u = list(re.finditer(r"await _0x[0-9a-f]+\(EPIC_LAUNCH_URI\);", text))
    if len(u) != 1 or u[0].end() > at:
        return None, "the Epic launch code is different from beta 38"
    call = BEGIN + "if(!" + x + ")" + x + "=__rlcbfEpicAuth(" + p + ");if(!" + x + ")" + END
    k = list(re.finditer(r"await _0x[0-9a-f]+\(\);for\(let _0x[0-9a-f]+=0x0;;", text))
    b = list(re.finditer(r"await beforeOwnCopy\(\);", text))
    if len(k) != 1 or len(b) != 1 or not (at < k[0].start() < b[0].start()):
        return None, "the Epic launch code is different from beta 38"
    us, ue, ks, bs = u[0].start(), u[0].end(), k[0].start(), b[0].start()
    out = (text[:us] + BEGIN + "__rlcbfEpicAsk();" + END + text[us:ue] + BEGIN + "__rlcbfEpicAnswered();" + END
           + text[ue:at] + call + text[at:ks] + BEGIN + "await __rlcbfEpicKill();" + END
           + text[ks:bs] + BEGIN + "__rlcbfEpicClosed();" + END + text[bs:] + EPIC_HELPER)
    return out, "applied"


DRILL_FILE = "drills.js"

DRILL_HELPER = BEGIN + r"""
function __rlcbfDrillWait(){try{
 const g=globalThis.__rlcbfEpic;if(!g||!g.asked)return false;const now=Date.now();
 if(now-g.asked>360000)return false;
 if(g.closing&&now-g.closing<120000){}
 else if(g.answered&&now-g.last>60000)return false;
 if(g.logged!==g.asked){g.logged=g.asked;console.log('[rlc bug fixes] drill: Epic is still starting Rocket League, giving it more time');}
 return true;
}catch(e){return false;}}
function __rlcbfDrillStep(s){try{if(!s)return;if(!s.__rlcbfT0)s.__rlcbfT0=s.startedAt||Date.now();const k=s.phase+'/'+s.step;if(s.__rlcbfK===k)return;s.__rlcbfK=k;
 console.log('[rlc bug fixes] drill: '+k+' at '+((Date.now()-s.__rlcbfT0)/1000).toFixed(1)+' s');}catch(e){}}
""" + END


def patch_drill(text):
    """The drill gives up 3 minutes after you press start, even while the hub is still waiting for
    Epic to start the game. On some PCs Epic takes about 3 minutes, so the drill gave up just before
    the game appeared. This lets the drill wait while Epic is starting the game (up to 6 minutes)."""
    if BEGIN in text:
        return None, "already patched"
    m = list(re.finditer(r"Date\['now'\]\(\)-_0x[0-9a-f]+\['startedAt'\]>LOAD_TIMEOUT_MS(?=\)\{)", text))
    if len(m) != 1 or "Training\\x20did\\x20not\\x20finish\\x20l" not in text[m[0].end():m[0].end() + 200]:
        return None, "the drill code is different from beta 38"
    st = list(re.finditer(r"(_0x[0-9a-f]+)\['msg'\]=_0x[0-9a-f]+,\1\['step'\]=_0x[0-9a-f]+;", text))
    if len(st) != 1:
        return None, "the drill code is different from beta 38"
    e, se = m[0].end(), st[0].end()
    step = BEGIN + "__rlcbfDrillStep(" + st[0].group(1) + ");" + END
    if se < e:
        out = text[:se] + step + text[se:e] + BEGIN + "&&!__rlcbfDrillWait()" + END + text[e:]
    else:
        out = text[:e] + BEGIN + "&&!__rlcbfDrillWait()" + END + text[e:se] + step + text[se:]
    return out + DRILL_HELPER, "applied"


FIXES = [
    ("season", "Next season crash (Cannot read properties of undefined (reading 'mvps'))", SEASON_FILE, patch_season),
    ("epic", "Epic: hub's game not signed in (stuck on 'Press any button', drills never load)", EPIC_FILE, patch_epic),
    ("drillwait", "Epic: drill gives up while Epic is still starting the game", DRILL_FILE, patch_drill),
]
