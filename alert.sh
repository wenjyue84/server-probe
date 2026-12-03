#!/usr/bin/env bash
# WhatsApp alert through wa-hub, only when the set of failing checks changes (a new problem, or a recovery), so an
# outage sends 2 messages, not one every 5 minutes. The run fails (and GitHub e-mails the owner) only when a new
# problem appears, so the e-mail is on change too.
# State is carried from run to run as an artifact encrypted with STATE_KEY: the repo is public and the state holds
# site urls. Needs: WAHUB_API (base URL), WAHUB_KEY, WA_FROM (instance), WA_TO, STATE_KEY, GH_TOKEN.
set -u
rm -rf prev prev.json

# Previous finished run of this workflow (not this one).
prev_id=$(gh run list -R "$GITHUB_REPOSITORY" --workflow probe.yml --limit 10 --json databaseId,status,conclusion \
  --jq "[.[] | select(.status==\"completed\" and .databaseId != $GITHUB_RUN_ID and (.conclusion==\"success\" or .conclusion==\"failure\"))][0].databaseId // empty")
if [ -n "$prev_id" ] && gh run download "$prev_id" -R "$GITHUB_REPOSITORY" -n state -D prev >/dev/null 2>&1 \
   && openssl enc -d -aes-256-cbc -pbkdf2 -pass env:STATE_KEY -in prev/state.enc -out prev.json 2>/dev/null; then
  echo "previous state: loaded"
else
  echo "previous state: none (first run, or artifact expired)"; rm -f prev.json
fi

python3 state.py || exit 1
openssl enc -aes-256-cbc -pbkdf2 -salt -pass env:STATE_KEY -in state.json -out state.enc
rm -f state.json prev.json

[ -s msg.txt ] || { echo "no change, no WhatsApp"; exit 0; }
body=$(python3 -c 'import json,os,sys; print(json.dumps({"instance":os.environ["WA_FROM"],"to":os.environ["WA_TO"],"text":sys.stdin.read(),"source":"server-probe"}))' < msg.txt)
code=$(curl -s -m 30 -o /dev/null -w '%{http_code}' -X POST "$WAHUB_API/api/send" \
  -H "x-api-key: $WAHUB_KEY" -H 'content-type: application/json' --data-binary "$body")
echo "WhatsApp send HTTP $code"
[ "$code" = "200" ] || echo "::warning::WhatsApp alert not sent (HTTP $code); GitHub e-mail still goes out on a new problem"
exit 0
