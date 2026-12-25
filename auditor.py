"""Offline checks for version 1 experiment bundles."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def invalid_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def read_object(path):
    with path.open("rb") as stream:
        data = stream.read(1_048_577)
    if len(data) > 1_048_576:
        raise ValueError("oversized document")
    obj = json.loads(
        data.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant
    )
    if not isinstance(obj, dict):
        raise TypeError("expected JSON object")
    return obj


def artifact(root, name):
    if not isinstance(name, str) or not all(
        NAME.fullmatch(part) and not part.endswith(".") for part in name.split("/")
    ):
        raise ValueError("invalid relative file name")
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file() or path != root / name:
        raise ValueError("expected regular file inside bundle")
    return path


def audit(manifest, expected_run=None, required=()):
    errors = []
    report = {
        "version": 1,
        "valid": False,
        "run_id": None,
        "verified_files": 0,
        "errors": errors,
    }
    try:
        root = manifest.resolve(strict=True).parent
        doc = read_object(manifest)
    except (OSError, TypeError, ValueError, RuntimeError):
        errors.append(
            "manifest: expected readable UTF-8 JSON object with unique keys (max 1 MiB)"
        )
        return report
    if type(doc.get("version")) is not int or doc["version"] != 1:
        errors.append("version: expected integer 1")
    run = doc.get("run_id")
    if not isinstance(run, str) or not NAME.fullmatch(run):
        errors.append("run_id: expected portable identifier")
    else:
        report["run_id"] = run
        if expected_run is not None and run != expected_run:
            errors.append("run_id: differs from expected run")
    for field in ("dataset", "revision"):
        if not isinstance(doc.get(field), str) or not doc[field].strip():
            errors.append(f"{field}: nonempty string required")
    if type(doc.get("seed")) is not int or doc["seed"] < 0:
        errors.append("seed: expected nonnegative integer")
    metrics = doc.get("required_metrics")
    if (
        not isinstance(metrics, list)
        or not metrics
        or any(not isinstance(m, str) or not NAME.fullmatch(m) for m in metrics)
        or len(set(metrics)) != len(metrics)
    ):
        errors.append("required_metrics: expected distinct metric names")
        metrics = []
    files = doc.get("files")
    if not isinstance(files, dict):
        errors.append("files: expected path to SHA-256 mapping")
        return report
    for name in ("config.json", "metrics.json"):
        if name not in files:
            errors.append(f"{name}: missing from files")
    for index, (name, digest) in enumerate(sorted(files.items())):
        label = name if name in ("metrics.json", "config.json") else f"files[{index}]"
        try:
            path = artifact(root, name)
            if path == manifest.resolve():
                raise ValueError("self reference")
            with path.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
        except (OSError, ValueError, RuntimeError):
            errors.append(f"{label}: missing, unreadable or unsafe path")
            continue
        if digest != actual:
            errors.append(f"{label}: SHA-256 mismatch")
            continue
        report["verified_files"] += 1
        if name not in ("config.json", "metrics.json"):
            continue
        try:
            evidence = read_object(path)
        except (OSError, TypeError, ValueError, RuntimeError):
            errors.append(f"{name}: invalid JSON object or over 1 MiB")
            continue
        if evidence.get("run_id") != run:
            errors.append(f"{name}: run_id mismatch")
        if name == "config.json":
            if type(evidence.get("seed")) is not int or evidence["seed"] != doc.get(
                "seed"
            ):
                errors.append("config.json: seed mismatch")
        else:
            for key in sorted(set(metrics).union(required)):
                value = evidence.get(key)
                if type(value) not in (int, float) or (
                    type(value) is float and not math.isfinite(value)
                ):
                    errors.append(f"metrics.json: {key} must be a finite number")
    report["valid"] = not errors
    return report


def markdown(report):
    status = "PASS" if report["valid"] else "FAIL"
    lines = [
        f"# Experiment audit: {status}",
        "",
        f"Run: `{report['run_id'] or 'unknown'}`",
        "",
        f"Verified checksums: {report['verified_files']}",
        "",
    ]
    return "\n".join(lines + [f"- {error}" for error in report["errors"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--expect-run")
    parser.add_argument("--require", action="append", default=[], metavar="METRIC")
    parser.add_argument("--format", choices=["json", "markdown"], default="json")
    args = parser.parse_args()
    if not all(NAME.fullmatch(m) for m in args.require):
        parser.error("invalid metric name")
    report = audit(args.manifest, args.expect_run, args.require)
    print(
        markdown(report) if args.format == "markdown" else json.dumps(report, indent=2)
    )
    return int(not report["valid"])


if __name__ == "__main__":
    raise SystemExit(main())
