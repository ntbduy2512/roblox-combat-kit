#!/usr/bin/env python3
"""Emit Luau install snippets for Roblox Studio MCP execute_luau (Edit datamodel).

Usage:
  python tools/emit_install.py [--groups core,critics,example-heavy-punch]
         [--only <repo path>...] [--out DIR] [--max-chars 20000] [--normalize]
"""
import argparse
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FX = "lib/luau/CombatKitFx/"

# (group, repo path, Studio parent path, instance name, class)
MANIFEST = [
    ("core", FX + "init.luau", "ReplicatedStorage", "CombatKitFx", "ModuleScript"),
    ("core", FX + "Attach.luau", "ReplicatedStorage.CombatKitFx", "Attach", "ModuleScript"),
    ("core", FX + "Clean.luau", "ReplicatedStorage.CombatKitFx", "Clean", "ModuleScript"),
    ("core", FX + "Cue.luau", "ReplicatedStorage.CombatKitFx", "Cue", "ModuleScript"),
    ("core", FX + "Fx.luau", "ReplicatedStorage.CombatKitFx", "Fx", "ModuleScript"),
    ("core", FX + "Pool.luau", "ReplicatedStorage.CombatKitFx", "Pool", "ModuleScript"),
    # BakeWriter header: plain module (`local BakeWriter = {}` ... `return BakeWriter`) -> ModuleScript
    ("core", "lib/luau/BakeWriter.luau", "ServerStorage", "BakeWriter", "ModuleScript"),
    ("critics", "critics/StudioCritics.luau", "ReplicatedStorage", "StudioCritics", "ModuleScript"),
    ("example-heavy-punch", "examples/heavy-punch/heavy_punch.spec.json",
     "ReplicatedStorage.CombatKitSpecs", "heavy_punch", "StringValue"),
    ("example-heavy-punch", "examples/heavy-punch/HeavyPunch.server.luau",
     "ServerScriptService", "HeavyPunch", "Script"),
    ("example-heavy-punch", "examples/heavy-punch/HeavyPunch.client.luau",
     "StarterPlayer.StarterPlayerScripts", "HeavyPunch", "LocalScript"),
]

TEMP_FOLDER = "__CKInstall"
NORMALIZE_EXT = (".luau", ".json", ".md", ".py")
SKIP_DIRS = {".git", "__pycache__", "node_modules", "graphify-out"}

PRELUDE = '''local function ensurePath(path)
	local parts = string.split(path, ".")
	local cur: Instance = game:GetService(parts[1])
	for i = 2, #parts do
		local nxt = cur:FindFirstChild(parts[i])
		if not nxt then
			nxt = Instance.new("Folder")
			nxt.Name = parts[i]
			nxt.Parent = cur
		end
		cur = nxt
	end
	return cur
end
local function tempFolder()
	local ss = game:GetService("ServerStorage")
	local f = ss:FindFirstChild("__CKInstall")
	if not f then
		f = Instance.new("Folder")
		f.Name = "__CKInstall"
		f.Parent = ss
	end
	return f
end
'''

PUT = '''local function put(parentPath, name, class, text, expected)
	local parent = ensurePath(parentPath)
	local inst = parent:FindFirstChild(name)
	local how = "updated"
	if inst and inst.ClassName ~= class then
		local new = Instance.new(class)
		new.Name = name
		for _, c in ipairs(inst:GetChildren()) do c.Parent = new end
		new.Parent = parent
		inst:Destroy()
		inst = new
		how = "replaced"
	elseif not inst then
		inst = Instance.new(class)
		inst.Name = name
		inst.Parent = parent
		how = "created"
	end
	if class == "StringValue" then inst.Value = text else inst.Source = text end
	local got = #(if class == "StringValue" then inst.Value else inst.Source)
	return string.format("%s %s.%s (%s) len=%d expected=%d %s", how, parentPath, name, class, got, expected, got == expected and "OK" or "MISMATCH")
end
'''


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def long_string(text):
    """Luau long string literal that round-trips text exactly."""
    n = 2
    while True:
        close = "]" + "=" * n + "]"
        if (text + close).find(close) == len(text):
            return "[" + "=" * n + "[\n" + text + close  # first newline is skipped by Luau
        n += 1


