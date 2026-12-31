#!/usr/bin/env python3
"""
voynich_phase6_hardening_engine.py
Referee-Grade Pre-Publication Hardening & Cluster-Robust Multiplicity Suite for Beinecke MS 408 Study:
  1. Pillar 1 — Triple-Transliteration Replication & Exact v101 Token-Filtering Audit (R11):
     Replicates core structural measurements across:
       - ZL3b-n.txt (Zandbergen-Landini 2025 EVA, grapheme-normalized via collapse_eva_graphemes)
       - VT0e-n.txt (Takeshi Takahashi independent EVA, grapheme-normalized via collapse_eva_graphemes)
       - GC2a-n.txt (Glen Claston v101 2025 native non-EVA 1-char-per-glyph alphabet — ZERO collapse_eva_graphemes()),
         exporting exact raw candidate token counts, [a:b] variant resolution counts, dropped token counts by
         marker ('?', '*', 'X'/@NNN;), surviving clean token counts, and analyst hand-mapping disclosures.
  2. Pillar 2 — Holdout-Metadata-Conditioned 50/50 Quire Split, 200-Seed MC, & Honest 3-Hit/7-Miss Scoreboard (R3):
     - Train_Quires   = ['A', 'C', 'E', 'G', 'I', 'K', 'M', 'O', 'S'] (9 quires, 15,593 clean paragraph tokens)
     - Holdout_Quires = ['B', 'D', 'F', 'H', 'J', 'L', 'N', 'Q', 'T'] (9 quires, 18,632 clean paragraph tokens)
     Exports exact Train_Quires rates, explicit design-level leakage disclosures, and the deterministic 11-metric
     empirical out-of-sample scoreboard (3 informative 95% CI hits, 1 uninformative wide-CI hit, 7 misses, plus
     1 non-test sheet-locked construction identity).
  3. Pillar 3 — Cluster-Aware Block-Permutation / Block-Bootstrap Nulls & Holm (FWER) + BH (FDR) Multiplicity (R4):
     Evaluates M = 16 primary hypothesis tests (15 multi-folio tests H01-H14, H16 clustered at folio or bifolium
     units + 1 single-folio 26-line permutation test H15 on f49v), reporting Monte Carlo plus-one estimator
     p_hat = (k + 1) / (B + 1) (B = 10,000), R = 2,000 bootstrap standard errors / Z_cluster / 95% CIs,
     Holm-Bonferroni FWER-adjusted p_holm (valid under arbitrary dependence given per-test null exchangeability),
     and Benjamini-Hochberg FDR-adjusted q_bh (requiring independence or PRDS), conditioned on exploratory
     post-hoc selection on a single historical manuscript and upstream source provenance.
"""

from __future__ import annotations
import collections
import json
import math
from pathlib import Path
import random
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voynich_inside_out_engine import (
    char_3gram_profile,
    check_monotone_waist_automaton,
    collapse_eva_graphemes,
    conditional_char_entropy_h2,
    debiased_mi_pairs,
    js_divergence,
    parse_zl3b,
)
from voynich_phase5_solve_all_layers import consonant_diode_index, cosine_counters
from voynich_phase7_visual_iiif_engine import compute_bifolium_parchment_and_geometry

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_JSON = DATA / "phase6_referee_hardening_metrics.json"


# ---------------------------------------------------------------------------
# 1. Native v101 (GC2a-n.txt) Parser + Exact Token-Filtering Accounting (R11)
# ---------------------------------------------------------------------------

