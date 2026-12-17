"""Local stand-in for Cloud Scheduler.

Cloud Scheduler calls an HTTP target on a cron schedule and adds the headers
X-CloudScheduler: true and X-CloudScheduler-JobName. This does the same on a fixed
interval so the service can be checked without a Google account. The real job is in
deploy/deploy.sh (cron "0 8 * * *", America/Santiago: every morning after the night).
"""
import argparse
import sys
import time
import urllib.request


def call(url: str, job: str) -> int:
    req = urllib.request.Request(url, data=b"", method="POST", headers={
        "X-CloudScheduler": "true", "X-CloudScheduler-JobName": job,
        "User-Agent": "Google-Cloud-Scheduler", "Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--every", type=float, default=60)
    p.add_argument("--first-after", type=float, default=20)
    p.add_argument("--job", default="cielo-nightly-refresh")
    p.add_argument("--count", type=int, default=0, help="stop after this many calls (0 = never)")
    a = p.parse_args()
    time.sleep(a.first_after)
    n = 0
    while True:
        try:
            status = call(a.url, a.job)
            print(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} POST {a.url} -> {status}", flush=True)
        except Exception as e:  # keep the timer alive, as Cloud Scheduler retries the next run
            print(f"call failed: {e}", file=sys.stderr, flush=True)
        n += 1
        if a.count and n >= a.count:
            break
        time.sleep(a.every)