def read_lf(path):
    with open(os.path.join(ROOT, path), "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return raw.decode("utf-8").replace("\r\n", "\n")


def blen(s):
    return len(s.encode("utf-8"))  # Luau # counts bytes


def snippets_for(entry, max_chars):
    _, repo, parent, name, cls = entry
    text = read_lf(repo)
    expected = blen(text)
    key = "%s_%s" % (parent.replace(".", "_"), name)
    head = "-- install %s -> %s.%s (%s)\n" % (repo, parent, name, cls)
    if len(text) <= max_chars:
        code = (head + PRELUDE + PUT +
                "local src = %s\nreturn put(%s, %s, %s, src, %d)\n"
                % (long_string(text), lua_str(parent), lua_str(name), lua_str(cls), expected))
        return [code]
    n = math.ceil(len(text) / max_chars)
    size = math.ceil(len(text) / n)
    parts = [text[i * size:(i + 1) * size] for i in range(n)]
    out = []
    for i, p in enumerate(parts[:-1], 1):
        nm = "%s_%d" % (key, i)
        out.append(head + "-- chunk %d/%d\n" % (i, n) + PRELUDE +
                   "local f = tempFolder()\n"
                   "local v = f:FindFirstChild(%s) or Instance.new(\"StringValue\")\n"
                   "v.Name = %s\nv.Value = %s\nv.Parent = f\n"
                   "return string.format(\"stored chunk %d/%d of %s len=%%d\", #v.Value)\n"
                   % (lua_str(nm), lua_str(nm), long_string(p), i, n, name))
    last = parts[-1]
    out.append(head + "-- chunk %d/%d (final)\n" % (n, n) + PRELUDE + PUT +
               "local f = tempFolder()\nlocal buf = {}\n"
               "for i = 1, %d do\n"
               "\tlocal v = f:FindFirstChild(%s .. \"_\" .. i)\n"
               "\tassert(v, \"missing chunk \" .. i)\n"
               "\tbuf[i] = v.Value\nend\n"
               "buf[%d] = %s\n"
               "local src = table.concat(buf)\n"
               "local res = put(%s, %s, %s, src, %d)\n"
               "for i = 1, %d do\n\tlocal v = f:FindFirstChild(%s .. \"_\" .. i)\n\tif v then v:Destroy() end\nend\n"
               "if #f:GetChildren() == 0 then f:Destroy() end\n"
               "return res .. \" chunks=%d\"\n"
               % (n - 1, lua_str(key), n, long_string(last),
                  lua_str(parent), lua_str(name), lua_str(cls), expected,
                  n - 1, lua_str(key), n))
    return out


def normalize():
    changed = []
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            if not fn.lower().endswith(NORMALIZE_EXT):
                continue
            p = os.path.join(dp, fn)
            with open(p, "rb") as f:
                raw = f.read()
            new = raw.replace(b"\r\n", b"\n")
            if new != raw:
                with open(p, "wb") as f:
                    f.write(new)
                changed.append(os.path.relpath(p, ROOT).replace(os.sep, "/"))
    return changed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--groups", default="core")
    ap.add_argument("--only", nargs="+", default=None, metavar="REPO_PATH")
    ap.add_argument("--out", default=None)
    ap.add_argument("--max-chars", type=int, default=20000)
    ap.add_argument("--normalize", action="store_true")
    a = ap.parse_args()

    if a.normalize:
        ch = normalize()
        print("normalized %d file(s)" % len(ch))
        for c in ch:
            print("  " + c)
        return 0

    if a.only:
        wanted = [p.replace("\\", "/") for p in a.only]
        entries = [e for e in MANIFEST if e[1] in wanted]
        missing = set(wanted) - {e[1] for e in entries}
        if missing:
            sys.exit("not in manifest: " + ", ".join(sorted(missing)))
        entries.sort(key=lambda e: wanted.index(e[1]))
    else:
        groups = {g.strip() for g in a.groups.split(",") if g.strip()}
        known = {e[0] for e in MANIFEST}
        if groups - known:
            sys.exit("unknown group(s): %s (known: %s)" % (", ".join(sorted(groups - known)), ", ".join(sorted(known))))
        entries = [e for e in MANIFEST if e[0] in groups]

    snippets = []
    for e in entries:
        snippets += snippets_for(e, a.max_chars)

    if a.out:
        os.makedirs(a.out, exist_ok=True)
        for i, s in enumerate(snippets, 1):
            with open(os.path.join(a.out, "install_%03d.luau" % i), "w", encoding="utf-8", newline="\n") as f:
                f.write(s)
        print("wrote %d snippet(s) to %s" % (len(snippets), a.out))
    else:
        for i, s in enumerate(snippets, 1):
            sys.stdout.buffer.write(("-- ==== install_%03d.luau ====\n" % i).encode())
            sys.stdout.buffer.write(s.encode("utf-8"))
            sys.stdout.buffer.write(b"\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
