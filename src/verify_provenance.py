#!/usr/bin/env python3
"""
verify_provenance.py — Cryptographic Raw-Data Lineage, Complete Dependency Inventory,
Claim-Label Neutrality Linter, Finite-Float, Exact Claim-Partition (25+17+19+19+20+40+16 = 156),
& Outer-Manifest Trust-Anchor Verifier.

Scope Note:
  Provenance certificates verify deterministic numerical reproduction from SHA-256-locked
  input files only; they do NOT certify physical, codicological, historical, or linguistic
  interpretations. Claim labels and notes are mechanically linted to enforce strictly
  operational, measurement-defined terminology.

Fails closed (exit 1) on:
  1. Missing, zero-byte, byte-length-mismatched, or SHA-256-mismatched files in
     data/provenance_manifest.json (11 external primary sources) OR
     data/dependency_inventory_all_inputs.json (all 68 consumed/staged inputs incl. 56 scans & canvas index);
  2. Any uninventoried extra file in scans/ or data/;
  3. Any non-finite float (NaN, +Inf, -Inf) anywhere in metrics_json, claims_json, inventory, or certificates;
  4. Any phase claim count differing from 25 + 17 + 19 + 19 + 20 + 40 + 16 = 156, empty claims,
     or duplicate claim_id / label;
  5. Any forbidden causal/interpretive buzzword in a claim label or note (FORBIDDEN_INTERPRETIVE_CLAIM_LABEL_RE);
  6. Any mismatch in parser_script_sha256, metrics_json_sha256, or generated figure plate SHA-256
     against pinned expectations;
  7. Any claim value drifting beyond rel_tol from resolved metrics_json[metric_dot_path];
  8. Any missing, unlisted, or SHA-256-mismatched file against outer COMPLETE_CANDIDATE_MANIFEST.sha256
     when verify-outer-manifest is invoked.
"""

from __future__ import annotations
import argparse
from datetime import datetime
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any

URI_OR_DOI_RE = re.compile(r"^(https?://\S+|10\.\d{4,9}/\S+|doi:10\.\d{4,9}/\S+)$", re.IGNORECASE)
FORBIDDEN_EYEBALL_NOTES_RE = re.compile(r"\b(eyeball|hand[- ]?typed|approx[- ]?read|guessed)\b", re.IGNORECASE)
FORBIDDEN_INTERPRETIVE_CLAIM_LABEL_RE = re.compile(
    r"(\bcalfskin(?:s)?\b|\bgoatskin(?:s)?\b|\bsheepskin(?:s)?\b|\bdouble[- ]?pounced\b"
    r"|\bwaney\b|\bnever[- ]+creased\b|\bworkshop[- ]+machine\b|\bpaduan\b"
    r"|\bgallo[- ]?italic\b|\bkill[- ]?shot\b|\bproof\b|\bproven\b|\bproves\b"
    r"|\bden[- ]+mus\b|\bder[- ]+mus\b|\bgerman\b|\bcielab\b"
    r"|\bdecoding\b|\bdecoded\b|\bdeciphered\b|\bsolved\b"
    r"|\bpatron\b|\bghibelline\b|\bhartlieb\b|\bfontana\b|\broccabonella\b"
    r"|\bcappelli\b|\bnotarial\b|\belongat[ae]\b)",
    re.IGNORECASE,
)
EXPECTED_PHASE_PARTITION = [25, 17, 19, 19, 20, 40, 16]
EXPECTED_TOTAL_CLAIMS = 156


def _read_bytes_eio_retry(path: Path, tries: int = 6) -> bytes:
    """Reads file bytes, retrying solely on transient WSL2/9p errno.EIO bursts."""
    for attempt in range(tries):
        try:
            return path.read_bytes()
        except OSError as exc:
            if exc.errno != errno.EIO or attempt == tries - 1:
                raise
            time.sleep(0.15 * (attempt + 1))
    raise RuntimeError("Unreachable")


def _stat_size_eio_retry(path: Path, tries: int = 6) -> int:
    for attempt in range(tries):
        try:
            return path.stat().st_size
        except OSError as exc:
            if exc.errno != errno.EIO or attempt == tries - 1:
                raise
            time.sleep(0.15 * (attempt + 1))
    raise RuntimeError("Unreachable")


def _is_file_eio_retry(path: Path, tries: int = 6) -> bool:
    for attempt in range(tries):
        try:
            return path.is_file()
        except OSError as exc:
            if exc.errno != errno.EIO or attempt == tries - 1:
                raise
            time.sleep(0.15 * (attempt + 1))
    raise RuntimeError("Unreachable")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(_read_bytes_eio_retry(path)).hexdigest()


def parse_iso_utc(ts: str) -> str:
    clean = ts.strip()
    if not clean.endswith(("Z", "+00:00")):
        raise ValueError(f"fetch_utc '{ts}' must carry explicit UTC zone ('Z' or '+00:00').")
    datetime.fromisoformat(clean.replace("Z", "+00:00"))
    return clean


def resolve_dot_path(obj: Any, path: str) -> Any:
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            raise KeyError(f"Metric path '{path}' missing at segment '{part}'.")
    return cur


