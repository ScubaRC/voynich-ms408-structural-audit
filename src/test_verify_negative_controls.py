#!/usr/bin/env python3
"""
test_verify_negative_controls.py
Independent fail-closed 12-fault negative-control test suite for Beinecke MS 408 Rev-2 bundle.

Operates strictly inside disposable tempfile.TemporaryDirectory() copies (zero writes to the
bundle directory) and verifies that `bash ./reproduce_and_verify_all.sh` (including
`--require-outer-manifest` when the external COMPLETE_CANDIDATE_MANIFEST.sha256 trust anchor is
staged beside the bundle) exits 0 on an untouched copy and fails closed (exit 1) with the
expected diagnostic reason on each of the 12 isolated single-fault injections:
  1. Missing primary raw file (data/VT0e-n.txt)
  2. Missing staged Phase-7 JPG detail crop
  3. 1-byte tampered Phase-7 JPG scan
  4. Uninventoried extra file in scans/
  5. Non-finite NaN / Infinity metric value (with updated temp inner hash pin)
  6. Missing claim row (155 total instead of 156)
  7. Extra claim row (157 total instead of 156)
  8. Tampered parser_script_sha256 pin
  9. Tampered metrics_json_sha256 pin
 10. Metric value perturbed beyond rel_tol (with updated temp inner hash pin)
 11. Coordinated scan tamper + inner dependency_inventory_all_inputs.json re-pin -> caught and
     rejected (exit 1) by external COMPLETE_CANDIDATE_MANIFEST.sha256 trust-anchor verification (R13)
 12. Interpretive buzzword injection ("Proven Calfskin Kill-Shot") into a claim label -> caught and
     rejected (exit 1) by verify_provenance.py's claim-label neutrality linter (R1 / R13).
"""

from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable


BUNDLE_ROOT = Path(__file__).resolve().parent.parent
OUTER_MANIFEST_SRC = BUNDLE_ROOT.parent / "COMPLETE_CANDIDATE_MANIFEST.sha256"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_outer_manifest_text(root: Path) -> str:
    rels: list[tuple[str, Path]] = []
    for cur_root, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        cur_p = Path(cur_root)
        for fname in sorted(files):
            fp = cur_p / fname
            rels.append((fp.relative_to(root).as_posix(), fp))
    rows = [f"{sha256_file(fp)}  {rel}" for rel, fp in sorted(rels, key=lambda x: x[0])]
    return "\n".join(rows) + "\n"