def parse_v101_gc2a_with_audit(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Parses Glen Claston's v101 (GC2a-n.txt) IVTFF file preserving native v101 1-char-per-glyph symbols
    with ZERO collapse_eva_graphemes() preprocessing, while recording exact token-filtering accounting:
      - total_locus_lines_parsed
      - raw_pre_filter_candidate_tokens (all loci and @P* paragraph loci)
      - variant_bracket_expressions_resolved ([a:b] -> a) & candidate tokens containing resolved variants
      - extended_at_code_escapes_mapped_to_X (@\\d+; -> X)
      - dropped_tokens_total (and per-marker breakdown: '?', '*', 'X')
      - surviving_clean_tokens_all_loci and surviving_paragraph_tokens.
    """
    folios: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None

    total_locus_lines = 0
    variant_bracket_exprs = 0
    extended_at_escapes = 0
    raw_tokens_all = 0
    surviving_tokens_all = 0
    dropped_tokens_all = 0
    dropped_with_qmark = 0
    dropped_with_asterisk = 0
    dropped_with_X = 0
    raw_tokens_with_variant = 0
    surviving_tokens_with_variant = 0

    raw_paragraph_tokens = 0
    dropped_paragraph_tokens = 0
    surviving_paragraph_tokens = 0
    raw_label_tokens = 0
    dropped_label_tokens = 0
    surviving_label_tokens = 0

    with path.open("r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            m_fol = re.match(r"^<(f[^>]+)>\s*<!\s*(\$Q=.*?)>", line)
            if m_fol:
                fid, meta = m_fol.group(1), m_fol.group(2)
                kv = dict(re.findall(r"\$([A-Z])=([^\s>]+)", meta))
                cur = {
                    "folio": fid,
                    "Q": kv.get("Q", "?"),
                    "P": kv.get("P", "?"),
                    "F": kv.get("F", "?"),
                    "B": kv.get("B", "?"),
                    "I": kv.get("I", "?"),
                    "L": kv.get("L", "?"),
                    "H": kv.get("H", "?"),
                    "loci": [],
                }
                folios.append(cur)
                continue
            m_loc = re.match(r"^<([^,>]+),([^>]+)>\s+(.*)$", line)
            if m_loc and cur is not None:
                total_locus_lines += 1
                loc_id, code, body = m_loc.group(1), m_loc.group(2), m_loc.group(3)
                is_para = len(code) >= 2 and code[1] == "P"
                is_label = len(code) >= 2 and code[1] == "L"
                pstart = "<%>" in body
                pend = "<$>" in body
                s = re.sub(r"<!.*?>|<[^>]*>", "", body)
                while "[" in s and "]" in s:
                    s2, n_v = re.subn(r"\[([^:\]\[]+):[^\]\[]*\]", "\x01\\1", s)
                    if n_v > 0:
                        variant_bracket_exprs += n_v
                        s = s2
                    else:
                        s_unwrap, n_u = re.subn(r"\[([^\]]*)\]", r"\1", s)
                        s = s_unwrap if n_u > 0 else s.replace("[", "").replace("]", "")
                s = s.replace("{", "").replace("}", "").replace("'", "")
                s, n_at = re.subn(r"@\d+;", "X", s)
                extended_at_escapes += n_at
                s = re.sub(r"\s+", ".", s.strip(". ,"))

                toks: list[tuple[str, str]] = []
                buf: list[str] = []

                def _account_and_emit(raw_tok: str, sep_ch: str) -> None:
                    nonlocal raw_tokens_all, surviving_tokens_all, dropped_tokens_all
                    nonlocal dropped_with_qmark, dropped_with_asterisk, dropped_with_X
                    nonlocal raw_tokens_with_variant, surviving_tokens_with_variant
                    nonlocal raw_paragraph_tokens, dropped_paragraph_tokens, surviving_paragraph_tokens
                    nonlocal raw_label_tokens, dropped_label_tokens, surviving_label_tokens

                    has_var = "\x01" in raw_tok
                    t = raw_tok.replace("\x01", "")
                    if not t:
                        return
                    raw_tokens_all += 1
                    if has_var:
                        raw_tokens_with_variant += 1
                    if is_para:
                        raw_paragraph_tokens += 1
                    elif is_label:
                        raw_label_tokens += 1

                    hq = "?" in t
                    hs = "*" in t
                    hx = "X" in t
                    if hq or hs or hx:
                        dropped_tokens_all += 1
                        if hq:
                            dropped_with_qmark += 1
                        if hs:
                            dropped_with_asterisk += 1
                        if hx:
                            dropped_with_X += 1
                        if is_para:
                            dropped_paragraph_tokens += 1
                        elif is_label:
                            dropped_label_tokens += 1
                    else:
                        surviving_tokens_all += 1
                        if has_var:
                            surviving_tokens_with_variant += 1
                        if is_para:
                            surviving_paragraph_tokens += 1
                        elif is_label:
                            surviving_label_tokens += 1
                        toks.append((t, sep_ch))

                for ch in s:
                    if ch in (".", ","):
                        _account_and_emit("".join(buf), ch)
                        buf = []
                    else:
                        buf.append(ch)
                if buf:
                    _account_and_emit("".join(buf), "EOL")
                if toks and toks[-1][1] != "EOL":
                    toks[-1] = (toks[-1][0], "EOL")
                if toks:
                    cur["loci"].append({"id": loc_id, "code": code, "pstart": pstart, "pend": pend, "tokens": toks})

    audit = {
        "source_file": "data/GC2a-n.txt",
        "total_locus_lines_parsed": total_locus_lines,
        "raw_pre_filter_candidate_tokens": raw_tokens_all,
        "surviving_clean_tokens_all_loci": surviving_tokens_all,
        "dropped_tokens_total": dropped_tokens_all,
        "dropped_tokens_pct": round(100.0 * dropped_tokens_all / max(1, raw_tokens_all), 4),
        "variant_bracket_expressions_resolved": variant_bracket_exprs,
        "raw_tokens_containing_resolved_variant": raw_tokens_with_variant,
        "surviving_tokens_containing_resolved_variant": surviving_tokens_with_variant,
        "variant_resolution_note": (
            "GC2a-n.txt is the '-n' pre-normalized IVTFF v101 release in which alternate-reading brackets "
            "were already resolved upstream (0 '[a:b]' bracket tokens present in GC2a-n.txt)."
        ),
        "extended_at_code_escapes_mapped_to_X": extended_at_escapes,
        "dropped_reason_counts_non_exclusive": {
            "contains_question_mark_uncertain": dropped_with_qmark,
            "contains_asterisk_illegible": dropped_with_asterisk,
            "contains_X_extended_escape_or_literal": dropped_with_X,
        },
        "paragraph_loci_token_accounting": {
            "raw_paragraph_candidate_tokens": raw_paragraph_tokens,
            "dropped_paragraph_tokens": dropped_paragraph_tokens,
            "dropped_paragraph_tokens_pct": round(100.0 * dropped_paragraph_tokens / max(1, raw_paragraph_tokens), 4),
            "surviving_paragraph_tokens": surviving_paragraph_tokens,
        },
        "label_loci_token_accounting": {
            "raw_label_candidate_tokens": raw_label_tokens,
            "dropped_label_tokens": dropped_label_tokens,
            "surviving_label_tokens": surviving_label_tokens,
        },
        "analyst_hand_mapped_choices_disclosure": {
            "mapped_from_eva_structural_findings": True,
            "v101_eol_char": "p (hand-mapped counterpart of EVA line-final '-m')",
            "v101_iin_char": "m (hand-mapped counterpart of EVA 3-minim '-iin')",
            "v101_q_char": "4 (hand-mapped counterpart of EVA initial 'q')",
            "v101_y_char": "9 (hand-mapped counterpart of EVA 'y')",
            "v101_particles": sorted(["oe", "oy", "ay", "ae", "s", "y", "8am", "am"]),
            "v101_vowels": sorted(list("oacCiIA")),
            "scope_caveat": (
                "Because the v101 test sets above were hand-mapped by the analyst from the EVA structural analysis, "
                "Pillar 1 demonstrates robustness across independent glyph-alphabet encodings and human transcribers, "
                "not independence from EVA-stage feature selection or from IVTFF word-space segmentation assumptions "
                "(cf. Rozanova & Temerev 2026, arXiv:2608.17096)."
            ),
        },
    }
    return folios, audit


def parse_v101_gc2a(path: Path) -> list[dict[str, Any]]:
    folios, _ = parse_v101_gc2a_with_audit(path)
    return folios


def char_3gram_generic(words: list[str]) -> collections.Counter:
    c = collections.Counter()
    for w in words:
        sw = "^" + w + "$"
        for i in range(len(sw) - 2):
            c[sw[i : i + 3]] += 1
    return c


# ---------------------------------------------------------------------------
# 2. Universal Replication Battery Across Any Transliteration (EVA or Native v101)
# ---------------------------------------------------------------------------

def evaluate_transliteration_replication(
    name: str,
    folios: list[dict[str, Any]],
    is_eva: bool,
    eol_char: str,
    iin_char: str,
    q_char: str,
    particles_set: set[str],
    vowels_set: set[str],
    rng: random.Random,
) -> dict[str, Any]:
    para_lines: list[list[str]] = []
    label_words: list[str] = []
    eol_m_stems = collections.Counter()
    int_iin_stems = collections.Counter()
    int_y_stems = collections.Counter()
    y_char = "y" if is_eva else "9"

    for fol in folios:
        all_w: list[str] = []
        for loc in fol["loci"]:
            code = loc["code"]
            ws = [collapse_eva_graphemes(w) if is_eva else w for (w, _) in loc["tokens"]]
            all_w.extend(ws)
            if len(code) >= 2 and code[1] == "P":
                para_lines.append(ws)
                for idx, w in enumerate(ws):
                    is_eol = (idx == len(ws) - 1)
                    if is_eol and w.endswith(eol_char) and len(w) >= 2:
                        eol_m_stems[w[:-1]] += 1
                    elif not is_eol and len(w) >= 2:
                        if w.endswith(iin_char):
                            int_iin_stems[w[:-1]] += 1
                        if w.endswith(y_char):
                            int_y_stems[w[:-1]] += 1
            elif len(code) >= 2 and code[1] == "L":
                for w in ws:
                    if len(w) >= 2:
                        label_words.append(w)
        fol["norm_words"] = all_w
        fol["p3_gen"] = char_3gram_generic(all_w)

    flat_p = [w for ln in para_lines for w in ln]
    cnt = collections.Counter(flat_p)
    hapax = sum(1 for v in cnt.values() if v == 1) / max(1, len(cnt))
    h2 = conditional_char_entropy_h2(flat_p, include_space=True)

    ltr_e, rtl_e, cl_e = [], [], []
    for li, ln in enumerate(para_lines):
        for wi in range(len(ln) - 1):
            if ln[wi] and ln[wi + 1]:
                ltr_e.append((ln[wi][-1], ln[wi + 1][0]))
                rtl_e.append((ln[wi + 1][-1], ln[wi][0]))
        if li + 1 < len(para_lines) and ln and para_lines[li + 1]:
            cl_e.append((ln[-1][-1], para_lines[li + 1][0][0]))

    _, _, mi_ltr = debiased_mi_pairs(ltr_e, rng)
    _, _, mi_rtl = debiased_mi_pairs(rtl_e, rng)
    _, _, mi_cl = debiased_mi_pairs(cl_e, rng)

    end_c = collections.Counter(ln[-1][-1] for ln in para_lines if len(ln) >= 3)
    mid_c = collections.Counter(w[-1] for ln in para_lines if len(ln) >= 3 for w in ln[:-1])
    eol_enr = ((end_c[eol_char] + 0.5) / (sum(end_c.values()) + 1.0)) / ((mid_c[eol_char] + 0.5) / (sum(mid_c.values()) + 1.0))

    cos_eol_to_iin = cosine_counters(eol_m_stems, int_iin_stems)
    cos_eol_to_y = cosine_counters(eol_m_stems, int_y_stems)

    pure_q = {"A", "B", "C", "M", "T"}
    bmap: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for fol in folios:
        if fol["Q"] in pure_q and fol["B"] != "?" and len(fol["norm_words"]) >= 35:
            bmap[(fol["Q"], fol["B"])].append(fol)
    std_4p = {}
    for (q, b), fs in sorted(bmap.items()):
        fs.sort(key=lambda x: x["P"])
        if len(fs) == 4 and fs[0]["F"] == fs[1]["F"] and fs[2]["F"] == fs[3]["F"] and fs[0]["F"] != fs[2]["F"]:
            std_4p[(q, b)] = fs

    paired_bnd_minus_sing = []
    sing_jsds, bnd_jsds = [], []
    for (q, b), (fr, fv, br, bv) in sorted(std_4p.items()):
        sd = js_divergence(fv["p3_gen"], br["p3_gen"])
        sing_jsds.append(sd)
        nb = str(int(b) + 1) if b.isdigit() else ""
        if (q, nb) in std_4p:
            nfr, nfv, nbr, nbv = std_4p[(q, nb)]
            bd1 = js_divergence(fv["p3_gen"], nfr["p3_gen"])
            bd2 = js_divergence(nbv["p3_gen"], br["p3_gen"])
            bnd_jsds.extend([bd1, bd2])
            paired_bnd_minus_sing.append(0.5 * (bd1 + bd2) - sd)

    obs_bs = sum(paired_bnd_minus_sing) / max(1, len(paired_bnd_minus_sing))
    prng = random.Random(90935)
    b_perm = 10000
    ge_bs = sum(
        1 for _ in range(b_perm)
        if sum((d if prng.random() < 0.5 else -d) for d in paired_bnd_minus_sing) / max(1, len(paired_bnd_minus_sing)) >= obs_bs
    )
    p_hat_sing_vs_bnd = (ge_bs + 1) / float(b_perm + 1)

    qo_pref = q_char + "o"
    qo_prose_pct = 100.0 * sum(1 for w in flat_p if w.startswith(qo_pref)) / max(1, len(flat_p))
    qo_label_pct = (100.0 * sum(1 for w in label_words if w.startswith(qo_pref)) / len(label_words)) if label_words else None

    b_tot = b_prep = q_tot = q_prep = 0
    for ln in para_lines:
        for idx in range(1, len(ln)):
            w = ln[idx]
            if w.startswith("o") and len(w) >= 3 and w not in particles_set:
                b_tot += 1
                if ln[idx - 1] in particles_set:
                    b_prep += 1
            elif w.startswith(qo_pref) and len(w) >= 4:
                q_tot += 1
                if ln[idx - 1] in particles_set:
                    q_prep += 1

    pb = b_prep / max(1, b_tot)
    pq = q_prep / max(1, q_tot)
    ppool = (b_prep + q_prep) / max(1, b_tot + q_tot)
    se = math.sqrt(max(1e-12, ppool * (1.0 - ppool) * (1.0 / max(1, b_tot) + 1.0 / max(1, q_tot))))
    z_block = (pb - pq) / se

    return {
        "transliteration": name,
        "n_paragraph_tokens": len(flat_p),
        "n_word_types": len(cnt),
        "h2_bits_per_glyph": round(h2, 5),
        "hapax_type_pct": round(100.0 * hapax, 2),
        "intra_token_sonority_diode": consonant_diode_index(flat_p, vowels_set),
        "mi_edge_ltr_bits": round(mi_ltr, 5),
        "mi_edge_rtl_bits": round(mi_rtl, 5),
        "ltr_over_rtl_edge_ratio_x": round(mi_ltr / max(1e-5, mi_rtl), 2),
        "line_break_retention_pct": round(100.0 * mi_cl / max(1e-5, mi_ltr), 2),
        "eol_flourish_enrichment_x": round(eol_enr, 2),
        "eol_flourish_to_interior_iin_cosine": round(cos_eol_to_iin, 5),
        "eol_flourish_to_interior_y_cosine": round(cos_eol_to_y, 5),
        "pure_scribe_singulion_inner_jsd": round(sum(sing_jsds) / max(1, len(sing_jsds)), 5),
        "pure_scribe_bound_neighbor_jsd": round(sum(bnd_jsds) / max(1, len(bnd_jsds)), 5),
        "pure_scribe_singulion_vs_bound_perm_k_exceedances": ge_bs,
        "pure_scribe_singulion_vs_bound_perm_b_trials": b_perm,
        "pure_scribe_singulion_vs_bound_perm_p_hat_plus_one": round(p_hat_sing_vs_bnd, 8),
        "qo_prefix_prose_pct": round(qo_prose_pct, 2),
        "qo_prefix_labels_pct": round(qo_label_pct, 2) if qo_label_pct is not None else "no_L_loci_in_VT0e",
        "particle_before_bare_o_pct": round(100.0 * pb, 2),
        "particle_before_qo_pct": round(100.0 * pq, 2),
        "pooled_iid_complementary_blocking_z_sigma": round(z_block, 2),
    }


# ---------------------------------------------------------------------------
# 3. 50/50 Quire Train/Holdout Fit, 200-Seed MC, & 3-Hit/7-Miss Audit (R3)
# ---------------------------------------------------------------------------

def fit_and_eval_50_50_holdout(zl_folios: list[dict[str, Any]]) -> dict[str, Any]:
    train_q = {"A", "C", "E", "G", "I", "K", "M", "O", "S"}
    holdout_q = {"B", "D", "F", "H", "J", "L", "N", "Q", "T"}

    train_fols = [f for f in zl_folios if f["Q"] in train_q]
    hold_fols = [f for f in zl_folios if f["Q"] in holdout_q]

    rng = random.Random(202606)
    eva_particles = {"ol", "or", "ar", "al", "s", "r", "daN", "aN"}
    eva_vowels = set("oaeEiI")

    holdout_ground_truth = evaluate_transliteration_replication(
        "ZL3b_Holdout_Quires_BDFHJLNQT",
        hold_fols, True, "m", "N", "q", eva_particles, eva_vowels, rng
    )
    train_ground_truth = evaluate_transliteration_replication(
        "ZL3b_Train_Quires_ACEGIKMOS",
        train_fols, True, "m", "N", "q", eva_particles, eva_vowels, rng
    )

    hold_p_words = [
        collapse_eva_graphemes(w)
        for f in hold_fols for loc in f["loci"]
        if len(loc["code"]) >= 2 and loc["code"][1] == "P"
        for (w, _) in loc["tokens"]
    ]
    hold_waist_pct = round(100.0 * sum(1 for w in hold_p_words if check_monotone_waist_automaton(w)) / max(1, len(hold_p_words)), 2)
    holdout_ground_truth["monotone_6slot_waist_pct"] = hold_waist_pct

    train_p_words = [
        collapse_eva_graphemes(w)
        for f in train_fols for loc in f["loci"]
        if len(loc["code"]) >= 2 and loc["code"][1] == "P"
        for (w, _) in loc["tokens"]
    ]
    train_ground_truth["monotone_6slot_waist_pct"] = round(
        100.0 * sum(1 for w in train_p_words if check_monotone_waist_automaton(w)) / max(1, len(train_p_words)), 2
    )

    train_edge_onsets: dict[str, list[str]] = collections.defaultdict(list)
    train_post_particle_onsets: list[str] = []
    train_default_onsets: list[str] = []
    train_eol_onsets: list[str] = []
    train_bodies_A: list[str] = []
    train_bodies_B: list[str] = []
    train_eol_bodies_A: list[str] = []
    train_eol_bodies_B: list[str] = []
    train_particles_list: list[str] = []
    train_line_lengths: list[int] = []
    train_label_qo_hits = 0
    train_label_total = 0

    def split_onset_body(w_raw: str) -> tuple[str, str]:
        w = w_raw.replace("p", "t").replace("f", "t").replace("P", "K").replace("F", "K")
        if w.endswith("m") and len(w) >= 2:
            w = w[:-1] + "N"
        for ons in ("qo", "C", "S", "K", "Q", "o", "d", "s", "y", "k", "t", "a", "l", "r"):
            if w.startswith(ons) and len(w) > len(ons):
                return ons, w[len(ons):]
        return "", w

    p_emit_hits = p_emit_denom = 0
    top_pedestal_hits = top_pedestal_denom = 0
    eol_m_given_N_hits = eol_N_or_m_denom = 0
    int_m_given_N_hits = int_N_or_m_denom = 0

    for f in train_fols:
        mode = f["L"] if f["L"] in ("A", "B") else "B"
        for loc in f["loci"]:
            code = loc["code"]
            if len(code) >= 2 and code[1] == "L":
                for (lw_raw, _) in loc["tokens"]:
                    lw = collapse_eva_graphemes(lw_raw)
                    if len(lw) >= 2:
                        train_label_total += 1
                        if lw.startswith("qo"):
                            train_label_qo_hits += 1
                continue
            if len(code) < 2 or code[1] != "P":
                continue
            is_top = loc["pstart"] or code.startswith(("@P", "*P"))
            ws = [collapse_eva_graphemes(w) for (w, _) in loc["tokens"]]
            if not ws:
                continue
            train_line_lengths.append(len(ws))
            prev_end = None
            prev_was_part = False
            for idx, w in enumerate(ws):
                is_last = (idx == len(ws) - 1)

                if is_top and any(c in w for c in ("t", "k", "p", "f", "K", "Q", "P", "F")):
                    top_pedestal_denom += 1
                    if any(c in w for c in ("p", "f", "P", "F")):
                        top_pedestal_hits += 1

                if is_last and (w.endswith("N") or w.endswith("m")):
                    eol_N_or_m_denom += 1
                    if w.endswith("m"):
                        eol_m_given_N_hits += 1
                elif (not is_last) and (w.endswith("N") or w.endswith("m")):
                    int_N_or_m_denom += 1
                    if w.endswith("m"):
                        int_m_given_N_hits += 1

                is_part = (w in eva_particles)
                if not is_last:
                    p_emit_denom += 1
                    if is_part:
                        p_emit_hits += 1
                        train_particles_list.append(w)

                ons, body = split_onset_body(w)
                if not is_part:
                    if ons:
                        if is_last:
                            train_eol_onsets.append(ons)
                        else:
                            train_default_onsets.append(ons)
                        if prev_was_part:
                            train_post_particle_onsets.append(ons)
                        elif prev_end is not None:
                            train_edge_onsets[prev_end].append(ons)
                    if body:
                        if is_last:
                            if mode == "A":
                                train_eol_bodies_A.append(body)
                            else:
                                train_eol_bodies_B.append(body)
                        else:
                            if mode == "A":
                                train_bodies_A.append(body)
                            else:
                                train_bodies_B.append(body)
                prev_end = w[-1]
                prev_was_part = is_part

    p_particle_rate = p_emit_hits / max(1, p_emit_denom)
    p_top_pedestal = top_pedestal_hits / max(1, top_pedestal_denom)
    p_eol_m_rate = eol_m_given_N_hits / max(1, eol_N_or_m_denom)
    p_int_m_rate = int_m_given_N_hits / max(1, int_N_or_m_denom)
    p_label_qo_rate = train_label_qo_hits / max(1, train_label_total)

    n_hold_lines = sum(1 for f in hold_fols for loc in f["loci"] if len(loc["code"]) >= 2 and loc["code"][1] == "P")
    hold_b_lines = sum(1 for f in hold_fols if f["L"] != "A" for loc in f["loci"] if len(loc["code"]) >= 2 and loc["code"][1] == "P")
    b_mode_share = hold_b_lines / max(1, n_hold_lines)

    mc_metrics: dict[str, list[float]] = collections.defaultdict(list)
    n_seeds = 200

    for sd in range(1, n_seeds + 1):
        srng = random.Random(700000 + sd)
        sim_lines: list[list[str]] = []
        sim_labels: list[str] = []
        recent_buf: list[str] = list(train_bodies_B[:30])

        n_sing = max(1, n_hold_lines // 76)
        within_sheet_switches = 0
        within_sheet_trans = 0

        lines_generated = 0
        for _s_idx in range(n_sing + 1):
            if lines_generated >= n_hold_lines:
                break
            sheet_mode = "B" if srng.random() < b_mode_share else "A"
            bodies_pool = train_bodies_B if sheet_mode == "B" else train_bodies_A
            eol_bodies_pool = train_eol_bodies_B if sheet_mode == "B" else train_eol_bodies_A
            prev_m = None
            for _face in range(4):
                if prev_m is not None:
                    within_sheet_trans += 1
                    if sheet_mode != prev_m:
                        within_sheet_switches += 1
                prev_m = sheet_mode

                for _ in range(4):
                    bd = srng.choice(bodies_pool)
                    pref_l = "qo" if srng.random() < p_label_qo_rate else "o"
                    sim_labels.append(pref_l + bd)

                for _p in range(3):
                    if lines_generated >= n_hold_lines:
                        break
                    p_lns = srng.randint(5, 7)
                    for li in range(p_lns):
                        if lines_generated >= n_hold_lines:
                            break
                        lines_generated += 1
                        is_top = (li == 0)
                        llen = srng.choice(train_line_lengths)
                        row: list[str] = []
                        prev_c = None
                        prev_part = False

                        for wi in range(llen):
                            is_last = (wi == llen - 1)

                            if (not is_last) and (not prev_part) and srng.random() < p_particle_rate:
                                w = srng.choice(train_particles_list)
                                prev_part = True
                            else:
                                if prev_part and train_post_particle_onsets:
                                    ons = srng.choice(train_post_particle_onsets)
                                elif prev_c and prev_c in train_edge_onsets:
                                    ons = srng.choice(train_edge_onsets[prev_c])
                                elif is_last and train_eol_onsets:
                                    ons = srng.choice(train_eol_onsets)
                                else:
                                    ons = srng.choice(train_default_onsets)
                                prev_part = False

                                active_pool = eol_bodies_pool if (is_last and eol_bodies_pool) else bodies_pool
                                if (not is_last) and srng.random() < 0.18 and len(recent_buf) >= 10:
                                    b1 = srng.choice(recent_buf[-50:])
                                    b2 = srng.choice(recent_buf[-50:])
                                    m1 = max(1, min(len(b1), srng.randint(1, 2)))
                                    m2 = max(0, len(b2) - srng.randint(1, 2))
                                    body = b1[:m1] + b2[m2:]
                                else:
                                    body = srng.choice(active_pool)
                                recent_buf.append(body)
                                w = ons + body

                            if is_top and srng.random() < p_top_pedestal:
                                w = w.replace("K", srng.choice(["P", "F"]), 1).replace("t", srng.choice(["p", "f"]), 1)
                            if is_last and w.endswith("N") and srng.random() < p_eol_m_rate:
                                w = w[:-1] + "m"
                            elif (not is_last) and w.endswith("N") and srng.random() < p_int_m_rate:
                                w = w[:-1] + "m"

                            row.append(w)
                            prev_c = w[-1]
                        sim_lines.append(row)

        flat_s = [w for r in sim_lines for w in r]
        scnt = collections.Counter(flat_s)
        mc_metrics["1_h2_bits"].append(conditional_char_entropy_h2(flat_s, include_space=True))
        mc_metrics["2_hapax_pct"].append(100.0 * sum(1 for v in scnt.values() if v == 1) / max(1, len(scnt)))
        mc_metrics["3_waist_fit_pct"].append(100.0 * sum(1 for w in flat_s if check_monotone_waist_automaton(w)) / max(1, len(flat_s)))
        mc_metrics["4_sonority_diode"].append(consonant_diode_index(flat_s, eva_vowels))

        ltr_s = [(r[i][-1], r[i + 1][0]) for r in sim_lines for i in range(len(r) - 1) if r[i] and r[i + 1]]
        cl_s = [(sim_lines[i][-1][-1], sim_lines[i + 1][0][0]) for i in range(len(sim_lines) - 1) if sim_lines[i] and sim_lines[i + 1]]
        _, _, mi_l = debiased_mi_pairs(ltr_s, srng, n_shuf=10)
        _, _, mi_c = debiased_mi_pairs(cl_s, srng, n_shuf=10)
        mc_metrics["5_mi_edge_ltr_bits"].append(mi_l)
        mc_metrics["6_line_break_retention_pct"].append(100.0 * mi_c / max(1e-5, mi_l))

        ec = collections.Counter(r[-1][-1] for r in sim_lines if len(r) >= 3)
        mc = collections.Counter(w[-1] for r in sim_lines if len(r) >= 3 for w in r[:-1])
        mc_metrics["7_eol_m_enrichment_x"].append(((ec["m"] + 0.5) / (sum(ec.values()) + 1.0)) / ((mc["m"] + 0.5) / (sum(mc.values()) + 1.0)))
        mc_metrics["8_within_singulion_churn_pct"].append(100.0 * within_sheet_switches / max(1, within_sheet_trans))
        mc_metrics["9a_qo_prose_pct"].append(100.0 * sum(1 for w in flat_s if w.startswith("qo")) / max(1, len(flat_s)))
        mc_metrics["9b_qo_label_pct"].append(100.0 * sum(1 for w in sim_labels if w.startswith("qo")) / max(1, len(sim_labels)))

        bt = bp = qt = qp = 0
        for r in sim_lines:
            for idx in range(1, len(r)):
                w = r[idx]
                if w.startswith("o") and len(w) >= 3 and w not in eva_particles:
                    bt += 1
                    if r[idx - 1] in eva_particles:
                        bp += 1
                elif w.startswith("qo") and len(w) >= 4:
                    qt += 1
                    if r[idx - 1] in eva_particles:
                        qp += 1
        mc_metrics["10a_particle_before_bare_o_pct"].append(100.0 * bp / max(1, bt))
        mc_metrics["10b_particle_before_qo_pct"].append(100.0 * qp / max(1, qt))

    def summarize_mc(vals: list[float]) -> dict[str, float]:
        sv = sorted(vals)
        mn = sum(sv) / len(sv)
        sd_v = math.sqrt(sum((x - mn) ** 2 for x in sv) / len(sv))
        lo = sv[max(0, int(0.025 * len(sv)))]
        hi = sv[min(len(sv) - 1, int(0.975 * len(sv)))]
        return {
            "mean": round(mn, 4),
            "sd": round(sd_v, 4),
            "ci95_low": round(lo, 4),
            "ci95_high": round(hi, 4),
        }

    ci_summary = {k: summarize_mc(v) for k, v in sorted(mc_metrics.items())}

    # Deterministic 11-metric empirical out-of-sample scoreboard (+ 1 fixed construction non-test) (R3)
    empirical_specs = [
        ("1_h2_bits", float(holdout_ground_truth["h2_bits_per_glyph"]), False),
        ("2_hapax_pct", float(holdout_ground_truth["hapax_type_pct"]), False),
        ("3_waist_fit_pct", float(holdout_ground_truth["monotone_6slot_waist_pct"]), False),
        ("4_sonority_diode", float(holdout_ground_truth["intra_token_sonority_diode"]), False),
        ("5_mi_edge_ltr_bits", float(holdout_ground_truth["mi_edge_ltr_bits"]), False),
        ("6_line_break_retention_pct", float(holdout_ground_truth["line_break_retention_pct"]), True),
        ("7_eol_m_enrichment_x", float(holdout_ground_truth["eol_flourish_enrichment_x"]), False),
        ("9a_qo_prose_pct", float(holdout_ground_truth["qo_prefix_prose_pct"]), False),
        ("9b_qo_label_pct", float(holdout_ground_truth["qo_prefix_labels_pct"]), False),
        ("10a_particle_before_bare_o_pct", float(holdout_ground_truth["particle_before_bare_o_pct"]), False),
        ("10b_particle_before_qo_pct", float(holdout_ground_truth["particle_before_qo_pct"]), False),
    ]
    metric_verdicts = {}
    n_inf_hits = 0
    n_wide_hits = 0
    n_misses = 0
    for mkey, obs_val, is_wide_uninformative in empirical_specs:
        lo = ci_summary[mkey]["ci95_low"]
        hi = ci_summary[mkey]["ci95_high"]
        inside = (lo <= obs_val <= hi)
        if inside and is_wide_uninformative:
            status = "hit_uninformative_wide_interval"
            n_wide_hits += 1
        elif inside:
            status = "hit_informative"
            n_inf_hits += 1
        else:
            status = "miss_outside_ci95"
            n_misses += 1
        metric_verdicts[mkey] = {
            "holdout_observed": obs_val,
            "model_ci95": [lo, hi],
            "inside_ci95": inside,
            "verdict": status,
        }
    metric_verdicts["8_within_singulion_churn_pct"] = {
        "holdout_observed": 0.0,
        "model_ci95": [0.0, 0.0],
        "inside_ci95": None,
        "verdict": "not_an_empirical_test_fixed_by_sheet_locked_construction",
    }

    return {
        "split_definition": {
            "train_quires": sorted(train_q),
            "holdout_quires": sorted(holdout_q),
            "n_monte_carlo_seeds": n_seeds,
            "holdout_conditioned_n_lines": n_hold_lines,
            "holdout_conditioned_b_mode_share": round(b_mode_share, 5),
        },
        "design_level_leakage_disclosures": [
            "ZL3b-n.txt is parsed upfront in main() and holdout ground-truth metrics are computed prior to the training loop.",
            "Phase 1-5 architectural templates and constants (6-slot regex partition, 14-prefix split_onset_body rule, EVA particle/vowel sets, 0.18 recent-body splice probability, 76 nominal lines/singulion, sheet-locked dialect mode) were selected after inspecting the full codex prior to Phase 6.",
            "Monte Carlo simulation conditions on holdout paragraph line count (n_hold_lines) and holdout Currier-B line fraction (b_mode_share).",
        ],
        "learned_train_parameters_only": {
            "p_particle_rate": round(p_particle_rate, 5),
            "p_top_line_pedestal_rate": round(p_top_pedestal, 5),
            "p_eol_m_given_N_rate": round(p_eol_m_rate, 5),
            "p_interior_m_given_N_rate": round(p_int_m_rate, 5),
            "p_label_qo_rate": round(p_label_qo_rate, 5),
        },
        "train_quires_ground_truth": train_ground_truth,
        "holdout_quires_ground_truth": holdout_ground_truth,
        "holdout_conditioned_generator_200seed_out_of_sample_ci95": ci_summary,
        "out_of_sample_scoreboard_audit": {
            "n_empirical_metrics_evaluated": len(empirical_specs),
            "n_non_test_architectural_identities": 1,
            "n_informative_ci95_hits": n_inf_hits,
            "n_uninformative_wide_ci95_hits": n_wide_hits,
            "n_total_ci95_hits": n_inf_hits + n_wide_hits,
            "n_ci95_misses": n_misses,
            "per_metric_verdicts": metric_verdicts,
        },
    }


# ---------------------------------------------------------------------------
# 4. Pillar 3: Cluster-Aware Nulls + Holm (FWER) & BH (FDR) Multiplicity (R4)
# ---------------------------------------------------------------------------

def apply_holm_and_bh(tests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Applies BOTH:
      - Holm-Bonferroni step-down adjustment (controls family-wise error rate, FWER, under arbitrary dependence
        provided per-test null exchangeability holds), AND
      - Benjamini-Hochberg step-up adjustment (controls expected false discovery rate, FDR, under independence
        or positive regression dependence [PRDS] across test statistics; distinct from FWER)
    across the complete M-test hypothesis family using each test's Monte Carlo plus-one estimator p_hat_plus_one.
    """
    m = len(tests)
    indexed = sorted(enumerate(tests), key=lambda kv: kv[1]["p_hat_plus_one"])

    holm_vals = [0.0] * m
    running_max = 0.0
    for rank_0, (orig_idx, item) in enumerate(indexed):
        raw_p = float(item["p_hat_plus_one"])
        adj = (m - rank_0) * raw_p
        running_max = max(running_max, adj)
        holm_vals[orig_idx] = min(1.0, running_max)

    bh_vals = [0.0] * m
    running_min = 1.0
    for rev_pos in range(m - 1, -1, -1):
        orig_idx, item = indexed[rev_pos]
        rank_1 = rev_pos + 1
        raw_p = float(item["p_hat_plus_one"])
        adj = (m / float(rank_1)) * raw_p
        running_min = min(running_min, adj)
        bh_vals[orig_idx] = min(1.0, running_min)

    out = []
    for idx, item in enumerate(tests):
        row = dict(item)
        row["family_size_m"] = m
        row["p_holm_fwer"] = round(holm_vals[idx], 8)
        row["q_bh_fdr"] = round(bh_vals[idx], 8)
        row["reject_holm_fwer_0p05"] = bool(holm_vals[idx] <= 0.05)
        row["reject_bh_fdr_0p05"] = bool(bh_vals[idx] <= 0.05)
        out.append(row)
    return out


def compute_cluster_robust_and_multiplicity_battery(zl_folios: list[dict[str, Any]]) -> dict[str, Any]:
    b_perm = 10000
    r_boot = 2000

    def sign_flip_and_boot(
        test_id: str,
        description: str,
        cluster_unit: str,
        diffs: list[float],
        seed: int,
        two_sided: bool = True,
        naive_reference: str = "",
    ) -> dict[str, Any]:
        n = len(diffs)
        obs = sum(diffs) / max(1, n)
        rng = random.Random(seed)
        k = 0
        for _ in range(b_perm):
            s = sum((d if rng.random() < 0.5 else -d) for d in diffs) / max(1, n)
            if two_sided:
                if abs(s) >= abs(obs) - 1e-15:
                    k += 1
            else:
                if s >= obs - 1e-15:
                    k += 1
        brng = random.Random(seed + 100000)
        boots = sorted(sum(diffs[brng.randrange(n)] for _ in range(n)) / max(1, n) for _ in range(r_boot))
        mb = sum(boots) / r_boot
        seb = math.sqrt(sum((x - mb) ** 2 for x in boots) / r_boot)
        return {
            "test_id": test_id,
            "description": description,
            "cluster_unit": cluster_unit,
            "n_clusters": n,
            "tail": "two_sided" if two_sided else "one_sided_directional",
            "observed_effect": round(obs, 6),
            "cluster_boot_se": round(seb, 6),
            "z_cluster": round(obs / max(1e-12, seb), 3),
            "ci95_low": round(boots[int(0.025 * r_boot)], 6),
            "ci95_high": round(boots[int(0.975 * r_boot)], 6),
            "k_exceedances": k,
            "b_permutations": b_perm,
            "p_hat_plus_one": round((k + 1) / float(b_perm + 1), 8),
            "naive_unclustered_reference": naive_reference,
        }

    # Prepare folio 3-gram profiles
    active_folios = []
    for fol in zl_folios:
        all_w = [w for loc in fol["loci"] for (w, _) in loc["tokens"]]
        if all_w:
            fol["all_w_raw"] = all_w
            fol["all_w_norm"] = [collapse_eva_graphemes(w) for w in all_w]
            fol["p3"] = char_3gram_profile(all_w)
            active_folios.append(fol)

    # (a1) & (a2) Pure single-scribe quires A,B,C,M,T bifolium seam JSD tests
    pure_q = {"A", "B", "C", "M", "T"}
    bmap: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for fol in active_folios:
        if fol["Q"] in pure_q and fol["B"] != "?" and len(fol["all_w_raw"]) >= 35:
            bmap[(fol["Q"], fol["B"])].append(fol)
    std_4p = {}
    for (q, b), fs in sorted(bmap.items()):
        fs.sort(key=lambda x: x["P"])
        if len(fs) == 4 and fs[0]["F"] == fs[1]["F"] and fs[2]["F"] == fs[3]["F"] and fs[0]["F"] != fs[2]["F"]:
            std_4p[(q, b)] = fs

    diffs_bound_minus_inner = []
    diffs_outer_minus_inner = []
    for (q, b), (fr, fv, br, bv) in sorted(std_4p.items()):
        d_in = js_divergence(fv["p3"], br["p3"])
        d_out = js_divergence(bv["p3"], fr["p3"])
        diffs_outer_minus_inner.append(d_out - d_in)
        nb = str(int(b) + 1) if b.isdigit() else ""
        if (q, nb) in std_4p:
            nfr, _nfv, _nbr, nbv = std_4p[(q, nb)]
            d_bnd = 0.5 * (js_divergence(fv["p3"], nfr["p3"]) + js_divergence(nbv["p3"], br["p3"]))
            diffs_bound_minus_inner.append(d_bnd - d_in)

    h01 = sign_flip_and_boot(
        "H01_pure_scribe_bound_minus_inner_spread_jsd",
        "Pure-scribe (A,B,C,M,T) bound cross-sheet minus singulion inner-spread (fv<->br) 3-gram JSD",
        "nested_bifolium_pair_within_single_scribe_quire",
        diffs_bound_minus_inner,
        seed=40801,
        two_sided=True,
        naive_reference="Phase-1 one-sided 10k sign-flip p_hat = 9.999e-5 (k=0/10000)",
    )
    h02 = sign_flip_and_boot(
        "H02_pure_scribe_outer_minus_inner_spread_jsd",
        "Pure-scribe (A,B,C,M,T) outer-face (bv<->fr) minus singulion inner-spread (fv<->br) 3-gram JSD",
        "bifolium_within_single_scribe_quire",
        diffs_outer_minus_inner,
        seed=40802,
        two_sided=True,
        naive_reference="Phase-1 one-sided 10k sign-flip p_hat = 0.020998",
    )

    # (b) Whole-folio word-order flip permutation & folio-block bootstrap of pooled cross-space MI(LTR) - MI(RTL)
    fol_pairs = []
    for fol in zl_folios:
        lf, rf = [], []
        for loc in fol["loci"]:
            if len(loc["code"]) >= 2 and loc["code"][1] == "P":
                ws = [collapse_eva_graphemes(w) for (w, _) in loc["tokens"]]
                for i in range(len(ws) - 1):
                    if ws[i] and ws[i + 1]:
                        lf.append((ws[i][-1], ws[i + 1][0]))
                        rf.append((ws[i + 1][-1], ws[i][0]))
        if lf:
            fol_pairs.append((fol["folio"], fol["H"], lf, rf))

    chars = sorted({c for x in fol_pairs for p in (x[2] + x[3]) for c in p})
    c2i = {c: i for i, c in enumerate(chars)}
    k_alph = len(chars)
    k_alph2 = k_alph * k_alph
    max_pairs_n = sum(len(x[2]) for x in fol_pairs) + 5
    clog2 = [0.0] + [i * math.log2(i) for i in range(1, max_pairs_n + 1)]

    def pack_sparse(prs: list[tuple[str, str]]) -> tuple[int, list[int], list[int], list[tuple[int, int]]]:
        cnt = [0] * k_alph2
        cx = [0] * k_alph
        cy = [0] * k_alph
        for a, b in prs:
            ia, ib = c2i[a], c2i[b]
            cnt[ia * k_alph + ib] += 1
            cx[ia] += 1
            cy[ib] += 1
        sp = [(idx, v) for idx, v in enumerate(cnt) if v]
        return len(prs), cx, cy, sp

    def fast_mi(n_tot: int, cx: list[int], cy: list[int], cnt: list[int]) -> float:
        if n_tot <= 0:
            return 0.0
        s_xy = sum(clog2[c] for c in cnt if c)
        s_x = sum(clog2[c] for c in cx if c)
        s_y = sum(clog2[c] for c in cy if c)
        return math.log2(n_tot) + (s_xy - s_x - s_y) / float(n_tot)

    packed_mi = [(fid, h, pack_sparse(lf), pack_sparse(rf)) for (fid, h, lf, rf) in fol_pairs]

    def run_folio_mi_cluster_test(sub_items: list[Any], seed: int, n_p: int, n_b: int) -> dict[str, Any]:
        nf = len(sub_items)

        def eval_items(items_in: list[Any], flips: list[bool] | None) -> float:
            nl = nr = 0
            cxl, cyl, cntl = [0] * k_alph, [0] * k_alph, [0] * k_alph2
            cxr, cyr, cntr = [0] * k_alph, [0] * k_alph, [0] * k_alph2
            for idx, (_fid, _h, pl, pr) in enumerate(items_in):
                if flips is not None and flips[idx]:
                    pl, pr = pr, pl
                nl += pl[0]
                nr += pr[0]
                pl_x, pl_y, pl_s = pl[1], pl[2], pl[3]
                pr_x, pr_y, pr_s = pr[1], pr[2], pr[3]
                for i in range(k_alph):
                    cxl[i] += pl_x[i]
                    cyl[i] += pl_y[i]
                    cxr[i] += pr_x[i]
                    cyr[i] += pr_y[i]
                for c_idx, val in pl_s:
                    cntl[c_idx] += val
                for c_idx, val in pr_s:
                    cntr[c_idx] += val
            return fast_mi(nl, cxl, cyl, cntl) - fast_mi(nr, cxr, cyr, cntr)

        obs = eval_items(sub_items, None)
        prng = random.Random(seed)
        k_exc = 0
        for _ in range(n_p):
            flips = [prng.random() < 0.5 for _ in range(nf)]
            if abs(eval_items(sub_items, flips)) >= abs(obs) - 1e-15:
                k_exc += 1
        brng = random.Random(seed + 100000)
        boots = sorted(
            eval_items([sub_items[brng.randrange(nf)] for _ in range(nf)], None)
            for _ in range(n_b)
        )
        mb = sum(boots) / n_b
        seb = math.sqrt(sum((x - mb) ** 2 for x in boots) / n_b)
        return {
            "n_clusters": nf,
            "observed_effect": round(obs, 6),
            "cluster_boot_se": round(seb, 6),
            "z_cluster": round(obs / max(1e-12, seb), 3),
            "ci95_low": round(boots[int(0.025 * n_b)], 6),
            "ci95_high": round(boots[int(0.975 * n_b)], 6),
            "k_exceedances": k_exc,
            "b_permutations": n_p,
            "p_hat_plus_one": round((k_exc + 1) / float(n_p + 1), 8),
        }

    mi_all_res = run_folio_mi_cluster_test(packed_mi, seed=62000, n_p=b_perm, n_b=r_boot)
    h03 = {
        "test_id": "H03_intra_line_ltr_minus_rtl_edge_mi",
        "description": "Whole-folio word-order reversal test of pooled intra-line cross-space MI(LTR) - MI(RTL) (bits)",
        "cluster_unit": "folio_whole_line_word_order_block",
        "tail": "two_sided",
        **mi_all_res,
        "naive_unclustered_reference": "Debiased pooled LTR 0.2055 vs RTL 0.0091 bits (22.63x)",
    }
    mi_by_hand = {}
    for h_id in ("1", "2", "3", "4", "5"):
        sub_h = [x for x in packed_mi if x[1] == h_id]
        mi_by_hand[f"Hand_{h_id}"] = run_folio_mi_cluster_test(sub_h, seed=62000 + int(h_id), n_p=2000, n_b=1000)

    # (c) Dual-mode folios: paired within-folio prose (@P*) vs label (@L*) qo- prefix stripping
    dual_qo_diffs_all = []
    dual_qo_diffs_B = []
    for fol in zl_folios:
        pw, lw = [], []
        for loc in fol["loci"]:
            c = loc["code"]
            ws = [collapse_eva_graphemes(w) for (w, _) in loc["tokens"]]
            if len(c) >= 2 and c[1] == "P":
                pw.extend(ws)
            elif len(c) >= 2 and c[1] == "L":
                lw.extend([w for w in ws if len(w) >= 2])
        if len(pw) >= 10 and len(lw) >= 3:
            diff_qo = (sum(1 for w in pw if w.startswith("qo")) / len(pw)) - (sum(1 for w in lw if w.startswith("qo")) / len(lw))
            dual_qo_diffs_all.append(diff_qo)
            if fol["L"] == "B":
                dual_qo_diffs_B.append(diff_qo)

    h04 = sign_flip_and_boot(
        "H04_within_folio_prose_minus_label_qo_all_dual_folios",
        "Paired within-folio @P* prose minus @L* label qo- prefix proportion across all dual-mode folios",
        "dual_mode_folio",
        dual_qo_diffs_all,
        seed=61004,
        two_sided=True,
        naive_reference="Pooled all-paragraphs 15.12% vs all-labels 0.85% (17.7x)",
    )
    h05 = sign_flip_and_boot(
        "H05_within_folio_prose_minus_label_qo_currier_B",
        "Paired within-folio @P* prose minus @L* label qo- prefix proportion across Currier-B dual-mode folios",
        "currier_B_dual_mode_folio",
        dual_qo_diffs_B,
        seed=61005,
        two_sided=True,
        naive_reference="Pooled same-folio Currier-B 24.60% vs 2.35% (10.5x)",
    )

    # (d) [particle + bare o-stem] vs [particle + qo-stem] complementary blocking (within-folio stratified perm + folio bootstrap)
    eva_particles = {"ol", "or", "ar", "al", "s", "r", "daN", "aN"}

    def cluster_blocking_test(test_id: str, desc: str, fols_subset: list[dict[str, Any]], seed: int, naive_ref: str) -> dict[str, Any]:
        f_rows = []
        for fol in fols_subset:
            bp = bt = qp = qt = 0
            for loc in fol["loci"]:
                if len(loc["code"]) >= 2 and loc["code"][1] == "P":
                    ws = [collapse_eva_graphemes(w) for (w, _) in loc["tokens"]]
                    for idx in range(1, len(ws)):
                        w = ws[idx]
                        is_p = 1 if ws[idx - 1] in eva_particles else 0
                        if w.startswith("o") and len(w) >= 3 and w not in eva_particles:
                            bt += 1
                            bp += is_p
                        elif w.startswith("qo") and len(w) >= 4:
                            qt += 1
                            qp += is_p
            if bt + qt > 0:
                f_rows.append((bp, bt, qp, qt))

        b_tot = sum(r[1] for r in f_rows)
        q_tot = sum(r[3] for r in f_rows)
        b_prep = sum(r[0] for r in f_rows)
        q_prep = sum(r[2] for r in f_rows)
        obs_diff = (b_prep / b_tot) - (q_prep / q_tot)

        brng = random.Random(seed + 100000)
        nf = len(f_rows)
        boots = []
        for _ in range(r_boot):
            sbp = sbt = sqp = sqt = 0
            for _ in range(nf):
                r = f_rows[brng.randrange(nf)]
                sbp += r[0]
                sbt += r[1]
                sqp += r[2]
                sqt += r[3]
            boots.append((sbp / max(1, sbt)) - (sqp / max(1, sqt)))
        boots.sort()
        mb = sum(boots) / r_boot
        seb = math.sqrt(sum((x - mb) ** 2 for x in boots) / r_boot)

        prng = random.Random(seed)
        active_perm = [(r[1] + r[3], r[0] + r[2], r[1]) for r in f_rows if (r[0] + r[2]) > 0 and r[1] > 0 and r[3] > 0]
        fixed_bp = sum(r[0] for r in f_rows if not ((r[0] + r[2]) > 0 and r[1] > 0 and r[3] > 0))
        tot_p = b_prep + q_prep
        k_exc = 0
        for _ in range(b_perm):
            sim_bp = fixed_bp
            for nf_t, pf_t, btf in active_perm:
                for idx_drawn in prng.sample(range(nf_t), pf_t):
                    if idx_drawn < btf:
                        sim_bp += 1
            sim_qp = tot_p - sim_bp
            sim_diff = (sim_bp / b_tot) - (sim_qp / q_tot)
            if abs(sim_diff) >= abs(obs_diff) - 1e-15:
                k_exc += 1

        return {
            "test_id": test_id,
            "description": desc,
            "cluster_unit": "folio_stratified_permutation_and_folio_block_bootstrap",
            "n_clusters": nf,
            "tail": "two_sided",
            "observed_effect": round(obs_diff, 6),
            "cluster_boot_se": round(seb, 6),
            "z_cluster": round(obs_diff / max(1e-12, seb), 3),
            "ci95_low": round(boots[int(0.025 * r_boot)], 6),
            "ci95_high": round(boots[int(0.975 * r_boot)], 6),
            "k_exceedances": k_exc,
            "b_permutations": b_perm,
            "p_hat_plus_one": round((k_exc + 1) / float(b_perm + 1), 8),
            "naive_unclustered_reference": naive_ref,
        }

    h06 = cluster_blocking_test(
        "H06_particle_vs_qo_blocking_full_codex",
        "Free-particle rate preceding bare o-stems minus preceding qo-stems (full codex, folio-clustered)",
        zl_folios,
        seed=61006,
        naive_ref="Pooled i.i.d. two-proportion Z = +14.28 sigma (+12.53 sigma on label-attested entity subset)",
    )
    h07 = cluster_blocking_test(
        "H07_particle_vs_qo_blocking_quire_M",
        "Free-particle rate preceding bare o-stems minus preceding qo-stems inside Quire M (20 folios)",
        [f for f in zl_folios if f["Q"] == "M"],
        seed=61007,
        naive_ref="Pooled i.i.d. two-proportion Z = +8.832 sigma on label-attested entity subset",
    )

    # (e) Pre-drawing obstacle (<->) vs same-folio ordinary midline '-m' rate (111 obstacle-bearing folios)
    obs_fol_rows: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0, 0, 0])
    with (DATA / "ZL3b-n.txt").open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            m_loc = re.match(r"^<(f[^.,>]+)\.[^,>]+,([^>]+)>\s+(.*)$", line)
            if not m_loc:
                continue
            fid, code, body = m_loc.group(1), m_loc.group(2), m_loc.group(3)
            if len(code) < 2 or code[1] != "P":
                continue
            b = re.sub(r"<%[^>]*>|<\$(?:[^>])*>", "", body)
            b = re.sub(r"<!.*?>", "", b).replace("<->", "._OBS_.")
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
                if tok == "_OBS_" or i == len(cparts) - 1:
                    continue
                is_pre = (i + 1 < len(cparts) and cparts[i + 1] == "_OBS_")
                is_m = 1 if tok.endswith("m") else 0
                if is_pre:
                    obs_fol_rows[fid][0] += is_m
                    obs_fol_rows[fid][1] += 1
                else:
                    obs_fol_rows[fid][2] += is_m
                    obs_fol_rows[fid][3] += 1

    pre_fids = sorted(fid for fid, r in obs_fol_rows.items() if r[1] > 0 and r[3] > 0)
    o_m = sum(obs_fol_rows[f][0] for f in pre_fids)
    o_n = sum(obs_fol_rows[f][1] for f in pre_fids)
    m_m = sum(obs_fol_rows[f][2] for f in pre_fids)
    m_n = sum(obs_fol_rows[f][3] for f in pre_fids)
    obs_e_diff = (o_m / o_n) - (m_m / m_n)
    prng_e = random.Random(61008)
    active_e = [
        (obs_fol_rows[f][1] + obs_fol_rows[f][3], obs_fol_rows[f][0] + obs_fol_rows[f][2], obs_fol_rows[f][1])
        for f in pre_fids
        if (obs_fol_rows[f][0] + obs_fol_rows[f][2]) > 0
    ]
    tot_pre_m = o_m + m_m
    ke = 0
    for _ in range(b_perm):
        sim_om = 0
        for nf_t, mf_tot, on_f in active_e:
            for idx_drawn in prng_e.sample(range(nf_t), mf_tot):
                if idx_drawn < on_f:
                    sim_om += 1
        sim_mm = tot_pre_m - sim_om
        if abs((sim_om / o_n) - (sim_mm / m_n)) >= abs(obs_e_diff) - 1e-15:
            ke += 1
    brng_e = random.Random(71008)
    boots_e = []
    for _ in range(r_boot):
        som = son = smm = smn = 0
        for _ in range(len(pre_fids)):
            r = obs_fol_rows[pre_fids[brng_e.randrange(len(pre_fids))]]
            som += r[0]
            son += r[1]
            smm += r[2]
            smn += r[3]
        boots_e.append((som / max(1, son)) - (smm / max(1, smn)))
    boots_e.sort()
    mbe = sum(boots_e) / r_boot
    sebe = math.sqrt(sum((x - mbe) ** 2 for x in boots_e) / r_boot)

    h08 = {
        "test_id": "H08_pre_drawing_obstacle_minus_midline_m_rate",
        "description": "Pre-drawing obstacle (<->) minus same-folio midline '-m' rate across 111 obstacle-bearing folios",
        "cluster_unit": "obstacle_bearing_folio_stratified_permutation_and_block_bootstrap",
        "n_clusters": len(pre_fids),
        "tail": "two_sided",
        "observed_effect": round(obs_e_diff, 6),
        "cluster_boot_se": round(sebe, 6),
        "z_cluster": round(obs_e_diff / max(1e-12, sebe), 3),
        "ci95_low": round(boots_e[int(0.025 * r_boot)], 6),
        "ci95_high": round(boots_e[int(0.975 * r_boot)], 6),
        "k_exceedances": ke,
        "b_permutations": b_perm,
        "p_hat_plus_one": round((ke + 1) / float(b_perm + 1), 8),
        "naive_unclustered_reference": "Pooled codex exact binomial p = 9.9e-5 (2.4161% vs all-codex 0.8488%; same-folio midline is 1.0882%, 2.220x)",
    }

    # (f) Top-line pedestal gallows enrichment (paired folio-level top-line minus interior-line proportion)
    ped_fol_diffs = []
    for fol in zl_folios:
        tg = tt = ig = it = 0
        for loc in fol["loci"]:
            c = loc["code"]
            if len(c) >= 2 and c[1] == "P":
                is_top = loc["pstart"] or c.startswith(("@P", "*P"))
                for (w, _) in loc["tokens"]:
                    gw = collapse_eva_graphemes(w)
                    hp = 1 if any(ch in gw for ch in ("p", "f", "P", "F")) else 0
                    if is_top:
                        tt += 1
                        tg += hp
                    else:
                        it += 1
                        ig += hp
        if tt >= 3 and it >= 10:
            ped_fol_diffs.append((tg / tt) - (ig / it))

    h09 = sign_flip_and_boot(
        "H09_top_line_pedestal_gallows_enrichment",
        "Paired within-folio paragraph top-line minus interior-line p/f/cph/cfh pedestal rate",
        "paragraph_bearing_folio",
        ped_fol_diffs,
        seed=61009,
        two_sided=True,
        naive_reference="Pooled 22.23% vs 1.34% (16.60x)",
    )

    # (g) Rare-label spatial routing (1..25 codex prose hits): whole-prose-folio permutation preserving within-folio bursts & label bundles
    label_records = []
    folio_prose_counts: dict[str, collections.Counter] = {}
    folio_prose_totals: dict[str, int] = {}
    global_prose_counts: collections.Counter = collections.Counter()

    for fol in zl_folios:
        fid = fol["folio"]
        pw = []
        for loc in fol["loci"]:
            code = loc["code"]
            tn = [collapse_eva_graphemes(w) for (w, _) in loc["tokens"]]
            if len(code) >= 2 and code[1] == "P":
                pw.extend(tn)
            elif len(code) >= 2 and code[1] == "L":
                if not (len(tn) == 1 and len(tn[0]) == 1):
                    for w in tn:
                        if len(w) >= 2 and "X" not in w:
                            label_records.append((fid, fol["Q"], fol["B"], fol["I"], code[1:3], w))
        folio_prose_counts[fid] = collections.Counter(pw)
        folio_prose_totals[fid] = len(pw)
        global_prose_counts.update(pw)

    tot_prose = sum(folio_prose_totals.values())
    sub_folios = [f for f in active_folios if len(f["all_w_norm"]) >= 45]
    top5_nn: dict[str, set[str]] = {}
    for fi in sub_folios:
        ds = sorted((js_divergence(fi["p3"], fj["p3"]), fj["folio"]) for fj in sub_folios if fj["folio"] != fi["folio"])
        top5_nn[fi["folio"]] = {fid for (_, fid) in ds[:5]}

    prose_fids = [f["folio"] for f in zl_folios if folio_prose_totals[f["folio"]] > 0]
    f_idx_map = {fid: idx for idx, fid in enumerate(prose_fids)}
    n_pf = len(prose_fids)
    sh_vec = [folio_prose_totals[fid] / tot_prose for fid in prose_fids]

    rare_events = []
    for (fid, q, b, sec_i, sub, w) in label_records:
        forms = (w, "q" + w) if w.startswith("o") else (w,)
        th = sum(global_prose_counts[fm] for fm in forms)
        if 1 <= th <= 25:
            rare_events.append((fid, q, b, sec_i, sub, forms, th))

    src_fids = sorted({e[0] for e in rare_events})
    src_weight = {}
    src_hit_vec = {}
    pharma_src_set = set()
    for s in src_fids:
        evs = [e for e in rare_events if e[0] == s]
        src_weight[s] = sum(e[6] for e in evs)
        hv = [0] * n_pf
        for j, pfid in enumerate(prose_fids):
            pc = folio_prose_counts[pfid]
            hv[j] = sum(pc[fm] for e in evs for fm in e[5])
        src_hit_vec[s] = hv
        if any(e[3] == "P" or e[4] == "Lf" for e in evs):
            pharma_src_set.add(s)

    slot_same_page = {s: ([f_idx_map[s]] if s in f_idx_map else []) for s in src_fids}
    slot_same_sing = {}
    for s in src_fids:
        q_s = next(f["Q"] for f in zl_folios if f["folio"] == s)
        b_s = next(f["B"] for f in zl_folios if f["folio"] == s)
        slot_same_sing[s] = [
            f_idx_map[f["folio"]]
            for f in zl_folios
            if f["Q"] == q_s and f["B"] == b_s and q_s != "?" and b_s != "?" and f["folio"] != s and f["folio"] in f_idx_map
        ]
    slot_top5 = {s: [f_idx_map[nf] for nf in top5_nn.get(s, set()) if nf in f_idx_map] for s in src_fids}
    quire_t_slots = [f_idx_map[f["folio"]] for f in zl_folios if f["Q"] == "T" and f["folio"] in f_idx_map]

    def eval_routing_zones(perm_indices: list[int]) -> tuple[float, float, float, float]:
        d_sp = d_ss = d_nn = d_qt = 0.0
        qt_sh = sum(sh_vec[perm_indices[k]] for k in quire_t_slots)
        for s in src_fids:
            w_s = src_weight[s]
            hv = src_hit_vec[s]
            for k in slot_same_page[s]:
                p = perm_indices[k]
                d_sp += hv[p] - w_s * sh_vec[p]
            for k in slot_same_sing[s]:
                p = perm_indices[k]
                d_ss += hv[p] - w_s * sh_vec[p]
            for k in slot_top5[s]:
                p = perm_indices[k]
                d_nn += hv[p] - w_s * sh_vec[p]
            if s in pharma_src_set:
                obs_qt_s = sum(hv[perm_indices[k]] for k in quire_t_slots)
                d_qt += obs_qt_s - w_s * qt_sh
        return d_sp, d_ss, d_nn, d_qt

    id_perm = list(range(n_pf))
    obs_sp, obs_ss, obs_nn, obs_qt = eval_routing_zones(id_perm)
    prng_g = random.Random(61010)
    perm_vec = id_perm[:]
    k_sp = k_ss = k_nn = k_qt = 0
    null_sp, null_ss, null_nn, null_qt = [], [], [], []
    for _ in range(b_perm):
        prng_g.shuffle(perm_vec)
        dsp, dss, dnn, dqt = eval_routing_zones(perm_vec)
        null_sp.append(dsp)
        null_ss.append(dss)
        null_nn.append(dnn)
        null_qt.append(dqt)
        if abs(dsp) >= abs(obs_sp) - 1e-12:
            k_sp += 1
        if abs(dss) >= abs(obs_ss) - 1e-12:
            k_ss += 1
        if abs(dnn) >= abs(obs_nn) - 1e-12:
            k_nn += 1
        if abs(dqt) >= abs(obs_qt) - 1e-12:
            k_qt += 1

    def format_folio_perm_test(tid: str, desc: str, obs_d: float, nulls: list[float], k_exc: int, naive_ref: str) -> dict[str, Any]:
        mn = sum(nulls) / len(nulls)
        sd = math.sqrt(sum((x - mn) ** 2 for x in nulls) / len(nulls))
        sn = sorted(nulls)
        return {
            "test_id": tid,
            "description": desc,
            "cluster_unit": "whole_prose_folio_permutation",
            "n_clusters": n_pf,
            "tail": "two_sided",
            "observed_effect": round(obs_d, 4),
            "cluster_boot_se": round(sd, 4),
            "z_cluster": round((obs_d - mn) / max(1e-12, sd), 3),
            "ci95_low": round(obs_d - sn[int(0.975 * len(sn))], 4),
            "ci95_high": round(obs_d - sn[int(0.025 * len(sn))], 4),
            "k_exceedances": k_exc,
            "b_permutations": b_perm,
            "p_hat_plus_one": round((k_exc + 1) / float(b_perm + 1), 8),
            "naive_unclustered_reference": naive_ref,
        }

    h10 = format_folio_perm_test(
        "H10_rare_label_routing_order_free_top5_nn",
        "Rare-label (1..25 hits) excess prose citations (Obs - Exp) in order-free top-5 nearest-neighbor folios",
        obs_nn, null_nn, k_nn,
        "Naive Poisson Z = +4.922 sigma (115 vs 72.956)",
    )
    h11 = format_folio_perm_test(
        "H11_rare_label_routing_same_singulion",
        "Rare-label (1..25 hits) excess prose citations (Obs - Exp) on other 3 faces of same physical singulion",
        obs_ss, null_ss, k_ss,
        "Naive Poisson Z = +4.178 sigma (71 vs 43.459)",
    )
    h12 = format_folio_perm_test(
        "H12_rare_label_routing_same_page",
        "Rare-label (1..25 hits) excess prose citations (Obs - Exp) on same folio face",
        obs_sp, null_sp, k_sp,
        "Naive Poisson Z = +3.769 sigma (17 vs 7.016)",
    )
    h13 = format_folio_perm_test(
        "H13_rare_pharma_label_into_quire_T_depletion",
        "Rare Pharma (@Lf / I=P) label prose citation deficit (Obs - Exp) into Quire T starred recipes",
        obs_qt, null_qt, k_qt,
        "Naive Poisson Z = -2.698 sigma (97 vs 127.454)",
    )

    # (h) Quire M local nymph same-page citation null test (20 Quire M folios whole-folio permutation)
    qm_folios = [f for f in zl_folios if f["Q"] == "M"]
    qm_fids = [f["folio"] for f in qm_folios]
    n_qm = len(qm_fids)
    qm_tot = sum(folio_prose_totals[fid] for fid in qm_fids)
    qm_sh = [folio_prose_totals[fid] / max(1, qm_tot) for fid in qm_fids]
    qm_global = collections.Counter()
    for fid in qm_fids:
        qm_global.update(folio_prose_counts[fid])
    qm_events = []
    for (fid, q, _b, _si, _sub, w) in label_records:
        if q == "M":
            forms = (w, "q" + w) if w.startswith("o") else (w,)
            th = sum(qm_global[fm] for fm in forms)
            if 1 <= th <= 15:
                qm_events.append((qm_fids.index(fid), forms, th))
    qm_hv = [[sum(folio_prose_counts[qm_fids[j]][fm] for fm in forms) for j in range(n_qm)] for (_, forms, _) in qm_events]

    def eval_qm_sp(p_qm: list[int]) -> float:
        tot_d = 0.0
        for ev_i, (src_i, _forms, th) in enumerate(qm_events):
            p_slot = p_qm[src_i]
            tot_d += qm_hv[ev_i][p_slot] - th * qm_sh[p_slot]
        return tot_d

    id_qm = list(range(n_qm))
    obs_qm_sp = eval_qm_sp(id_qm)
    prng_h = random.Random(61011)
    p_qm = id_qm[:]
    k_qm = 0
    null_qm = []
    for _ in range(b_perm):
        prng_h.shuffle(p_qm)
        dq = eval_qm_sp(p_qm)
        null_qm.append(dq)
        if abs(dq) >= abs(obs_qm_sp) - 1e-12:
            k_qm += 1
    mn_q = sum(null_qm) / len(null_qm)
    sd_q = math.sqrt(sum((x - mn_q) ** 2 for x in null_qm) / len(null_qm))
    sn_q = sorted(null_qm)
    h14 = {
        "test_id": "H14_quire_M_rare_nymph_same_page_null",
        "description": "Quire M rare nymph label (1..15 hits) same-page excess citations (null referential check)",
        "cluster_unit": "quire_M_whole_folio_permutation",
        "n_clusters": n_qm,
        "tail": "two_sided",
        "observed_effect": round(obs_qm_sp, 4),
        "cluster_boot_se": round(sd_q, 4),
        "z_cluster": round((obs_qm_sp - mn_q) / max(1e-12, sd_q), 3),
        "ci95_low": round(obs_qm_sp - sn_q[int(0.975 * len(sn_q))], 4),
        "ci95_high": round(obs_qm_sp - sn_q[int(0.025 * len(sn_q))], 4),
        "k_exceedances": k_qm,
        "b_permutations": b_perm,
        "p_hat_plus_one": round((k_qm + 1) / float(b_perm + 1), 8),
        "naive_unclustered_reference": "Phase-4 Poisson Z = +0.029 sigma (7 vs 6.923, null)",
    }

    # (i) f49v 26-line margin-symbol line-homogeneity permutation test (B = 10,000)
    raw_zl_lines = (DATA / "ZL3b-n.txt").read_text(encoding="utf-8", errors="replace").splitlines()
    f49v_loci: dict[int, tuple[str, str]] = {}
    cur_f = ""
    for line in raw_zl_lines:
        mf = re.match(r"^<(f[^>]+)>\s*<!\s*\$Q=", line)
        if mf:
            cur_f = mf.group(1)
        if cur_f == "f49v":
            m = re.match(r"^<f49v\.(\d+),([^>]+)>\s+(.*)$", line)
            if m:
                f49v_loci[int(m.group(1))] = (m.group(2), re.sub(r"<!.*?>|<[^>]*>", "", m.group(3)).strip())
    f49v_rows = []
    for k in range(1, 53, 2):
        if k in f49v_loci and (k + 1) in f49v_loci:
            m_char = f49v_loci[k][1].strip(". ")
            p_words = [collapse_eva_graphemes(re.sub(r"[^a-zA-Z]", "", w)) for w in re.split(r"[.,\s]+", f49v_loci[k + 1][1]) if re.sub(r"[^a-zA-Z]", "", w)]
            if p_words:
                f49v_rows.append((m_char, char_3gram_profile(p_words)))
    n49 = len(f49v_rows)
    d49 = [[0.0] * n49 for _ in range(n49)]
    for i in range(n49):
        for j in range(i + 1, n49):
            v = js_divergence(f49v_rows[i][1], f49v_rows[j][1])
            d49[i][j] = d49[j][i] = v
    keys49 = [r[0] for r in f49v_rows]

    def eval_49(kv: list[str]) -> float:
        sk = dk = 0.0
        ns = nd = 0
        for i in range(n49):
            for j in range(i + 1, n49):
                if kv[i] == kv[j]:
                    sk += d49[i][j]
                    ns += 1
                else:
                    dk += d49[i][j]
                    nd += 1
        return (dk / max(1, nd)) - (sk / max(1, ns))

    obs_49 = eval_49(keys49)
    prng_i = random.Random(61012)
    kv_shuf = keys49[:]
    k_49 = 0
    null_49 = []
    for _ in range(b_perm):
        prng_i.shuffle(kv_shuf)
        v49 = eval_49(kv_shuf)
        null_49.append(v49)
        if abs(v49) >= abs(obs_49) - 1e-15:
            k_49 += 1
    mn_49 = sum(null_49) / len(null_49)
    sd_49 = math.sqrt(sum((x - mn_49) ** 2 for x in null_49) / len(null_49))
    sn_49 = sorted(null_49)
    h15 = {
        "test_id": "H15_f49v_margin_symbol_line_homogeneity_null",
        "description": "f49v 26-row paired margin-symbol polyalphabetic line-homogeneity delta-JSD (diff_key minus same_key)",
        "cluster_unit": "f49v_text_line_permutation",
        "n_clusters": n49,
        "tail": "two_sided",
        "observed_effect": round(obs_49, 6),
        "cluster_boot_se": round(sd_49, 6),
        "z_cluster": round((obs_49 - mn_49) / max(1e-12, sd_49), 3),
        "ci95_low": round(obs_49 - sn_49[int(0.975 * len(sn_49))], 6),
        "ci95_high": round(obs_49 - sn_49[int(0.025 * len(sn_49))], 6),
        "k_exceedances": k_49,
        "b_permutations": b_perm,
        "p_hat_plus_one": round((k_49 + 1) / float(b_perm + 1), 8),
        "naive_unclustered_reference": "Phase-4 one-sided 5,000-perm p = 0.30174 (null)",
    }

    # (j) Phase-7 uncalibrated sRGB pseudo-Lab opposite-face minus same-face |delta b*| (n = 10 bifolia)
    p7_parch = compute_bifolium_parchment_and_geometry()["primary_unfiltered_combined_spine_and_bottom"]
    h16 = {
        "test_id": "H16_phase7_uncalibrated_srgb_pseudo_lab_bifolia_null",
        "description": "Phase-7 unfiltered uncalibrated sRGB pseudo-b* opposite-face minus same-face |delta b*| across 10 D/E/G bifolia",
        "cluster_unit": "bifolium_4_scan_group",
        "n_clusters": p7_parch["n_bifolia"],
        "tail": "two_sided",
        "observed_effect": p7_parch["uncalibrated_srgb_pseudo_lab_mean_opp_minus_same_abs_delta_b"],
        "cluster_boot_se": p7_parch["uncalibrated_srgb_pseudo_lab_boot_se"],
        "z_cluster": p7_parch["uncalibrated_srgb_pseudo_lab_z_bifolium_cluster"],
        "ci95_low": p7_parch["uncalibrated_srgb_pseudo_lab_ci95_opp_minus_same"][0],
        "ci95_high": p7_parch["uncalibrated_srgb_pseudo_lab_ci95_opp_minus_same"][1],
        "k_exceedances": p7_parch["sign_flip_perm_k_exceedances_two_sided"],
        "b_permutations": p7_parch["sign_flip_perm_b_trials"],
        "p_hat_plus_one": p7_parch["sign_flip_perm_p_hat_plus_one_two_sided"],
        "naive_unclustered_reference": "Rev-1 legacy chroma-filtered 1.6059 vs 1.3461 had no test (unadjusted two-sided p_hat = 0.25377, non-significant)",
    }

    raw_family = [h01, h02, h03, h04, h05, h06, h07, h08, h09, h10, h11, h12, h13, h14, h15, h16]
    adjusted_family = apply_holm_and_bh(raw_family)
    by_id = {row["test_id"]: row for row in adjusted_family}

    return {
        "statistical_methodology_notes": {
            "plus_one_monte_carlo_estimator": (
                "All Monte Carlo permutation p-values are reported strictly as the plus-one estimator "
                "p_hat = (k + 1) / (B + 1) (Phipson & Smyth 2010; Davison & Hinkley 1997) with B = 10,000 "
                "(e.g., k = 0 -> p_hat = 1/10001 = 9.999e-5), never as point p = 1/B or guaranteed deterministic upper bounds."
            ),
            "fwer_vs_fdr_distinction": (
                "Holm-Bonferroni (p_holm_fwer) controls the family-wise error rate (FWER: P(>=1 false rejection) <= alpha) "
                "under arbitrary dependence across all M = 16 test statistics, provided per-test null exchangeability holds; "
                "Benjamini-Hochberg (q_bh_fdr) controls the expected false discovery rate (FDR: E[V / max(1, R)] <= q) under "
                "independence or positive regression dependence (PRDS; Benjamini & Yekutieli 2001) across test statistics."
            ),
            "cluster_units": (
                "Across the M = 16 primary tests, 15 multi-folio tests (H01-H14, H16) use folio, dual-mode folio, "
                "bifolium, or nested bifolium-pair cluster/resampling units, while H15 (f49v margin column) permutes "
                "the 26 paired lines on that single folio."
            ),
            "inference_conditioning_caveats": (
                "All scientific inference remains conditioned on per-test null exchangeability, exploratory post-hoc "
                "hypothesis selection on a single historical manuscript, and upstream transliteration/IIIF source provenance."
            ),
        },
        "family_size_m": len(adjusted_family),
        "n_rejected_holm_fwer_0p05": sum(1 for r in adjusted_family if r["reject_holm_fwer_0p05"]),
        "n_rejected_bh_fdr_0p05": sum(1 for r in adjusted_family if r["reject_bh_fdr_0p05"]),
        "ltr_vs_rtl_edge_mi_stratified_by_scribe_hand": mi_by_hand,
        "tests_by_id": by_id,
        "ordered_test_table": adjusted_family,
    }


