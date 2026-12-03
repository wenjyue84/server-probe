#!/usr/bin/env bash
# WhatsApp alert through wa-hub, only when the state changes (up -> down, down -> up), so an outage sends 2 messages,
# not one every 5 minutes. E-mail comes from GitHub itself: the job fails while anything is down.
# Needs: PROBE_RC, WAHUB_API (base URL), WAHUB_KEY, WA_FROM (instance), WA_TO, GH_TOKEN.
set -u
now=$([ "$PROBE_RC" = "0" ] && echo up || echo down)

# Previous finished run of this workflow (not this one): success = up, failure = down.
prev=$(gh run list -R "$GITHUB_REPOSITORY" --workflow probe.yml --limit 10 --json databaseId,status,conclusion \
  --jq "[.[] | select(.status==\"completed\" and .databaseId != $GITHUB_RUN_ID and (.conclusion==\"success\" or .conclusion==\"failure\"))][0].conclusion // \"success\"")
prev=$([ "$prev" = "failure" ] && echo down || echo up)
echo "previous=$prev now=$now"

[ "$prev" = "$now" ] && { echo "no change, no WhatsApp"; exit 0; }

stamp=$(TZ=Asia/Kuala_Lumpur date '+%Y-%m-%d %H:%M')
if [ "$now" = "down" ]; then
  text=$(printf '🔴 伺服器探測（GitHub 外部）%s MYT\n失敗項目：\n%s\n\n主機掛掉時 WhatsApp 可能發不出來，GitHub 會另外寄 email。\n紀錄：%s/%s/actions/runs/%s' \
    "$stamp" "$(sed 's/^/• /' failed.txt)" "$GITHUB_SERVER_URL" "$GITHUB_REPOSITORY" "$GITHUB_RUN_ID")
else
  text=$(printf '🟢 伺服器探測（GitHub 外部）%s MYT\n兩台伺服器全部恢復正常。' "$stamp")
fi

body=$(python3 -c 'import json,os,sys; print(json.dumps({"instance":os.environ["WA_FROM"],"to":os.environ["WA_TO"],"text":sys.stdin.read(),"source":"server-probe"}))' <<<"$text")
code=$(curl -s -m 30 -o /dev/null -w '%{http_code}' -X POST "$WAHUB_API/api/send" \
  -H "x-api-key: $WAHUB_KEY" -H 'content-type: application/json' --data-binary "$body")
echo "WhatsApp send HTTP $code"
[ "$code" = "200" ] || echo "::warning::WhatsApp alert not sent (HTTP $code); GitHub e-mail still goes out"
exit 0
