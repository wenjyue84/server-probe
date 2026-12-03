#!/usr/bin/env python3
"""Compare this run's failures with the previous run's and keep a monthly tally.

In:  failed.txt (this run), prev.json (previous run's decrypted state, may be missing), FORCE_FAIL.
Out: state.json (next run's prev.json), msg.txt (WhatsApp text, empty = nothing changed),
     GITHUB_OUTPUT new_failures=true|false (true makes the run fail, which is what makes GitHub e-mail the owner).

A check's identity is its line without the trailing （reason）, so "HTTP 502" turning into "HTTP 504" is not a change.
State holds names and urls, so it only ever leaves this job encrypted. stdout prints counts only.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

MYT = timezone(timedelta(hours=8))
TEST_PREFIX = "測試"


def key(line):
    return re.sub(r"（[^（）]*）$", "", line).strip()


def main():
    now = datetime.now(MYT)
    month = now.strftime("%Y-%m")
    try:
        prev = json.load(open("prev.json", encoding="utf-8"))
    except Exception:
        prev = {}
    lines = []
    for ln in open("failed.txt", encoding="utf-8"):
        ln = ln.strip()
        if ln and ln not in lines:
            lines.append(ln)
    cur = {key(x): x for x in lines}
    before = {key(x): x for x in prev.get("failed", [])}
    new = [cur[k] for k in cur if k not in before]
    gone = [before[k] for k in before if k not in cur]
    still = [cur[k] for k in cur if k in before]

    tally = prev.get("tally", {})
    t = tally.setdefault(month, {"runs": 0, "bad_runs": 0, "tests": 0, "items": {}, "since": now.isoformat()})
    t["runs"] += 1
    if os.environ.get("FORCE_FAIL") == "true":
        t["tests"] += 1
    real = [k for k in cur if not k.startswith(TEST_PREFIX)]
    if real:
        t["bad_runs"] += 1
        for k in real:
            t["items"][k] = t["items"].get(k, 0) + 1
    tally = {m: tally[m] for m in sorted(tally)[-3:]}
    json.dump({"at": now.isoformat(), "failed": lines, "tally": tally}, open("state.json", "w", encoding="utf-8"),
              ensure_ascii=False)

    msg = ""
    if new or gone:
        stamp = now.strftime("%Y-%m-%d %H:%M")
        bullet = lambda xs: "\n".join("• " + x for x in xs)
        parts = []
        if new:
            parts.append(f"🔴 網站／伺服器探測（GitHub 外部）{stamp} MYT\n新出現的問題：\n{bullet(new)}")
        else:
            parts.append(f"{'🟡' if cur else '🟢'} 網站／伺服器探測（GitHub 外部）{stamp} MYT")
        if gone:
            parts.append(f"已恢復：\n{bullet(gone)}")
        if still:
            parts.append(f"仍未恢復：\n{bullet(still)}")
        if not cur:
            parts.append("目前全部正常。")
        if new:
            parts.append("主機掛掉時 WhatsApp 可能發不出來，GitHub 會另外寄 email。")
        run = f'{os.environ.get("GITHUB_SERVER_URL", "")}/{os.environ.get("GITHUB_REPOSITORY", "")}/actions/runs/' \
              f'{os.environ.get("GITHUB_RUN_ID", "")}'
        parts.append(f"紀錄：{run}")
        msg = "\n\n".join(parts)
    open("msg.txt", "w", encoding="utf-8").write(msg)

    print(f"previous={len(before)} now={len(cur)} new={len(new)} recovered={len(gone)} "
          f"month_runs={t['runs']} month_bad_runs={t['bad_runs']}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"new_failures={'true' if new else 'false'}\n")


if __name__ == "__main__":
    main()
