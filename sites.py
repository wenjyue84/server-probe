#!/usr/bin/env python3
"""Check each website's home page and a few internal links found on it.

Sites come from the SITES secret, one per line: "<label> <home url>". An error is HTTP 404, any 5xx, or no answer
(after retries). Other codes (403 from a bot shield, 401, redirects followed to 200) count as up.

Logs of a public repo are public, so stdout shows only "site<n>" and counts. The full detail (label, url, reason in a
trailing （…）) goes to failed.txt, which the alert step sends by WhatsApp and stores only encrypted.
"""
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

LINKS_PER_SITE = 4
TIMEOUT = 20
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 server-probe"
# prisma-tech4u (NewPages host) serves a "Checking your browser" page until this cookie is set.
JS_COOKIE = "np_js_c=1"
SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".css", ".js", ".pdf", ".zip", ".mp4", ".xml",
            ".json", ".woff", ".woff2", ".ttf")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href)


def fetch(url, want_body=False):
    """Return (status, body). status 0 = no answer."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*", "Cookie": JS_COOKIE})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read(2_000_000).decode("utf-8", "replace") if want_body else ""
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def bad(status):
    return status == 0 or status == 404 or status >= 500


def check(url, tries, want_body=False):
    for i in range(tries):
        status, body = fetch(url, want_body)
        if not bad(status):
            return status, body
        if i < tries - 1:
            time.sleep(10)
    return status, body


def host_key(netloc):
    h = netloc.lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def internal_links(home, html):
    p = Links()
    try:
        p.feed(html)
    except Exception:
        pass
    base = urllib.parse.urlsplit(home)
    seen, out = {base.path.rstrip("/") or "/"}, []
    for href in p.hrefs:
        u = urllib.parse.urlsplit(urllib.parse.urljoin(home, href.strip()))
        if u.scheme not in ("http", "https") or host_key(u.netloc) != host_key(base.netloc):
            continue
        path = u.path.rstrip("/") or "/"
        if path in seen or path.lower().endswith(SKIP_EXT):
            continue
        seen.add(path)
        out.append(urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, u.query, "")))
        if len(out) == LINKS_PER_SITE:
            break
    return out


def probe_site(n, label, home):
    """Return (log lines, failure lines)."""
    tag = f"site{n}"
    status, html = check(home, 3, want_body=True)
    if bad(status):
        why = "無回應" if status == 0 else f"HTTP {status}"
        return [f"FAIL  {tag} 首頁"], [f"網站 {label} 首頁 {home}（{why}）"]
    links = internal_links(home, html)
    fails = []
    for link in links:
        s, _ = check(link, 2)
        if bad(s):
            why = "無回應" if s == 0 else f"HTTP {s}"
            fails.append(f"網站 {label} 內頁 {link}（{why}）")
    word = "OK  " if not fails else "FAIL"
    return [f"{word}  {tag} 首頁 OK，內頁 {len(links) - len(fails)}/{len(links)} OK"], fails


def main():
    sites = [ln.split() for ln in os.environ.get("SITES", "").splitlines() if ln.strip() and not ln.startswith("#")]
    if not sites:
        print("FAIL  網站清單（SITES secret 是空的）")
        with open("failed.txt", "a", encoding="utf-8") as f:
            f.write("網站清單（SITES secret 是空的）\n")
        return 1
    with ThreadPoolExecutor(max_workers=len(sites)) as ex:
        results = list(ex.map(lambda a: probe_site(a[0], *a[1][:2]), enumerate(sites, 1)))
    failed = []
    for log, fails in results:
        print("\n".join(log))
        failed += fails
    with open("failed.txt", "a", encoding="utf-8") as f:
        f.writelines(x + "\n" for x in failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
