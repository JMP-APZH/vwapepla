"""Délégations and designations of CTM elected members (data/ctm/portfolios.yaml -> table ctm_portfolios).

Transcribed by hand from the Presidents' scanned orders. One row per order and person (an order may name several).
Rows carry person_id + seat_id (stable keys) rather than mandates.id (an identity column, unknown at build time).
Checks, returned as errors:
- the order is in the President's orders index (ctm_president_acts) and its PDF is archived (job ctm-arrete-<number>);
- the person holds the stated seat on start_date (core mandates);
- dates are ordered, kind and competence tags are known, every row has a quote.
"""
import datetime

import yaml

KINDS = {"delegation_fonction", "interim", "presidence_seance", "designation"}
TAGS = {str(c) for c in range(9)}  # M57 function codes, as in ctm_functional_actuals


def _date(v):
    return v if isinstance(v, datetime.date) or v is None else datetime.date.fromisoformat(str(v))


def _holds(mandates, person, seat, day):
    for m in mandates:
        if m["person_id"] == person and m["seat_id"] == seat:
            start, end = _date(m["start_date"]), _date(m.get("end_date"))
            if start <= day and (end is None or day <= end):
                return True
    return False


def read_portfolios(path, manifest, president_acts, mandates, sid):
    rows, errors = [], []
    numbers = {a["number"]: a for a in president_acts if a["number"]}
    for e in yaml.safe_load(path.read_text(encoding="utf-8"))["portfolios"]:
        act, job = e["id"], f"ctm-arrete-{e['id'].lower()}"
        where = f"portfolios.yaml {act}"
        if act not in numbers:
            errors.append(f"{where}: not in the President's orders index")
            continue
        if job not in manifest:
            errors.append(f"{where}: PDF not archived ({job})")
            continue
        start, end = _date(e["start_date"]), _date(e.get("end_date"))
        if e["kind"] not in KINDS:
            errors.append(f"{where}: unknown kind {e['kind']!r}")
        if not set(e["competence_tags"]) <= TAGS:
            errors.append(f"{where}: unknown competence tags {sorted(set(e['competence_tags']) - TAGS)}")
        if end is not None and end < start:
            errors.append(f"{where}: ends before it starts")
        if not e.get("quote"):
            errors.append(f"{where}: no quote")
        people = e["person_id"] if isinstance(e["person_id"], list) else [e["person_id"]]
        for person in people:
            if not _holds(mandates, person, e["seat"], start):
                errors.append(f"{where}: {person} holds no {e['seat']} mandate on {start}")
            rows.append({"id": f"{act}:{person}", "person_id": person, "seat_id": e["seat"], "kind": e["kind"],
                         "label_fr": e["label_fr"], "competence_tags": e["competence_tags"],
                         "start_date": start.isoformat(), "end_date": end.isoformat() if end else None,
                         "act_number": act, "source_url": numbers[act]["page_url"], "source_id": sid(job),
                         "checked": bool(e.get("checked"))})
    return rows, errors