def find_nonfinite_numbers(obj: Any, prefix: str = "$") -> list[str]:
    """Recursively locates any NaN, +Inf, or -Inf numeric values in a parsed JSON tree."""
    bad: list[str] = []
    if isinstance(obj, float):
        if not math.isfinite(obj):
            bad.append(f"{prefix}={obj!r}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            bad.extend(find_nonfinite_numbers(v, f"{prefix}.{k}"))
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            bad.extend(find_nonfinite_numbers(v, f"{prefix}[{idx}]"))
    return bad


def load_json_strict_finite(path: Path, label: str) -> tuple[Any, list[str]]:
    """Loads JSON from disk and flags both JSON parse errors and any non-finite float constants."""
    nonfinite_tokens: list[str] = []

    def _reject_const(tok: str) -> float:
        nonfinite_tokens.append(tok)
        return float(tok)

    raw_text = _read_bytes_eio_retry(path).decode("utf-8")
    data = json.loads(raw_text, parse_constant=_reject_const)
    errors: list[str] = []
    tree_bad = find_nonfinite_numbers(data)
    if nonfinite_tokens or tree_bad:
        locs = ", ".join(tree_bad[:10]) if tree_bad else ", ".join(nonfinite_tokens[:10])
        errors.append(f"NON-FINITE NUMBER in {label} ({path}): {locs}")
    return data, errors


def lock_raw_artifact(
    raw_file: Path,
    source_uri: str,
    fetch_utc: str,
    manifest_path: Path,
    dataset_id: str | None = None,
) -> dict[str, Any]:
    if not raw_file.is_file() or raw_file.stat().st_size == 0:
        raise ValueError(f"Raw file '{raw_file}' does not exist or is empty (0 bytes).")
    if not URI_OR_DOI_RE.match(source_uri.strip()):
        raise ValueError(f"source_uri '{source_uri}' must be an https:// URL or 10.xxxx/... DOI.")
    utc_norm = parse_iso_utc(fetch_utc)
    if FORBIDDEN_EYEBALL_NOTES_RE.search(source_uri):
        raise ValueError("Eyeballed / hand-typed figures are forbidden as raw data sources.")

    manifest: dict[str, Any] = {"schema": "scubarc.raw_provenance.v1", "artifacts": []}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    did = dataset_id or raw_file.name
    entry = {
        "dataset_id": did,
        "raw_path": str(raw_file.resolve()),
        "bytes": raw_file.stat().st_size,
        "raw_sha256": sha256_file(raw_file),
        "source_uri": source_uri.strip(),
        "fetch_utc": utc_norm,
    }
    manifest["artifacts"] = [a for a in manifest.get("artifacts", []) if a.get("dataset_id") != did] + [entry]
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def verify_claims_lineage(
    manifest_path: Path,
    parser_script: Path,
    metrics_json_path: Path,
    claims_doc: dict[str, Any],
    expected_claims: int | None = None,
    expected_parser_sha256: str | None = None,
    expected_metrics_sha256: str | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    if not manifest_path.is_file():
        return {"passed": False, "errors": [f"Missing manifest: {manifest_path}"]}

    try:
        manifest, mf_errs = load_json_strict_finite(manifest_path, "provenance_manifest")
        errors.extend(mf_errs)
    except Exception as exc:  # noqa: BLE001
        return {"passed": False, "errors": [f"Invalid JSON in manifest {manifest_path}: {exc}"]}

    if manifest.get("schema") != "scubarc.raw_provenance.v1":
        errors.append("Invalid provenance manifest schema.")

    artifacts = manifest.get("artifacts", [])
    by_id: dict[str, dict[str, Any]] = {}
    if not isinstance(artifacts, list) or len(artifacts) < 1:
        errors.append("Manifest registers 0 raw data artifacts.")
    else:
        for art in artifacts:
            did = str(art.get("dataset_id", "")).strip()
            if not did:
                errors.append("Manifest artifact missing dataset_id.")
                continue
            if did in by_id:
                errors.append(f"Duplicate dataset_id '{did}' in provenance manifest.")
            rp = Path(str(art.get("raw_path", "")))
            if not rp.is_absolute() and not rp.is_file():
                rp = manifest_path.resolve().parent.parent / rp
            try:
                parse_iso_utc(str(art.get("fetch_utc", "")))
            except Exception as exc:  # noqa: BLE001
                errors.append(f"Artifact '{did}' invalid fetch_utc: {exc}")
            if not URI_OR_DOI_RE.match(str(art.get("source_uri", ""))):
                errors.append(f"Artifact '{did}' missing valid URL/DOI source_uri.")
            if not _is_file_eio_retry(rp):
                errors.append(f"Artifact '{did}' raw file missing on disk: {rp}")
            else:
                live_bytes = _stat_size_eio_retry(rp)
                expected_bytes = art.get("bytes")
                if live_bytes <= 0 or (expected_bytes is not None and live_bytes != expected_bytes):
                    errors.append(
                        f"RAW FILE BYTE-LENGTH MISMATCH on '{did}': disk bytes={live_bytes} != locked={expected_bytes}."
                    )
                live_sha = sha256_file(rp)
                if live_sha != art.get("raw_sha256"):
                    errors.append(
                        f"RAW FILE TAMPER/DRIFT on '{did}': disk sha256={live_sha} != locked={art.get('raw_sha256')}."
                    )
            by_id[did] = art

    if not parser_script.is_file() or parser_script.stat().st_size == 0:
        errors.append(f"Missing or empty parser_script: {parser_script}")
        parser_sha = ""
    else:
        parser_sha = sha256_file(parser_script)
        if expected_parser_sha256 and parser_sha != expected_parser_sha256:
            errors.append(
                f"PARSER SHA-256 PIN MISMATCH on '{parser_script}': disk={parser_sha} != pinned={expected_parser_sha256}."
            )

    if not metrics_json_path.is_file() or metrics_json_path.stat().st_size == 0:
        errors.append(f"Missing or empty computed metrics_json: {metrics_json_path}")
        metrics_data = {}
        metrics_sha = ""
    else:
        metrics_sha = sha256_file(metrics_json_path)
        if expected_metrics_sha256 and metrics_sha != expected_metrics_sha256:
            errors.append(
                f"METRICS SHA-256 PIN MISMATCH on '{metrics_json_path}': disk={metrics_sha} != pinned={expected_metrics_sha256}."
            )
        try:
            metrics_data, m_errs = load_json_strict_finite(metrics_json_path, "metrics_json")
            errors.extend(m_errs)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Invalid JSON in metrics_json {metrics_json_path}: {exc}")
            metrics_data = {}

    c_bad = find_nonfinite_numbers(claims_doc)
    if c_bad:
        errors.append(f"NON-FINITE NUMBER in claims_doc: {', '.join(c_bad[:10])}")

    claims = claims_doc.get("claims", [])
    verified_rows: list[dict[str, Any]] = []
    if not isinstance(claims, list) or len(claims) < 1:
        errors.append("claims_json must contain a non-empty 'claims' list.")
    else:
        if expected_claims is not None and len(claims) != expected_claims:
            errors.append(
                f"CLAIM COUNT MISMATCH: expected {expected_claims} claims, found {len(claims)}."
            )
        seen_claim_ids: set[str] = set()
        seen_labels: set[str] = set()
        for idx, cl in enumerate(claims):
            tag = f"claims[{idx}]"
            if not isinstance(cl, dict):
                errors.append(f"{tag} must be a JSON object.")
                continue
            cid = str(cl.get("claim_id", "")).strip()
            if cid:
                if cid in seen_claim_ids:
                    errors.append(f"{tag} duplicate claim_id '{cid}'.")
                seen_claim_ids.add(cid)
            label = str(cl.get("label", "")).strip()
            if label:
                if label in seen_labels:
                    errors.append(f"{tag} duplicate claim label '{label}'.")
                seen_labels.add(label)
            did = str(cl.get("dataset_id", "")).strip()
            mpath = str(cl.get("metric_dot_path", "")).strip()
            if not label or not did or not mpath:
                errors.append(f"{tag} must specify 'label', 'dataset_id', and 'metric_dot_path' (hand-typed literals forbidden).")
                continue
            note_str = str(cl.get("note", ""))
            if FORBIDDEN_EYEBALL_NOTES_RE.search(label) or FORBIDDEN_EYEBALL_NOTES_RE.search(note_str):
                errors.append(f"{tag} ('{label}') flagged for eyeballed/hand-typed provenance.")
            m_interp_lbl = FORBIDDEN_INTERPRETIVE_CLAIM_LABEL_RE.search(label)
            m_interp_note = FORBIDDEN_INTERPRETIVE_CLAIM_LABEL_RE.search(note_str)
            if m_interp_lbl or m_interp_note:
                bad_term = (m_interp_lbl or m_interp_note).group(0)  # type: ignore[union-attr]
                errors.append(
                    f"INTERPRETIVE CLAIM LABEL FORBIDDEN in {tag} ('{label}'): term '{bad_term}' violates numeric-only operational certificate scope."
                )
            if did not in by_id:
                errors.append(f"{tag} ('{label}') references unregistered dataset_id '{did}'.")
            try:
                actual = resolve_dot_path(metrics_data, mpath)
            except KeyError as exc:
                errors.append(f"{tag} ('{label}') failed lookup in metrics_json: {exc}")
                continue

            if isinstance(actual, float) and not math.isfinite(actual):
                errors.append(f"{tag} ('{label}') NON-FINITE NUMBER at metrics_json[{mpath}]: {actual!r}.")
                continue

            claimed = cl.get("claimed_value")
            if isinstance(claimed, (int, float)) and not isinstance(claimed, bool):
                if not isinstance(actual, (int, float)) or isinstance(actual, bool):
                    errors.append(
                        f"{tag} ('{label}') TYPE MISMATCH: numeric claimed_value={claimed!r} vs non-numeric actual={actual!r}."
                    )
                    continue
                try:
                    f_act = float(actual)
                    f_clm = float(claimed)
                    tol = float(cl.get("rel_tol", 1e-6))
                    if not (math.isfinite(f_act) and math.isfinite(f_clm) and math.isfinite(tol)) or tol < 0.0:
                        errors.append(
                            f"{tag} ('{label}') NON-FINITE OR NEGATIVE TOLERANCE: actual={f_act!r}, claimed={f_clm!r}, rel_tol={tol!r}."
                        )
                        continue
                    scale = max(abs(f_act), 1e-30)
                    rel_err = abs(f_act - f_clm) / scale if abs(f_act) > 0 else abs(f_clm)
                    if (not math.isfinite(rel_err)) or (rel_err > tol):
                        errors.append(
                            f"{tag} ('{label}') VALUE DRIFT: claimed={f_clm} vs parser_output[{mpath}]={f_act} (rel_err={rel_err:.3g} > tol={tol})."
                        )
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{tag} numeric comparison error: {exc}")
            else:
                if (isinstance(actual, bool) ^ isinstance(claimed, bool)) or (actual != claimed):
                    errors.append(f"{tag} ('{label}') exact match failed: claimed={claimed!r} != actual={actual!r}.")

            verified_rows.append({
                "label": label,
                "dataset_id": did,
                "metric_dot_path": mpath,
                "verified_value": actual,
            })

    return {
        "schema": "scubarc.provenance_certificate.v1",
        "scope_boundary": (
            "Verifies deterministic numerical reproduction from SHA-256-locked input files only; "
            "does NOT certify physical, codicological, historical, or linguistic interpretations."
        ),
        "passed": len(errors) == 0,
        "n_errors": len(errors),
        "errors": errors,
        "parser_script": str(parser_script),
        "parser_sha256": parser_sha,
        "metrics_json": str(metrics_json_path),
        "metrics_sha256": metrics_sha,
        "n_claims_verified": len(verified_rows),
        "verified_claims": verified_rows,
    }


def verify_bundle_integrity(
    root_dir: Path,
    manifest_rel: Path,
    inventory_rel: Path,
) -> dict[str, Any]:
    """
    Fail-closed full-bundle verifier across:
      - data/provenance_manifest.json (11 locked primary sources)
      - data/dependency_inventory_all_inputs.json (all 68 consumed/staged inputs + derived canvas index lineage)
      - Zero uninventoried extra files in scans/ or data/
      - Exact 25+17+19+19+20+40+16 = 156 claim partition across Phases 1-7 + claim-label neutrality linter
      - Zero non-finite floats across all metrics, claims, inventory, and certificates
      - Exact pinned parser_script_sha256, metrics_json_sha256, and composite figure SHA-256 digests.
    """
    errors: list[str] = []
    root = root_dir.resolve()
    manifest_path = manifest_rel if manifest_rel.is_absolute() else (root / manifest_rel)
    inventory_path = inventory_rel if inventory_rel.is_absolute() else (root / inventory_rel)

    if not manifest_path.is_file():
        errors.append(f"Missing provenance manifest: {manifest_path}")
        return {"passed": False, "n_errors": len(errors), "errors": errors}
    if not inventory_path.is_file():
        errors.append(f"Missing dependency inventory: {inventory_path}")
        return {"passed": False, "n_errors": len(errors), "errors": errors}

    try:
        manifest, mf_errs = load_json_strict_finite(manifest_path, "provenance_manifest")
        errors.extend(mf_errs)
    except Exception as exc:  # noqa: BLE001
        return {"passed": False, "n_errors": 1, "errors": [f"Invalid JSON in provenance manifest: {exc}"]}

    try:
        inventory, inv_errs = load_json_strict_finite(inventory_path, "dependency_inventory")
        errors.extend(inv_errs)
    except Exception as exc:  # noqa: BLE001
        return {"passed": False, "n_errors": 1, "errors": [f"Invalid JSON in dependency inventory: {exc}"]}

    if inventory.get("schema") != "voynich.ms408.dependency_inventory.v1":
        errors.append(f"Invalid dependency inventory schema: {inventory.get('schema')!r}")

    inputs = inventory.get("inputs", [])
    expected_total_inputs = inventory.get("summary_counts", {}).get("total_inventoried_inputs", 68)
    if not isinstance(inputs, list) or len(inputs) != expected_total_inputs or len(inputs) < 68:
        errors.append(
            f"INVENTORY COUNT MISMATCH: expected {expected_total_inputs} (>=68) inputs, found {len(inputs) if isinstance(inputs, list) else 'non-list'}."
        )

    required_input_keys = {
        "input_id",
        "rel_path",
        "bytes",
        "sha256",
        "consumed_by_phases",
        "artifact_role",
        "folio_or_canvas_mapping",
        "documented_provenance",
        "derived_lineage",
        "missing_provenance_fields",
    }
    valid_roles = {
        "primary_transliteration",
        "historical_baseline",
        "iiif_manifest",
        "derived_canvas_index",
        "iiif_full_folio_scan",
        "iiif_detail_crop",
    }

    inv_by_rel: dict[str, dict[str, Any]] = {}
    seen_input_ids: set[str] = set()
    if isinstance(inputs, list):
        for idx, item in enumerate(inputs):
            if not isinstance(item, dict):
                errors.append(f"inputs[{idx}] is not a JSON object.")
                continue
            missing_k = required_input_keys - set(item.keys())
            if missing_k:
                errors.append(f"inputs[{idx}] missing required keys: {sorted(missing_k)}")
                continue
            iid = str(item["input_id"]).strip()
            rpath = str(item["rel_path"]).strip()
            role = str(item["artifact_role"]).strip()
            if role not in valid_roles:
                errors.append(f"Input '{iid}' invalid artifact_role '{role}'.")
            if iid in seen_input_ids:
                errors.append(f"Duplicate input_id '{iid}' in dependency inventory.")
            seen_input_ids.add(iid)
            if rpath in inv_by_rel:
                errors.append(f"Duplicate rel_path '{rpath}' in dependency inventory.")
            inv_by_rel[rpath] = item

            fpath = root / rpath
            if not _is_file_eio_retry(fpath):
                errors.append(f"INVENTORY INPUT MISSING ON DISK: '{iid}' ({rpath})")
            else:
                live_b = _stat_size_eio_retry(fpath)
                if live_b <= 0 or live_b != item["bytes"]:
                    errors.append(
                        f"INVENTORY BYTE-LENGTH MISMATCH on '{iid}' ({rpath}): disk={live_b} != pinned={item['bytes']}."
                    )
                live_h = sha256_file(fpath)
                if live_h != item["sha256"]:
                    errors.append(
                        f"INVENTORY SHA-256 MISMATCH on '{iid}' ({rpath}): disk={live_h} != pinned={item['sha256']}."
                    )

    mf_arts = manifest.get("artifacts", [])
    if not isinstance(mf_arts, list) or len(mf_arts) != 11:
        errors.append(f"Provenance manifest expected 11 primary artifacts, found {len(mf_arts) if isinstance(mf_arts, list) else 'non-list'}.")
    else:
        for art in mf_arts:
            rp_str = str(art.get("raw_path", ""))
            if rp_str not in inv_by_rel:
                errors.append(f"Provenance manifest artifact '{rp_str}' missing from dependency_inventory_all_inputs.json.")
            else:
                inv_e = inv_by_rel[rp_str]
                if inv_e.get("sha256") != art.get("raw_sha256") or inv_e.get("bytes") != art.get("bytes"):
                    errors.append(f"Hash/byte discrepancy between provenance_manifest and dependency_inventory on '{rp_str}'.")

    iiif_mf_p = root / "data/yale_ms408_iiif_manifest_2002046.json"
    iiif_idx_p = root / "data/yale_iiif_canvas_index.json"
    if iiif_mf_p.is_file() and iiif_idx_p.is_file():
        try:
            iiif_mf_doc, e1 = load_json_strict_finite(iiif_mf_p, "yale_iiif_manifest")
            iiif_idx_doc, e2 = load_json_strict_finite(iiif_idx_p, "yale_iiif_canvas_index")
            errors.extend(e1)
            errors.extend(e2)
            derived_idx: dict[str, dict[str, Any]] = {}
            for c in iiif_mf_doc.get("items", []):
                lbl = c["label"]["none"][0]
                body = c["items"][0]["items"][0]["body"]
                svc = body["service"][0].get("@id") or body["service"][0].get("id")
                derived_idx[lbl] = {"svc": svc, "w": c["width"], "h": c["height"]}
            if derived_idx != iiif_idx_doc:
                errors.append("DERIVED CANVAS INDEX MISMATCH: data/yale_iiif_canvas_index.json does not match deterministic projection of yale_ms408_iiif_manifest_2002046.json.")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Failed verifying derived canvas index lineage: {exc}")

    scans_dir = root / "scans"
    if not scans_dir.is_dir():
        errors.append("Missing scans/ directory.")
    else:
        for p in sorted(scans_dir.rglob("*")):
            if p.is_file():
                rel_p = p.relative_to(root).as_posix()
                if rel_p not in inv_by_rel:
                    errors.append(f"UNINVENTORIED FILE IN scans/: {rel_p}")

    phase_pins = inventory.get("phase_verification_pins", [])
    pinned_metrics_rels = {
        str(pp.get("metrics_json", ""))
        for pp in phase_pins
        if isinstance(pp, dict) and pp.get("metrics_json")
    }
    allowed_data_rels = set(inv_by_rel.keys()) | pinned_metrics_rels | {
        manifest_path.relative_to(root).as_posix(),
        inventory_path.relative_to(root).as_posix(),
    }
    data_dir = root / "data"
    if not data_dir.is_dir():
        errors.append("Missing data/ directory.")
    else:
        for p in sorted(data_dir.rglob("*")):
            if p.is_file():
                rel_p = p.relative_to(root).as_posix()
                if rel_p not in allowed_data_rels:
                    errors.append(f"UNINVENTORIED FILE IN data/: {rel_p}")

    part = inventory.get("expected_claim_partition", {})
    if part.get("per_phase") != EXPECTED_PHASE_PARTITION or part.get("total_claims") != EXPECTED_TOTAL_CLAIMS:
        errors.append(
            f"CLAIM PARTITION SPEC DRIFT: inventory has {part!r}, required {EXPECTED_PHASE_PARTITION} = {EXPECTED_TOTAL_CLAIMS}."
        )

    if not isinstance(phase_pins, list) or len(phase_pins) != 7:
        errors.append(f"Expected 7 phase_verification_pins, found {len(phase_pins) if isinstance(phase_pins, list) else 'non-list'}.")
        total_verified = 0
    else:
        observed_partition: list[int] = []
        total_verified = 0
        for idx, pp in enumerate(phase_pins):
            exp_phase_num = idx + 1
            exp_phase_claims = EXPECTED_PHASE_PARTITION[idx]
            if pp.get("phase") != exp_phase_num:
                errors.append(f"phase_verification_pins[{idx}] expected phase={exp_phase_num}, got {pp.get('phase')!r}.")
            if pp.get("expected_claims") != exp_phase_claims:
                errors.append(
                    f"Phase {exp_phase_num} pinned expected_claims={pp.get('expected_claims')!r} != required {exp_phase_claims}."
                )

            ps_path = root / str(pp.get("parser_script", ""))
            mj_path = root / str(pp.get("metrics_json", ""))
            cj_path = root / str(pp.get("claims_json", ""))
            cert_path = root / str(pp.get("certificate_json", ""))
            exp_ps_sha = str(pp.get("parser_script_sha256", ""))
            exp_mj_sha = str(pp.get("metrics_json_sha256", ""))

            if not cj_path.is_file():
                errors.append(f"Phase {exp_phase_num} missing claims_json: {cj_path}")
                observed_partition.append(0)
                continue

            try:
                claims_doc, cj_errs = load_json_strict_finite(cj_path, f"phase{exp_phase_num}_claims_json")
                errors.extend(cj_errs)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"Phase {exp_phase_num} invalid JSON in {cj_path}: {exc}")
                observed_partition.append(0)
                continue

            claims_list = claims_doc.get("claims", [])
            n_cl = len(claims_list) if isinstance(claims_list, list) else 0
            observed_partition.append(n_cl)

            res = verify_claims_lineage(
                manifest_path=manifest_path,
                parser_script=ps_path,
                metrics_json_path=mj_path,
                claims_doc=claims_doc,
                expected_claims=exp_phase_claims,
                expected_parser_sha256=exp_ps_sha,
                expected_metrics_sha256=exp_mj_sha,
            )
            if not res["passed"]:
                for e in res["errors"]:
                    errors.append(f"[Phase {exp_phase_num}] {e}")
            total_verified += res.get("n_claims_verified", 0)

            if not cert_path.is_file():
                errors.append(f"Phase {exp_phase_num} missing provenance certificate: {cert_path}")
            else:
                try:
                    cert_doc, cert_errs = load_json_strict_finite(cert_path, f"phase{exp_phase_num}_certificate")
                    errors.extend(cert_errs)
                    if cert_doc.get("passed") is not True or cert_doc.get("n_errors") != 0:
                        errors.append(f"Phase {exp_phase_num} certificate on disk is not passed=True / n_errors=0.")
                    if cert_doc.get("n_claims_verified") != exp_phase_claims:
                        errors.append(
                            f"Phase {exp_phase_num} certificate n_claims_verified={cert_doc.get('n_claims_verified')} != {exp_phase_claims}."
                        )
                    if cert_doc.get("parser_sha256") != exp_ps_sha:
                        errors.append(
                            f"Phase {exp_phase_num} certificate PARSER SHA-256 PIN MISMATCH: cert={cert_doc.get('parser_sha256')} != pinned={exp_ps_sha}."
                        )
                    if cert_doc.get("metrics_sha256") != exp_mj_sha:
                        errors.append(
                            f"Phase {exp_phase_num} certificate METRICS SHA-256 PIN MISMATCH: cert={cert_doc.get('metrics_sha256')} != pinned={exp_mj_sha}."
                        )
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"Phase {exp_phase_num} invalid certificate JSON {cert_path}: {exc}")

        if observed_partition != EXPECTED_PHASE_PARTITION or sum(observed_partition) != EXPECTED_TOTAL_CLAIMS:
            errors.append(
                f"CLAIM COUNT MISMATCH ACROSS PHASES: observed={observed_partition} (sum={sum(observed_partition)}) != required {EXPECTED_PHASE_PARTITION} (sum={EXPECTED_TOTAL_CLAIMS})."
            )

    fig_pins = inventory.get("generated_figure_pins", [])
    if not isinstance(fig_pins, list) or len(fig_pins) != 3:
        errors.append(f"Expected 3 generated_figure_pins, found {len(fig_pins) if isinstance(fig_pins, list) else 'non-list'}.")
    else:
        for fp in fig_pins:
            frel = str(fp.get("rel_path", ""))
            fpath = root / frel
            if not _is_file_eio_retry(fpath):
                errors.append(f"GENERATED FIGURE MISSING ON DISK: {frel}")
            else:
                fb = _stat_size_eio_retry(fpath)
                fh = sha256_file(fpath)
                if fb <= 0 or fb != fp.get("bytes"):
                    errors.append(f"GENERATED FIGURE BYTE MISMATCH on {frel}: disk={fb} != pinned={fp.get('bytes')}.")
                if fh != fp.get("sha256"):
                    errors.append(f"GENERATED FIGURE SHA-256 MISMATCH on {frel}: disk={fh} != pinned={fp.get('sha256')}.")

    return {
        "schema": "voynich.ms408.bundle_verification.v1",
        "passed": len(errors) == 0,
        "n_errors": len(errors),
        "errors": errors,
        "n_inputs_verified": len(inv_by_rel),
        "claim_partition_required": EXPECTED_PHASE_PARTITION,
        "total_claims_verified": total_verified,
    }


