# server-probe

Every 5 minutes GitHub Actions checks, from outside:

- two servers: the website through Cloudflare and straight to the box, both ssh ports, the standby watchdog heartbeat
  (`probe.sh`);
- the owner's websites: each home page and the first few internal links found on it (`sites.py`). An error is HTTP
  404, any 5xx, or no answer after retries.

Addresses, the site list and keys live in repository secrets; this repo holds no server data, and the logs print check
names and counts only.

- A new problem: the run fails, so GitHub e-mails the owner, and one WhatsApp goes out through wa-hub.
- A recovery: one WhatsApp. Nothing is sent while the state stays the same (`alert.sh`, `state.py`).
- State passes from run to run as an artifact encrypted with `STATE_KEY` (it holds site urls).
- 1st of each month, 09:00 MYT (`monthly.yml`, `monthly.py`): one WhatsApp and one e-mail (a closed issue that
  mentions the owner) with last month's run count and problems, and a counts-only report in `reports/`.

Test: Actions -> probe -> Run workflow -> tick `force_fail` (the next scheduled run sends the recovery).
Actions -> monthly -> Run workflow (optionally with a month) sends the report now.

Secrets: `PRIMARY_IP`, `SECONDARY_IP`, `HB_HOST`, `SITE_URL`, `SITES` (one `<label> <url>` per line), `STATE_KEY`,
`WAHUB_API`, `WAHUB_KEY`, `WA_FROM`, `WA_TO`.
