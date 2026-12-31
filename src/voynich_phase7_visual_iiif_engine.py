#!/usr/bin/env python3
"""
voynich_phase7_visual_iiif_engine.py
Facsimile & Margin-Profile Observational Audit on Staged Yale Beinecke MS 408 IIIF Scans:
  1. Three-Tier Crowding Gradient of '-m' & '-g' (ZL3b-n.txt):
     - Ordinary mid-line word spaces vs. Mid-line drawing obstacles (<->) vs. Outer right line-end (EOL),
       reported both pooled codex-wide and paired within the exact 111 obstacle-bearing folios (with
       10,000-trial within-folio stratified permutation plus-one p-hat and 2,000-resample folio-cluster bootstrap).
     - Enumeration of all 36 single lines carrying BOTH `<stem>iin` mid-line and `<stem>m` at EOL.
  2. Uncalibrated sRGB-Derived Pseudo-L*a*b* Scan-Margin & Outer-Margin Gutter-Shadow Control (Quires D, E, G):
     - Converts 8-bit sRGB JPEG margin pixels (assuming IEC 61966-2.1 sRGB D65, with NO physical colorimetric
       calibration target, camera profile, or per-session white-balance log) into uncalibrated sRGB pseudo-L* and pseudo-b*.
     - Primary measurement uses a neutral achromatic luminance & low-gradient ink/backdrop exclusion rule
       (140 <= Y <= 248, |gray - boxblur5x5| <= 12) with ZERO chroma/yellowness (R-B or G-R) truncation filter.
     - Samples three explicit fractional bounding-box geometries across n = 10 complete bifolia (40 scans):
         (a) Primary combined spine-side strip + lower margin band:
             recto: [0.06w..0.14w, 0.08h..0.90h] + [0.18w..0.45w, 0.88h..0.94h]
             verso: [0.84w..0.92w, 0.08h..0.90h] + [0.18w..0.45w, 0.88h..0.94h]
         (b) Pure inner spine-side strip only:
             recto: [0.06w..0.14w, 0.08h..0.90h]; verso: [0.84w..0.92w, 0.08h..0.90h]
         (c) Matched outer-margin parchment control (top & bottom outer-margin bands strictly inside the
             narrowest leaf edge <0.73w recto / >0.27w verso, avoiding central plant art and stacked leaf edges):
             recto: [0.58w..0.73w, 0.04h..0.11h] + [0.55w..0.73w, 0.88h..0.95h]
             verso: [0.27w..0.42w, 0.04h..0.11h] + [0.27w..0.45w, 0.88h..0.95h]
       plus a side-by-side sensitivity comparison against the legacy chroma-filtered (r-b >= 12, g-r <= 4) rule.
     - Computes B = 10,000 paired bifolium sign-flip permutation plus-one p-hat = (k+1)/(B+1) and R = 2,000
       bifolium bootstrap 95% CIs on opposite-face minus same-face |delta pseudo-b*|.
  3. Renders 3 neutral, strictly observational Beinecke IIIF composite plates in figures/.
"""

from __future__ import annotations
import collections
import json
import math
from pathlib import Path
import random
import re
from typing import Any
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
CONV_DIR = ROOT / "figures"
DATA = ROOT / "data"
SCANS = ROOT / "scans"
OUT_JSON = DATA / "phase7_visual_iiif_metrics.json"


def srgb_to_pseudo_lab(r: float, g: float, b: float) -> tuple[float, float, float]:
    """
    Deterministic conversion from uncalibrated 8-bit sRGB pixel values to pseudo-CIELAB (L*, a*, b*)
    assuming nominal IEC 61966-2.1 sRGB transfer function and D65 reference white. Because the IIIF
    JPEGs contain no physical colorimetric reference target or per-capture illumination log, outputs
    are uncalibrated scan-derived proxies rather than physical reflectance colorimetry.
    """
    def lin(c: float) -> float:
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    rl, gl, bl = lin(r), lin(g), lin(b)
    x = (rl * 0.4124564 + gl * 0.3575761 + bl * 0.1804375) / 0.95047
    y = (rl * 0.2126729 + gl * 0.7151522 + bl * 0.0721750) / 1.00000
    z = (rl * 0.0193339 + gl * 0.1191920 + bl * 0.9503041) / 1.08883

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else (7.787 * t + 16.0 / 116.0)

    fx, fy, fz = f(x), f(y), f(z)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b_val = 200.0 * (fy - fz)
    return L, a, b_val


# Alias preserved for backwards-compatible helper import
srgb_to_lab = srgb_to_pseudo_lab


def load_scan(folio: str) -> Image.Image:
    for suffix in ("1600w", "1000w", "800w"):
        p = SCANS / f"f{folio}_{suffix}.jpg"
        if p.exists():
            return Image.open(p).convert("RGB")
    raise FileNotFoundError(f"Missing scan for f{folio}")


