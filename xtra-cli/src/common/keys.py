"""Object keys for a catalog run. No zip, no pack directory.

One converter turns a catalog URL into the folder that holds its runs, so a
crawl is recognisable from the storage path alone.
"""

from __future__ import annotations

import hashlib
import re
from urllib.parse import urlsplit

from common.clock import is_iso8601_utc, run_id_for_path

_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*://")
_NOT_ALNUM_RE = re.compile(r"[^a-z0-9]+")

# 80 + "-" + 10 hex keeps a Windows run path well under the 260 character
# limit, and the digest keeps two long URLs apart when the slug truncates.
STEM_SLUG_LIMIT = 80
STEM_DIGEST_LENGTH = 10

_DEFAULT_PORTS = {"http": 80, "https": 443}


def hyphenate(value: str) -> str:
    """Lowercase, then every run of non a-z0-9 becomes one hyphen."""
    return _NOT_ALNUM_RE.sub("-", value.lower()).strip("-")


def catalog_folder_name(url: str) -> str:
    """Folder that holds every run of one catalog, from the URL as typed.

    https://catalog.bergen.edu/content.php?catoid=13&navoid=664
      -> catalog-bergen-edu-content-php-catoid-13-navoid-664
    """
    without_fragment = url.split("#", 1)[0]
    without_scheme = _SCHEME_RE.sub("", without_fragment)
    return hyphenate(without_scheme.rstrip("/"))


def dedupe_key(url: str) -> str:
    """Identity of one page: lowercased host, path and query, no fragment.

    http and https are the same page, so the scheme is dropped. A port is
    kept only when it is not the default for its scheme, so a catalog served
    on a spare port cannot collide with the same path on 443.
    """
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    port = parsed.port
    scheme = (parsed.scheme or "").lower()
    suffix = ""
    if port is not None and port != _DEFAULT_PORTS.get(scheme, port):
        suffix = f":{port}"
    path = parsed.path or "/"
    query = f"?{parsed.query}" if parsed.query else ""
    return f"{host}{suffix}{path}{query}"


def page_stem(url: str) -> str:
    """File name for one saved page: readable slug plus a collision guard."""
    key = dedupe_key(url)
    slug = hyphenate(key)[:STEM_SLUG_LIMIT].rstrip("-")
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[
        :STEM_DIGEST_LENGTH
    ]
    return f"{slug}-{digest}" if slug else digest


def stage_run_ref(root: str, command: str, stage_id: str) -> str:
    """CLI reference to a stage stored beneath its original crawl."""
    return f"{run_id_for_path(root)}__{command}-{run_id_for_path(stage_id)}"


def split_stage_run_ref(run_id: str) -> tuple[str, str, str] | None:
    root, sep, suffix = run_id_for_path(run_id).partition("__")
    command, _, stage_id = suffix.partition("-")
    if (
        sep
        and command in {"discover", "extract"}
        and is_iso8601_utc(root)
        and is_iso8601_utc(stage_id)
    ):
        return root, command, stage_id
    return None


def run_prefix(catalog_folder: str, run_id: str) -> str:
    run_id = run_id_for_path(run_id)
    ref = split_stage_run_ref(run_id)
    if ref:
        root, command, stage_id = ref
        folder = "discovery" if command == "discover" else "extractions"
        return f"{catalog_folder.strip('/')}/{root}/{folder}/{stage_id}"
    root, separator, filters = run_id.partition("__")
    # Keep the short, lineage-bearing run ID in the CLI, but store derived
    # page representations beneath their original crawl.
    if separator and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z", root
    ):
        if not re.fullmatch(r"[A-Za-z0-9-]+(?:_{1,2}[A-Za-z0-9-]+)*", filters):
            raise ValueError("Invalid preprocessing run ID")
        return f"{catalog_folder.strip('/')}/{root}/cleaned/{filters}"
    return f"{catalog_folder.strip('/')}/{run_id}"


def crawl_key(catalog_folder: str, run_id: str) -> str:
    return f"{run_prefix(catalog_folder, run_id)}/crawl.json"


def navigation_key(catalog_folder: str, run_id: str) -> str:
    """The run's link map, rebuilt from its saved pages."""
    return f"{run_prefix(catalog_folder, run_id)}/navigation.json"


def manifest_key(catalog_folder: str, run_id: str) -> str:
    return f"{run_prefix(catalog_folder, run_id)}/manifest.json"


