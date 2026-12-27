#!/usr/bin/env python3
"""Validate an OpenIntent release models directory.

Run it the same way locally and in CI, from the repository root:

    pip install -r scripts/requirements.txt
    python scripts/validate_schema.py release/2.0.0/models

For each models directory it runs these checks:

  metaschema  oi-wifi.schema.json and src/openintent-wifi.yaml are valid
              JSON Schema Draft 2020-12 documents.
  refs        Every "$ref" in the JSON and in the YAML source resolves to a
              location inside the same document. This catches broken refs
              that instance validation never reaches.
  example     Every examples/*.json payload validates against
              oi-wifi.schema.json.
  invalid     Every examples/invalid/*.json fixture fails validation, and
              fails for the intended reason (see "Invalid fixtures" below).

Invalid fixtures
----------------
Name each fixture <keyword>__<description>.json, where <keyword> is the JSON
Schema keyword that must reject it (type, enum, required, anyOf, pattern...).
The fixture passes the check only if validation reports at least one error
and every top-level error comes from that keyword. Keep fixtures minimal:
one deliberate defect per file, so an unrelated error cannot mask a missing
one.

Known deviations
----------------
scripts/known-deviations.json lists failures that are known, tracked, and
temporarily accepted. Each entry names one check and the exact errors it is
expected to produce. The entry applies only if the check produces exactly
those errors:

  * the same errors        -> XFAIL (reported, does not fail the run)
  * extra or different     -> FAIL  (new problems are never hidden)
  * no errors any more     -> FAIL  (stale entry: delete it from the file)

So the list cannot hide a new error, and it must be emptied in the same PR
that fixes the underlying problem. Pass --no-known-deviations to see the raw
result of every check.

Exit status is 0 when every check is PASS or XFAIL, 1 otherwise, 2 on usage
errors.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    import yaml
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import ValidationError
except ImportError as exc:  # pragma: no cover - environment problem
    sys.exit(f"missing dependency ({exc}); run: pip install -r scripts/requirements.txt")

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEVIATIONS = Path(__file__).resolve().parent / "known-deviations.json"
SCHEMA_JSON = "oi-wifi.schema.json"
SCHEMA_YAML = "src/openintent-wifi.yaml"


@dataclass
class Result:
    check: str
    target: str
    errors: list[str] = field(default_factory=list)
    status: str = ""  # PASS, FAIL, XFAIL
    note: str = ""


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def fmt_path(error: ValidationError) -> str:
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in error.absolute_path)


def fmt_error(error: ValidationError) -> str:
    return f"{fmt_path(error)}: [{error.validator}] {error.message}"


def load_document(path: Path):
    with path.open(encoding="utf-8") as fh:
        if path.suffix in (".yaml", ".yml"):
            return yaml.safe_load(fh)
        return json.load(fh)


def iter_refs(node, pointer: str = ""):
    """Yield (location, ref) for every "$ref" string in a document."""
    if isinstance(node, dict):
        for key, value in node.items():
            child = f"{pointer}/{str(key).replace('~', '~0').replace('/', '~1')}"
            if key == "$ref" and isinstance(value, str):
                yield pointer or "/", value
            else:
                yield from iter_refs(value, child)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from iter_refs(value, f"{pointer}/{index}")


def resolve_pointer(document, fragment: str):
    """Resolve a JSON Pointer fragment ("/$defs/x") or raise LookupError."""
    node = document
    if fragment == "":
        return node
    if not fragment.startswith("/"):
        raise LookupError("only JSON Pointer fragments are supported")
    for raw in fragment[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and token in node:
            node = node[token]
        elif isinstance(node, list) and token.isdigit() and int(token) < len(node):
            node = node[int(token)]
        else:
            raise LookupError(f"no '{token}'")
    return node


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------


def check_metaschema(document, label: str) -> Result:
    result = Result("metaschema", label)
    validator = Draft202012Validator(Draft202012Validator.META_SCHEMA)
    for error in sorted(validator.iter_errors(document), key=lambda e: list(e.absolute_path)):
        result.errors.append(fmt_error(error))
    return result


def check_refs(document, label: str) -> Result:
    result = Result("refs", label)
    for location, ref in iter_refs(document):
        if not ref.startswith("#"):
            result.errors.append(f"{location}: $ref '{ref}' is not a local reference")
            continue
        try:
            resolve_pointer(document, ref[1:])
        except LookupError as exc:
            result.errors.append(f"{location}: $ref '{ref}' does not resolve ({exc})")
    return result


def instance_errors(validator: Draft202012Validator, instance) -> list[ValidationError]:
    return sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))


def check_example(validator, path: Path, label: str) -> Result:
    result = Result("example", label)
    try:
        instance = load_document(path)
        result.errors = [fmt_error(e) for e in instance_errors(validator, instance)]
    except Exception as exc:  # unreadable payload or validator crash
        result.errors = [f"could not validate: {type(exc).__name__}: {exc}"]
    return result


def check_invalid(validator, path: Path, label: str) -> Result:
    result = Result("invalid", label)
    keyword, sep, _ = path.stem.partition("__")
    if not sep or not keyword:
        result.errors = ["fixture name must be <keyword>__<description>.json"]
        return result
    try:
        errors = instance_errors(validator, load_document(path))
    except Exception as exc:
        result.errors = [f"could not validate: {type(exc).__name__}: {exc}"]
        return result
    if not errors:
        result.errors = [f"expected a '{keyword}' error, but the fixture is valid"]
        return result
    wrong = [e for e in errors if e.validator != keyword]
    if wrong:
        result.errors = [f"expected only '{keyword}' errors, also got: " + fmt_error(e) for e in wrong]
        return result
    result.note = "rejected as expected: " + "; ".join(fmt_error(e) for e in errors)
    return result


def run_models_dir(models: Path) -> list[Result]:
    results: list[Result] = []
    schema = None
    for rel in (SCHEMA_JSON, SCHEMA_YAML):
        path = models / rel
        if not path.is_file():
            results.append(Result("load", rel, [f"missing file {path}"]))
            continue
        try:
            document = load_document(path)
        except Exception as exc:
            results.append(Result("load", rel, [f"cannot parse: {exc}"]))
            continue
        results.append(check_metaschema(document, rel))
        results.append(check_refs(document, rel))
        if rel == SCHEMA_JSON:
            schema = document

    if schema is None:
        return results

    # Instances are validated against the schema as published, even when the
    # metaschema check fails: that is what consumers' validators see.
    validator = Draft202012Validator(schema)

    examples = sorted((models / "examples").glob("*.json"))
    if not examples:
        results.append(Result("example", "examples/*.json", ["no valid example payloads found"]))
    for path in examples:
        results.append(check_example(validator, path, str(path.relative_to(models))))

    for path in sorted((models / "examples" / "invalid").glob("*.json")):
        results.append(check_invalid(validator, path, str(path.relative_to(models))))
    return results


# --------------------------------------------------------------------------
# Known deviations and reporting
# --------------------------------------------------------------------------


def load_deviations(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("deviations", [])
    for entry in entries:
        missing = {"models_dir", "check", "target", "errors", "reason", "remove_when"} - entry.keys()
        if missing:
            sys.exit(f"{path}: deviation entry missing {sorted(missing)}: {entry}")
    return entries


def apply_deviations(models_rel: str, results: list[Result], deviations: list[dict]) -> list[Result]:
    mine = [d for d in deviations if d["models_dir"] == models_rel]
    used = set()
    for result in results:
        for index, dev in enumerate(mine):
            if dev["check"] != result.check or dev["target"] != result.target:
                continue
            used.add(index)
            expected, actual = set(dev["errors"]), set(result.errors)
            if not actual:
                result.status = "FAIL"
                result.errors = [
                    "stale known deviation: this check now passes. Delete its entry "
                    f"from scripts/known-deviations.json ({dev['remove_when']})."
                ]
            elif actual == expected:
                result.status = "XFAIL"
                result.note = f"known deviation, {dev['reason']} [remove when: {dev['remove_when']}]"
            else:
                result.status = "FAIL"
                new = sorted(actual - expected)
                gone = sorted(expected - actual)
                result.errors = [f"new error: {e}" for e in new] + [
                    f"expected deviation no longer reported (update the entry): {e}" for e in gone
                ]
    for index, dev in enumerate(mine):
        if index not in used:
            results.append(
                Result(dev["check"], dev["target"], status="FAIL",
                       errors=["known deviation names a check that did not run; fix or delete the entry"])
            )
    return results


def report(models_rel: str, results: list[Result]) -> int:
    print(f"== {models_rel}")
    failures = 0
    for r in results:
        if not r.status:
            r.status = "FAIL" if r.errors else "PASS"
        print(f"{r.status:<6}{r.check:<11}{r.target}")
        if r.status == "FAIL":
            failures += 1
            for e in r.errors:
                print(f"        - {e}")
        elif r.status == "XFAIL":
            print(f"        {r.note}")
            for e in r.errors:
                print(f"        - {e}")
        elif r.note:
            print(f"        {r.note}")
    counts = {s: sum(r.status == s for r in results) for s in ("PASS", "XFAIL", "FAIL")}
    print(f"-- {counts['PASS']} passed, {counts['XFAIL']} known deviations, {counts['FAIL']} failed\n")
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("models_dirs", nargs="+", type=Path, help="e.g. release/2.0.0/models")
    parser.add_argument("--known-deviations", type=Path, default=DEFAULT_DEVIATIONS,
                        help="known-deviations file (default: %(default)s)")
    parser.add_argument("--no-known-deviations", action="store_true",
                        help="ignore the known-deviations file and report raw results")
    args = parser.parse_args(argv)

    deviations = [] if args.no_known_deviations else load_deviations(args.known_deviations)
    failures = 0
    for models in args.models_dirs:
        models = models.resolve()
        if not models.is_dir():
            print(f"not a directory: {models}", file=sys.stderr)
            return 2
        try:
            models_rel = models.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            models_rel = models.as_posix()
        results = apply_deviations(models_rel, run_models_dir(models), deviations)
        failures += report(models_rel, results)

    print("RESULT: FAIL" if failures else "RESULT: OK")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