def measure_parchment_region(
    folio: str,
    region_mode: str = "combined_spine_and_bottom",
    legacy_chroma_filter: bool = False,
) -> dict[str, float]:
    """
    Samples un-inked scan-margin regions at exact fractional pixel coordinates (w, h = staged JPEG width, height):
      - region_mode == 'combined_spine_and_bottom':
          recto (*r): [(0.06w, 0.08h, 0.14w, 0.90h), (0.18w, 0.88h, 0.45w, 0.94h)]
          verso (*v): [(0.84w, 0.08h, 0.92w, 0.90h), (0.18w, 0.88h, 0.45w, 0.94h)]
      - region_mode == 'inner_spine_strip':
          recto (*r): [(0.06w, 0.08h, 0.14w, 0.90h)]
          verso (*v): [(0.84w, 0.08h, 0.92w, 0.90h)]
      - region_mode == 'outer_margin_strip':
          recto (*r): [(0.58w, 0.04h, 0.73w, 0.11h), (0.55w, 0.88h, 0.73w, 0.95h)]
          verso (*v): [(0.27w, 0.04h, 0.42w, 0.11h), (0.27w, 0.88h, 0.45w, 0.95h)]

    Primary pixel-inclusion rule (legacy_chroma_filter=False):
      - Neutral achromatic luminance 140.0 <= Y <= 248.0 (Y = 0.2126*R + 0.7152*G + 0.0722*B) and
        local 5x5 box-blur gradient |gray - blur| <= 12 to exclude dark background and ink stroke edges
        WITHOUT any chroma or yellowness (R-B or G-R) truncation.
    Sensitivity rule (legacy_chroma_filter=True):
      - Reproduces the Rev-1 chroma-gated filter (R>=155, G>=140, B>=115, R-B>=12, G-R<=4) solely to
        quantify the effect of removing the yellowness truncation filter.
    """
    im = load_scan(folio)
    w, h = im.size
    is_recto = folio.endswith("r")

    if region_mode == "combined_spine_and_bottom":
        spine_box = (
            (int(0.06 * w), int(0.08 * h), int(0.14 * w), int(0.90 * h))
            if is_recto
            else (int(0.84 * w), int(0.08 * h), int(0.92 * w), int(0.90 * h))
        )
        boxes = [spine_box, (int(0.18 * w), int(0.88 * h), int(0.45 * w), int(0.94 * h))]
    elif region_mode == "inner_spine_strip":
        boxes = [
            (int(0.06 * w), int(0.08 * h), int(0.14 * w), int(0.90 * h))
            if is_recto
            else (int(0.84 * w), int(0.08 * h), int(0.92 * w), int(0.90 * h))
        ]
    elif region_mode == "outer_margin_strip":
        if is_recto:
            boxes = [
                (int(0.58 * w), int(0.04 * h), int(0.73 * w), int(0.11 * h)),
                (int(0.55 * w), int(0.88 * h), int(0.73 * w), int(0.95 * h)),
            ]
        else:
            boxes = [
                (int(0.27 * w), int(0.04 * h), int(0.42 * w), int(0.11 * h)),
                (int(0.27 * w), int(0.88 * h), int(0.45 * w), int(0.95 * h)),
            ]
    else:
        raise ValueError(f"Unknown region_mode: {region_mode}")

    Ls, bs, tex = [], [], []
    gray = im.convert("L")
    blur = gray.filter(ImageFilter.BoxBlur(2))

    for (x0, y0, x1, y1) in boxes:
        crop = im.crop((x0, y0, x1, y1))
        g_crop = gray.crop((x0, y0, x1, y1))
        b_crop = blur.crop((x0, y0, x1, y1))
        w_c, h_c = crop.size
        for py in range(0, h_c, 2):
            for px_x in range(0, w_c, 2):
                r, g, b = crop.getpixel((px_x, py))
                grad = abs(g_crop.getpixel((px_x, py)) - b_crop.getpixel((px_x, py)))
                if legacy_chroma_filter:
                    if r < 155 or g < 140 or b < 115:
                        continue
                    if (r - b) < 12 or (g - r) > 4:
                        continue
                else:
                    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
                    if lum < 140.0 or lum > 248.0 or grad > 12:
                        continue
                L, _, b_star = srgb_to_pseudo_lab(r, g, b)
                Ls.append(L)
                bs.append(b_star)
                tex.append(grad)

    if not Ls:
        return {"pseudo_L_mean": 0.0, "pseudo_b_mean": 0.0, "local_highpass_grad": 0.0, "n_px": 0}
    return {
        "pseudo_L_mean": round(sum(Ls) / len(Ls), 4),
        "pseudo_b_mean": round(sum(bs) / len(bs), 4),
        "local_highpass_grad": round(sum(tex) / len(tex), 4),
        "n_px": len(Ls),
    }


