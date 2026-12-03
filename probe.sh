#!/usr/bin/env bash
# Outside-in probe of two servers and of Jay's websites (sites.py). Addresses and the site list come from repository
# secrets, so this public repo holds no server data. Each server check retries 3 times, 10 s apart.
# Logs of a public repo are public: print check names only, never addresses or response bodies.
set -u
: "${PRIMARY_IP:?}" "${SECONDARY_IP:?}" "${HB_HOST:?}" "${SITE_URL:?}"
: > failed.txt

try() { # try "<name>" <command...>
  local name="$1" i; shift
  for i in 1 2 3; do
    if "$@" >/dev/null 2>&1; then echo "OK    $name"; return 0; fi
    if [ "$i" -lt 3 ]; then sleep 10; fi
  done
  echo "FAIL  $name"; echo "$name" >> failed.txt
}

heartbeat_fresh() { # standby watchdog heartbeat must be < 300 s old and status OK
  local hb at
  hb=$(curl -fsS -m 15 -H "Host: $HB_HOST" "http://$SECONDARY_IP/__watchdog") || return 1
  at=$(printf '%s' "$hb" | python3 -c 'import json,sys; print(json.load(sys.stdin)["at"])') || return 1
  printf '%s' "$hb" | grep -q '"status": "OK"' || return 1
  [ $(( $(date +%s) - at )) -le 300 ]
}

site_host=$(printf '%s' "$SITE_URL" | sed -E 's#^https?://([^/]+).*#\1#')

try "主機網站（經 Cloudflare）" curl -fsS -m 15 -o /dev/null "$SITE_URL"
try "主機 HTTPS 直連"          curl -fsS -m 15 -o /dev/null --resolve "$site_host:443:$PRIMARY_IP" "$SITE_URL"
try "主機 SSH 埠"              timeout 10 bash -c "</dev/tcp/$PRIMARY_IP/22"
try "備機 SSH 埠"              timeout 10 bash -c "</dev/tcp/$SECONDARY_IP/22"
try "備機看門狗心跳"           heartbeat_fresh

python3 sites.py   # Jay's websites: home page + a few internal links (list in the SITES secret)

if [ "${FORCE_FAIL:-}" = "true" ]; then echo "FAIL  測試（故意失敗）"; echo "測試（故意失敗，請忽略）" >> failed.txt; fi
[ ! -s failed.txt ]
