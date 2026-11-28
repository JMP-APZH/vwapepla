"""Recueils des actes administratifs (RAA) of the préfecture de la Martinique: list of the acts, from the table of contents
(« Sommaire ») of each bulletin published on martinique.gouv.fr. Standard library + pypdf.

The site has one folder per year (raa-2026, archives/raa-2025, archives/raap-2016 …), with sub-folders (regular and
special editions, sometimes one per month). Since the site moved to Drupal (between 17 and 28 Nov 2026) paths are lower
case and the PDFs are under /sites/default/files/contenu/telechargement/ (same file ids as before); before, paths were
capitalised and listings had pages of 10 (« (offset)/10 »). `crawl` follows every link under a year's
folder and collects the PDF links with their published date and size.

Each PDF is downloaded once (fetching.fetch: complete or nothing), its first pages read for the Sommaire, then deleted:
only the list of acts is kept, in a per-bulletin cache (data/raw/prefet/raa/cache/<n>.json) so a re-run downloads only
new bulletins. The bulletins themselves stay on the préfecture's site (each act links to its PDF and page).
"""
import html, json, pathlib, re, tempfile, time, urllib.parse, urllib.request

SITE = "https://www.martinique.gouv.fr"
ROOT_PATH = "/publications/recueils-des-actes-administratifs-publies"
UA = {"User-Agent": "Mozilla/5.0 (vwapepla.org civic transparency; contact vwapepla.org@gmail.com)"}
PDF_LINK = re.compile(r'href="((?:/sites/default/files)?/contenu/telechargement/[^"]+?\.pdf)"(.*?)</a>', re.S)
META = re.compile(r"PDF\s*-\s*([\d,.]+)\s*([KMG]o|[KMG]b)\s*-\s*(\d\d/\d\d/\d{4})", re.I)
OLD_PDF = SITE + "/contenu/telechargement/"  # links of the old site: 404 since the move to Drupal
NEW_PDF = SITE + "/sites/default/files/contenu/telechargement/"


def current_pdf_url(url):
    """A bulletin link read before the site moved -> its address now (same path under /sites/default/files)."""
    return NEW_PDF + url[len(OLD_PDF):] if url and url.startswith(OLD_PDF) else url


# The site cuts off clients that ask too fast (seen on 5 Nov 2026: blocked for minutes after ~200 quick page loads;
# on 9 Nov a whole year failed on one listing page). So: one request at a time, PAUSE seconds between requests, long
# waits when it stops answering, listing pages of past years kept on disk (a re-run does not ask for them again), and a
# page or bulletin that still fails is skipped, the year finished, then reported as incomplete (re-run to complete it).
PAUSE = 4.0
BACKOFF = (30, 60, 120, 300, 600)  # seconds


def patient(call, what):
    """Run `call()`; when the site stops answering, wait BACKOFF[i] seconds and try again."""
    for i, wait in enumerate((*BACKOFF, None)):
        try:
            result = call()
            time.sleep(PAUSE)
            return result
        except Exception as e:  # noqa: BLE001 — connection dropped or refused: back off, then give up loudly
            if wait is None or getattr(e, "code", None) == 404:  # a missing page does not come back by waiting
                raise
            print(f"     site not answering ({type(e).__name__}) on {what}: waiting {wait} s")
            time.sleep(wait)


def get(url):
    def call():
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
            return r.read().decode("utf-8", "replace")
    return patient(call, url)


def download(url, dest, resumes=10):
    """One bulletin, with our User-Agent (the site drops Python's default one), checked against Content-Length.
    The site ends long transfers early (4.4 MB bulletin cut at 1.9 MB, 5 Nov 2026): a short read is resumed with an
    HTTP Range request from the last byte. Still incomplete: raises, so `patient` retries and nothing is parsed."""
    dest = pathlib.Path(dest)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900) as r, open(dest, "wb") as f:
        expected = r.headers.get("Content-Length")
        final = r.geturl()
        while chunk := r.read(1 << 20):
            f.write(chunk)
    if not (expected and expected.isdigit()):
        return
    size = int(expected)
    for _ in range(resumes):
        got = dest.stat().st_size
        if got >= size:
            break
        time.sleep(PAUSE)
        req = urllib.request.Request(final, headers={**UA, "Range": f"bytes={got}-"})
        with urllib.request.urlopen(req, timeout=900) as r, open(dest, "ab") as f:
            if r.status != 206:
                raise OSError(f"incomplete download ({got} of {size} bytes) and the server does not resume")
            while chunk := r.read(1 << 20):
                f.write(chunk)
    if dest.stat().st_size != size:
        raise OSError(f"incomplete download: {dest.stat().st_size} of {size} bytes")


