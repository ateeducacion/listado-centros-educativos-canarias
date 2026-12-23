#!/usr/bin/env python3
"""Detect centre changes in the BOC that may precede the OpenData dataset."""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

from directory_diff import directory_index

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "centros.csv"
FIELD_OVERRIDES = ROOT / "data" / "centre_field_overrides.csv"
NAME_HISTORY = ROOT / "data" / "centre_name_history.csv"
OUTPUT_DIR = ROOT / "dist"
OUTPUT_JSON = OUTPUT_DIR / "boc-watch.json"
OUTPUT_MD = OUTPUT_DIR / "boc-watch.md"
# Tracked on purpose: while it exists the refresh workflow sees a diff and opens
# a pull request, so a pending BOC change is reviewed even if the data is equal.
PENDING_MD = ROOT / "data" / "boc-pendiente.md"
RSS_URL = "https://www.gobiernodecanarias.org/boc/feeds/capitulo/otras_resoluciones.rss"
USER_AGENT = "listado-centros-educativos-canarias/1.0"
CENTER_CODE_RE = re.compile(r"\b(?:35|38)\d{6}\b")
GUID_RE = re.compile(r"BOC-A-(\d{4})-(\d+)-(\d+)")
RELEVANT_TERMS = (
    "denominacion especifica",
    "cambio de denominacion",
    "creacion",
    "se crea",
    "supresion",
    "se suprime",
    "transformacion",
    "se transforma",
    "centro educativo",
    "centro docente",
    "colegio",
    "instituto",
    "cifp",
    "ceip",
    "ies",
    "cee",
    "cepa",
    "eoi",
)


class TextExtractor(HTMLParser):
    """Collect readable text nodes from an HTML document."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        value = " ".join(data.split())
        if value:
            self.parts.append(value)


def normalized(value: str) -> str:
    """Return accent-free case-folded text for matching."""
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(value.casefold().split())


def is_relevant(text: str) -> bool:
    """Return whether a BOC item may change the centre catalogue."""
    candidate = normalized(text)
    return any(term in candidate for term in RELEVANT_TERMS)


def extract_codes(text: str) -> list[str]:
    """Extract unique Canary Islands educational centre codes."""
    return list(dict.fromkeys(CENTER_CODE_RE.findall(text)))


def text_from_html(document: str) -> str:
    """Return readable text from HTML."""
    parser = TextExtractor()
    parser.feed(document)
    return "\n".join(parser.parts)


def load_catalog(path: Path = DATASET) -> dict[str, dict[str, str]]:
    """Load the canonical dataset keyed by centre code."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {
            (row.get("Codigo") or "").strip(): row
            for row in csv.DictReader(handle)
            if (row.get("Codigo") or "").strip()
        }


def parse_rss(payload: str) -> list[dict[str, str]]:
    """Parse the BOC RSS feed into a stable list of items."""
    root = ET.fromstring(payload)
    items: list[dict[str, str]] = []
    for item in root.findall(".//item"):
        values = {
            key: (item.findtext(key) or "").strip()
            for key in ("title", "link", "description", "pubDate", "guid")
        }
        items.append(values)
    return items


def publication_url(item: dict[str, str]) -> str:
    """Return the readable URL of one BOC entry.

    The feed publishes a `link` built from the entry position, which the site
    no longer serves. The guid carries the announcement number, which is what
    the public page is named after.
    """
    match = GUID_RE.search(item.get("guid", ""))
    if match:
        year, issue, number = match.groups()
        return f"https://www.gobiernodecanarias.org/boc/{year}/{issue}/{number}.html"
    return (item.get("link") or "").strip()


def is_active(row: dict[str, str]) -> bool:
    """Return whether one canonical catalogue row is active."""
    return (row.get("Activo") or "1").strip().casefold() not in {"0", "false", "no"}


def compare_directory(
    code: str,
    catalog_row: dict[str, str] | None,
    directory: dict[str, str] | None,
) -> list[str]:
    """Describe material discrepancies between the catalogue and directory."""
    issues: list[str] = []
    if directory is not None and catalog_row is None:
        issues.append("missing_from_catalogue")
        return issues
    if catalog_row is None:
        return issues
    if directory is None:
        if is_active(catalog_row):
            issues.append("active_but_missing_from_directory")
        return issues

    catalogue_name = (catalog_row.get("Denominacion") or "").strip()
    directory_name = directory.get("name", "").strip()
    names_differ = (
        catalogue_name
        and directory_name
        and normalized(catalogue_name) != normalized(directory_name)
    )
    if names_differ:
        issues.append("name_differs_from_directory")
    if not is_active(catalog_row):
        issues.append("inactive_but_present_in_directory")
    return issues


def canonical(value: str) -> str:
    """Return normalized text with uniform dashes and quotes."""
    return normalized(value).translate(str.maketrans("\u2013—\u2011“”«»", '---""""'))


