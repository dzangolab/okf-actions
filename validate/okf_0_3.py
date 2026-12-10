"""OKF 0.3 checks for one file.

Errors are what §11.1 makes conformance: every frontmatter block parses as a
YAML mapping, without the duplicate keys §4 forbids, and reserved files follow
§8 and §9. A markdown file without frontmatter or without `type` isn't a
concept, which §3.2 says validators should warn about. Other warnings are the
recommendations of §4 to §10, and the entries §11.2 says consumers ignore.
"""

import datetime
import re
from pathlib import Path

import yaml

# `<producer>/<version>`, or `<scheme>:<id>` with any scheme (§7).
ACTOR = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:\S+$|^[^\s/:]+/\S+$")
DATE_HEADING = re.compile(r"^## \d{4}-\d{2}-\d{2}$")
# RFC 3339 `date-time`, with an offset, or `full-date` (§5).
INSTANT = re.compile(r"^\d{4}-\d{2}-\d{2}([Tt]\d{2}:\d{2}:\d{2}(\.\d+)?([Zz]|[+-]\d{2}:\d{2}))?$")
STATUS = ("deprecated", "draft", "stable")
VERSION = "0.3"


class DuplicateKey(Exception):
    pass


class Loader(yaml.SafeLoader):
    """yaml.SafeLoader, but a repeated key in a mapping is an error rather than the last value winning."""


def construct_mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=True)
        try:
            if key in seen:
                raise DuplicateKey(f"the frontmatter repeats the key `{key}`, line {key_node.start_mark.line + 2}")
            seen.add(key)
        except TypeError:
            pass  # an unhashable key: SafeLoader reports it
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)


def split(text):
    """The frontmatter's text and the line after its closing `---`, or None."""
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != "---":
        return None
    for i, line in enumerate(lines[1:], 1):
        if line.rstrip() == "---":
            return "\n".join(lines[1:i]), i + 1
    return None


def parse(text):
    """(frontmatter, error): the frontmatter mapping, None without frontmatter, or why it can't be read."""
    found = split(text)
    if found is None:
        return None, None
    try:
        data = yaml.load(found[0], Loader=Loader)
    except DuplicateKey as error:
        return None, f"{error}: keys must be unique (OKF {VERSION} §4)"
    except yaml.YAMLError as error:
        return None, f"the frontmatter isn't valid YAML: {error}".replace("\n", " ") + f" (OKF {VERSION} §4)"
    if data is None:
        return {}, None
    if not isinstance(data, dict):
        return None, f"the frontmatter must be a YAML mapping (OKF {VERSION} §4)"
    return data, None


def absent(value):
    """§11.2: null, an empty string and an empty list are the same as an absent key."""
    return value is None or value == "" or value == []


def as_list(value):
    """§11.2: a list field accepts one item as a list with one item."""
    return value if isinstance(value, list) else [value]


def check_instant(where, value):
    if isinstance(value, datetime.datetime):
        valid = value.tzinfo is not None
    elif isinstance(value, datetime.date):
        valid = True
    else:
        valid = isinstance(value, str) and bool(INSTANT.match(value))
        if valid:
            try:
                datetime.datetime.fromisoformat(value.upper().replace("Z", "+00:00"))
            except ValueError:
                valid = False
    if valid:
        return []
    return [("warning", f"{where} `{value}` isn't an RFC 3339 date-time with an offset, such as "
                        f"`2026-06-30T14:00:00Z`, or a date, such as `2026-06-30` (OKF {VERSION} §5)")]


def check_actor(where, value):
    if isinstance(value, str) and ACTOR.match(value):
        return []
    return [("warning", f"{where} `{value}` isn't an actor: use `<scheme>:<id>`, such as `human:<id>`, "
                        f"`team:<id>` or `process:<id>`, or `<producer>/<version>` (OKF {VERSION} §7)")]


def check_window(where, window):
    if not isinstance(window, dict):
        return [("warning", f"{where} must be a mapping `{{ from, to }}` (OKF {VERSION} §5.1)")]
    findings = []
    for key in ("from", "to"):
        if not absent(window.get(key)):
            findings += check_instant(f"{where}.{key}", window[key])
    return findings


def check_trust(data):
    findings = []
    generated = data.get("generated")
    if not absent(generated):
        if not isinstance(generated, dict) or absent(generated.get("by")):
            findings.append(("warning", f"`generated` must be a mapping with `by`; consumers ignore it (OKF {VERSION} §5.2)"))
        else:
            findings += check_actor("`generated.by`", generated["by"])
            if not absent(generated.get("at")):
                findings += check_instant("`generated.at`", generated["at"])

    verified = data.get("verified")
    if not absent(verified):
        for i, entry in enumerate(as_list(verified)):
            if not isinstance(entry, dict) or absent(entry.get("by")) or absent(entry.get("at")):
                findings.append(("warning", f"`verified[{i}]` must have `by` and `at`; consumers ignore it (OKF {VERSION} §5.2)"))
                continue
            findings += check_actor(f"`verified[{i}].by`", entry["by"])
            findings += check_instant(f"`verified[{i}].at`", entry["at"])
    return findings