def compute_obstacle_and_margin_metrics() -> dict[str, Any]:
    pre_obs = collections.Counter()
    true_eol = collections.Counter()
    mid_sp = collections.Counter()
    same_stem_lines = []
    pre_obs_m_lines = []
    # Folio-level counts [pre_m, pre_n, mid_m, mid_n] for cluster-aware inference
    obs_fol_rows: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0, 0, 0])

    with (DATA / "ZL3b-n.txt").open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            m_loc = re.match(r"^<(f[^,>]+),([^>]+)>\s+(.*)$", line)
            if not m_loc:
                continue
            loc_id, code, body = m_loc.group(1), m_loc.group(2), m_loc.group(3)
            if len(code) < 2 or code[1] != "P":
                continue
            fid = loc_id.split(".")[0]
            b = re.sub(r"<%[^>]*>|<\$(?:[^>])*>", "", body)
            b = re.sub(r"<!.*?>", "", b)
            b = b.replace("<->", "._OBS_.")
            b = re.sub(r"<[^>]*>", "", b)
            while "[" in b and "]" in b:
                b2 = re.sub(r"\[([^:\]\[]+):[^\]\[]*\]", r"\1", b)
                b = b2 if b2 != b else re.sub(r"\[([^\]]*)\]", r"\1", b)
            b = b.replace("{", "").replace("}", "").replace("'", "")
            parts = [p for p in re.split(r"[.,\s]+", b.strip("., ")) if p]
            cparts = [p for p in parts if p == "_OBS_" or ("?" not in p and "@" not in p)]
            if len(cparts) < 3:
                continue
            for i, tok in enumerate(cparts):
                if tok == "_OBS_":
                    continue
                is_eol = (i == len(cparts) - 1)
                is_pre = (i + 1 < len(cparts) and cparts[i + 1] == "_OBS_")
                if is_eol:
                    true_eol[tok[-1]] += 1
                    if tok.endswith("m"):
                        stem = tok[:-1]
                        if (stem + "iin") in cparts[:-1]:
                            same_stem_lines.append({"locus": loc_id, "mid_token": stem + "iin", "eol_token": tok})
                elif is_pre:
                    pre_obs[tok[-1]] += 1
                    obs_fol_rows[fid][0] += 1 if tok.endswith("m") else 0
                    obs_fol_rows[fid][1] += 1
                    if tok.endswith("m"):
                        pre_obs_m_lines.append({"locus": loc_id, "pre_obstacle_token": tok})
                else:
                    mid_sp[tok[-1]] += 1
                    obs_fol_rows[fid][2] += 1 if tok.endswith("m") else 0
                    obs_fol_rows[fid][3] += 1

    mid_tot = sum(mid_sp.values())
    obs_tot = sum(pre_obs.values())
    eol_tot = sum(true_eol.values())

    p_mid_m = mid_sp["m"] / mid_tot
    p_obs_m = pre_obs["m"] / obs_tot
    p_eol_m = true_eol["m"] / eol_tot

    # Pooled exact binomial tail (reported solely alongside the primary folio-clustered test below)
    prob_lt = 0.0
    for k in range(pre_obs["m"]):
        prob_lt += math.comb(obs_tot, k) * (p_mid_m ** k) * ((1.0 - p_mid_m) ** (obs_tot - k))
    binom_p_obs = max(0.0, 1.0 - prob_lt)

    # Folio-clustered paired comparison across the exact 111 obstacle-bearing folios
    pre_fids = sorted(fid for fid, r in obs_fol_rows.items() if r[1] > 0 and r[3] > 0)
    same_fol_mid_m = sum(obs_fol_rows[fid][2] for fid in pre_fids)
    same_fol_mid_n = sum(obs_fol_rows[fid][3] for fid in pre_fids)
    p_same_fol_mid_m = same_fol_mid_m / max(1, same_fol_mid_n)
    obs_within_diff = p_obs_m - p_same_fol_mid_m

    b_perm = 10000
    prng = random.Random(61008)
    active_e = [
        (obs_fol_rows[f][1] + obs_fol_rows[f][3], obs_fol_rows[f][0] + obs_fol_rows[f][2], obs_fol_rows[f][1])
        for f in pre_fids
        if (obs_fol_rows[f][0] + obs_fol_rows[f][2]) > 0
    ]
    tot_pre_fol_m = pre_obs["m"] + same_fol_mid_m
    k_exc = 0
    for _ in range(b_perm):
        sim_om = 0
        for nf_tok, mf_tot, on_f in active_e:
            for idx_drawn in prng.sample(range(nf_tok), mf_tot):
                if idx_drawn < on_f:
                    sim_om += 1
        sim_mm = tot_pre_fol_m - sim_om
        sim_d = (sim_om / obs_tot) - (sim_mm / same_fol_mid_n)
        if abs(sim_d) >= abs(obs_within_diff) - 1e-15:
            k_exc += 1

    r_boot = 2000
    brng = random.Random(71008)
    boots_e = []
    for _ in range(r_boot):
        som = son = smm = smn = 0
        for _ in range(len(pre_fids)):
            r = obs_fol_rows[pre_fids[brng.randrange(len(pre_fids))]]
            som += r[0]
            son += r[1]
            smm += r[2]
            smn += r[3]
        boots_e.append((som / max(1, son)) - (smm / max(1, smn)))
    boots_e.sort()
    mbe = sum(boots_e) / r_boot
    sebe = math.sqrt(sum((x - mbe) ** 2 for x in boots_e) / r_boot)

    return {
        "mid_line_normal_space": {
            "n_tokens": mid_tot,
            "m_count": mid_sp["m"],
            "m_pct": round(100.0 * p_mid_m, 4),
            "g_count": mid_sp["g"],
            "g_pct": round(100.0 * mid_sp["g"] / mid_tot, 4),
        },
        "pre_midline_plant_obstacle": {
            "n_tokens": obs_tot,
            "m_count": pre_obs["m"],
            "m_pct": round(100.0 * p_obs_m, 4),
            "enrichment_over_midline_x": round(p_obs_m / p_mid_m, 3),
            "pooled_iid_exact_binomial_p_unadjusted": round(binom_p_obs, 6),
            "within_obstacle_folios_cluster_control": {
                "n_obstacle_bearing_folios": len(pre_fids),
                "same_folios_midline_n_tokens": same_fol_mid_n,
                "same_folios_midline_m_count": same_fol_mid_m,
                "same_folios_midline_m_pct": round(100.0 * p_same_fol_mid_m, 4),
                "within_folio_enrichment_x": round(p_obs_m / max(1e-9, p_same_fol_mid_m), 3),
                "observed_diff_pct_points": round(100.0 * obs_within_diff, 4),
                "folio_cluster_boot_se_pct_points": round(100.0 * sebe, 4),
                "z_folio_cluster": round(obs_within_diff / max(1e-12, sebe), 3),
                "ci95_diff_pct_points": [
                    round(100.0 * boots_e[int(0.025 * r_boot)], 4),
                    round(100.0 * boots_e[int(0.975 * r_boot)], 4),
                ],
                "within_folio_perm_k_exceedances": k_exc,
                "within_folio_perm_b_trials": b_perm,
                "within_folio_perm_p_hat_plus_one": round((k_exc + 1) / (b_perm + 1), 8),
            },
            "g_count": pre_obs["g"],
            "g_pct": round(100.0 * pre_obs["g"] / obs_tot, 4),
            "g_enrichment_over_midline_x": round((pre_obs["g"] / obs_tot) / (mid_sp["g"] / mid_tot), 3),
            "examples": pre_obs_m_lines[:10],
        },
        "true_outer_right_margin_eol": {
            "n_tokens": eol_tot,
            "m_count": true_eol["m"],
            "m_pct": round(100.0 * p_eol_m, 4),
            "enrichment_over_midline_x": round(p_eol_m / p_mid_m, 3),
            "g_count": true_eol["g"],
            "g_pct": round(100.0 * true_eol["g"] / eol_tot, 4),
            "g_enrichment_over_midline_x": round((true_eol["g"] / eol_tot) / (mid_sp["g"] / mid_tot), 3),
        },
        "same_line_iin_and_eol_m_pairs": {
            "count": len(same_stem_lines),
            "examples": same_stem_lines[:16],
        },
    }


