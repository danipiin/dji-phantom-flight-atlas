#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
base="$PWD"
viewer=phantom3-atlas-visor.service
# Manual imports use the same local-only viewer but no automatic USB service.
if [[ "${1:-}" == --origen ]]; then
  exec python3 "$base/extraer.py" "$@"
fi
systemctl --user show-environment >/dev/null
if ! systemctl --user is-active --quiet "$viewer"; then
  rm -f -- "$base/Visor Phantom.url"
  systemd-run --user --collect --quiet --unit="$viewer" /usr/bin/python3 -u "$base/extraer.py" --ver --control --enlace 'Visor Phantom.url'
fi
if [[ ! -e "$base/.pausa-manual" ]] && ! systemctl --user is-active --quiet phantom3-mapa-local.service; then
  systemd-run --user --collect --quiet --unit=phantom3-mapa-local.service --property=UMask=0077 /usr/bin/python3 -u "$base/extraer.py"
fi
if ! systemctl --user is-active --quiet phantom3-atlas-telemetria.service; then
  systemd-run --user --collect --quiet --unit=phantom3-atlas-telemetria.service --property=UMask=0077 /usr/bin/python3 -u "$base/telemetria.py" --usb-despues
fi
for i in {1..100}; do
  if [[ -s 'Visor Phantom.url' ]]; then
    url="$(sed -n 's/^URL=//p' 'Visor Phantom.url')"
    if [[ "$url" =~ ^http://127\.0\.0\.1:[0-9]+/[A-Za-z0-9_-]+/$ ]]; then
      printf '%s\n' "$url"
      for b in brave brave-browser; do
        if command -v "$b" >/dev/null; then exec "$b" "$url"; fi
      done
      if command -v xdg-open >/dev/null; then exec xdg-open "$url"; fi
      exit
    fi
  fi
  sleep .15
done
printf 'No se pudo iniciar el visor local.\n' >&2
exit 1
