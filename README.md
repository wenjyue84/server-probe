# server-probe

Every 5 minutes GitHub Actions checks two servers from outside: the website through Cloudflare and straight to the box,
both ssh ports, and the standby watchdog heartbeat. Addresses and keys live in repository secrets; this repo holds no
server data.

- Anything down: the run fails, so GitHub e-mails the owner.
- State change (down / back up): one WhatsApp message through wa-hub (`alert.sh`).

Test: Actions -> probe -> Run workflow -> tick `force_fail`.

Secrets: `PRIMARY_IP`, `SECONDARY_IP`, `HB_HOST`, `SITE_URL`, `WAHUB_API`, `WAHUB_KEY`, `WA_FROM`, `WA_TO`.
