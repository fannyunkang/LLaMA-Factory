"""Locust closed-loop load test of the interview bank intake HTTP contract."""
from locust import HttpUser, between, task
from locust.env import Environment
import argparse
from datetime import datetime, timezone
import importlib.metadata
import itertools
import json
import math
from pathlib import Path
import time
from urllib.parse import urlsplit
import gevent
import psutil

COMPANY = "CUST-1001"
DOC = dict(type="collection", owner="杭州星河精密制造有限公司", number="PERF-001", signed=True, value="48")
BAD = dict(DOC, signed=False)
# submit count, expected HTTP status, final receipt validity, two-product delta
CASES = {
    "single": ([DOC], 200, True, [1, 1]),
    "unsigned": ([BAD], 200, False, [0, 0]),
    "corrected": ([BAD, DOC], 200, True, [1, 1]),
    "sixty": ([DOC] * 60, 200, True, [0, 0]),
    "over_limit": ([DOC] * 61, 400, None, []),
}
SEQUENCE = ["single", "unsigned", "corrected", "single", "corrected", "sixty", "over_limit"]
offsets = itertools.count()


def defect(result, name):
    docs, status, accepted, delta = CASES[name]
    if result.status_code != status:
        return f"预期 HTTP {status}，实际 {result.status_code}"
    data = result.json()
    if status == 400:
        return "" if "60" in data.get("error", "") else "缺少 60 份上限提示"
    receipt = data["receipts"][-1]
    products = data["products"]
    if data["customer"]["id"] != COMPANY or data["count"] != len(docs):
        return "企业或补件数量错误"
    if (not receipt["issues"]) != accepted or (
        not accepted and not any("签章" in s for s in receipt["issues"])
    ):
        return "材料判定或拒绝原因错误"
    if {p["id"] for p in products} != {"PROD-WC-001", "PROD-SCF-001"}:
        return "双产品身份错误"
    if [len(p["after"]) - len(p["before"]) for p in products] != delta:
        return "双产品材料增量错误"
    return ""


class BankUser(HttpUser):
    wait_time = between(0.5, 1.0)

    def on_start(self):
        self.index = next(offsets)
        self.client.trust_env = False

    @task
    def intake(self):
        name = SEQUENCE[self.index % len(SEQUENCE)]
        self.index += 1
        with self.client.post(
            "/api/bank/assess",
            name=name,
            timeout=10,
            catch_response=True,
            json={"company": COMPANY, "submissions": CASES[name][0]},
        ) as result:
            try:
                reason = defect(result, name)
            except (ValueError, KeyError, TypeError, IndexError) as exc:
                reason = "回执结构错误：" + type(exc).__name__
            if reason:
                result.failure(reason)
            else:
                result.success()


def percentile(values, q):
    values = sorted(values)
    return round(values[math.ceil(q * len(values)) - 1], 2) if values else None


def measure(host, users, seconds, warmup):
    env = Environment(user_classes=[BankUser], host=host)
    samples = []
    resources = []
    proc = next(
        (
            psutil.Process(c.pid)
            for c in psutil.net_connections(kind="tcp")
            if c.pid and c.status == "LISTEN" and c.laddr.port == urlsplit(host).port
        ),
        None,
    )
    runner = env.create_local_runner()
    start = None

    def record(name, response_time, exception, response, **kwargs):
        if start is None:
            return
        elapsed = time.monotonic() - start
        if elapsed < seconds:
            samples.append(
                dict(
                    s=round(elapsed, 3),
                    ms=round(response_time, 3),
                    case=name,
                    http=response.status_code,
                    error=str(exception) if exception else "",
                )
            )

    env.events.request.add_listener(record)
    try:
        runner.start(users, spawn_rate=users, wait=True)
        gevent.sleep(warmup)
        start = time.monotonic()
        psutil.cpu_percent()
        while (remaining := seconds - (time.monotonic() - start)) > 0:
            gevent.sleep(min(10, remaining))
            resources.append(
                dict(
                    s=round(time.monotonic() - start, 1),
                    hostCpuPct=psutil.cpu_percent(),
                    portalRssMiB=round(proc.memory_info().rss / 2**20, 1) if proc else None,
                )
            )
    finally:
        runner.quit()
    if not samples:
        raise RuntimeError("Locust did not record any requests")
    return dict(
        users=users,
        seconds=seconds,
        requests=len(samples),
        rps=round(len(samples) / seconds, 2),
        failed=sum(bool(r["error"]) for r in samples),
        p50=percentile([r["ms"] for r in samples], 0.5),
        p95=percentile([r["ms"] for r in samples], 0.95),
        resources=resources,
        samples=samples,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="http://127.0.0.1:8766")
    p.add_argument("--seconds", type=int, default=300)
    p.add_argument("--warmup", type=int, default=5)
    p.add_argument("--users", type=int, nargs="+", default=[1, 5, 10])
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists() or min(args.users) <= 0 or args.seconds <= 0 or args.warmup < 0:
        p.error("use a new output and positive load settings")
    report = dict(
        started=datetime.now(timezone.utc).isoformat(),
        locust=importlib.metadata.version("locust"),
        waitSeconds=[0.5, 1],
        warmup=args.warmup,
        profile=[],
    )
    for users in args.users:
        tier = measure(args.host, users, args.seconds, args.warmup)
        report["profile"].append(tier)
        print({k: v for k, v in tier.items() if k not in ("samples", "resources")}, flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as f:
        json.dump(report, f, ensure_ascii=False, separators=(",", ":"))