def check_sources(data):
    findings = []
    sources = data.get("sources")
    if not absent(sources):
        for i, entry in enumerate(as_list(sources)):
            where = f"`sources[{i}]"
            if not isinstance(entry, dict) or absent(entry.get("resource")):
                findings.append(("warning", f"{where}` must have `resource`; consumers ignore it (OKF {VERSION} §5.1)"))
                continue
            if not absent(entry.get("author")):
                findings += check_actor(f"{where}.author`", entry["author"])
            if not absent(entry.get("last_modified")):
                findings += check_instant(f"{where}.last_modified`", entry["last_modified"])
            if not absent(entry.get("usage_window")):
                findings += check_window(f"{where}.usage_window`", entry["usage_window"])
    if not absent(data.get("usage_window")):
        findings += check_window("`usage_window`", data["usage_window"])
    return findings


def check_lifecycle(data):
    findings = []
    status = data.get("status")
    if not absent(status) and status not in STATUS:
        findings.append(("warning", f"`status: {status}` isn't one of {', '.join(STATUS)}, so consumers "
                                    f"don't treat it as current (OKF {VERSION} §5.4)"))
    superseded_by = data.get("superseded_by")
    if not absent(superseded_by):
        if not isinstance(superseded_by, str):
            findings.append(("warning", f"`superseded_by` must be one path (OKF {VERSION} §5.4)"))
        if status != "deprecated":
            findings.append(("warning", f"`superseded_by` only has a meaning with `status: deprecated` (OKF {VERSION} §5.4)"))
    if not absent(data.get("stale_after")):
        findings += check_instant("`stale_after`", data["stale_after"])
    return findings


def check_computation(data):
    findings = []
    if absent(data.get("runtime")):
        findings.append(("warning", f"an Attested Computation needs `runtime` (OKF {VERSION} §10.2)"))
    parameters = data.get("parameters")
    if not absent(parameters):
        for i, entry in enumerate(as_list(parameters)):
            if not isinstance(entry, dict) or absent(entry.get("name")) or absent(entry.get("type")):
                findings.append(("warning", f"`parameters[{i}]` must have `name` and `type`; consumers ignore it (OKF {VERSION} §10.2)"))
    return findings


def check_concept(text):
    data, error = parse(text)
    if error:
        return [("error", error)]
    if data is None:
        return [("warning", "no YAML frontmatter, so it isn't a concept and OKF consumers skip it: "
                            f"start the file with `---`, then close it with `---` (OKF {VERSION} §3.2)")]
    kind = data.get("type")
    if absent(kind) or (isinstance(kind, str) and not kind.strip()):
        return [("warning", f"no `type`, so it isn't a concept and OKF consumers skip it (OKF {VERSION} §3.2)")]
    findings = []
    if not isinstance(kind, str):
        findings.append(("warning", f"`type` must be a string (OKF {VERSION} §4.1)"))

    tags = data.get("tags")
    if not absent(tags) and not isinstance(tags, (list, str)):
        findings.append(("warning", f"`tags` must be a YAML list, or one tag (OKF {VERSION} §4.1)"))

    findings += check_trust(data) + check_sources(data) + check_lifecycle(data)
    if kind == "Attested Computation":
        findings += check_computation(data)
    return findings


def check_index(text):
    data, error = parse(text)
    if error:
        return [("error", error)]
    if data is None:
        return []
    # Frontmatter makes the folder a bundle root (§2), so any index.md may have it.
    declared = data.get("okf_version")
    if absent(declared):
        return []
    if not isinstance(declared, str):
        return [("warning", f"`okf_version: {declared}` must be a quoted string, such as \"{VERSION}\" (OKF {VERSION} §8.1)")]
    if declared.strip() != VERSION:
        return [("warning", f"declares OKF {declared}, but the rule validates against {VERSION}")]
    return []


def check_log(text):
    if split(text) is not None:
        return [("error", f"`log.md` has no frontmatter (OKF {VERSION} §9)")]
    findings, dates = [], []
    for line in text.split("\n"):
        if line.startswith("## "):
            if DATE_HEADING.match(line.rstrip()):
                dates.append(line.strip()[3:])
            else:
                findings.append(("error", f"`{line.strip()}`: date headings use `## YYYY-MM-DD` (OKF {VERSION} §9)"))
    if dates != sorted(dates, reverse=True):
        findings.append(("warning", f"date headings should be newest first (OKF {VERSION} §9)"))
    return findings


def check(path):
    """[(severity, message)] for the file at `path`."""
    text = Path(path).read_text(encoding="utf-8")
    name = Path(path).name
    if name == "index.md":
        return check_index(text)
    if name == "log.md":
        return check_log(text)
    return check_concept(text)
