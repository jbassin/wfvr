#!/usr/bin/env python3
"""Search Forever's own UI source code (Blizzard's Lua/XML, the real FrameXML).

Source: github.com/Gethe/wow-ui-source, branch `forever` (each commit is tagged with
the client build, e.g. "1.60.1 (71037)"). Cached in data/uisrc/<branch>/; re-checked
against GitHub once a day.

Use it for "what does this slash command / macro / UI function actually do":
slash commands are in Blizzard_ChatFrameBase/Shared/SlashCommands.lua, /castsequence
in CastSequenceManager.lua. Anything implemented in C (SecureCmdOptionParse,
CastSpellByName and its `!` handling, TargetUnit, ...) is not here; see
warcraft.wiki.gg for those.

Usage:
  tools/uisrc.py build                     # which client build the cache is
  tools/uisrc.py grep <regex> [-p PATHSUB] [-C N]   # search (case-insensitive)
  tools/uisrc.py find <substring>          # file paths
  tools/uisrc.py cat <path-substring> [start [end]]
  tools/uisrc.py update                    # force a re-download
  --branch classic_era                     # any option above, against another branch
"""
import json
import os
import subprocess
import sys
import tarfile
import time
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "uisrc")
REPO = "Gethe/wow-ui-source"


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "uisrc-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def ensure(branch, force=False):
    d = os.path.join(ROOT, branch)
    meta_p = os.path.join(ROOT, branch + ".json")
    meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
    if not force and os.path.isdir(d) and time.time() - meta.get("checked", 0) < 86400:
        return d, meta
    try:
        c = json.loads(_get(f"https://api.github.com/repos/{REPO}/commits/{branch}"))
        sha, msg = c["sha"], c["commit"]["message"].splitlines()[0]
    except Exception as e:  # offline or rate-limited: keep what we have
        if os.path.isdir(d):
            print(f"(couldn't check GitHub: {e}; using cached {meta.get('build')})", file=sys.stderr)
            return d, meta
        sys.exit(f"can't reach GitHub and no cache: {e}")
    if force or sha != meta.get("sha") or not os.path.isdir(d):
        os.makedirs(ROOT, exist_ok=True)
        tgz = os.path.join(ROOT, branch + ".tar.gz")
        open(tgz, "wb").write(_get(f"https://codeload.github.com/{REPO}/tar.gz/{sha}"))
        tmp = d + ".tmp"
        subprocess.run(["rm", "-rf", tmp], check=True)
        with tarfile.open(tgz) as tf:
            for m in tf.getmembers():
                parts = m.name.split("/", 1)
                if len(parts) < 2 or not parts[1] or not (m.isfile() or m.isdir()):
                    continue  # top-level dir, links, devices
                rel = os.path.normpath(parts[1])
                if rel.startswith("..") or os.path.isabs(rel):
                    continue
                if m.isdir():
                    os.makedirs(os.path.join(tmp, rel), exist_ok=True)
                else:
                    os.makedirs(os.path.dirname(os.path.join(tmp, rel)), exist_ok=True)
                    with tf.extractfile(m) as src, open(os.path.join(tmp, rel), "wb") as out:
                        out.write(src.read())
        subprocess.run(["rm", "-rf", d], check=True)
        os.rename(tmp, d)
        os.remove(tgz)
        print(f"(downloaded {branch}: {msg})", file=sys.stderr)
    meta = {"sha": sha, "build": msg, "checked": time.time()}
    json.dump(meta, open(meta_p, "w"))
    return d, meta


def main(argv):
    branch = "forever"
    if "--branch" in argv:
        i = argv.index("--branch")
        branch = argv[i + 1]
        del argv[i:i + 2]
    if not argv:
        sys.exit(__doc__)
    cmd, args = argv[0], argv[1:]
    d, meta = ensure(branch, force=(cmd == "update"))
    if cmd in ("build", "update"):
        print(f"{branch}: {meta.get('build')} ({meta.get('sha', '')[:10]})")
    elif cmd == "grep":
        path_sub, ctx, pats = None, None, []
        it = iter(args)
        for a in it:
            if a == "-p":
                path_sub = next(it)
            elif a == "-C":
                ctx = next(it)
            else:
                pats.append(a)
        if not pats:
            sys.exit("grep needs a pattern")
        cmdline = ["grep", "-rniE", "--include=*.lua", "--include=*.xml", "--include=*.toc"]
        if ctx:
            cmdline += ["-C", ctx]
        cmdline += [" ".join(pats), "."]
        out = subprocess.run(cmdline, cwd=d, capture_output=True, text=True).stdout
        for line in out.splitlines():
            if path_sub and path_sub.lower() not in line.lower().split(":", 1)[0]:
                continue
            print(line[2:] if line.startswith("./") else line)
    elif cmd == "find":
        q = " ".join(args).lower()
        for base, _, files in os.walk(d):
            for f in files:
                p = os.path.relpath(os.path.join(base, f), d)
                if q in p.lower():
                    print(p)
    elif cmd == "cat":
        q = args[0].lower()
        hits = [os.path.relpath(os.path.join(b, f), d) for b, _, fs in os.walk(d) for f in fs
                if q in os.path.relpath(os.path.join(b, f), d).lower()]
        if len(hits) != 1:
            sys.exit("matches:\n" + "\n".join(hits) if hits else "no file matches")
        lines = open(os.path.join(d, hits[0]), encoding="utf-8", errors="replace").read().splitlines()
        start = int(args[1]) if len(args) > 1 else 1
        end = int(args[2]) if len(args) > 2 else len(lines)
        print(f"== {hits[0]}")
        for n in range(start, min(end, len(lines)) + 1):
            print(f"{n:5}  {lines[n - 1]}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
