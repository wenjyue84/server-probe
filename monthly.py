#!/usr/bin/env python3
"""Monthly proof that the probe ran: how many runs, how many found a problem, and which checks failed.

Run counts come from the GitHub API (one query per MYT day, because a filtered query returns at most 1,000 runs).
Problem counts come from the tally that alert.sh keeps in the latest run's encrypted state (tally.json here).
Writes wa.txt (private detail, for WhatsApp) and report.md (counts only: it is committed to this public repo and
posted as an issue, which is what makes GitHub e-mail the owner).
Needs: MONTH (YYYY-MM, empty = last month in MYT), GH_TOKEN, GITHUB_REPOSITORY.
"""
import json
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

MYT = timezone(timedelta(hours=8))


def api(path):
    req = urllib.request.Request("https://api.github.com/" + path, headers={
        "Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def runs_on(repo, day):
    rng = f"{day}T00:00:00+08:00..{day}T23:59:59+08:00"
    out, page = [], 1
    while True:
        q = urllib.parse.urlencode({"created": rng, "per_page": 100, "page": page})
        data = api(f"repos/{repo}/actions/workflows/probe.yml/runs?{q}")
        out += data["workflow_runs"]
        if len(data["workflow_runs"]) < 100:
            return out
        page += 1


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    today = datetime.now(MYT).date()
    month = os.environ.get("MONTH", "").strip()
    if not month:
        month = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    y, m = map(int, month.split("-"))
    first = date(y, m, 1)
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    last = min(nxt - timedelta(days=1), today)

    sched = tests = ok = bad = 0
    d = first
    while d <= last:
        for r in runs_on(repo, d.isoformat()):
            if r["status"] != "completed":
                continue
            if r["event"] == "schedule":
                sched += 1
                ok += r["conclusion"] == "success"
            else:
                tests += 1
        d += timedelta(days=1)
    days = (last - first).days + 1

    try:
        tally = json.load(open("tally.json", encoding="utf-8")).get("tally", {}).get(month)
    except Exception:
        tally = None

    partial = "（月中，計到今天）" if last < nxt - timedelta(days=1) else ""
    lines = [f"📋 網站／伺服器探測月報 {month}{partial}（GitHub 外部，每 5 分鐘一次）",
             f"自動執行：{sched} 次，{days} 天內（平均每天 {sched / days:.0f} 次）"]
    if tests:
        lines.append(f"手動測試：{tests} 次")
    if tally is None:
        lines.append("問題統計：沒有資料（加密狀態讀不到），只能確定探測有在跑。")
        verdict = "沒有統計資料"
        pub_bad = "no data"
    else:
        since = tally.get("since", "")[:16].replace("T", " ")
        lines.append(f"統計開始：{since} MYT，共 {tally['runs']} 次檢查")
        if tally["bad_runs"] == 0:
            lines.append("結論：整個月全部正常 ✅（7 個網站首頁與內頁、2 台伺服器都沒出問題）")
            verdict = "all OK"
        else:
            lines.append(f"結論：有 {tally['bad_runs']} 次檢查發現問題 ⚠️")
            for k, n in sorted(tally["items"].items(), key=lambda kv: -kv[1]):
                lines.append(f"• {k}：{n} 次（約 {n * 5} 分鐘）")
            verdict = f"{tally['bad_runs']} runs found a problem"
        pub_bad = str(tally["bad_runs"])
    # A quiet month with almost no scheduled runs is not "all OK": the 5-minute schedule itself has stopped.
    # GitHub skips some runs at busy times, so warn below half of the 288 a day.
    if sched < days * 288 // 2:
        lines.append(f"⚠️ 自動探測次數太少（應約 {days * 288} 次，只有 {sched} 次）：排程可能被 GitHub 停用或延遲，"
                     f"請到 https://github.com/{repo}/actions 檢查。")
        verdict = f"WARNING only {sched} scheduled runs; " + verdict
    lines.append(f"這則訊息本身證明月報在運作。紀錄：https://github.com/{repo}/actions")
    open("wa.txt", "w", encoding="utf-8").write("\n".join(lines))

    open("report.md", "w", encoding="utf-8").write(
        f"# Probe report {month}{' (partial, to ' + last.isoformat() + ')' if partial else ''}\n\n"
        f"- Scheduled runs: {sched} over {days} days\n- Manual test runs: {tests}\n"
        f"- Runs that found a problem: {pub_bad}\n- Verdict: {verdict}\n\n"
        "Check names and addresses are not published here; the detail goes to the owner by WhatsApp.\n")
    open("title.txt", "w", encoding="utf-8").write(
        f"Probe report {month}: {sched} runs, {verdict}")
    print(f"month={month} scheduled={sched} tests={tests} verdict={verdict}")


if __name__ == "__main__":
    main()