def verify_outer_manifest(root_dir: Path, outer_manifest_path: Path) -> dict[str, Any]:
    """
    Verifies the complete bundle directory tree against the external trust-anchor
    COMPLETE_CANDIDATE_MANIFEST.sha256 sitting outside the bundle root (R13).
    Checks exact 1-to-1 file set equality (0 missing, 0 unlisted extra files) and
    exact SHA-256 equality across every file in root_dir.
    """
    errors: list[str] = []
    root = root_dir.resolve()
    if not outer_manifest_path.is_file() or outer_manifest_path.stat().st_size == 0:
        return {
            "passed": False,
            "n_errors": 1,
            "errors": [f"OUTER MANIFEST MISSING OR EMPTY: {outer_manifest_path}"],
            "n_files_verified": 0,
        }

    line_re = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+)$")
    pinned: dict[str, str] = {}
    for lineno, raw_line in enumerate(_read_bytes_eio_retry(outer_manifest_path).decode("utf-8").splitlines(), 1):
        s = raw_line.strip()
        if not s or s.startswith("#"):
            continue
        m = line_re.match(s)
        if not m:
            errors.append(f"OUTER MANIFEST FORMAT ERROR at line {lineno}: {raw_line!r}")
            continue
        digest, rel_raw = m.group(1).lower(), m.group(2).strip()
        if rel_raw.startswith("./"):
            rel_raw = rel_raw[2:]
        for bundle_prefix in ("Voynich-MS408-Audit/", "voynich-ms408-structural-audit/"):
            if rel_raw.startswith(bundle_prefix):
                rel_raw = rel_raw[len(bundle_prefix) :]
                break
        if not rel_raw or ".." in Path(rel_raw).parts:
            errors.append(f"OUTER MANIFEST INVALID PATH at line {lineno}: {rel_raw!r}")
            continue
        if rel_raw in pinned:
            errors.append(f"OUTER MANIFEST DUPLICATE ENTRY: {rel_raw}")
            continue
        pinned[rel_raw] = digest

    disk_files: dict[str, Path] = {}
    for cur_root, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        cur_p = Path(cur_root)
        for fname in sorted(files):
            fp = cur_p / fname
            disk_files[fp.relative_to(root).as_posix()] = fp

    for rel_p in sorted(set(pinned) - set(disk_files)):
        errors.append(f"OUTER MANIFEST MISSING FILE ON DISK: {rel_p}")
    for rel_p in sorted(set(disk_files) - set(pinned)):
        errors.append(f"OUTER MANIFEST UNLISTED EXTRA FILE ON DISK: {rel_p}")

    verified_cnt = 0
    for rel_p in sorted(set(pinned) & set(disk_files)):
        live_sha = sha256_file(disk_files[rel_p])
        if live_sha != pinned[rel_p]:
            errors.append(
                f"OUTER MANIFEST SHA-256 MISMATCH on '{rel_p}': disk={live_sha} != outer_manifest={pinned[rel_p]}."
            )
        else:
            verified_cnt += 1

    return {
        "schema": "voynich.ms408.outer_manifest_verification.v1",
        "passed": len(errors) == 0,
        "n_errors": len(errors),
        "errors": errors,
        "outer_manifest": str(outer_manifest_path),
        "n_files_expected": len(pinned),
        "n_files_verified": verified_cnt,
    }


