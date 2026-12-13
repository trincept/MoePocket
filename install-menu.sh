#!/bin/sh
set -eu
cd "$(dirname "$0")"
menu=/usr/share/APPLaunch/applications
icons=/usr/share/APPLaunch/share/images
if [ ! -d "$menu" ]; then
    echo "Stock APPLaunch directory missing: $menu" >&2
    exit 1
fi
case "$PWD" in
    *[!a-zA-Z0-9_./-]*) echo 'Use a simple path like ~/MoePocket without spaces.' >&2; exit 1 ;;
esac
python3 moe.py --check
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/moepocket" <<EOF
#!/bin/sh
cd "$PWD" || exit 1
exec /usr/bin/python3 "$PWD/moe.py"
EOF
cat > "$tmp/moepocket.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Moe Pocket
Exec=/usr/local/bin/moepocket
Icon=$icons/moepocket.png
Terminal=false
Categories=Graphics;
EOF
sudo install -Dm755 "$tmp/moepocket" /usr/local/bin/moepocket
sudo install -Dm644 moepocket.png "$icons/moepocket.png"
sudo install -Dm644 "$tmp/moepocket.desktop" "$menu/moepocket.desktop"
echo 'Installed Moe Pocket. Reboot if the menu has not refreshed.'
