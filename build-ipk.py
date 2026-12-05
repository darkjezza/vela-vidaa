#!/usr/bin/env python3
"""Build vela-dev.ipk — a VIDAA package that installs Vela Dev as a
locally-hosted TV app.

Payload (extracted under /APPS/pkgs/, moved by postinst):
  APPS/vela-dist/** — the exported web bundle (apps/vela/dist), so the app
      shell loads from flash instead of WAN
  APPS/vela-host/vela-host.js — phoenix-node static+proxy server on
      127.0.0.1:8771 (statics local, /vela/v0/ + /vela/player/ proxied to
      ETHER_UPSTREAM over TLS; release builds treat page origin as Ether,
      so same-origin proxying needs no CORS)
  services/vela_host/index.js — jsservice wrapper (autoStart+keepAlive) so
      vela-host comes up at boot the same way re_sshd rides

postinst merges the tile into /APPS/websdk/Appinfo.json (grep/sed/printf
only — the TV's jq is broken), adds the serviceList.json entry idempotently,
and launches vela-host immediately via the phoenix runtime.

Usage: python build-ipk.py [upstream]   ->  dist/vela-dev.ipk
"""
import io, os, sys, tarfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "..", "vela", "apps", "vela", "dist")
UPSTREAM = sys.argv[1] if len(sys.argv) > 1 else "vela.spiritnetworks.org"
TILE_URL = "http://127.0.0.1:8771/vela/?tv=1"
ICON_URL = "http://127.0.0.1:8770/vela-dev.png"  # staged on-TV, matches vela/stremio tiles
PKG = "vela-dev"
OUT = os.path.join(HERE, "dist", "vela-dev.ipk")
# 256px copy kept in-repo: the 1024px source icon (223 KB) never painted on the
# launcher while ~15 KB staged PNGs do — keep the tile image in the same league.
ICON_PNG = os.path.join(HERE, "vela-dev.png")
TVNAV_JS = os.path.join(HERE, "tv-nav.js")
VELA_HOST_JS = os.path.join(HERE, "vela-host.js")
SERVICE_INDEX_JS = os.path.join(HERE, "service-index.js")
SVC_DIR = "APPS/pkgs/tv.vidaa.jsservice.basic/current/services/vela_host"

CONTROL = f"""Package: {PKG}
Version: 1.2.0
Architecture: all
AppId: {PKG}
AppName: Vela Dev
Section: ns
Priority: optional
Maintainer: vela-vidaa
Description: Vela fork tile -> {TILE_URL} (local host, upstream {UPSTREAM})
Format: 1
Persistent: false
PackageType: Entry
Userid: 0:0
Installed-Size: 300
"""

# IconURL is loopback: the websdk tile's icon fetch happens on-device.
POSTINST = f"""#!/bin/sh
# Install vela-dist + vela-host, register the tile + jsservice, start the host.
# No jq (broken on this unit) — grep/sed/printf only.
export PATH=/usr/local/bin:/bin:/usr/bin:/sbin:/usr/sbin:/opt/bin
T=/APPS/websdk/Appinfo.json
ID={PKG}
URL='{TILE_URL}'
ICON='{ICON_URL}'

# opkg extracts data.tar under /APPS/pkgs/ — move payload into place.
for f in iconcache/veladev.img iconcache/veladev.type vela-dev.png tvnav/tv-nav.js; do
  [ -f "/APPS/pkgs/APPS/launcher/$f" ] && mv -f "/APPS/pkgs/APPS/launcher/$f" "/APPS/launcher/$f"
done
if [ -d /APPS/pkgs/APPS/vela-dist ]; then
  mkdir -p /APPS/vela-dist
  cp -fR /APPS/pkgs/APPS/vela-dist/. /APPS/vela-dist/
  chmod -R a+r /APPS/vela-dist
fi
if [ -f /APPS/pkgs/APPS/vela-host/vela-host.js ]; then
  mkdir -p /APPS/vela-host
  mv -f /APPS/pkgs/APPS/vela-host/vela-host.js /APPS/vela-host/vela-host.js
  chmod 755 /APPS/vela-host /APPS/vela-host/vela-host.js
fi
if [ -f /APPS/pkgs/{SVC_DIR}/index.js ]; then
  mkdir -p "/{SVC_DIR}"
  mv -f "/APPS/pkgs/{SVC_DIR}/index.js" "/{SVC_DIR}/index.js"
  chmod 644 "/{SVC_DIR}/index.js"
fi
rm -rf /APPS/pkgs/APPS 2>/dev/null

# jsservice entry (boot start + keep-alive), idempotent.
SL=/APPS/pkgs/tv.vidaa.jsservice.basic/current/services/serviceList.json
if [ -f "$SL" ] && ! grep -q '"vela_host"' "$SL"; then
  sed 's|]$|,\\n    {{\\"id\\":\\"vela_host\\",\\"autoStart\\":true,\\"isKeepAlive\\":true}}\\n]|' "$SL" > "$SL.new" \\
    && [ -s "$SL.new" ] && cat "$SL.new" > "$SL" && rm -f "$SL.new"
fi

# Start vela-host now (port 8771 = 0x2243) if not already listening.
if ! grep -qE '(00000000|0100007F):2243[[:space:]]' /proc/net/tcp 2>/dev/null; then
  busybox setsid sh -c 'LD_LIBRARY_PATH=/lib:/usr/local/lib:/basic/lib exec /opt/pkgs/tv.vidaa.app.phoenix/bin/phoenix /APPS/vela-host/vela-host.js' \\
      > /tmp/vela-host.out 2>&1 < /dev/null &
fi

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
vela_host = open(VELA_HOST_JS, "rb").read().replace(b"vela.spiritnetworks.org", UPSTREAM.encode())
service_index = open(SERVICE_INDEX_JS, "rb").read()

data_members = [
    ("APPS/launcher/iconcache/veladev.img", icon, 0o640),
    ("APPS/launcher/iconcache/veladev.type", b"image/png\n", 0o640),
    ("APPS/launcher/vela-dev.png", icon, 0o640),
    ("APPS/launcher/tvnav/tv-nav.js", tvnav, 0o640),
    ("APPS/vela-host/vela-host.js", vela_host, 0o755),
    (SVC_DIR + "/index.js", service_index, 0o644),
]
# The whole exported web bundle rides along (13 MB; /APPS has ~300 MB free).
dist_count = 0
for dirpath, _dirs, files in os.walk(DIST):
    for fn in files:
        full = os.path.join(dirpath, fn)
        rel = os.path.relpath(full, DIST).replace(os.sep, "/")
        data_members.append(("APPS/vela-dist/" + rel, open(full, "rb").read(), 0o644))
        dist_count += 1

control = tar_bytes([
    ("control", CONTROL.encode(), 0o644),
    ("postinst", POSTINST.encode(), 0o755),
])
data = tar_bytes(data_members)
ipk = b"!<arch>\n" + ar_member("debian-binary", b"2.0\n") + ar_member("control.tar.gz", control) + ar_member("data.tar.gz", data)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "wb") as f:
    f.write(ipk)
print("wrote %s (%d bytes, %d dist files) -> %s upstream %s" % (OUT, len(ipk), dist_count, TILE_URL, UPSTREAM))
