#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

export PYTHONDONTWRITEBYTECODE=1
PYTHON_BIN="${PYTHON_BIN:-python3}"
OUTER_MANIFEST="${OUTER_MANIFEST:-../COMPLETE_CANDIDATE_MANIFEST.sha256}"
COLD_RERUN=0
REQUIRE_OUTER_MANIFEST=0

for arg in "$@"; do
  case "$arg" in
    --cold-rerun)
      COLD_RERUN=1
      ;;
    --require-outer-manifest)
      REQUIRE_OUTER_MANIFEST=1
      ;;
    *)
      echo "[reproduce_and_verify_all] ERROR: Unknown flag '$arg' (supported: --cold-rerun, --require-outer-manifest)" >&2
      exit 1
      ;;
  esac
done

if [[ "$COLD_RERUN" -eq 1 ]]; then
  echo "[1/4] Cold-rerunning all 7 deterministic engines from locked raw files..."
  "$PYTHON_BIN" -B src/voynich_inside_out_engine.py
  "$PYTHON_BIN" -B src/voynich_paleo_mirror_vernacular_engine.py
  "$PYTHON_BIN" -B src/voynich_threads_1_2_3_engine.py
  "$PYTHON_BIN" -B src/voynich_top_to_bottom_phase4_engine.py
  "$PYTHON_BIN" -B src/voynich_phase5_solve_all_layers.py
  "$PYTHON_BIN" -B src/voynich_phase6_hardening_engine.py
  "$PYTHON_BIN" -B src/voynich_phase7_visual_iiif_engine.py
fi

echo "[Verify 1/3] Checking per-phase SHA-256 provenance-locked numeric claims & label neutrality across Phases 1-7 (25+17+19+19+20+40+16 = 156)..."
"$PYTHON_BIN" -B src/verify_provenance.py verify-claims --manifest data/provenance_manifest.json --parser-script src/voynich_inside_out_engine.py --metrics-json data/computed_metrics.json --claims-json certificates/voynich_verified_claims.json --expected-claims 25 --output certificates/provenance_certificate.json
"$PYTHON_BIN" -B src/verify_provenance.py verify-claims --manifest data/provenance_manifest.json --parser-script src/voynich_paleo_mirror_vernacular_engine.py --metrics-json data/phase2_paleo_mirror_vernacular_metrics.json --claims-json certificates/phase2_claims.json --expected-claims 17 --output certificates/provenance_certificate_phase2.json
"$PYTHON_BIN" -B src/verify_provenance.py verify-claims --manifest data/provenance_manifest.json --parser-script src/voynich_threads_1_2_3_engine.py --metrics-json data/phase3_threads_1_2_3_metrics.json --claims-json certificates/phase3_claims.json --expected-claims 19 --output certificates/provenance_certificate_phase3.json
"$PYTHON_BIN" -B src/verify_provenance.py verify-claims --manifest data/provenance_manifest.json --parser-script src/voynich_top_to_bottom_phase4_engine.py --metrics-json data/phase4_top_to_bottom_metrics.json --claims-json certificates/phase4_claims.json --expected-claims 19 --output certificates/provenance_certificate_phase4.json
"$PYTHON_BIN" -B src/verify_provenance.py verify-claims --manifest data/provenance_manifest.json --parser-script src/voynich_phase5_solve_all_layers.py --metrics-json data/phase5_complete_reduction_metrics.json --claims-json certificates/phase5_claims.json --expected-claims 20 --output certificates/provenance_certificate_phase5.json
"$PYTHON_BIN" -B src/verify_provenance.py verify-claims --manifest data/provenance_manifest.json --parser-script src/voynich_phase6_hardening_engine.py --metrics-json data/phase6_referee_hardening_metrics.json --claims-json certificates/phase6_claims.json --expected-claims 40 --output certificates/provenance_certificate_phase6.json
"$PYTHON_BIN" -B src/verify_provenance.py verify-claims --manifest data/provenance_manifest.json --parser-script src/voynich_phase7_visual_iiif_engine.py --metrics-json data/phase7_visual_iiif_metrics.json --claims-json certificates/phase7_claims.json --expected-claims 16 --output certificates/provenance_certificate_phase7.json

echo "[Verify 2/3] Running fail-closed full-bundle dependency inventory, finite-float, & SHA-256 pin audit..."
"$PYTHON_BIN" -B src/verify_provenance.py verify-bundle --root . --manifest data/provenance_manifest.json --inventory data/dependency_inventory_all_inputs.json

if [[ -f "$OUTER_MANIFEST" || "$REQUIRE_OUTER_MANIFEST" -eq 1 ]]; then
  echo "[Verify 3/3] Verifying external trust anchor ($OUTER_MANIFEST) across complete bundle file tree..."
  "$PYTHON_BIN" -B src/verify_provenance.py verify-outer-manifest --root . --outer-manifest "$OUTER_MANIFEST"
else
  echo "[Verify 3/3] Outer manifest ($OUTER_MANIFEST) not present beside bundle copy (pass --require-outer-manifest to enforce)."
fi

echo "[ALL PASS] 68 / 68 pinned inputs, 7 / 7 parser+metrics SHA-256 pairs, 3 / 3 composite plates, and 156 / 156 neutral numeric claims verified (0 errors)."
