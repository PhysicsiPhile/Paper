import requests
import difflib
import bibtexparser
from bibtexparser.bparser import BibTexParser
from bibtexparser.bwriter import BibTexWriter

INSPIRE_API = "https://inspirehep.net/api/literature"

CHECK_FIELDS = ["title", "journal", "year", "volume", "pages", "doi", "eprint"]


# -------------------------------------------------
# Normalization helpers
# -------------------------------------------------

def normalize(s):
    if not s:
        return ""
    return (
        str(s)
        .lower()
        .replace("{", "")
        .replace("}", "")
        .replace("\\", "")
        .strip()
    )


def canonical_journal(j):
    if not j:
        return ""
    return (
        str(j)
        .lower()
        .replace(".", "")
        .replace(" ", "")
        .replace("-", "")
        .strip()
    )


def author_lastnames(entry):
    if "author" not in entry:
        return set()
    authors = entry["author"].replace("\n", " ")
    return {
        a.split(",")[0].strip().lower()
        for a in authors.split(" and ")
    }


# -------------------------------------------------
# INSPIRE search and matching
# -------------------------------------------------

def search_inspire(entry):
    title = normalize(entry.get("title", ""))
    authors = author_lastnames(entry)
    first_author = next(iter(authors), "")

    query = f'title:"{title}" and author:{first_author}'

    r = requests.get(
        INSPIRE_API,
        params={"q": query, "size": 10},
        timeout=20,
    )
    r.raise_for_status()
    return r.json()["hits"]["hits"]


def score_candidate(entry, hit):
    meta = hit["metadata"]
    score = 0.0

    inspire_title = normalize(meta["titles"][0]["title"])
    score += difflib.SequenceMatcher(
        None, normalize(entry.get("title", "")), inspire_title
    ).ratio()

    inspire_authors = {
        a["full_name"].split(",")[0].lower()
        for a in meta.get("authors", [])
    }
    overlap = len(author_lastnames(entry) & inspire_authors)
    if overlap == 0:
        return -1

    score += overlap

    pubinfo = meta.get("publication_info", [])
    if pubinfo:
        inspire_year = pubinfo[0].get("year")
        try:
            year_diff = abs(int(entry.get("year", 0)) - int(inspire_year))
            score += max(0.0, 1.0 - year_diff / 10.0)
        except Exception:
            pass

    return score


def best_inspire_match(entry):
    hits = search_inspire(entry)
    scored = []

    for h in hits:
        s = score_candidate(entry, h)
        if s >= 0:
            scored.append((s, h))

    if not scored:
        return None

    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


# -------------------------------------------------
# INSPIRE metadata extraction
# -------------------------------------------------

def extract_inspire_fields(hit):
    meta = hit["metadata"]
    out = {}

    out["title"] = meta["titles"][0]["title"]

    pubinfo = meta.get("publication_info", [])
    if pubinfo:
        p = pubinfo[0]
        out["journal"] = p.get("journal_title")
        out["volume"] = p.get("journal_volume")
        out["year"] = p.get("year")
        out["pages"] = p.get("page_start") or p.get("artid")

    dois = meta.get("dois", [])
    if dois:
        out["doi"] = dois[0].get("value")

    arxiv = meta.get("arxiv_eprints", [])
    if arxiv:
        out["eprint"] = arxiv[0].get("value")

    return out


# -------------------------------------------------
# Comparison + UPDATE logic (minimal addition)
# -------------------------------------------------

def compare_and_update(entry):
    hit = best_inspire_match(entry)

    if hit is None:
        print(f"{entry['ID']}: ❌ NO INSPIRE MATCH")
        return entry

    inspire = extract_inspire_fields(hit)
    diffs = {}

    for f in CHECK_FIELDS:
        if f not in inspire:
            continue

        if f == "journal":
            old = canonical_journal(entry.get(f))
            new = canonical_journal(inspire.get(f))
        else:
            old = normalize(entry.get(f))
            new = normalize(inspire.get(f))

        if old != new:
            diffs[f] = inspire[f]

    if not diffs:
        print(f"{entry['ID']}: ✅ MATCHES INSPIRE")
        return entry

    print(f"{entry['ID']}: ❌ DIFFER (updated)")
    for k, v in diffs.items():
        print(f"  {k}: {entry.get(k)} → {v}")
        entry[k] = str(v)

    return entry


# -------------------------------------------------
# Main
# -------------------------------------------------

def check_and_write_bib(infile, outfile):
    with open(infile) as f:
        parser = BibTexParser(common_strings=True)
        bib = bibtexparser.load(f, parser=parser)

    updated_entries = []
    for entry in bib.entries:
        updated_entries.append(compare_and_update(entry))

    bib.entries = updated_entries

    writer = BibTexWriter()
    writer.indent = "  "

    with open(outfile, "w") as f:
        f.write(writer.write(bib))


if __name__ == "__main__":
    check_and_write_bib("references.bib", "references_updated.bib")