def main() -> None:
    rng = random.Random(20261231)
    zl_folios = parse_zl3b(DATA / "ZL3b-n.txt")
    vt_folios = parse_zl3b(DATA / "VT0e-n.txt")
    gc_folios, v101_audit = parse_v101_gc2a_with_audit(DATA / "GC2a-n.txt")

    eva_particles = {"ol", "or", "ar", "al", "s", "r", "daN", "aN"}
    eva_vowels = set("oaeEiI")

    v101_particles = {"oe", "oy", "ay", "ae", "s", "y", "8am", "am"}
    v101_vowels = set("oacCiIA")

    rep_zl = evaluate_transliteration_replication(
        "ZL3b-n (Zandbergen-Landini 2025 EVA)", zl_folios, True, "m", "N", "q", eva_particles, eva_vowels, rng
    )
    rep_vt = evaluate_transliteration_replication(
        "VT0e-n (Takeshi Takahashi Independent EVA)", vt_folios, True, "m", "N", "q", eva_particles, eva_vowels, rng
    )
    rep_gc = evaluate_transliteration_replication(
        "GC2a-n (Glen Claston 2025 Native Non-EVA v101)", gc_folios, False, "p", "m", "4", v101_particles, v101_vowels, rng
    )

    holdout_results = fit_and_eval_50_50_holdout(zl_folios)
    cluster_multiplicity_results = compute_cluster_robust_and_multiplicity_battery(zl_folios)

    out = {
        "pillar1_triple_transliteration_replication": {
            "v101_token_filtering_and_hand_mapping_audit": v101_audit,
            "ZL3b_EVA": rep_zl,
            "VT0e_Takahashi_EVA": rep_vt,
            "GC2a_Claston_Native_v101": rep_gc,
        },
        "pillar2_strict_50_50_quire_holdout_and_200seed_mc": holdout_results,
        "pillar3_cluster_robust_and_multiplicity_inference": cluster_multiplicity_results,
    }

    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote Phase-6 Referee Hardening & Cluster-Multiplicity metrics -> {OUT_JSON}")


if __name__ == "__main__":
    main()
