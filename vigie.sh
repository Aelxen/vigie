#!/bin/sh
# Lance Vigie sous Linux et FreeBSD.
#   ./vigie.sh          ouvre Vigie
#   ./vigie.sh --demo   l'ouvre avec des données inventées
#   ./vigie.sh --menu   l'ajoute au menu des applications

ici=$(CDPATH= cd -- "$(dirname -- "$(readlink -f -- "$0")")" && pwd) || exit 1

if [ "$1" = "--menu" ]; then
  menu=${XDG_DATA_HOME:-$HOME/.local/share}/applications
  mkdir -p "$menu" || exit 1
  # Une ligne Exec demande ses propres échappements.
  chemin=$(printf %s "$ici/vigie.sh" | sed -e 's/[\\"`$]/\\&/g' -e 's/\\/\\\\/g' -e 's/%/%%/g')
  image=$(printf %s "$ici/vigie/vigie.png" | sed 's/\\/\\\\/g')
  cat > "$menu/vigie.desktop" <<FIN || exit 1
[Desktop Entry]
Type=Application
Name=Vigie
Comment=Surveillance des modifications de Wikipédia en français
Exec="$chemin"
Icon=$image
Terminal=false
Categories=Network;
StartupWMClass=vigie
FIN
  echo "Vigie est dans le menu des applications."
  exit 0
fi

pythons="python3 python3.14 python3.13 python3.12 python3.11 python3.10"
if [ "$(uname)" = FreeBSD ]; then  # PySide6 n'y est fourni que pour l'un des Python
  for python in $pythons; do
    if "$python" -c 'import PySide6' 2>/dev/null; then
      exec "$python" "$ici/Vigie.pyw" "$@"
    fi
  done
fi
for python in $pythons; do
  if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    exec "$python" "$ici/Vigie.pyw" "$@"
  fi
done
message="Vigie a besoin de Python 3.10 au minimum."
echo "$message" >&2
command -v notify-send >/dev/null && notify-send Vigie "$message"
exit 1
