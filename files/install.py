"""RLC Bug Fixes (r1nnit) - installer / uninstaller. Run by the .bat files with the game's own Python.

    python install.py [--uninstall] [folder ...]

Finds RL Career Hub - the normal install and the RLC Hub Addon Manager copy, plus any folder given
(an RL Career Hub folder, its resources folder or its python folder) - and in each one:

  * adds rlc_bug_fixes.pth and rlc_bug_fixes_hook.py to its Python's Lib\\site-packages
    (match text fix; no game file changed)
  * patches resources\\app.asar for the next season fix and the Epic sign-in fix, after saving
    what it needs to put the original back exactly

Everything it did is listed in %APPDATA%\\RLC Bug Fixes\\manifest.json. The uninstaller reads that
list, removes the added files and puts back the original app.asar - only if the game has not
replaced it since (a hub update), in which case there is nothing to undo there.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asar_fixes as A  # noqa: E402

PACK = "1.0.4"
GAME = "0.2.0-beta.38"
HOOK_FILES = ("rlc_bug_fixes.pth", "rlc_bug_fixes_hook.py")
STATE = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "RLC Bug Fixes")
MANIFEST = os.path.join(STATE, "manifest.json")


# ---------------------------------------------------------------- finding the game
def documents():
    try:
        import ctypes
        guid = ctypes.c_byte * 16
        fid = guid(*bytes.fromhex("D09AD3FD8F23AF46ADB46C85480369C7"))  # FOLDERID_Documents
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) == 0:
            path = out.value
            ctypes.windll.ole32.CoTaskMemFree(out)
            return path
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def resources_of(folder):
    """The resources folder (with python\\ and app.asar) from an RL Career Hub folder, its resources
    folder or its python folder."""
    folder = folder.strip().strip('"')
    if os.path.isfile(folder):
        folder = os.path.dirname(folder)
    for cand in (folder, os.path.join(folder, "resources"), os.path.dirname(folder)):
        if os.path.isfile(os.path.join(cand, "app.asar")) and os.path.isfile(os.path.join(cand, "python", "python.exe")):
            return os.path.normpath(cand)
    return None


def targets(extra):
    found = []
    cands = list(extra)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        cands.append(os.path.join(local, "Programs", "RL Career Hub"))
    cands.append(os.path.join(documents(), "RLC Hub Addon Manager", "RL Career Hub"))
    cands.append(os.path.dirname(os.path.abspath(sys.executable)))
    for c in cands:
        r = resources_of(c)
        if r and os.path.normcase(r) not in (os.path.normcase(x) for x in found):
            found.append(r)
    return found


# ---------------------------------------------------------------- manifest
def load_manifest():
    try:
        with open(MANIFEST, encoding="utf-8") as h:
            return json.load(h)
    except Exception:
        return {"pack": PACK, "installs": {}}


def save_manifest(m):
    os.makedirs(STATE, exist_ok=True)
    m["pack"] = PACK
    tmp = MANIFEST + ".new"
    with open(tmp, "w", encoding="utf-8") as h:
        json.dump(m, h, indent=1)
    os.replace(tmp, MANIFEST)


def replace(tmp, dst):
    """os.replace that also works when the old file is marked read-only."""
    try:
        import stat
        if os.path.exists(dst):
            os.chmod(dst, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass
    os.replace(tmp, dst)


def key_of(res):
    return hashlib.sha1(os.path.normcase(res).encode("utf-8")).hexdigest()[:16]


def hub_running():
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30).stdout
        return "rl career hub.exe" in out.lower()
    except Exception:
        return False


# ---------------------------------------------------------------- Python hook (match text fix)
def site_of(res):
    return os.path.join(res, "python", "Lib", "site-packages")


def site_enabled(pydir):
    pths = [f for f in os.listdir(pydir) if f.lower().endswith("._pth")]
    if not pths:
        return True
    for f in pths:
        with open(os.path.join(pydir, f), encoding="utf-8", errors="replace") as h:
            if any(line.strip() == "import site" for line in h):
                return True
    return False


def hook_check(res):
    py = os.path.join(res, "python", "python.exe")
    try:
        out = subprocess.run([py, "-c", "import sys;m=sys.modules.get('rlc_bug_fixes_hook');print(m.VERSION if m else 'not loaded')"],
                             capture_output=True, text=True, timeout=60, cwd=os.path.dirname(py))
        text = (out.stdout or out.stderr).strip()
        return text.splitlines()[-1] if text else "no answer"
    except Exception as exc:
        return f"could not run ({exc!r})"


def install_hook(res):
    site = site_of(res)
    if not os.path.isdir(site):
        return "skipped: this Python has no site-packages folder"
    if not site_enabled(os.path.join(res, "python")):
        return "skipped: this Python does not read .pth files"
    for f in HOOK_FILES:
        tmp = os.path.join(site, f + ".new")
        shutil.copyfile(os.path.join(HERE, f), tmp)
        os.replace(tmp, os.path.join(site, f))
    got = hook_check(res)
    return "applied" if got[:1].isdigit() else f"files copied but the fix did not load: {got}"


def remove_hook(res):
    site = site_of(res)
    removed = 0
    for f in HOOK_FILES:
        p = os.path.join(site, f)
        if os.path.exists(p):
            os.remove(p)
            removed += 1
    cache = os.path.join(site, "__pycache__")
    if os.path.isdir(cache):
        for f in os.listdir(cache):
            if f.startswith("rlc_bug_fixes_hook."):
                try:
                    os.remove(os.path.join(cache, f))
                except OSError:
                    pass
    return removed


# ---------------------------------------------------------------- app.asar fixes
def restore_asar(res, rec):
    """Put back the original app.asar from the saved header. Returns a message."""
    asar = os.path.join(res, "app.asar")
    hfile = os.path.join(STATE, rec.get("header_file", ""))
    if not rec.get("patched_sha"):
        return "nothing to undo"
    cur = A.sha256_file(asar)
    if cur == rec.get("orig_sha"):
        return "already original"
    if cur != rec["patched_sha"]:
        # Changed since we patched it: a hub update replaced it, or the Addon Manager rebuilt it.
        return strip_asar(asar)
    with open(hfile, "rb") as h:
        orig_h = h.read()
    _hdr, _hb, base = A.read_header(asar)
    tmp = asar + ".rlcbf-new"
    import struct
    with open(asar, "rb") as fi, open(tmp, "wb") as fo:
        fo.write(struct.pack("<II", 4, len(orig_h)))
        fo.write(orig_h)
        fi.seek(base)
        left = int(rec["orig_data_len"])
        while left > 0:
            chunk = fi.read(min(left, 8 * 1024 * 1024))
            if not chunk:
                break
            fo.write(chunk)
            left -= len(chunk)
    if A.sha256_file(tmp) != rec["orig_sha"]:
        os.remove(tmp)
        return strip_asar(asar)
    replace(tmp, asar)
    return "original app.asar put back"


def strip_asar(asar):
    """Fallback: take our marked code out of whatever app.asar is there now."""
    hdr, _hb, base = A.read_header(asar)
    changes = {}
    for _id, _desc, rel, _fn in A.FIXES:
        raw = A.read_file(asar, hdr, base, rel)
        if raw is None:
            continue
        text = raw.decode("utf-8")
        if A.BEGIN in text:
            changes[rel] = A.strip_marks(text).encode("utf-8")
    if not changes:
        return "app.asar was replaced since (game update) - nothing of ours left in it"
    tmp = asar + ".rlcbf-new"
    A.write_patched(asar, tmp, changes)
    replace(tmp, asar)
    return "our code taken out of app.asar"


def install_asar(res, rec, results):
    asar = os.path.join(res, "app.asar")
    # An older version of this pack: put the original back first, then patch fresh.
    if rec.get("patched_sha"):
        restore_asar(res, rec)
        for k in ("patched_sha", "orig_sha", "orig_data_len", "header_file", "fixes"):
            rec.pop(k, None)
    hdr, hbytes, base = A.read_header(asar)
    changes = {}
    for fid, _desc, rel, fn in A.FIXES:
        raw = A.read_file(asar, hdr, base, rel)
        if raw is None:
            results[fid] = "skipped: file not found in this game version"
            continue
        out, msg = fn(raw.decode("utf-8"))
        if out is None:
            results[fid] = "skipped: " + msg
            continue
        changes[rel] = out.encode("utf-8")
        results[fid] = "applied"
    if not changes:
        return
    orig_sha = A.sha256_file(asar)
    os.makedirs(STATE, exist_ok=True)
    hname = "original-header-" + key_of(res) + ".bin"
    with open(os.path.join(STATE, hname), "wb") as h:
        h.write(hbytes)
    tmp = asar + ".rlcbf-new"
    data_len = A.write_patched(asar, tmp, changes)
    patched_sha = A.sha256_file(tmp)
    replace(tmp, asar)
    rec.update({"orig_sha": orig_sha, "patched_sha": patched_sha, "orig_data_len": data_len,
                "header_file": hname, "fixes": sorted(k for k, v in results.items() if v == "applied")})


# ---------------------------------------------------------------- main
LABELS = {"text": "Match text fix (UnicodeEncodeError, match never starts)"}
LABELS.update({fid: desc for fid, desc, _r, _f in A.FIXES})


def main():
    args = [a for a in sys.argv[1:] if a]
    removing = "--uninstall" in args
    extra = [a.strip('"') for a in args if not a.startswith("--")]
    print()
    print(f"  RLC Bug Fixes {PACK} by r1nnit - " + ("uninstall" if removing else "install / update") + f"  (made for {GAME})")
    print()
    found = targets(extra)
    if not found:
        print("  RL Career Hub was not found. Drag your RL Career Hub folder onto this .bat file.")
        return 1
    if hub_running():
        print("  RL Career Hub (or the RLC Hub Addon Manager) is open.")
        print("  Close it completely, then run this again.")
        return 1
    m = load_manifest()
    ok = failed = 0
    for res in found:
        k = key_of(res)
        rec = m["installs"].get(k, {"path": res})
        print(f"  {os.path.dirname(res)}")
        try:
            if removing:
                n = remove_hook(res)
                print(f"    - match text fix: {'removed' if n else 'was not installed'}")
                print(f"    - app.asar: {restore_asar(res, rec) if rec.get('patched_sha') else 'nothing to undo'}")
                hf = os.path.join(STATE, rec.get("header_file", "") or "-")
                if os.path.isfile(hf):
                    os.remove(hf)
                m["installs"].pop(k, None)
                ok += 1
            else:
                results = {"text": install_hook(res)}
                install_asar(res, rec, results)
                for fid in [f[0] for f in A.FIXES] + ["text"]:
                    print(f"    - {LABELS[fid]}: {results.get(fid, 'skipped')}")
                rec["path"] = res
                rec["hook"] = results["text"] == "applied"
                rec["pack"] = PACK
                m["installs"][k] = rec
                if all(not v.startswith("files copied") for v in results.values()):
                    ok += 1
                else:
                    failed += 1
            save_manifest(m)
        except PermissionError:
            failed += 1
            print("    -> failed: no permission to write here. Run the .bat as administrator.")
        except OSError as exc:
            failed += 1
            print(f"    -> failed: {exc}")
        print()
    if removing and not m["installs"]:
        try:
            os.remove(MANIFEST)
        except OSError:
            pass
    if removing:
        verdict = "RLC Bug Fixes is uninstalled. RL Career Hub is back to its original files." if not failed else \
                  "Something went wrong - see above. Close RL Career Hub and try again."
    elif ok and not failed:
        verdict = "SUCCESS: RLC Bug Fixes is installed. Start RL Career Hub as usual."
    else:
        verdict = "RLC Bug Fixes was NOT fully installed - see above."
    line = "=" * (len(verdict) + 4)
    print("  " + line + "\n    " + verdict + "\n  " + line)
    if not removing:
        print("\n  A fix marked 'skipped' was not needed or the game code changed (for example the devs fixed it).")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
