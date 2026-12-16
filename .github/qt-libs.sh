#!/usr/bin/env bash
# Qt's system libraries for the offscreen platform, on GitHub's Ubuntu runners (every workflow's Linux jobs).
#
# #511: apt-get update alone once took 7 min on one runner (a slow mirror; 10 s on the others), so install from
# the runner image's own package lists first, and update only when that fails.
#
# #703: ubuntu-latest became Ubuntu 26.04 (2026-12). Its image's lists can name package versions the mirrors
# no longer hold (404), and the update that should then help stops with exit 100, because the image also lists
# packages.microsoft.com, which answers 403 ("no longer signed"). Nothing here comes from that source, so it
# is dropped before the update.
set -euo pipefail
pkgs="libegl1 libgl1 libxkbcommon0 libxkbcommon-x11-0 libdbus-1-3 libfontconfig1"
if sudo apt-get install -y -q $pkgs; then
  exit 0
fi
echo "Installing from the image's lists failed; dropping Microsoft's apt source and updating."
for f in /etc/apt/sources.list.d/*; do
  [ -f "$f" ] && grep -q 'packages\.microsoft\.com' "$f" && { echo "  removing $f"; sudo rm -f "$f"; }
done
sudo apt-get update -q
sudo apt-get install -y -q $pkgs