def run_verifier_in_copy(
    mutator: Callable[[Path], str],
    include_outer_manifest: bool = False,
    extra_args: list[str] | None = None,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="voynich_negctrl_") as tmp:
        tmp_path = Path(tmp)
        copy_dir = tmp_path / BUNDLE_ROOT.name
        shutil.copytree(BUNDLE_ROOT, copy_dir, ignore=shutil.ignore_patterns(".git"))
        if include_outer_manifest:
            outer_dst = tmp_path / "COMPLETE_CANDIDATE_MANIFEST.sha256"
            if OUTER_MANIFEST_SRC.is_file():
                shutil.copy2(OUTER_MANIFEST_SRC, outer_dst)
            else:
                outer_dst.write_text(build_outer_manifest_text(BUNDLE_ROOT), encoding="utf-8")
        fault_desc = mutator(copy_dir)
        cmd = ["bash", "./reproduce_and_verify_all.sh"] + (extra_args or [])
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            cmd,
            cwd=str(copy_dir),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return {
            "fault_injected": fault_desc,
            "exit_code": proc.returncode,
            "stdout_tail": proc.stdout.strip().splitlines()[-3:] if proc.stdout.strip() else [],
            "stderr_tail": proc.stderr.strip().splitlines()[-5:] if proc.stderr.strip() else [],
            "combined_output": (proc.stdout + "\n" + proc.stderr),
        }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run 12 independent fail-closed negative controls.")
    ap.add_argument("--json-out", default=None, type=Path, help="Optional path outside bundle to save JSON report.")
    args = ap.parse_args(argv)

    # 0A. Positive baseline control on untouched disposable copy (including outer trust anchor!)
    pos = run_verifier_in_copy(
        lambda _d: "none (untouched baseline copy + outer COMPLETE_CANDIDATE_MANIFEST.sha256)",
        include_outer_manifest=True,
        extra_args=["--require-outer-manifest"],
    )
    baseline_ok = (pos["exit_code"] == 0)

    def fault_1_missing_primary_raw(d: Path) -> str:
        target = d / "data/VT0e-n.txt"
        target.unlink()
        return "Deleted primary raw file data/VT0e-n.txt"

    def fault_2_missing_phase7_scan(d: Path) -> str:
        target = d / "scans/crop_f11v_line2_daiin_dam.jpg"
        target.unlink()
        return "Deleted staged Phase-7 detail crop scans/crop_f11v_line2_daiin_dam.jpg"

    def fault_3_tampered_1byte_phase7_scan(d: Path) -> str:
        target = d / "scans/f30r_1600w.jpg"
        buf = bytearray(target.read_bytes())
        mid = len(buf) // 2
        buf[mid] ^= 0x01
        target.write_bytes(bytes(buf))
        return f"Flipped 1 byte at offset {mid} in scans/f30r_1600w.jpg (same byte length)"

    def fault_4_uninventoried_extra_scan(d: Path) -> str:
        extra = d / "scans/uninventoried_rogue_scan.jpg"
        extra.write_bytes(b"\xff\xd8\xff\xe0rogue_untracked_scan")
        return "Added uninventoried file scans/uninventoried_rogue_scan.jpg"

    def fault_5_nonfinite_nan_inf_metric(d: Path) -> str:
        mpath = d / "data/computed_metrics.json"
        txt = mpath.read_text(encoding="utf-8")
        replaced = txt.replace(
            '"overall_6slot_monotone_fit_rate": 0.883344',
            '"overall_6slot_monotone_fit_rate": NaN, "injected_inf_probe": Infinity',
        )
        assert "NaN" in replaced and "Infinity" in replaced
        mpath.write_text(replaced, encoding="utf-8")
        inv_p = d / "data/dependency_inventory_all_inputs.json"
        inv = json.loads(inv_p.read_text(encoding="utf-8"))
        inv["phase_verification_pins"][0]["metrics_json_sha256"] = sha256_file(mpath)
        inv_p.write_text(json.dumps(inv, indent=2) + "\n", encoding="utf-8")
        return "Injected non-finite NaN and Infinity into data/computed_metrics.json (with updated temp hash pin)"

    def fault_6_missing_claim_row(d: Path) -> str:
        cpath = d / "certificates/phase4_claims.json"
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        doc["claims"] = doc["claims"][:-1]
        cpath.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        return "Removed 1 claim row from certificates/phase4_claims.json (155 total claims instead of 156)"

    def fault_7_extra_claim_row(d: Path) -> str:
        cpath = d / "certificates/phase4_claims.json"
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        dup = dict(doc["claims"][0])
        dup["label"] = "Injected extra 157th neutral claim row with valid metric path"
        doc["claims"].append(dup)
        cpath.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        return "Appended 1 extra valid-valued claim row to certificates/phase4_claims.json (157 total claims instead of 156)"

    def fault_8_tampered_parser_sha256_pin(d: Path) -> str:
        inv_p = d / "data/dependency_inventory_all_inputs.json"
        inv = json.loads(inv_p.read_text(encoding="utf-8"))
        orig = inv["phase_verification_pins"][5]["parser_script_sha256"]
        inv["phase_verification_pins"][5]["parser_script_sha256"] = ("0" if orig[0] != "0" else "1") + orig[1:]
        inv_p.write_text(json.dumps(inv, indent=2) + "\n", encoding="utf-8")
        return "Tampered Phase-6 parser_script_sha256 pin in data/dependency_inventory_all_inputs.json"

    def fault_9_tampered_metrics_sha256_pin(d: Path) -> str:
        mpath = d / "data/computed_metrics.json"
        mpath.write_text(mpath.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        return "Appended 1 trailing newline to data/computed_metrics.json (values unchanged; SHA-256 drifted from pin)"

    def fault_10_metric_perturbed_beyond_rel_tol(d: Path) -> str:
        mpath = d / "data/computed_metrics.json"
        doc = json.loads(mpath.read_text(encoding="utf-8"))
        doc["narrow_waist_word_automaton"]["overall_6slot_monotone_fit_rate"] = 0.91
        mpath.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        inv_p = d / "data/dependency_inventory_all_inputs.json"
        inv = json.loads(inv_p.read_text(encoding="utf-8"))
        inv["phase_verification_pins"][0]["metrics_json_sha256"] = sha256_file(mpath)
        inv_p.write_text(json.dumps(inv, indent=2) + "\n", encoding="utf-8")
        return "Perturbed overall_6slot_monotone_fit_rate 0.883344 -> 0.910000 beyond rel_tol=1e-5 (with updated temp hash pin)"

    def fault_11_coordinated_scan_tamper_and_inner_inventory_repin(d: Path) -> str:
        target = d / "scans/f30r_1600w.jpg"
        buf = bytearray(target.read_bytes())
        mid = len(buf) // 2
        buf[mid] ^= 0x01
        target.write_bytes(bytes(buf))
        new_sha = sha256_file(target)
        inv_p = d / "data/dependency_inventory_all_inputs.json"
        inv = json.loads(inv_p.read_text(encoding="utf-8"))
        for item in inv["inputs"]:
            if item["rel_path"] == "scans/f30r_1600w.jpg":
                item["sha256"] = new_sha
        inv_p.write_text(json.dumps(inv, indent=2) + "\n", encoding="utf-8")
        return "Coordinated 1-byte tamper of scans/f30r_1600w.jpg + inner dependency_inventory_all_inputs.json re-pin (caught by outer COMPLETE_CANDIDATE_MANIFEST.sha256)"

    def fault_12_interpretive_buzzword_in_claim_label(d: Path) -> str:
        cpath = d / "certificates/phase7_claims.json"
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        doc["claims"][0]["label"] = "Proven Calfskin Kill-Shot"
        cpath.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        return "Injected interpretive buzzword label 'Proven Calfskin Kill-Shot' into certificates/phase7_claims.json (numeric value still valid)"

    cases: list[tuple[str, Callable[[Path], str], str, bool]] = [
        ("NC-01_missing_primary_raw_file", fault_1_missing_primary_raw, "raw file missing on disk", False),
        ("NC-02_missing_staged_phase7_jpg", fault_2_missing_phase7_scan, "INVENTORY INPUT MISSING ON DISK", False),
        ("NC-03_tampered_1byte_phase7_jpg", fault_3_tampered_1byte_phase7_scan, "INVENTORY SHA-256 MISMATCH", False),
        ("NC-04_uninventoried_extra_file_in_scans", fault_4_uninventoried_extra_scan, "UNINVENTORIED FILE IN scans/", False),
        ("NC-05_nonfinite_nan_inf_metric", fault_5_nonfinite_nan_inf_metric, "NON-FINITE NUMBER", False),
        ("NC-06_missing_claim_row_155", fault_6_missing_claim_row, "CLAIM COUNT MISMATCH", False),
        ("NC-07_extra_claim_row_157", fault_7_extra_claim_row, "CLAIM COUNT MISMATCH", False),
        ("NC-08_tampered_parser_script_sha256_pin", fault_8_tampered_parser_sha256_pin, "PARSER SHA-256 PIN MISMATCH", False),
        ("NC-09_tampered_metrics_json_sha256_pin", fault_9_tampered_metrics_sha256_pin, "METRICS SHA-256 PIN MISMATCH", False),
        ("NC-10_metric_perturbed_beyond_rel_tol", fault_10_metric_perturbed_beyond_rel_tol, "VALUE DRIFT", False),
        ("NC-11_coordinated_scan_tamper_and_inner_repin", fault_11_coordinated_scan_tamper_and_inner_inventory_repin, "OUTER MANIFEST SHA-256 MISMATCH", True),
        ("NC-12_interpretive_buzzword_in_claim_label", fault_12_interpretive_buzzword_in_claim_label, "INTERPRETIVE CLAIM LABEL FORBIDDEN", False),
    ]

    results = []
    all_passed = baseline_ok
    if not baseline_ok:
        print(f"[BASELINE] FAIL (exit {pos['exit_code']}): {pos['combined_output']}", file=sys.stderr)

    for cid, fn, expected_substr, use_outer in cases:
        res = run_verifier_in_copy(fn, include_outer_manifest=use_outer)
        rejected = (res["exit_code"] == 1) and (expected_substr in res["combined_output"])
        all_passed = all_passed and rejected
        row = {
            "control_id": cid,
            "outer_manifest_staged": use_outer,
            "fault_injected": res["fault_injected"],
            "expected_exit_code": 1,
            "actual_exit_code": res["exit_code"],
            "expected_error_substring": expected_substr,
            "matched_expected_error": expected_substr in res["combined_output"],
            "control_passed": rejected,
            "stderr_tail": res["stderr_tail"],
        }
        results.append(row)
        status = "PASS (rejected exit 1)" if rejected else "FAIL"
        print(f"[{cid}] {status} | {res['fault_injected']}")

    report = {
        "schema": "voynich.ms408.negative_controls_report.v2",
        "positive_baseline_untouched_copy_with_outer_manifest_exit_code": pos["exit_code"],
        "positive_baseline_passed": baseline_ok,
        "n_negative_controls_total": len(results),
        "n_negative_controls_passed": sum(1 for r in results if r["control_passed"]),
        "all_controls_passed": all_passed,
        "controls": results,
    }

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote negative-control report -> {args.json_out}")

    if not all_passed:
        print("[NEGATIVE CONTROLS] FAILED!", file=sys.stderr)
        return 1
    print(f"[NEGATIVE CONTROLS] ALL PASS: positive baseline exit 0 + {len(results)}/{len(results)} single-fault controls exit 1.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
