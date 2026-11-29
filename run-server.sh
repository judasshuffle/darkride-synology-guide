#!/bin/bash
set -eu
cd /opt/darkride
umask 077

# Initialize a NEW installation only. Existing configurations are never replaced.
python3 - <<'PY'
import json, os
from pathlib import Path
root = Path('/data')
for name in ('home', 'config', 'cache', 'share'):
    (root / name).mkdir(parents=True, exist_ok=True)
path = root / 'config.json'
port = int(os.environ['HIFI_DOMAIN_SERVER_PORT'])
try:
    with path.open('x') as stream:
        json.dump({'metaverse': {'local_port': port, 'automatic_networking': 'disabled'}}, stream, indent=2)
        stream.write('\n')
except FileExistsError:
    config = json.loads(path.read_text())
    if config.get('metaverse', {}).get('local_port') != port:
        raise SystemExit('Existing domain port differs from the environment. Reconcile while stopped; do not replace the configuration.')
PY

clients=()
domain=''
stop() {
    trap '' TERM INT
    if ((${#clients[@]})); then
        kill -TERM "${clients[@]}" 2>/dev/null || true
        for pid in "${clients[@]}"; do wait "$pid" 2>/dev/null || true; done
    fi
    if [[ -n "$domain" ]]; then
        kill -TERM "$domain" 2>/dev/null || true
        wait "$domain" 2>/dev/null || true
    fi
}
trap 'stop; exit 0' TERM INT

./server.AppDir/domain-server --user-config /data/config.json &
domain=$!

# Explicit roles and consecutive ports; no unconstrained agent pool.
roles=(0 1 3 4 5 6)
case "${ENABLE_PHYSICS_CLIENT:-0}" in
    1) roles+=(7) ;;
    0) ;;
    *) echo 'ENABLE_PHYSICS_CLIENT must be 0 or 1' >&2; stop; exit 1 ;;
esac
offset=0
for type in "${roles[@]}"; do
    ./server.AppDir/assignment-client -t "$type" -a 127.0.0.1 \
        --server-port "$HIFI_DOMAIN_SERVER_PORT" -p "$((AC_PORT_BASE + offset))" &
    clients+=($!)
    offset=$((offset + 1))
done

set +e
wait -n "$domain" "${clients[@]}"
status=$?
echo "A Darkride process exited ($status); stopping the other processes" >&2
stop
exit 1
