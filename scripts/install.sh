#!/bin/sh
set -eu
cd "$(dirname "$0")"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$HOME/.local/bin" "$data/applications" "$data/icons/hicolor/scalable/apps"
ln -sfn "$PWD/cactusmemory" "$HOME/.local/bin/cactusmemory"
cp cactusmemory.svg "$data/icons/hicolor/scalable/apps/"
escaped=$(printf '%s' "$PWD" | sed 's/[&|\\]/\\&/g')
sed "s|^Exec=.*|Exec=\"$escaped/cactusmemory\" --show|" org.cactusmemory.CactusMemory.desktop > "$data/applications/org.cactusmemory.CactusMemory.desktop"
echo "Installed. Keep this folder in place."