def year_folders():
    """{year: folder path} from the RAA home page and its archives."""
    out = {}
    for page in (ROOT_PATH, ROOT_PATH + "/archives"):
        for href in re.findall(r'href="(' + re.escape(ROOT_PATH) + r'/[^"]+)"', get(SITE + page), re.I):
            m = re.search(r"/(?:R\.?A\.?A\.?P?)-(\d{4})$", href, re.I)
            if m:
                out[int(m[1])] = href
    return out


def listing(path, page_cache=None):
    """One listing page; kept in `page_cache` (a folder) when given, so a re-run reads it from disk."""
    cached = page_cache / (re.sub(r"[^a-zA-Z0-9_-]", "_", path)[-150:] + ".html") if page_cache else None
    if cached and cached.exists():
        return cached.read_text(encoding="utf-8")
    s = get(SITE + urllib.parse.quote(path, safe="/()%"))
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_text(s, encoding="utf-8")
    return s


MONTHS = ("janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre",
          "decembre")
MONTH_PAGE = re.compile(r"^(?P<parent>.+)/(?:" + "|".join(MONTHS) + r")-(?P<year>\d{4})$")


def crawl(folder, page_cache=None):
    """Every PDF under `folder`: ([{url, name, size_mb, published (YYYY-MM-DD), page}] deduplicated by URL,
    [listing pages that could not be read]).
    When a folder has month pages (« …/raap/aout-2017 »), the twelve months of that year are tried too: the Drupal site
    has pages that no index links to (janvier-2017 and fevrier-2017, 25 bulletins, 28 Nov 2026). A tried month that does
    not exist (404) is skipped quietly."""
    seen, todo, pdfs, failed, tried = set(), [folder], {}, [], set()
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        try:
            s = listing(path, page_cache)
        except Exception as e:  # noqa: BLE001 — site still refusing after the waits: skip the page, report it
            if not (path in tried and getattr(e, "code", None) == 404):
                failed.append(f"{path}: {type(e).__name__}")
            continue
        for href, rest in PDF_LINK.findall(s):
            m = META.search(html.unescape(re.sub(r"<[^>]+>", " ", rest)))
            url = SITE + urllib.parse.quote(html.unescape(href), safe="/%")  # 2016 names: « RAA - N° 02-2016-016.pdf »
            url = current_pdf_url(url)
            if url not in pdfs:
                size = float(m[1].replace(",", ".")) * {"k": 1 / 1024, "m": 1, "g": 1024}[m[2][0].lower()] if m else None
                d = m[3] if m else None
                pdfs[url] = {"url": url, "name": urllib.parse.unquote(html.unescape(href).rsplit("/", 1)[-1]), "size_mb": size,
                             "published": f"{d[6:]}-{d[3:5]}-{d[:2]}" if d else None, "page": SITE + path}
        for href in re.findall(r'href="(' + re.escape(folder) + r'/[^"#?]*)"', s):
            href = html.unescape(href)
            if href not in seen:
                todo.append(href)
            m = MONTH_PAGE.match(href)
            if m:
                for month in MONTHS:
                    probe = f"{m['parent']}/{month}-{m['year']}"
                    if probe not in seen and probe not in todo:
                        tried.add(probe)
                        todo.append(probe)
    return list(pdfs.values()), failed


# --- Sommaire --------------------------------------------------------------------------------------------------------
# Lines look like:  « R02-2026-10-30-00005 - Arrêté autorisation drones DTPN (3 pages) Page 3 »
# preceded by the service: « Préfecture de la Martinique / Cabinet du Préfet ». Titles may wrap over several lines.
ACT = re.compile(r"^(?P<id>R02-\d{4}-\d\d-\d\d-\d{3,5})\s*-\s*(?P<title>.+?)\s*\((?P<pages>\d+)\s*pages?\)\s*Page\s*(?P<page>\d+)\s*$")
ACT_START = re.compile(r"^R02-\d{4}-\d\d-\d\d-\d{3,5}\s*-")  # 3 digits in 2016, 5 later


def sommaire(pdf_path, max_pages=40):
    """Acts listed in the bulletin's Sommaire: [{act_id, act_date, service, title, pages, page}]."""
    from pypdf import PdfReader
    reader = PdfReader(str(pdf_path))
    lines, started = [], False
    for p in reader.pages[1:max_pages]:
        try:
            text = p.extract_text() or ""
        except Exception:  # noqa: BLE001 — a broken page: skip it, the act count check reports gaps
            continue
        if not started and "Sommaire" not in text:
            continue
        started = True
        if re.search(r"^\s*Préfecture de la Martinique\s*\nR02-\d{4}", text) and "Sommaire" not in text:
            break  # first act page: the Sommaire is over
        lines += [line.strip() for line in text.splitlines() if line.strip()]
    acts, service, buf = [], None, ""
    for line in lines:
        if line == "Sommaire" or re.fullmatch(r"\d+", line):
            continue
        if ACT_START.match(line) or buf:
            buf = f"{buf} {line}".strip() if buf else line
            m = ACT.match(buf)
            if m:
                d = m["id"][4:14]
                acts.append({"act_id": m["id"], "act_date": d, "service": service, "title": m["title"].strip(),
                             "pages": int(m["pages"]), "page": int(m["page"])})
                buf = ""
            elif len(buf) > 600:  # not an act line after all
                buf = ""
            continue
        service = line  # a heading line between acts = the issuing service
    return acts


