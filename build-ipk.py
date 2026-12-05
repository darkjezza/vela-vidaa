#!/usr/bin/env python3
"""Build vela-dev.ipk — a VIDAA package that registers the Vela tile.

The ipk carries no app payload; its postinst merges one entry into
/APPS/websdk/Appinfo.json (same thing install-vela.html does via HiUtils,
but run as root at install time). Rebuild after changing TARGET_URL.

Usage: python build-ipk.py [target-url]   ->  dist/vela-dev.ipk
"""
import io, json, os, sys, tarfile, time

URL = sys.argv[1] if len(sys.argv) > 1 else "https://vela-dev.spiritnetworks.org/vela?tv=1"
ICON = URL.split("?")[0].rstrip("/") + "/vela-icon.png"
PKG = "vela-dev"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist", "vela-dev.ipk")

CONTROL = f"""Package: {PKG}
Version: 1.0.0
Architecture: all
AppId: {PKG}
AppName: Vela
Section: ns
Priority: optional
Maintainer: vela-vidaa
Description: Vela fork tile -> {URL}
Format: 1
Persistent: false
PackageType: Entry
Userid: 0:0
Installed-Size: 1
"""

POSTINST = f"""#!/bin/sh
# Register the Vela browser-app entry in websdk/Appinfo.json.
# jq exists at /usr/local/bin/jq on VIDAA; fall back to a fresh registry.
T=/APPS/websdk/Appinfo.json
JQ=/usr/local/bin/jq
ID={PKG}
URL='{URL}'
ICON='{ICON}'
cp -f "$T" "$T.vela.bak" 2>/dev/null
if [ -f "$T" ] && "$JQ" -e '.AppInfo' "$T" >/dev/null 2>&1; then
  "$JQ" --arg id "$ID" --arg url "$URL" --arg icon "$ICON" '
    .AppInfo = ([.AppInfo[] | select(.Id != $id)] + [{{
      Id:$id, AppName:"Vela", Title:"Vela", URL:$url, StartCommand:$url,
      IconURL:$icon, Icon_96:$icon, Image:$icon, Thumb:$icon,
      Type:"Browser", InstallTime:(now|todate|.[0:10]), RunTimes:0,
      StoreType:"custom", PreInstall:false }}])' "$T" > "$T.new" \
    && cat "$T.new" > "$T" && rm -f "$T.new"
else
  printf '{{"AppInfo":[{{"Id":"%s","AppName":"Vela","Title":"Vela","URL":"%s","StartCommand":"%s","IconURL":"%s","Icon_96":"%s","Image":"%s","Thumb":"%s","Type":"Browser","InstallTime":"%s","RunTimes":0,"StoreType":"custom","PreInstall":false}}]}}' \
    "$ID" "$URL" "$URL" "$ICON" "$ICON" "$ICON" "$ICON" "$(date +%F)" > "$T"
fi
# registry is owned by the phoenix user — keep it that way
chown UhisPhoenix:713 "$T" 2>/dev/null
chmod 660 "$T" 2>/dev/null
exit 0
"""


def tar_bytes(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for name, data, mode in members:
            ti = tarfile.TarInfo("./" + name)
            ti.size = len(data)
            ti.mode = mode
            t.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def ar_member(name, data):
    if len(name) > 15:
        raise ValueError(name)
    header = b"%-16s%-12d%-6d%-6d%-8s%-10d`\n" % (
        name.encode(), int(time.time()), 0, 0, b"100644", len(data))
    return header + data + (b"\n" if len(data) & 1 else b"")


control = tar_bytes([
    ("control", CONTROL.encode(), 0o644),
    ("postinst", POSTINST.encode(), 0o755),
])
data = tar_bytes([])  # no payload — registration is the whole package
ipk = b"!<arch>\n" + ar_member("debian-binary", b"2.0\n") + ar_member("control.tar.gz", control) + ar_member("data.tar.gz", data)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "wb") as f:
    f.write(ipk)
print("wrote %s (%d bytes) -> %s" % (OUT, len(ipk), URL))
