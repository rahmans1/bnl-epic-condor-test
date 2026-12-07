#!/usr/bin/env python3
"""Summarise finished or running Condor runs of this repo from their logs.

  python3 run_summary.py RUN_DIR [RUN_DIR ...]      (--json FILE to save the table)

RUN_DIR is anything above the per-sample run directories (the ones holding
condor/, LOG/ and RECO/), for example out/<name>. One row per sample: the
directory under RUN_DIR that the run directories share. Needs only the
Python standard library, so it runs on the submit node.
"""
import sys, os, re, glob, json, statistics


def runs_under(top):
    for d, sub, _ in os.walk(top):
        if "condor" in sub and "RECO" in sub:
            sub[:] = []
            yield d


def read_run(run):
    r = dict(submitted=0, done=0, ok=0, evicted=0, held=0, mem=[], cpu=[], first="", last="")
    for lg in glob.glob(os.path.join(run, "condor", "*.log")):
        t = open(lg, errors="ignore").read()
        r["submitted"] += len(re.findall(r"^000 ", t, re.M))
        r["evicted"] += len(re.findall(r"^004 ", t, re.M))
        r["held"] += len(re.findall(r"^012 ", t, re.M))
        for e in re.findall(r"^005 .*?\n\.\.\.", t, re.M | re.S):
            r["done"] += 1
            r["ok"] += "return value 0)" in e
            m = re.search(r"Memory \(MB\)\s+:\s+(\d+)", e)
            if m: r["mem"].append(int(m.group(1)))
            m = re.search(r"Usr \d+ (\d+):(\d+):(\d+), Sys \d+ (\d+):(\d+):(\d+)\s+-\s+Run Remote Usage", e)
            if m:
                a = list(map(int, m.groups()))
                r["cpu"].append((a[0] * 3600 + a[1] * 60 + a[2] + a[3] * 3600 + a[4] * 60 + a[5]) / 3600)
        ts = re.findall(r"^\d{3} \(\S+\) (\S+ \S+)", t, re.M)
        if ts:
            r["first"] = min([x for x in (r["first"], min(ts)) if x]); r["last"] = max(r["last"], max(ts))
    reco = glob.glob(os.path.join(run, "RECO", "*.root"))
    r["reco_files"] = len(reco); r["reco_gb"] = sum(os.path.getsize(f) for f in reco) / 1e9
    env = os.path.join(run, "run.env")
    r["env"] = dict(l.strip().split("=", 1) for l in open(env) if "=" in l and not l.startswith("#")) if os.path.exists(env) else {}
    return r


def main():
    args = sys.argv[1:]; out = None
    if "--json" in args:
        i = args.index("--json"); out = args[i + 1]; del args[i:i + 2]
    rows = {}
    for top in args:
        runs = list(runs_under(top))
        # a sample is the first directory under RUN_DIR; a run directly at RUN_DIR is its own sample
        for run in runs:
            rel = os.path.relpath(run, top).split(os.sep)
            key = os.path.join(top, rel[0]) if rel[0] not in (".", "FILE", "SINGLE") else os.path.join(top, *rel[:2])
            rows.setdefault(key, []).append(read_run(run))
    table = []
    for key, rr in sorted(rows.items()):
        mem = sum((r["mem"] for r in rr), []); cpu = sum((r["cpu"] for r in rr), [])
        s = lambda k: sum(r[k] for r in rr)
        env = rr[0]["env"]
        table.append(dict(sample=key, runs=len(rr), submitted=s("submitted"), done=s("done"), ok=s("ok"), failed=s("done") - s("ok"),
                          not_done=s("submitted") - s("done"), evicted=s("evicted"), held=s("held"), reco_files=s("reco_files"),
                          reco_gb=round(s("reco_gb"), 1), mem_median_mb=statistics.median(mem) if mem else None, mem_max_mb=max(mem) if mem else None,
                          cpu_median_h=round(statistics.median(cpu), 2) if cpu else None, cpu_total_h=round(sum(cpu)) if cpu else None,
                          first=min(r["first"] for r in rr if r["first"]) if any(r["first"] for r in rr) else "", last=max(r["last"] for r in rr),
                          release=env.get("DETECTOR_VERSION"), beams=env.get("DETECTOR_BEAMS") or f'{env.get("EBEAM")}x{env.get("PBEAM")}',
                          events_per_job=env.get("SIGNAL_BLOCK") or env.get("FRAMES"), signal_file=env.get("SIGNAL_FILE")))
    for t in table:
        print(f'{os.path.basename(t["sample"]):44s} jobs {t["done"]}/{t["submitted"]} ok {t["ok"]} failed {t["failed"]} not done {t["not_done"]} '
              f'reco {t["reco_files"]} ({t["reco_gb"]} GB) mem {t["mem_median_mb"]}/{t["mem_max_mb"]} MB cpu {t["cpu_median_h"]} h/job, {t["cpu_total_h"]} h '
              f'{t["release"]} {t["beams"]} last {t["last"]}')
    tot = lambda k: sum(t[k] or 0 for t in table)
    print(f'TOTAL samples {len(table)} jobs {tot("done")}/{tot("submitted")} ok {tot("ok")} reco {tot("reco_files")} ({tot("reco_gb"):.0f} GB) cpu {tot("cpu_total_h")} h')
    if out: json.dump(table, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()