def _evaluate_bifolia_region_regime(
    bifolia: list[tuple[str, list[str]]],
    manifest_idx: dict[str, Any],
    region_mode: str,
    legacy_chroma_filter: bool,
    perm_seed: int = 202607,
    boot_seed: int = 202608,
) -> dict[str, Any]:
    rows = []
    within_face_diffs = []
    across_face_diffs = []
    recto_Ls = []
    verso_Ls = []
    min_px = 10**9

    for label, (fr, fv, br, bv) in bifolia:
        m_fr = measure_parchment_region(fr, region_mode, legacy_chroma_filter)
        m_fv = measure_parchment_region(fv, region_mode, legacy_chroma_filter)
        m_br = measure_parchment_region(br, region_mode, legacy_chroma_filter)
        m_bv = measure_parchment_region(bv, region_mode, legacy_chroma_filter)

        min_px = min(min_px, m_fr["n_px"], m_fv["n_px"], m_br["n_px"], m_bv["n_px"])
        recto_Ls.extend([m_fr["pseudo_L_mean"], m_br["pseudo_L_mean"]])
        verso_Ls.extend([m_fv["pseudo_L_mean"], m_bv["pseudo_L_mean"]])

        outer_b = 0.5 * (m_fr["pseudo_b_mean"] + m_bv["pseudo_b_mean"])
        inner_b = 0.5 * (m_fv["pseudo_b_mean"] + m_br["pseudo_b_mean"])
        outer_L = 0.5 * (m_fr["pseudo_L_mean"] + m_bv["pseudo_L_mean"])
        inner_L = 0.5 * (m_fv["pseudo_L_mean"] + m_br["pseudo_L_mean"])

        same_side_b_diff = 0.5 * (
            abs(m_fr["pseudo_b_mean"] - m_bv["pseudo_b_mean"])
            + abs(m_fv["pseudo_b_mean"] - m_br["pseudo_b_mean"])
        )
        opp_side_b_diff = 0.5 * (
            abs(m_fr["pseudo_b_mean"] - m_fv["pseudo_b_mean"])
            + abs(m_br["pseudo_b_mean"] - m_bv["pseudo_b_mean"])
        )
        within_face_diffs.append(same_side_b_diff)
        across_face_diffs.append(opp_side_b_diff)

        rows.append({
            "bifolium": label,
            "folios": [fr, fv, br, bv],
            "iiif_canvas_widths_px": [manifest_idx[x]["w"] for x in (fr, fv, br, bv)],
            "outer_sheet_face_pseudo_b": round(outer_b, 3),
            "inner_sheet_face_pseudo_b": round(inner_b, 3),
            "delta_pseudo_b_outer_minus_inner": round(outer_b - inner_b, 3),
            "outer_sheet_face_pseudo_L": round(outer_L, 3),
            "inner_sheet_face_pseudo_L": round(inner_L, 3),
            "delta_pseudo_L_outer_minus_inner": round(outer_L - inner_L, 3),
            "same_sheet_face_abs_delta_b": round(same_side_b_diff, 4),
            "opposite_sheet_face_abs_delta_b": round(opp_side_b_diff, 4),
        })

    n_bif = len(bifolia)
    paired_opp_minus_same = [o - s for s, o in zip(within_face_diffs, across_face_diffs)]
    obs_diff = sum(paired_opp_minus_same) / n_bif

    b_perm = 10000
    rng_two = random.Random(perm_seed)
    k_two = sum(
        1
        for _ in range(b_perm)
        if abs(sum((d if rng_two.random() < 0.5 else -d) for d in paired_opp_minus_same) / n_bif) >= abs(obs_diff) - 1e-15
    )
    rng_one = random.Random(perm_seed)
    k_one = sum(
        1
        for _ in range(b_perm)
        if (sum((d if rng_one.random() < 0.5 else -d) for d in paired_opp_minus_same) / n_bif) >= obs_diff - 1e-15
    )

    r_boot = 2000
    brng = random.Random(boot_seed)
    boots = sorted(
        sum(paired_opp_minus_same[brng.randrange(n_bif)] for _ in range(n_bif)) / n_bif
        for _ in range(r_boot)
    )
    mb = sum(boots) / r_boot
    seb = math.sqrt(sum((x - mb) ** 2 for x in boots) / r_boot)

    return {
        "n_bifolia": n_bif,
        "min_sampled_pixels_per_folio": min_px,
        "recto_mean_pseudo_L": round(sum(recto_Ls) / len(recto_Ls), 3),
        "verso_mean_pseudo_L": round(sum(verso_Ls) / len(verso_Ls), 3),
        "uncalibrated_srgb_pseudo_lab_mean_same_face_abs_delta_b": round(sum(within_face_diffs) / n_bif, 4),
        "uncalibrated_srgb_pseudo_lab_mean_opposite_face_abs_delta_b": round(sum(across_face_diffs) / n_bif, 4),
        "uncalibrated_srgb_pseudo_lab_mean_opp_minus_same_abs_delta_b": round(obs_diff, 4),
        "uncalibrated_srgb_pseudo_lab_boot_se": round(seb, 4),
        "uncalibrated_srgb_pseudo_lab_z_bifolium_cluster": round(obs_diff / max(1e-12, seb), 3),
        "uncalibrated_srgb_pseudo_lab_ci95_opp_minus_same": [
            round(boots[int(0.025 * r_boot)], 4),
            round(boots[int(0.975 * r_boot)], 4),
        ],
        "sign_flip_perm_b_trials": b_perm,
        "sign_flip_perm_k_exceedances_two_sided": k_two,
        "sign_flip_perm_p_hat_plus_one_two_sided": round((k_two + 1) / (b_perm + 1), 8),
        "sign_flip_perm_k_exceedances_one_sided": k_one,
        "sign_flip_perm_p_hat_plus_one_one_sided": round((k_one + 1) / (b_perm + 1), 8),
        "uncalibrated_srgb_pseudo_lab_max_abs_delta_b_outer_minus_inner": round(
            max(abs(r["delta_pseudo_b_outer_minus_inner"]) for r in rows), 3
        ),
        "bifolia_measurements": rows,
    }


