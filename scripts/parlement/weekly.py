"""Weekly rebuild of the parlement domain (JM, 5 Nov 2026, Q10): download → build → load → prune, one step at a time.

Current terms only (JM, 28 Nov 2026): the XIVth-XVIth legislatures are closed and already online (loaded 7 Nov 2026);
the AN archive server cut their archives on every run from 16 to 22 Nov 2026. Their archives are no longer fetched and
their rows stay online as loaded (scripts/parlement/scope.py). A full rebuild of every legislature is a local run
(scripts/parlement/README.md).
- Downloads, each job in its own process (`download_sources.py --only <job>`), amendments last: every current-term job.
- Guard (nothing online is lost):
  (a) before the build: every closed legislature must already be online (AN scrutins of XIV-XVI, amendments of XIV and
      XVI, the « pas encore chargés » gap of the XVth amendments); otherwise stop (exit 1): a full rebuild is needed;
  (b) the closed-legislature rows online are counted per table before the load,
  (c) and again after the prune: any difference stops the run (exit 1) and names the tables.
- build.py --current-only: its checks stop the run (exit 1) before anything is loaded.
- load_supabase.py --domain parlement, then prune.py --current-only (B2's own stale current-term rows only).
A failed download does not stop the run: the build uses the previous file of that job (its own retrieval date stays on
the cards). A failed download makes the run exit 1 at the end, so it shows (GitHub Actions emails the owner).

Run: python -I scripts/parlement/weekly.py [--dry-run] [--download-only | --skip-download]
  --dry-run        print the jobs and the guard's checks (a) and (b), download and write nothing
  --download-only  downloads only (CI step 1: the cache of data/raw/parlement is saved after it, even if a later step
                   fails); the failed jobs are kept in data/raw/parlement/weekly-failed.json for step 2
  --skip-download  guard, build, load, prune on the files already there (CI step 2)
"""
import json, pathlib, subprocess, sys, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "parlement"))
import scope  # noqa: E402

RAW = ROOT / "data" / "raw" / "parlement"
FAILED = RAW / "weekly-failed.json"
PY = [sys.executable, "-I"]
# parl_* tables and the column counted (scripts/parlement/tables.py); closed-legislature rows are found by source_id
PARL = {"parl_mandate_details": "id", "parl_organes": "id", "parl_memberships": "id", "parl_texts": "id",
        "parl_scrutins": "id", "parl_votes": "scrutin_id", "parl_amendments": "id", "parl_questions": "id",
        "parl_interest_declarations": "id", "parl_interest_items": "id", "parl_data_gaps": "id"}
XV_AMEND_GAP = "an-15-amendements-non-charges"  # stated gap with no source_id (the archive never arrived)


def jobs():
    sys.path.insert(0, str(ROOT / "scripts" / "core"))
    import download_sources  # noqa: E402
    return [j["id"] for j in download_sources.load_jobs("parlement")]


def run(*args):
    print(f"\n$ {' '.join(args)}", flush=True)
    return subprocess.run([*PY, *args], cwd=ROOT).returncode


def public_env():
    vals = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"')
    return vals["NEXT_PUBLIC_SUPABASE_URL"].rstrip("/"), vals["NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"]


def count(query):
    """Rows online for a PostgREST query (public read, exact count, one row fetched at most)."""
    base, key = public_env()
    req = urllib.request.Request(f"{base}/rest/v1/{query}&limit=1", headers={"apikey": key, "Prefer": "count=exact"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return int(r.headers["Content-Range"].split("/")[-1])


def closed_online():
    """Guard (a): every closed legislature already online. Returns what is missing."""
    missing = []
    for leg in scope.CLOSED_LEGS:
        if not count(f"parl_scrutins?select=id&chamber=eq.AN&legislature=eq.{leg}"):
            missing.append(f"scrutins {leg}")
        if leg == "15":
            if not count(f"parl_data_gaps?select=id&id=eq.{XV_AMEND_GAP}"):
                missing.append(f"gap {XV_AMEND_GAP}")
        elif not count(f"parl_amendments?select=id&chamber=eq.AN&legislature=eq.{leg}"):
            missing.append(f"amendments {leg}")
    return missing


def closed_counts():
    """Guards (b) and (c): closed-legislature rows online per table (closed source_id, plus the XVth amendments gap)."""
    ids = {j for j in jobs() if scope.closed(j)}
    inlist = urllib.parse.quote(",".join(f'"{i}"' for i in sorted(ids)), safe=",")
    out = {t: count(f"{t}?select={k}&source_id=in.({inlist})") for t, k in PARL.items()}
    out["parl_data_gaps"] += count(f"parl_data_gaps?select=id&id=eq.{XV_AMEND_GAP}")
    return out


def download(todo, dry):
    failed = []
    for j in todo:
        if not dry and run("scripts/core/download_sources.py", "--domain", "parlement", "--only", j) != 0:
            failed.append(j)
    return failed


def main():
    dry = "--dry-run" in sys.argv
    todo = [j for j in jobs() if not scope.closed(j)]
    todo.sort(key=lambda j: "amendements" in j)  # stable: amendments last, otherwise the JOBS order
    print("jobs:", ", ".join(todo))
    print("not fetched (closed legislatures, kept online as loaded):", ", ".join(j for j in jobs() if scope.closed(j)))
    if "--skip-download" in sys.argv:
        failed = json.loads(FAILED.read_text(encoding="utf-8")) if FAILED.exists() else []
    else:
        failed = download(todo, dry)
        if not dry:
            RAW.mkdir(parents=True, exist_ok=True)
            FAILED.write_text(json.dumps(failed), encoding="utf-8")
        if "--download-only" in sys.argv:
            print(f"\ndownloads done; failed: {', '.join(failed) or 'none'}")
            return
    failed = [j for j in failed if not scope.closed(j)]  # an older weekly-failed.json may list closed archives
    missing = closed_online()
    print(f"guard (a): closed legislatures online: {'MISSING ' + ', '.join(missing) if missing else 'all'}")
    if missing:
        sys.exit(f"stopped before the build: {', '.join(missing)} not online. The weekly run rebuilds the current "
                 "terms only: load the closed legislatures with a local full rebuild first (scripts/parlement/README.md)")
    before = closed_counts()
    print("guard (b): closed-legislature rows online:", before)
    if dry:
        return
    for step in (["scripts/parlement/build.py", "--current-only"], ["scripts/core/load_supabase.py", "--domain", "parlement"],
                 ["scripts/parlement/prune.py", "--current-only"]):
        if run(*step) != 0:
            sys.exit(f"stopped at {step[0]}" + (f" (downloads failed: {', '.join(failed)})" if failed else ""))
    after = closed_counts()
    changed = {t: (before[t], after[t]) for t in before if before[t] != after[t]}
    if changed:
        sys.exit(f"guard (c): closed-legislature rows changed online (before, after): {changed}")
    print("guard (c): closed-legislature rows unchanged")
    if failed:
        sys.exit(f"done, but downloads failed (previous file used): {', '.join(failed)}")
    print("\ndone")


if __name__ == "__main__":
    main()
