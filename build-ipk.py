#!/usr/bin/env python3
"""Build vela-dev.ipk — a VIDAA package that registers the Vela Dev tile.

Payload (installed to /):
  APPS/launcher/iconcache/veladev.img  + .type — tile icon via the on-TV
      alvidaa bridge (http://127.0.0.1:8770/icon/vela-dev, works offline)
  APPS/launcher/vela-dev.png — tile icon for the native launcher staging
  APPS/launcher/tvnav/tv-nav.js — refresh the staged nav layer

postinst merges one entry into /APPS/websdk/Appinfo.json using only
grep/sed/printf (the TV's jq is a broken shared-lib build). Removing a
stale vela-dev entry and appending makes reinstalls update-in-place.

Usage: python build-ipk.py [target-url]   ->  dist/vela-dev.ipk
"""
import io, os, sys, tarfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
URL = sys.argv[1] if len(sys.argv) > 1 else "https://vela-dev.spiritnetworks.org/vela?tv=1"
ICON_URL = "http://127.0.0.1:8770/vela-dev.png"  # staged on-TV, matches vela/stremio tiles
PKG = "vela-dev"
OUT = os.path.join(HERE, "dist", "vela-dev.ipk")
# 256px copy kept in-repo: the 1024px source icon (223 KB) never painted on the
# launcher while ~15 KB staged PNGs do — keep the tile image in the same league.
ICON_PNG = os.path.join(HERE, "vela-dev.png")
TVNAV_JS = os.path.join(HERE, "tv-nav.js")

CONTROL = f"""Package: {PKG}
Version: 1.1.1
Architecture: all
AppId: {PKG}
AppName: Vela Dev
Section: ns
Priority: optional
Maintainer: vela-vidaa
Description: Vela fork tile -> {URL}
Format: 1
Persistent: false
PackageType: Entry
Userid: 0:0
Installed-Size: 300
"""

# IconURL is loopback: the websdk tile's icon fetch happens on-device.
POSTINST = f"""#!/bin/sh
# Register the Vela Dev browser-app entry in websdk/Appinfo.json.
# No jq (broken on this unit) — grep/sed/printf only. Reinstall removes any
# old vela-dev entry then appends the current one (update-in-place).
T=/APPS/websdk/Appinfo.json
ID={PKG}
URL='{URL}'
ICON='{ICON_URL}'
# opkg extracts data.tar under /APPS/pkgs/ — move payload into place.
SRC=/APPS/pkgs/APPS/launcher
for f in iconcache/veladev.img iconcache/veladev.type vela-dev.png tvnav/tv-nav.js; do
  [ -f "$SRC/$f" ] && mv -f "$SRC/$f" "/APPS/launcher/$f"
done
rm -rf /APPS/pkgs/APPS/launcher 2>/dev/null

ENTRY="{{\\"Id\\":\\"$ID\\",\\"AppName\\":\\"Vela Dev\\",\\"Title\\":\\"Vela Dev\\",\\"URL\\":\\"$URL\\",\\"StartCommand\\":\\"$URL\\",\\"IconURL\\":\\"$ICON\\",\\"Icon_96\\":\\"$ICON\\",\\"Image\\":\\"$ICON\\",\\"Thumb\\":\\"$ICON\\",\\"Type\\":\\"Browser\\",\\"InstallTime\\":\\"$(date +%F)\\",\\"RunTimes\\":0,\\"StoreType\\":\\"custom\\",\\"PreInstall\\":false}}"

if [ -f "$T" ] && grep -q '"AppInfo":\\[' "$T" && grep -q ']}}[[:space:]]*$' "$T"; then
  [ -f "$T.vela.bak" ] || cp -f "$T" "$T.vela.bak" 2>/dev/null
  sed -e "s|,{{\\"Id\\":\\"$ID\\"[^}}]*}}||g" \\
      -e "s|{{\\"Id\\":\\"$ID\\"[^}}]*}},||g" \\
      -e "s|\\[{{\\"Id\\":\\"$ID\\"[^}}]*}}|[|g" \\
      -e "s|]}}[[:space:]]*$|,$ENTRY]}}|" \\
      -e "s|\\[,|[|g" \\
      "$T" > "$T.new" \\
    && [ -s "$T.new" ] && cat "$T.new" > "$T" && rm -f "$T.new"
else
  printf '{{"AppInfo":[%s]}}\\n' "$ENTRY" > "$T"
fi
chown UhisPhoenix:713 "$T" 2>/dev/null
chmod 660 "$T" 2>/dev/null
exit 0
"""


def tar_bytes(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for name, data, mode in members:
            ti = tarfile.TarInfo("./" + name.lstrip("./"))
            ti.size = len(data)
            ti.mode = mode
            ti.uid = ti.gid = 0
            t.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def ar_member(name, data):
    header = b"%-16s%-12d%-6d%-6d%-8s%-10d`\n" % (
        name.encode(), int(time.time()), 0, 0, b"100644", len(data))
    return header + data + (b"\n" if len(data) & 1 else b"")


icon = open(ICON_PNG, "rb").read()
tvnav = open(TVNAV_JS, "rb").read()

control = tar_bytes([
    ("control", CONTROL.encode(), 0o644),
    ("postinst", POSTINST.encode(), 0o755),
])
data = tar_bytes([
    ("APPS/launcher/iconcache/veladev.img", icon, 0o640),
    ("APPS/launcher/iconcache/veladev.type", b"image/png\n", 0o640),
    ("APPS/launcher/vela-dev.png", icon, 0o640),
    ("APPS/launcher/tvnav/tv-nav.js", tvnav, 0o640),
])
ipk = b"!<arch>\n" + ar_member("debian-binary", b"2.0\n") + ar_member("control.tar.gz", control) + ar_member("data.tar.gz", data)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "wb") as f:
    f.write(ipk)
print("wrote %s (%d bytes) -> %s" % (OUT, len(ipk), URL))