def pages_prefix(catalog_folder: str, run_id: str) -> str:
    return f"{run_prefix(catalog_folder, run_id)}/pages"


PAGES_FAILED = "failed"
PAGES_SKIPPED = "skipped"


def page_html_key(catalog_folder: str, run_id: str, stem: str) -> str:
    return f"{run_prefix(catalog_folder, run_id)}/pages/{stem}.html"


def page_meta_key(catalog_folder: str, run_id: str, stem: str) -> str:
    return f"{run_prefix(catalog_folder, run_id)}/pages/{stem}.meta.json"


def failed_meta_key(catalog_folder: str, run_id: str, stem: str) -> str:
    """What became of a URL that was asked for and not saved."""
    prefix = pages_prefix(catalog_folder, run_id)
    return f"{prefix}/{PAGES_FAILED}/{stem}.meta.json"


def skipped_meta_key(catalog_folder: str, run_id: str, stem: str) -> str:
    """A URL that answered and is not a page of the run."""
    prefix = pages_prefix(catalog_folder, run_id)
    return f"{prefix}/{PAGES_SKIPPED}/{stem}.meta.json"


def discovery_root(catalog_folder: str, run_id: str) -> str:
    """Where every discovery run of one crawl run lives, side by side."""
    return f"{run_prefix(catalog_folder, run_id)}/discovery"


def discovery_prefix(
    catalog_folder: str, run_id: str, discovery_run_id: str
) -> str:
    return (
        f"{discovery_root(catalog_folder, run_id)}/"
        f"{run_id_for_path(discovery_run_id)}"
    )


def discovery_key(
    catalog_folder: str, run_id: str, discovery_run_id: str, name: str
) -> str:
    return (
        f"{discovery_prefix(catalog_folder, run_id, discovery_run_id)}/{name}"
    )


def normalize_property_path(prop: str) -> str:
    """Canonical dotted path; accept legacy separators at read boundaries."""
    return ".".join(step.strip() for step in re.split(r"[.>]", prop))


def property_key(prop: str) -> str:
    """A property, or a class, as a file or key name: "ceterms:name" is
    ceterms_name, "ceterms:Course" is ceterms_Course.
    This is the same as the extractor module name, so the extractor can be found by the property.
    """
    steps = normalize_property_path(prop).split(".")
    return "__".join(step.replace(":", "_", 1) for step in steps)


def property_from_key(key: str) -> str:
    """The property a key names: ceterms_name is "ceterms:name"."""
    steps = [step.replace("_", ":", 1) for step in key.split("__")]
    return ".".join(steps)


EXTRACTIONS_DIR = "extractions"


def extractions_root(catalog_folder: str, run_id: str) -> str:
    """Where every extraction run of one crawl run lives, side by side."""
    ref = split_stage_run_ref(run_id)
    if ref:
        run_id = ref[0]
    return f"{run_prefix(catalog_folder, run_id)}/{EXTRACTIONS_DIR}"


def extraction_run_prefix(
    catalog_folder: str, run_id: str, extraction_run_id: str
) -> str:
    """One extraction run: every property extracted under its id."""
    root = extractions_root(catalog_folder, run_id)
    return f"{root}/{run_id_for_path(extraction_run_id)}"


def extract_property_prefix(
    catalog_folder: str,
    run_id: str,
    extraction_run_id: str,
    term: str,
    prop: str,
) -> str:
    """One property of one class, in one extraction run.

    Classes and properties are named as CE's split schema names their
    files: ceterms:name read from ceterms:Course is under
    ceterms_Course/ceterms_name/.
    """
    run = extraction_run_prefix(catalog_folder, run_id, extraction_run_id)
    return f"{run}/{property_key(term)}/{property_key(prop)}"


def extract_resource_key(
    catalog_folder: str,
    run_id: str,
    extraction_run_id: str,
    term: str,
    prop: str,
    resource_id: str,
) -> str:
    """One property of one resource, in one extraction run."""
    prefix = extract_property_prefix(
        catalog_folder, run_id, extraction_run_id, term, prop
    )
    return f"{prefix}/{resource_id}.json"


# The property's own files start with "_", which sorts before the resource
# files, named for their catalog folder in lowercase, in Azure's listing.
EXTRACTION_INDEX_FILE = "_index.jsonl"
EXTRACTION_SUMMARY_FILE = "_summary.json"
# Beside the class folders of an extraction run. A class folder is named
# prefix_Term, so the two can't meet.
EXTRACTION_SCORING_DIR = "scoring"

