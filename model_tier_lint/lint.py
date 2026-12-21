"""Validate the structure of JSON model-tier catalogs."""

from __future__ import annotations

import json
import math
from os import PathLike

DEFAULT_TIERS = {"T1", "T2", "T3"}


def lint(entries: object, known_tiers: set[str] | None = None) -> list[str]:
    """Return violations by entry index without copying catalog values into logs."""
    if not isinstance(entries, list):
        return ["catalog must be a JSON array"]

    tiers = known_tiers if known_tiers is not None else DEFAULT_TIERS
    errors: list[str] = []
    first_seen: dict[str, int] = {}
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"entry {i}: not an object")
            continue

        model_id = entry.get("model_id")
        if model_id is None:
            errors.append(f"entry {i}: missing required field 'model_id'")
        elif not isinstance(model_id, str) or not model_id.strip():
            errors.append(f"entry {i}: model_id must be a nonblank string")
        elif model_id in first_seen:
            errors.append(
                f"entry {i}: duplicate model_id (first seen at entry {first_seen[model_id]})"
            )
        else:
            first_seen[model_id] = i

        tier = entry.get("tier")
        if tier is None:
            errors.append(f"entry {i}: missing required field 'tier'")
        elif not isinstance(tier, str) or not tier.strip():
            errors.append(f"entry {i}: tier must be a nonblank string")
        elif tier not in tiers:
            errors.append(f"entry {i}: unknown tier")
    return errors


class _InvalidCatalog(Exception):
    """A value-free diagnostic that can be returned to the caller."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise _InvalidCatalog("catalog contains a duplicate JSON key")
    return obj


def _finite_number(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise _InvalidCatalog("catalog contains a non-finite number")
    return value


def lint_file(
    path: str | PathLike[str], known_tiers: set[str] | None = None
) -> tuple[bool, list[str]]:
    """Read one UTF-8 catalog and return (valid, diagnostics), including read errors."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(
                fh,
                object_pairs_hook=_unique_object,
                parse_constant=_finite_number,
                parse_float=_finite_number,
            )
    except OSError as exc:
        return False, [f"cannot read catalog ({type(exc).__name__})"]
    except UnicodeDecodeError:
        return False, ["catalog must be UTF-8"]
    except json.JSONDecodeError as exc:
        return False, [f"invalid JSON at line {exc.lineno}, column {exc.colno}"]
    except _InvalidCatalog as exc:
        return False, [str(exc)]
    except (ValueError, RecursionError):
        return False, ["catalog could not be decoded within JSON parser limits"]

    errors = lint(data, known_tiers)
    return not errors, errors