def granted_name(title: str) -> str:
    """Return the specific name granted by a naming order title, or an empty string."""
    match = re.search(r'"([^"]+)"\s*\.?$', canonical(title))
    return match.group(1).strip() if match else ""


def load_recorded_orders(catalog: dict[str, dict[str, str]], path: Path) -> set[str]:
    """Return the URLs of the recorded orders whose name reached the catalogue."""
    urls: set[str] = set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            centre = catalog.get(row["Codigo"].strip(), {})
            names = [
                centre.get("Denominacion") or "",
                *(centre.get("DenominacionesAnteriores") or "").split("|"),
            ]
            if normalized(row["DenominacionNueva"]) in map(normalized, names):
                urls.add(row["FuenteURL"].strip())
    return urls


def reconcile_naming_order(
    title: str,
    checks: list[dict[str, Any]],
    catalog: dict[str, dict[str, str]],
    recorded: bool,
) -> None:
    """Update the issues of a naming order that may be ahead of the directory.

    The directory may take weeks to publish a new name. Until then it agrees with
    the outdated catalogue, or keeps a former name of a corrected one. An order
    whose name or centre cannot be identified is pending until it is recorded, and
    so is one that quotes several centres while any of them lacks the granted name.
    """
    if "denominacion especifica" not in normalized(title):
        return
    name = granted_name(title)
    unnamed: list[dict[str, Any]] = []
    for check in checks:
        current = canonical(check["catalogue_name"]).partition(" ")[2]
        named = bool(name) and check["catalogue_active"] and current == name
        if not named:
            unnamed.append(check)
        former = catalog.get(check["code"], {}).get("DenominacionesAnteriores") or ""
        lagging = normalized(check["directory_name"]) in map(normalized, former.split("|"))
        if (named or recorded) and lagging:
            check["issues"] = [
                issue for issue in check["issues"] if issue != "name_differs_from_directory"
            ]
    if recorded or any(check["issues"] for check in checks):
        return
    for check in unnamed:
        check["issues"] = ["boc_name_not_applied"]


def verified_rename(
    title: str, publication: str, codes: list[str], check: dict[str, Any]
) -> bool:
    """Only propose explicit single-centre naming orders confirmed by the directory."""
    if (
        check["code"] not in codes
        or check["issues"] != ["name_differs_from_directory"]
        or not check["catalogue_active"]
        or "autoriza como denominacion especifica" not in normalized(title)
    ):
        return False

    name = granted_name(title)
    if not name:
        return False
    prefix = canonical(check["catalogue_name"]).split(" ", 1)[0]
    if not prefix or canonical(check["directory_name"]) != f"{prefix} {name}":
        return False

    document = canonical(publication)
    # Prefer the operative decision whenever it is available.
    decision = re.search(
        r"\bresuelvo\s*:?\s*(?:primero[\s.:\-]*)?"
        r"(autorizar como denominacion especifica.*?)"
        r"(?=\bsegundo\s*[.:\-]|\bcontra el presente acto\b|$)",
        document,
    )
    if decision:
        clause = decision.group(1)
        operative_name = re.search(r'\bla de\b[^"]{0,200}"([^"]+)"', clause)
        return (
            extract_codes(clause) == [check["code"]]
            and operative_name is not None
            and operative_name.group(1).strip() == name
        )

    # The published HTML may expose only the heading and abbreviated text.
    # Require the full explicit order title in that page, exactly one centre
    # code, and agreement with the operational directory. Never infer a rename
    # from the feed title alone or a document with multiple centre codes.
    heading = canonical(title).rstrip(".")
    return codes == [check["code"]] and heading in document