def run_selftest() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        raw_csv = tdir / "lee2020_fig5_digitized_table.csv"
        raw_csv.write_text("lambda_um,alpha_95cl\n10.0,92.0\n52.0,1.0\n", encoding="utf-8")
        parser_py = tdir / "parse_curve.py"
        parser_py.write_text("# deterministic parser\n", encoding="utf-8")
        metrics_json = tdir / "metrics.json"
        metrics_json.write_text(json.dumps({"eot_wash": {"alpha_10um": 92.0, "n_channels": 35}}), encoding="utf-8")
        manifest_json = tdir / "manifest.json"

        lock_raw_artifact(
            raw_csv,
            source_uri="https://doi.org/10.1103/PhysRevLett.124.101101",
            fetch_utc="2026-12-28T22:00:00Z",
            manifest_path=manifest_json,
            dataset_id="lee2020_table",
        )

        good_claims = {
            "claims": [
                {
                    "label": "Eot-Wash 10 um 95% CL |alpha| bound",
                    "dataset_id": "lee2020_table",
                    "metric_dot_path": "eot_wash.alpha_10um",
                    "claimed_value": 92.0,
                    "rel_tol": 1e-6,
                }
            ]
        }
        v_good = verify_claims_lineage(manifest_json, parser_py, metrics_json, good_claims, expected_claims=1)

        bad_float = {
            "claims": [
                {
                    "label": "Misread 10 um ratio",
                    "dataset_id": "lee2020_table",
                    "metric_dot_path": "eot_wash.alpha_10um",
                    "claimed_value": 4500.0,
                }
            ]
        }
        v_bad_float = verify_claims_lineage(manifest_json, parser_py, metrics_json, bad_float)

        bad_buzzword = {
            "claims": [
                {
                    "label": "Proven Calfskin Kill-Shot",
                    "dataset_id": "lee2020_table",
                    "metric_dot_path": "eot_wash.alpha_10um",
                    "claimed_value": 92.0,
                    "rel_tol": 1e-6,
                }
            ]
        }
        v_bad_buzzword = verify_claims_lineage(manifest_json, parser_py, metrics_json, bad_buzzword, expected_claims=1)

        unlinked = {"claims": [{"label": "Unpinned Alaska M7.2 attribution", "claimed_value": "2023-07-16"}]}
        v_unlinked = verify_claims_lineage(manifest_json, parser_py, metrics_json, unlinked)

        nan_metrics = tdir / "nan_metrics.json"
        nan_metrics.write_text('{"eot_wash": {"alpha_10um": NaN, "n_channels": 35}}', encoding="utf-8")
        v_nan = verify_claims_lineage(manifest_json, parser_py, nan_metrics, good_claims)

        raw_csv.write_text("lambda_um,alpha_95cl\n10.0,999.0\n", encoding="utf-8")
        v_tampered = verify_claims_lineage(manifest_json, parser_py, metrics_json, good_claims)

        ok = (
            v_good["passed"]
            and (not v_bad_float["passed"])
            and (not v_bad_buzzword["passed"])
            and (not v_unlinked["passed"])
            and (not v_nan["passed"])
            and (not v_tampered["passed"])
        )
        return {
            "selftest_passed": ok,
            "positive_lineage_passed": v_good["passed"],
            "spoiler_4500_vs_92_drift_rejected": (not v_bad_float["passed"]),
            "spoiler_interpretive_buzzword_rejected": (not v_bad_buzzword["passed"]),
            "spoiler_unlinked_hand_typed_rejected": (not v_unlinked["passed"]),
            "spoiler_nan_metric_rejected": (not v_nan["passed"]),
            "spoiler_raw_file_tamper_rejected": (not v_tampered["passed"]),
        }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Cryptographic Raw-Data Lineage, Neutrality Linter, Inventory & Bundle Verifier.")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("selftest")
    p_st.add_argument("--output", required=True, type=Path)

    p_lk = sub.add_parser("lock-raw")
    p_lk.add_argument("--raw-file", required=True, type=Path)
    p_lk.add_argument("--source-uri", required=True)
    p_lk.add_argument("--fetch-utc", required=True)
    p_lk.add_argument("--dataset-id", default=None)
    p_lk.add_argument("--manifest", required=True, type=Path)

    p_vc = sub.add_parser("verify-claims")
    p_vc.add_argument("--manifest", required=True, type=Path)
    p_vc.add_argument("--parser-script", required=True, type=Path)
    p_vc.add_argument("--metrics-json", required=True, type=Path)
    p_vc.add_argument("--claims-json", required=True, type=Path)
    p_vc.add_argument("--output", required=True, type=Path)
    p_vc.add_argument("--expected-claims", default=None, type=int)
    p_vc.add_argument("--expected-parser-sha256", default=None)
    p_vc.add_argument("--expected-metrics-sha256", default=None)

    p_vb = sub.add_parser("verify-bundle")
    p_vb.add_argument("--root", default=Path("."), type=Path)
    p_vb.add_argument("--manifest", required=True, type=Path)
    p_vb.add_argument("--inventory", required=True, type=Path)
    p_vb.add_argument("--output", default=None, type=Path)

    p_vo = sub.add_parser("verify-outer-manifest")
    p_vo.add_argument("--root", default=Path("."), type=Path)
    p_vo.add_argument("--outer-manifest", required=True, type=Path)

    args = p.parse_args(argv)

    if args.cmd == "selftest":
        res = run_selftest()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
        print(f"[verify_provenance] selftest_passed={res['selftest_passed']} -> {args.output}")
        return 0 if res["selftest_passed"] else 1

    if args.cmd == "lock-raw":
        m = lock_raw_artifact(args.raw_file, args.source_uri, args.fetch_utc, args.manifest, args.dataset_id)
        print(f"[verify_provenance] locked {len(m['artifacts'])} artifact(s) -> {args.manifest}")
        return 0

    if args.cmd == "verify-claims":
        if not args.claims_json.is_file():
            print(f"[verify_provenance] FAIL: Missing claims_json: {args.claims_json}", file=sys.stderr)
            return 1
        try:
            claims_doc, cj_errs = load_json_strict_finite(args.claims_json, "claims_json")
        except Exception as exc:  # noqa: BLE001
            print(f"[verify_provenance] FAIL: Invalid JSON in claims_json {args.claims_json}: {exc}", file=sys.stderr)
            return 1
        cert = verify_claims_lineage(
            args.manifest,
            args.parser_script,
            args.metrics_json,
            claims_doc,
            expected_claims=args.expected_claims,
            expected_parser_sha256=args.expected_parser_sha256,
            expected_metrics_sha256=args.expected_metrics_sha256,
        )
        if cj_errs:
            cert["errors"] = cj_errs + cert["errors"]
            cert["n_errors"] = len(cert["errors"])
            cert["passed"] = False
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(cert, indent=2) + "\n", encoding="utf-8")
        if not cert["passed"]:
            for err in cert["errors"]:
                print(f"[verify_provenance] FAIL: {err}", file=sys.stderr)
            return 1
        print(f"[verify_provenance] VERIFIED {cert['n_claims_verified']} numeric claim(s) -> {args.output}")
        return 0

    if args.cmd == "verify-bundle":
        res = verify_bundle_integrity(args.root, args.manifest, args.inventory)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
        if not res["passed"]:
            for err in res["errors"]:
                print(f"[verify-bundle] FAIL: {err}", file=sys.stderr)
            return 1
        part_s = "+".join(str(x) for x in res["claim_partition_required"])
        print(
            f"[verify-bundle] VERIFIED {res['n_inputs_verified']} pinned inputs and "
            f"{res['total_claims_verified']} neutral numeric claims ({part_s}={EXPECTED_TOTAL_CLAIMS})."
        )
        return 0

    if args.cmd == "verify-outer-manifest":
        res = verify_outer_manifest(args.root, args.outer_manifest)
        if not res["passed"]:
            for err in res["errors"]:
                print(f"[verify-outer-manifest] FAIL: {err}", file=sys.stderr)
            return 1
        print(
            f"[verify-outer-manifest] VERIFIED {res['n_files_verified']}/{res['n_files_expected']} bundle files against {args.outer_manifest}."
        )
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