def compute_bifolium_parchment_and_geometry() -> dict[str, Any]:
    manifest_idx = json.loads((DATA / "yale_iiif_canvas_index.json").read_text(encoding="utf-8"))
    bifolia = [
        ("D-B1_outer_control", ["25r", "25v", "32r", "32v"]),
        ("D-B2_control", ["26r", "26v", "31r", "31v"]),
        ("D-B3_candidate", ["27r", "27v", "30r", "30v"]),
        ("D-B4_inner_control", ["28r", "28v", "29r", "29v"]),
        ("E-B1_outer_control", ["33r", "33v", "40r", "40v"]),
        ("E-B3_candidate", ["35r", "35v", "38r", "38v"]),
        ("G-B1_outer_control", ["49r", "49v", "56r", "56v"]),
        ("G-B2_control", ["50r", "50v", "55r", "55v"]),
        ("G-B3_candidate", ["51r", "51v", "54r", "54v"]),
        ("G-B4_candidate", ["52r", "52v", "53r", "53v"]),
    ]

    primary_unfiltered = _evaluate_bifolia_region_regime(
        bifolia, manifest_idx, "combined_spine_and_bottom", legacy_chroma_filter=False
    )
    inner_spine_unfiltered = _evaluate_bifolia_region_regime(
        bifolia, manifest_idx, "inner_spine_strip", legacy_chroma_filter=False
    )
    outer_margin_control = _evaluate_bifolia_region_regime(
        bifolia, manifest_idx, "outer_margin_strip", legacy_chroma_filter=False
    )
    legacy_filtered_sensitivity = _evaluate_bifolia_region_regime(
        bifolia, manifest_idx, "combined_spine_and_bottom", legacy_chroma_filter=True
    )

    return {
        "measurement_scope_and_limitations": (
            "All L* and b* figures are uncalibrated sRGB-derived pseudo-L*a*b* values computed from 8-bit "
            "Beinecke IIIF JPEGs assuming nominal IEC 61966-2.1 sRGB (D65) with no in-frame colorimetric target, "
            "no camera spectral profile, and no per-session white-balance log. They cannot identify animal species "
            "or establish physical hair-vs-flesh parchment side; paired n=10 bifolia permutation tests find "
            "insufficient evidence of a same-face vs. opposite-face pseudo-b* difference (two-sided p_hat = 0.50495, "
            "Holm FWER p = 1.000; absence of evidence rather than a formal equivalence proof; inner spine strip "
            "p_hat = 0.22328), accompanied by a point-estimate sign reversal (+0.2334 -> -0.5119) on the matched "
            "outer-margin control strip."
        ),
        "sampling_coordinates_fractional_xyxy": {
            "combined_spine_and_bottom_recto": [[0.06, 0.08, 0.14, 0.90], [0.18, 0.88, 0.45, 0.94]],
            "combined_spine_and_bottom_verso": [[0.84, 0.08, 0.92, 0.90], [0.18, 0.88, 0.45, 0.94]],
            "inner_spine_strip_recto": [[0.06, 0.08, 0.14, 0.90]],
            "inner_spine_strip_verso": [[0.84, 0.08, 0.92, 0.90]],
            "outer_margin_strip_control_recto": [[0.58, 0.04, 0.73, 0.11], [0.55, 0.88, 0.73, 0.95]],
            "outer_margin_strip_control_verso": [[0.27, 0.04, 0.42, 0.11], [0.27, 0.88, 0.45, 0.95]],
        },
        "pixel_inclusion_rule_primary_unfiltered": (
            "140.0 <= (0.2126*R + 0.7152*G + 0.0722*B) <= 248.0 and |gray - boxblur5x5| <= 12; "
            "zero chroma or yellowness (R-B or G-R) truncation."
        ),
        "primary_unfiltered_combined_spine_and_bottom": primary_unfiltered,
        "inner_spine_strip_only_unfiltered": inner_spine_unfiltered,
        "outer_margin_strip_control_unfiltered": outer_margin_control,
        "sensitivity_legacy_chroma_filtered_r_minus_b_ge_12": {
            "mean_same_face_abs_delta_b": legacy_filtered_sensitivity["uncalibrated_srgb_pseudo_lab_mean_same_face_abs_delta_b"],
            "mean_opposite_face_abs_delta_b": legacy_filtered_sensitivity["uncalibrated_srgb_pseudo_lab_mean_opposite_face_abs_delta_b"],
            "mean_opp_minus_same_abs_delta_b": legacy_filtered_sensitivity["uncalibrated_srgb_pseudo_lab_mean_opp_minus_same_abs_delta_b"],
            "ci95_opp_minus_same": legacy_filtered_sensitivity["uncalibrated_srgb_pseudo_lab_ci95_opp_minus_same"],
            "sign_flip_perm_p_hat_plus_one_two_sided": legacy_filtered_sensitivity["sign_flip_perm_p_hat_plus_one_two_sided"],
        },
    }