def propose_renames(candidates: list[dict[str, Any]], path: Path) -> int:
    """Write only new, unambiguous corrections; never overwrite a reviewed override."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    if fields != ["Codigo", "Campo", "Valor", "Fuente", "FuenteURL"]:
        raise ValueError("Unexpected field override schema")
    existing = {(row["Codigo"], row["Campo"]) for row in rows}
    proposals: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = {}
    for candidate in candidates:
        url = candidate["url"]
        if not re.fullmatch(
            r"https://www\.gobiernodecanarias\.org/boc/\d{4}/\d+/\d+\.html", url
        ):
            continue
        for check in candidate["checks"]:
            if check.get("verified_rename"):
                proposals.setdefault(check["code"], []).append((candidate, check))

    added = 0
    for code, matches in sorted(proposals.items()):
        if (code, "Denominacion") in existing or len(matches) != 1:
            continue
        candidate, check = matches[0]
        rows.append(
            {
                "Codigo": code,
                "Campo": "Denominacion",
                "Valor": check["directory_name"],
                "Fuente": candidate["title"],
                "FuenteURL": candidate["url"],
            }
        )
        check["proposed_rename"] = True
        added += 1

    if added:
        temporary = path.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(sorted(rows, key=lambda row: (row["Codigo"], row["Campo"])))
        temporary.replace(path)
    return added


def pending_report(candidates: list[dict[str, Any]]) -> str:
    """List only the BOC checks with discrepancies; empty when none remain."""
    lines: list[str] = []
    for candidate in candidates:
        checks = [
            check for check in candidate["checks"]
            if check["issues"] and not check.get("proposed_rename")
        ]
        if not checks:
            continue
        lines.extend([f"## {candidate['title']}", "", candidate["url"], ""])
        for check in checks:
            lines.append(
                f"- `{check['code']}`: {', '.join(check['issues'])}; "
                f"catálogo=`{check['catalogue_name']}`; "
                f"directorio=`{check['directory_name']}`"
            )
        lines.append("")
    if not lines:
        return ""
    header = [
        "# Cambios del BOC pendientes de revisar",
        "",
        "Generado por `scripts/check_boc.py`. Añade las correcciones en",
        "`data/centre_field_overrides.csv` o `data/centre_overrides.csv` y los",
        "cambios de nombre también en `data/centre_name_history.csv`, con la URL",
        "de la orden; este archivo desaparece solo cuando no quedan discrepancias.",
        "",
    ]
    return "\n".join(header + lines).rstrip() + "\n"


def main() -> None:
    """Check recent BOC entries and optionally stage verified naming corrections."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--propose-renames", action="store_true")
    args = parser.parse_args()
    catalog = load_catalog()
    recorded_orders = load_recorded_orders(catalog, NAME_HISTORY)
    directory = directory_index()
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    response = session.get(RSS_URL, timeout=60)
    response.raise_for_status()
    candidates: list[dict[str, Any]] = []
    unreadable: list[dict[str, str]] = []
    attention_count = 0

    for item in parse_rss(response.text):
        summary = html.unescape(f"{item['title']}\n{item['description']}")
        if not is_relevant(summary):
            continue

        url = publication_url(item)
        publication_text = summary
        if url:
            # A feed entry may point at a page that is not published yet: keep
            # watching the rest of the feed instead of losing the whole report.
            try:
                publication = session.get(url, timeout=60)
                publication.raise_for_status()
            except requests.RequestException as exc:
                unreadable.append({"url": url, "error": str(exc)})
                continue
            # The charset is only declared in the HTML, so requests would assume
            # ISO-8859-1 and no accented term or name would match.
            publication.encoding = "utf-8"
            publication_text = text_from_html(publication.text)
            if not is_relevant(publication_text):
                continue

        codes = extract_codes(publication_text)
        if not codes:
            continue

        checks: list[dict[str, Any]] = []
        for code in codes:
            entry = directory.get(code)
            catalog_row = catalog.get(code)
            check = {
                "code": code,
                "catalogue_present": catalog_row is not None,
                "catalogue_active": is_active(catalog_row) if catalog_row else None,
                "catalogue_name": (catalog_row or {}).get("Denominacion", ""),
                "directory_present": entry is not None,
                "directory_name": (entry or {}).get("name", ""),
                "issues": compare_directory(code, catalog_row, entry),
            }
            checks.append(check)
        reconcile_naming_order(item["title"], checks, catalog, url in recorded_orders)
        attention_count += sum(bool(check["issues"]) for check in checks)

        for check in checks:
            check["verified_rename"] = bool(url) and verified_rename(
                item["title"], publication_text, codes, check
            )

        candidates.append(
            {
                "title": item["title"],
                "url": url,
                "published": item["pubDate"],
                "codes": codes,
                "checks": checks,
            }
        )

    proposed_count = propose_renames(candidates, FIELD_OVERRIDES) if args.propose_renames else 0
    attention_count -= proposed_count
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "rss_url": RSS_URL,
        "candidate_count": len(candidates),
        "attention_count": attention_count,
        "proposed_rename_count": proposed_count,
        "unreadable_count": len(unreadable),
        "unreadable": unreadable,
        "candidates": candidates,
    }
    OUTPUT_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# Vigilancia de cambios de centros en el BOC",
        "",
        f"- Publicaciones candidatas: {len(candidates)}",
        f"- Comprobaciones que requieren revisión manual: {attention_count}",
        f"- Cambios de denominación propuestos: {proposed_count}",
        f"- Publicaciones no legibles: {len(unreadable)}",
        "",
    ]
    for candidate in candidates:
        lines.extend([f"## {candidate['title']}", "", candidate["url"], ""])
        for check in candidate["checks"]:
            issues = ", ".join(check["issues"]) or "sin discrepancias"
            if check.get("proposed_rename"):
                issues = "corrección propuesta en centre_field_overrides.csv"
            lines.append(
                f"- `{check['code']}`: {issues}; "
                f"catálogo=`{check['catalogue_name']}`; "
                f"directorio=`{check['directory_name']}`"
            )
        lines.append("")
    OUTPUT_MD.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    pending = pending_report(candidates)
    if pending:
        PENDING_MD.write_text(pending, encoding="utf-8")
    else:
        PENDING_MD.unlink(missing_ok=True)
    print(f"BOC watch: {len(candidates)} candidates, {attention_count} checks need review")


if __name__ == "__main__":
    main()
