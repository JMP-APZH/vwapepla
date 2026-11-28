"""Acts of the CTM bodies, from the indexes of collectivitedemartinique.mq (scripts/ctm/sources.py LISTINGS).

One row per act as listed: number (YY-NNN-K, may be missing), title as published, a display title without the
"délib n°…" / "arrêté n°…" prefix, the CTM's download page. No session date, no vote, no topic: not in the index.
Names of private individuals (after Monsieur / Madame / M. / Mme…) are masked in the stored title (data minimisation,
GDPR); the full act stays on the CTM's page linked from each row. Companies and public bodies are kept.
"""
import re

BODY = {"ctm-deliberations-assemblee": "assemblee", "ctm-arretes-deliberes-ce": "conseil_executif",
        "ctm-arretes-president-ce": "president_ce", "ctm-arretes-president-assemblee": "president_assemblee"}
PREFIX = re.compile(r"^\s*(d[ée]lib(?:[ée]ration)?|arr[êe]t[ée](?:\s+d[ée]lib[ée]r[ée])?|ad|n°)?[\s.\-_]*(n\s*°|n°|no)?\s*"
                    r"[0-9]{2}\s*-\s*[0-9]{1,4}\s*-?\s*[0-9]*\s*[-–:]?\s*", re.I)


PERSON = re.compile(r"\b(Monsieur|Madame|Mademoiselle|MM\.|M\.|Mme|Mlle)\s+"
                    r"(?!le\b|la\b|les\b|l'|le |la )"  # "M. le Président": a function, not a name
                    r"(?:[A-ZÀ-ÖØ-Ý][A-Za-zÀ-ÖØ-öø-ÿ'’\-]*\.?\s*){1,4}", re.U)


def mask_people(title):
    masked = PERSON.sub(lambda m: f"{m.group(1)} [nom masqué] ", title)
    return re.sub(r"\s+([,.;:)])", r"\1", re.sub(r"\s{2,}", " ", masked)).strip()


# The Presidents' orders: "26-PCE-1290 Portant …", "Arrêté n°2026-PAM-17 Collège …".
# Published in many spellings: "26-PCE-1290", "2026-PCE-337", "25PCE1342", "25PCE 758", "26-PCE184", "AD25PCE743", "nt26-PCE-146" (stray letters before the number).
# Read at the start of the title only (a later number is usually an order being amended or repealed).
PREFIX_PRESIDENT = re.compile(r"^\s*(arr[êe]t[ée])?\s*(n\s*°|n°|no)?\s*[A-Za-z]{0,3}\s*(?:20)?(?P<yy>[0-9]{2})\s*-?\s*(?P<kind>PCE|PAM)"
                              r"\s*-?\s*(?P<n>[0-9]+)\s*[-–:]?\s*", re.I)


def president_number(title):
    """Canonical number of a President's order from its published title: "26-PCE-337", "2025-PAM-05"; None if absent."""
    m = PREFIX_PRESIDENT.match(title)
    if not m:
        return None
    kind = m["kind"].upper()
    return f"{m['yy']}-PCE-{m['n']}" if kind == "PCE" else f"20{m['yy']}-PAM-{m['n']}"


def act_year(number):
    """2026 from "26-PCE-1290", "2026-PAM-17" or "26-276-1"."""
    head = number.split("-", 1)[0]
    return int(head) if len(head) == 4 else 2000 + int(head[:2])


def display_title(title, number):
    """Published title without its leading act number; the published title is kept as is when nothing is removed."""
    prefix = PREFIX_PRESIDENT if number and re.search(r"-(PCE|PAM)-", number, re.I) else PREFIX
    t = prefix.sub("", title, count=1).strip() if number else title.strip()
    t = mask_people(t or title.strip())
    return t[:1].upper() + t[1:]


def build_acts(ds, rows, source_id):
    body = BODY[ds]
    out, seen = [], set()
    for r in rows:
        number = president_number(r["titre"]) if body.startswith("president") else (r["numero"].strip() or None)
        key = f"{body}:{number}" if number else f"{body}:wpdm-{r['wpdm_id'] or r['page_url']}"
        if key in seen:  # the same number listed twice (e.g. corrected title): keep the first, with a suffix for the next
            key = f"{key}:{r['wpdm_id']}"
        seen.add(key)
        out.append({"id": key, "body": body, "number": number, "year": act_year(number) if number else None,
                    "title": display_title(r["titre"], number),
                    "page_url": r["page_url"], "source_id": source_id})
    return out