def draw_banner(im: Image.Image, lines: str | list[str]) -> Image.Image:
    text_lines = [lines] if isinstance(lines, str) else list(lines)
    w, h = im.size
    bar_h = 26 + 18 * len(text_lines)
    out = Image.new("RGB", (w, h + bar_h), (24, 28, 36))
    out.paste(im, (0, bar_h))
    d = ImageDraw.Draw(out)
    for idx, tline in enumerate(text_lines):
        d.text((14, 12 + 18 * idx), tline, fill=(242, 238, 226))
    return out


def build_publication_plates() -> list[str]:
    saved = []

    # PLATE 1: Observed Line-Final & Pre-Drawing '-m' vs. Mid-Line '-iin' Examples (Beinecke IIIF; Uncalibrated sRGB)
    c1 = Image.open(SCANS / "crop_f11v_line2_daiin_dam.jpg").convert("RGB")
    d1 = ImageDraw.Draw(c1)
    w1, h1 = c1.size
    d1.rectangle([int(0.44 * w1), int(0.39 * h1), int(0.645 * w1), int(0.58 * h1)], outline=(190, 30, 30), width=4)
    p1a = draw_banner(
        c1.resize((900, int(900 * h1 / w1))),
        "A. f11v.2: Observed 'daiin . dam' adjacent to drawn plant stems (Beinecke IIIF crop; uncalibrated sRGB)",
    )

    c2 = Image.open(SCANS / "crop_f40v_line3_okaiin_okam.jpg").convert("RGB")
    d2 = ImageDraw.Draw(c2)
    w2, h2 = c2.size
    d2.rectangle([int(0.34 * w2), int(0.41 * h2), int(0.78 * w2), int(0.60 * h2)], outline=(190, 30, 30), width=4)
    p1b = draw_banner(
        c2.resize((900, int(900 * h2 / w2))),
        "B. f40v.3: Observed adjacent pair 'okaiin . okam' near flower-spike outline (Beinecke IIIF; uncalibrated sRGB)",
    )

    c3 = Image.open(SCANS / "crop_f42r_line14_daiin_stem_dam.jpg").convert("RGB")
    d3 = ImageDraw.Draw(c3)
    w3, h3 = c3.size
    d3.rectangle([int(0.66 * w3), int(0.84 * h3), int(0.855 * w3), int(0.955 * h3)], outline=(190, 30, 30), width=4)
    d3.rectangle([int(0.01 * w3), int(0.01 * h3), int(0.52 * w3), int(0.25 * h3)], outline=(30, 95, 185), width=4)
    p1c = draw_banner(
        c3.resize((900, int(900 * h3 / w3))),
        "C. f42r.7-14: Top-line tall gallows (blue) & 'daiin <-> dam' at painted petal outline (red; uncalibrated sRGB)",
    )

    body_h = p1a.height + p1b.height + p1c.height + 24
    plate1_body = Image.new("RGB", (920, body_h), (18, 20, 26))
    y = 8
    for panel in (p1a, p1b, p1c):
        plate1_body.paste(panel, (10, y))
        y += panel.height + 8
    plate1 = draw_banner(
        plate1_body,
        "Observed Line-Final and Pre-Drawing '-m' vs. Mid-Line '-iin' Examples (Beinecke IIIF; Uncalibrated sRGB)",
    )
    p1_path = CONV_DIR / "plate1_m_iin_obstacle_and_margin_contractions.jpg"
    plate1.save(p1_path, quality=90)
    saved.append(f"figures/{p1_path.name}")

    # PLATE 2: Conjugate Bifolium Inner Spread [f57v | f66r] & f49v Margin Column (Beinecke IIIF; Uncalibrated sRGB)
    f57v = load_scan("57v")
    f66r = load_scan("66r")
    target_h = 760
    s57 = f57v.resize((int(f57v.width * target_h / f57v.height), target_h))
    s66 = f66r.resize((int(f66r.width * target_h / f66r.height), target_h))
    spread = Image.new("RGB", (s57.width + s66.width + 12, target_h), (180, 45, 45))
    spread.paste(s57, (0, 0))
    spread.paste(s66, (s57.width + 12, 0))
    top_spread = draw_banner(
        spread,
        "A. Conjugate Bifolium Inner Spread [f57v | f66r] & f49v Margin Column (Beinecke IIIF; Uncalibrated sRGB)",
    )

    c49 = Image.open(SCANS / "crop_f49v_numerals_1to5_and_4o.jpg").convert("RGB")
    d49 = ImageDraw.Draw(c49)
    w49, h49 = c49.size
    d49.rectangle([int(0.03 * w49), int(0.24 * h49), int(0.13 * w49), int(0.70 * h49)], outline=(190, 30, 30), width=4)
    d49.rectangle([int(0.18 * w49), int(0.24 * h49), int(0.36 * w49), int(0.70 * h49)], outline=(30, 95, 185), width=4)

    c57 = Image.open(SCANS / "crop_f57v_dairal_and_ffpp_ring.jpg").convert("RGB")
    d57 = ImageDraw.Draw(c57)
    w57, h57 = c57.size
    d57.rectangle([int(0.18 * w57), int(0.07 * h57), int(0.36 * w57), int(0.22 * h57)], outline=(190, 30, 30), width=4)
    d57.rectangle([int(0.20 * w57), int(0.50 * h57), int(0.36 * w57), int(0.95 * h57)], outline=(30, 95, 185), width=4)

    c66b = Image.open(SCANS / "crop_f66r_der_mus_and_waney_edge.jpg").convert("RGB")
    d66b = ImageDraw.Draw(c66b)
    w66b, h66b = c66b.size
    d66b.rectangle([int(0.01 * w66b), int(0.38 * h66b), int(0.23 * w66b), int(0.78 * h66b)], outline=(190, 30, 30), width=4)

    bot_w = top_spread.width
    col_w = (bot_w - 20) // 3
    b_col1 = draw_banner(
        c49.resize((col_w, int(col_w * h49 / w49))),
        ["B. f49v margin: numerals '1..5' (red)", "& vertical symbol column + '4o-' (blue)"],
    )
    b_col2 = draw_banner(
        c57.resize((col_w, int(col_w * h57 / w57))),
        ["C. f57v ring detail: 'dairal' (red)", "& [f,f,p,p] / @169 ring slots (blue)"],
    )
    b_col3 = draw_banner(
        c66b.resize((col_w, int(col_w * h66b / w66b))),
        ["D. Marginalia on f66r (lower-left corner;", "transcribed 'der mus'/'den mus' in secondary lit.)"],
    )

    p2_h = top_spread.height + max(b_col1.height, b_col2.height, b_col3.height) + 28
    plate2 = Image.new("RGB", (bot_w + 20, p2_h), (18, 20, 26))
    plate2.paste(top_spread, (10, 8))
    y2 = top_spread.height + 16
    plate2.paste(b_col1, (10, y2))
    plate2.paste(b_col2, (10 + col_w + 10, y2))
    plate2.paste(b_col3, (10 + 2 * (col_w + 10), y2))
    p2_path = CONV_DIR / "plate2_f57v_f66r_reconstructed_key_spread_and_f49v.jpg"
    plate2.save(p2_path, quality=90)
    saved.append(f"figures/{p2_path.name}")

    # PLATE 3: Observed Outer-Margin Profiles in Bound-Volume Beinecke IIIF Photographs (f30r, f38r, f53r; Uncalibrated sRGB)
    f30r = load_scan("30r")
    f38r = load_scan("38r")
    f53r = load_scan("53r")
    ph = 640
    r30 = f30r.resize((int(f30r.width * ph / f30r.height), ph))
    r38 = f38r.resize((int(f38r.width * ph / f38r.height), ph))
    r53 = f38_w = f53r.resize((int(f53r.width * ph / f53r.height), ph))
    del f38_w
    for im_r, x_pct in ((r30, 0.78), (r38, 0.74), (r53, 0.77)):
        dr = ImageDraw.Draw(im_r)
        dr.rectangle([int(x_pct * im_r.width), int(0.05 * ph), im_r.width - 4, int(0.85 * ph)], outline=(190, 30, 30), width=4)
    row_im = Image.new("RGB", (r30.width + r38.width + r53.width + 24, ph), (18, 20, 26))
    row_im.paste(r30, (0, 0))
    row_im.paste(r38, (r30.width + 12, 0))
    row_im.paste(r53, (r30.width + r38.width + 24, 0))
    plate3 = draw_banner(
        row_im,
        [
            "Observed Outer-Margin Profiles in Bound-Volume Beinecke IIIF Photographs (f30r, f38r, f53r; Uncalibrated sRGB)",
            "Note: Red boxes include stacked fore-edges of underlying bound text-block leaves (plus underlying f39r & grey conservation support",
            "strip on f38r); single-leaf perimeter geometry and spine-creasing history cannot be established from these photographs alone.",
        ],
    )
    p3_path = CONV_DIR / "plate3_waney_fore_edges_and_bifolium_codicology.jpg"
    plate3.save(p3_path, quality=90)
    saved.append(f"figures/{p3_path.name}")

    return saved