# Bulletins whose file name has no number: the number printed on the cover (« N°R02-2023-169 », read 28 Nov 2026).
COVER_NUMBERS = {"20939/166551/file/RAA%2002-2023.pdf": "2023-0169"}


def bulletin_number(name, url=None):
    """'recueil-r02-2026-374-…', 'RAA - N° 02-2016-016.pdf' or 'RAA-2022-322.pdf' -> '2026-0374', '2016-0016',
    '2022-0322'; a file name with no number -> the cover's number from COVER_NUMBERS, else None."""
    if url and url.split("/telechargement/")[-1] in COVER_NUMBERS:
        return COVER_NUMBERS[url.split("/telechargement/")[-1]]
    name = urllib.parse.unquote(name)
    m = re.search(r"r?0?2-(\d{4})-(\d+)", name, re.I) or re.search(r"\bRAA-(20\d\d)-(\d{1,3})\.pdf$", name, re.I)
    return f"{m[1]}-{int(m[2]):04d}" if m else None


def read_bulletin(b, pdf):
    """Download a bulletin and read its Sommaire -> (acts, None), or (None, flaw) when the site's own file is empty or
    unreadable by pypdf after a second download (2024-533: 0 bytes; 2017-136: ends mid-stream; 16 and 28 Nov 2026).
    Network failures raise (the year is then reported incomplete)."""
    from pypdf.errors import PdfReadError
    for attempt in (1, 2):
        if attempt == 2:
            time.sleep(PAUSE)
        patient(lambda: download(b["url"], pdf), b["name"])
        if not pdf.stat().st_size:
            flaw = "fichier vide sur le site (0 octet, lu deux fois)"
            continue
        try:
            return sommaire(pdf), None
        except PdfReadError:
            flaw = "fichier endommagé sur le site (illisible, lu deux fois)"
    return None, flaw


def index_year(year, folder, cache_dir, log=print):
    """Acts of one year's bulletins (cached per bulletin). Returns (acts, bulletins, problems).
    Raises after going through the whole year if a listing page or a bulletin could not be read: the year is then not
    recorded as done, and a re-run completes it (pages of past years and bulletins already read come from disk)."""
    import datetime
    cache_dir.mkdir(parents=True, exist_ok=True)
    past = year < datetime.date.today().year  # a past year's listing pages no longer change
    # Listing pages of the Drupal site in their own folder: Windows file names ignore case, so the new lower-case paths
    # would read the old site's pages kept in « pages/ » (28 Nov 2026).
    bulletins, failed = crawl(folder, cache_dir.parent / "pages-drupal" if past else None)
    if not bulletins:
        raise RuntimeError(f"RAA {year}: no bulletin found under {folder} (site changed?)" +
                           "".join("\n  " + f for f in failed))
    acts, problems, unread = [], [], list(failed)
    for b in sorted(bulletins, key=lambda b: b["url"]):
        key = re.sub(r"[^a-zA-Z0-9_-]", "_", b["url"].split("/telechargement/")[-1])[:150]
        cached = cache_dir / f"{key}.json"
        if cached.exists():
            found = json.loads(cached.read_text(encoding="utf-8"))
        else:
            with tempfile.TemporaryDirectory() as tmp:
                pdf = pathlib.Path(tmp) / "raa.pdf"
                try:
                    found, flaw = read_bulletin(b, pdf)
                except Exception as e:  # noqa: BLE001 — one unreadable bulletin must not stop the year
                    unread.append(f"{b['name']}: {e}")
                    continue
                if flaw:  # the site's own file is empty or damaged: reported, not cached (a re-run asks again)
                    problems.append(f"{b['name']}: {flaw}")
                    continue
            cached.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
            log(f"     {b['name']}: {len(found)} acts")
        if not found:
            problems.append(f"{b['name']}: no act found in the Sommaire")
        for a in found:
            acts.append({**a, "bulletin": bulletin_number(b["name"], b["url"]) or b["name"], "published": b["published"],
                         "pdf_url": b["url"], "listing_page": b["page"]})
    if unread:
        raise RuntimeError(f"RAA {year} incomplete ({len(bulletins)} bulletins found, {len(acts)} acts read so far); "
                           "not read, re-run to complete:" + "".join("\n  " + u for u in unread))
    return acts, bulletins, problems