# Beside extractions/ in a crawl run.
TRANSFORMATIONS_DIR = "transformations"
TRANSFORM_SUMMARY_FILE = "_summary.json"
TRANSFORM_MANIFEST_FILE = "_manifest.json"


def extraction_class_prefix(
    catalog_folder: str, run_id: str, extraction_run_id: str, term: str
) -> str:
    """One class of one extraction run: ceterms_Course/."""
    run = extraction_run_prefix(catalog_folder, run_id, extraction_run_id)
    return f"{run}/{property_key(term)}"


def transformations_root(catalog_folder: str, run_id: str) -> str:
    """Where every transform run of one crawl run lives, beside its
    extraction runs."""
    return f"{run_prefix(catalog_folder, run_id)}/{TRANSFORMATIONS_DIR}"


def transform_run_prefix(
    catalog_folder: str, run_id: str, transform_run_id: str
) -> str:
    """One transform run. Its manifest names the extraction run it read."""
    root = transformations_root(catalog_folder, run_id)
    return f"{root}/{run_id_for_path(transform_run_id)}"


def transform_class_prefix(
    catalog_folder: str, run_id: str, transform_run_id: str, term: str
) -> str:
    """One class of one transform run: ceterms_Course/."""
    run = transform_run_prefix(catalog_folder, run_id, transform_run_id)
    return f"{run}/{property_key(term)}"


def transform_csv_name(term: str) -> str:
    """The Bulk Upload CSV of a class: ceterms_Course.csv."""
    return f"{property_key(term)}.csv"


def extraction_index_key(
    catalog_folder: str,
    run_id: str,
    extraction_run_id: str,
    term: str,
    prop: str,
) -> str:
    """Which page each of the property's resource files was read from."""
    prefix = extract_property_prefix(
        catalog_folder, run_id, extraction_run_id, term, prop
    )
    return f"{prefix}/{EXTRACTION_INDEX_FILE}"


def extraction_summary_key(
    catalog_folder: str,
    run_id: str,
    extraction_run_id: str,
    term: str,
    prop: str,
) -> str:
    """The property's counts, and whether it read the whole catalog."""
    prefix = extract_property_prefix(
        catalog_folder, run_id, extraction_run_id, term, prop
    )
    return f"{prefix}/{EXTRACTION_SUMMARY_FILE}"


def scoring_run_prefix(
    catalog_folder: str,
    run_id: str,
    extraction_run_id: str,
    scoring_run_id: str,
) -> str:
    """One scoring of one extraction run."""
    run = extraction_run_prefix(catalog_folder, run_id, extraction_run_id)
    return f"{run}/{EXTRACTION_SCORING_DIR}/{run_id_for_path(scoring_run_id)}"


def extraction_score_key(
    catalog_folder: str,
    run_id: str,
    extraction_run_id: str,
    scoring_run_id: str,
    term: str,
    prop: str,
    tier: str,
) -> str:
    """One class/property score against golden or silver.

    The class and property folders mirror extraction's own layout.
    """
    scoring = scoring_run_prefix(
        catalog_folder, run_id, extraction_run_id, scoring_run_id
    )
    return (
        f"{scoring}/{property_key(term)}/{property_key(prop)}/{tier}-score.json"
    )


def extract_report_key(catalog_folder: str, run_id: str) -> str:
    """Skipped pages live beside records/, never inside it.

    A report stored under records/ would be read as if it were a record.
    """
    return f"{run_prefix(catalog_folder, run_id)}/extract-report.json"


def records_prefix(catalog_folder: str, run_id: str) -> str:
    return f"{run_prefix(catalog_folder, run_id)}/records"


def record_key(catalog_folder: str, run_id: str, record_id: str) -> str:
    return f"{records_prefix(catalog_folder, run_id)}/{record_id}.json"


def baseline_run_prefix(catalog_folder: str, run_id: str) -> str:
    """Where the baseline files of one run live, in the baseline container."""
    return run_prefix(catalog_folder, run_id)


def baseline_record_key(catalog_folder: str, run_id: str, stem: str) -> str:
    prefix = baseline_run_prefix(catalog_folder, run_id)
    return f"{prefix}/{stem}/{stem}.json"