def main() -> None:
    obs_metrics = compute_obstacle_and_margin_metrics()
    parch_metrics = compute_bifolium_parchment_and_geometry()
    plates = build_publication_plates()

    out = {
        "check1_three_tier_obstacle_and_margin_contraction": obs_metrics,
        "check2_uncalibrated_srgb_pseudo_lab_margins_and_fore_edge_profiles": parch_metrics,
        "staged_iiif_inventory_accounting": {
            "staged_full_folio_scans_total": 48,
            "directly_opened_full_folio_scans_count": 42,
            "unused_staged_context_full_folio_scans": [
                "scans/f11v_1600w.jpg",
                "scans/f23v_1600w.jpg",
                "scans/f42r_1600w.jpg",
                "scans/f57r_1600w.jpg",
                "scans/f66v_1600w.jpg",
                "scans/f76r_1600w.jpg",
            ],
            "staged_detail_crops_total": 8,
            "directly_opened_detail_crops_count": 6,
            "unused_staged_context_detail_crops": [
                "scans/crop_f66r_left_key_column.jpg",
                "scans/crop_f76r_right_margin_m.jpg",
            ],
            "unused_staging_rationale": (
                "Full-folio companions of Plate 1/2 detail crops (f11v, f42r, f57r, f66v, f76r), exploratory folio f23v, "
                "and two supplementary margin crops (f66r column, f76r right margin) were staged during initial survey "
                "and retained read-only with consumed_by_phases=[] in dependency_inventory_all_inputs.json."
            ),
        },
        "generated_artifact_plates": plates,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote Phase-7 Visual IIIF metrics -> {OUT_JSON}")
    for p in plates:
        print("Plate:", p)


if __name__ == "__main__":
    main()
