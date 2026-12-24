#!/usr/bin/env bash
# Calendário do Pomar OS (o Calendário do macOS) e o serviço de alertas. Idempotente.
#   /usr/local/bin/macbook-calendario                                  o app
#   /usr/local/bin/macbook-calendario-avisos                           o serviço (systemd --user, quase sem CPU)
#   /usr/local/share/pomar/calendario/{calendario_dados,ics}.py        os dados (também lidos pela Central)
#   /usr/local/lib/systemd/user/macbook-calendario-avisos.service      ligado para todos (systemctl --global)
#   /usr/local/share/applications/macbook-calendario.desktop (abre .ics: text/calendar) e o ícone em hicolor
# Os dados de cada usuário ficam em ~/.local/share/pomar/calendario (não são apagados ao remover).
# Uso (root): instalar.sh [usuário]        instalar.sh --remover
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
APPS=/usr/local/share/applications
ICO=/usr/local/share/icons/hicolor/scalable/apps
LIB=/usr/local/share/pomar/calendario
SRV=/usr/local/lib/systemd/user/macbook-calendario-avisos.service
if [ "${1:-}" = --remover ]; then
  systemctl --global disable macbook-calendario-avisos.service 2>/dev/null || true
  rm -rf /usr/local/bin/macbook-calendario /usr/local/bin/macbook-calendario-avisos "$LIB" "$SRV" \
         "$APPS/macbook-calendario.desktop" "$ICO/macbook-calendario.svg"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "calendario: removido (os dados dos usuários ficam)"; exit 0
fi
install -Dm755 "$AQUI/calendario.py" /usr/local/bin/macbook-calendario
install -Dm755 "$AQUI/avisos.py" /usr/local/bin/macbook-calendario-avisos
install -Dm644 "$AQUI/calendario_dados.py" "$LIB/calendario_dados.py"
install -Dm644 "$AQUI/ics.py" "$LIB/ics.py"
install -Dm644 "$AQUI/macbook-calendario-avisos.service" "$SRV"
install -Dm644 "$AQUI/macbook-calendario.desktop" "$APPS/macbook-calendario.desktop"
install -Dm644 "$AQUI/macbook-calendario.svg" "$ICO/macbook-calendario.svg"
python3 -m py_compile /usr/local/bin/macbook-calendario /usr/local/bin/macbook-calendario-avisos \
  "$LIB/calendario_dados.py" "$LIB/ics.py"
rm -rf /usr/local/bin/__pycache__
systemctl --global enable macbook-calendario-avisos.service >/dev/null 2>&1 || echo "AVISO: serviço de alertas não ligado" >&2
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database "$APPS" 2>/dev/null || true
echo "calendario: instalado"
