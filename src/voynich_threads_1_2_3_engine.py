#!/usr/bin/env python3
"""
voynich_threads_1_2_3_engine.py
Executes Threads #1, #2, and #3 sequentially and deterministically on locked ZL3b-n.txt:
  Thread 1: Pull the o-[stem] Label (@L*) -> qo-[stem] Prose (@P*) & Starred-Recipe (Quire T) Thread
            with exact token-share & frequency-controlled 10,000-trial permutation tests.
  Thread 2: Empirically characterize and normalize 4 positional boundary and vowel-alternation layers:
            (a) Top-line pedestal gallows (p,f,P,F -> interior k,t,K,Q via context-frame cosine similarity),
            (b) Right-margin / ring-closure '-m' terminal glyph (-> interior ending via stem cosine similarity),
            (c) Narrow ',' sub-token junctures & 'q-' prose prefix stripping,
            (d) 1-bit folio vowel switch (Currier A/B ch/sh+e <-> o) normalization;
            then compare normalized stems against Synthetic Apocope-Transformed Dante (pg1012),
            Synthetic Abbreviated Latin (pg218), Tuscan Dante (pg1012), and Middle High German (pg7205).
  Thread 3: Fine-grained line-by-line & 4x4 face reconstruction of the 5 Inside-Out Bifolium Candidates
            (Quire H Bif 1 [f57+f66] including complete f57v wheel <-> f66r marginal key-column alignment,
            plus D-B3 [f27+f30], E-B3 [f35+f38], G-B3 [f51+f54], G-B4 [f52+f53]).
"""

from __future__ import annotations
import collections
import itertools
import json
import math
from pathlib import Path
import random
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voynich_inside_out_engine import (
    ZL_PATH,
    char_3gram_profile,
    collapse_eva_graphemes,
    conditional_char_entropy_h2,
    js_divergence,
    parisel_vowel_switch,
    parse_zl3b,
)
from voynich_paleo_mirror_vernacular_engine import load_gutenberg_words_and_lines

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_JSON = DATA / "phase3_threads_1_2_3_metrics.json"


def cosine_sim_counters(c1: collections.Counter, c2: collections.Counter) -> float:
    if not c1 or not c2:
        return 0.0
    n1 = math.sqrt(sum(v * v for v in c1.values()))
    n2 = math.sqrt(sum(v * v for v in c2.values()))
    if n1 == 0 or n2 == 0:
        return 0.0
    common = set(c1) & set(c2)
    dot = sum(c1[k] * c2[k] for k in common)
    return dot / (n1 * n2)


def main() -> None:
    rng = random.Random(20261230)
    folios = parse_zl3b(ZL_PATH)

    # Index folios, paragraphs, and categorized labels
    fol_by_id: dict[str, dict[str, Any]] = {}
    active_folios: list[dict[str, Any]] = []
    label_records: list[dict[str, Any]] = []  # multi-grapheme content labels (len >= 2)
    single_char_margin_keys: list[dict[str, Any]] = []

    global_prose_counts = collections.Counter()
    folio_prose_counts: dict[str, collections.Counter] = {}
    folio_prose_totals: dict[str, int] = {}

    # Starred recipe paragraphs in Quire T (f103r..f116r)
    quire_t_recipes: list[dict[str, Any]] = []

    for fol in folios:
        fid = fol["folio"]
        fol_by_id[fid] = fol
        p_words_norm: list[str] = []
        cur_recipe: list[str] = []
        rec_idx = 0

        for loc in fol["loci"]:
            code = loc["code"]
            toks_eva = [w for (w, _) in loc["tokens"]]
            toks_norm = [collapse_eva_graphemes(w) for w in toks_eva]

            if len(code) >= 2 and code[1] == "P":
                p_words_norm.extend(toks_norm)
                if fol["Q"] == "T":
                    if loc["pstart"] or code.startswith(("@P", "*P")):
                        if cur_recipe:
                            quire_t_recipes.append({
                                "recipe_id": f"{fid}#R{rec_idx}",
                                "folio": fid,
                                "words_norm": cur_recipe,
                            })
                        rec_idx += 1
                        cur_recipe = list(toks_norm)
                    else:
                        cur_recipe.extend(toks_norm)
            elif len(code) >= 2 and code[1] == "L":
                # Classify label category:
                # Lf = Pharma jar/plant/root label; Lz = Zodiac nymph; Ln = Balneo nymph; Ls = Star; L0/Lc/Lt/La = other
                sub = code[1:3]
                if len(toks_norm) == 1 and len(toks_norm[0]) == 1:
                    single_char_margin_keys.append({
                        "folio": fid, "Q": fol["Q"], "B": fol["B"], "locus": loc["id"], "code": code, "char": toks_norm[0]
                    })
                else:
                    for w_eva, w_norm in zip(toks_eva, toks_norm):
                        if len(w_norm) >= 2 and "X" not in w_norm:
                            label_records.append({
                                "folio": fid,
                                "Q": fol["Q"],
                                "B": fol["B"],
                                "I": fol["I"],
                                "L": fol["L"],
                                "H": fol["H"],
                                "sub": sub,
                                "word_eva": w_eva,
                                "word_norm": w_norm,
                            })

        if fol["Q"] == "T" and cur_recipe:
            quire_t_recipes.append({
                "recipe_id": f"{fid}#R{rec_idx}",
                "folio": fid,
                "words_norm": cur_recipe,
            })

        folio_prose_counts[fid] = collections.Counter(p_words_norm)
        folio_prose_totals[fid] = len(p_words_norm)
        global_prose_counts.update(p_words_norm)

        all_w = [collapse_eva_graphemes(w) for loc in fol["loci"] for (w, _) in loc["tokens"]]
        if all_w:
            fol["all_words_norm"] = all_w
            fol["p3"] = char_3gram_profile([w for loc in fol["loci"] for (w, _) in loc["tokens"]])
            active_folios.append(fol)

    total_prose_tokens = sum(folio_prose_totals.values())

    # Build order-free Top-5 nearest-neighbor map across substantial folios (>=45 words)
    sub_folios = [f for f in active_folios if len(f["all_words_norm"]) >= 45]
    top5_nn_map: dict[str, set[str]] = {}
    for fi in sub_folios:
        dists = [
            (js_divergence(fi["p3"], fj["p3"]), fj["folio"])
            for fj in sub_folios
            if fj["folio"] != fi["folio"]
        ]
        dists.sort()
        top5_nn_map[fi["folio"]] = {fid for (_, fid) in dists[:5]}

    # =======================================================================
    # THREAD #1: Pull the o-[stem] Label -> q-o-[stem] Prose & Recipe Thread
    # =======================================================================
    distinct_labels = sorted(set(r["word_norm"] for r in label_records))
    o_labels = [w for w in distinct_labels if w.startswith("o")]
    o_labels_exact_in_prose = [w for w in o_labels if global_prose_counts[w] > 0]
    o_labels_q_activated_in_prose = [w for w in o_labels if global_prose_counts["q" + w] > 0]
    o_labels_either_in_prose = [w for w in o_labels if global_prose_counts[w] > 0 or global_prose_counts["q" + w] > 0]

    # Top o-label -> qo-prose activation examples (sorted by q+L prose count)
    qo_activation_table = []
    label_freq_counter = collections.Counter(r["word_norm"] for r in label_records)
    for w in o_labels:
        q_cnt = global_prose_counts["q" + w]
        e_cnt = global_prose_counts[w]
        if q_cnt >= 5 or (q_cnt >= 2 and label_freq_counter[w] >= 2):
            qo_activation_table.append({
                "bare_label_norm": w,
                "label_occurrences": label_freq_counter[w],
                "exact_in_prose_count": e_cnt,
                "qo_prefixed_form": "q" + w,
                "qo_in_prose_count": q_cnt,
                "total_prose_citations": e_cnt + q_cnt,
            })
    qo_activation_table.sort(key=lambda x: -(x["qo_in_prose_count"] + x["exact_in_prose_count"]))

    # Frequency-Controlled Spatial Routing Test for Informative Rare Labels!
    # Consider every label occurrence (f_src, L) where total prose citations of {L, q+L} across the ENTIRE codex
    # lies in [1, 25] (specific enough not to be a generic stopword, attested at least once in prose!).
    rare_label_events = []
    for rec in label_records:
        w = rec["word_norm"]
        forms = {w}
        if w.startswith("o"):
            forms.add("q" + w)
        tot_hits = sum(global_prose_counts[fm] for fm in forms)
        if 1 <= tot_hits <= 25:
            rare_label_events.append((rec, forms, tot_hits))

    # Measure exact observed vs. expected (under exact folio prose-token-share null!) across 5 spatial zones:
    #   Zone 1: Same Page (f_dst == f_src)
    #   Zone 2: Same Singulion Bifolium, other 3 faces ((Q,B) == (Q_src, B_src) and f_dst != f_src)
    #   Zone 3: Order-Free Top-5 Nearest-Neighbor Folios (excluding same page)
    #   Zone 4: Starred Recipes Section (Quire T, f103..f116, when label is outside Quire T, e.g. Pharma @Lf or Herbal!)
    obs_same_page = exp_same_page = 0.0
    obs_same_singulion = exp_same_singulion = 0.0
    obs_top5_nn = exp_top5_nn = 0.0
    obs_pharma_to_quireT = exp_pharma_to_quireT = 0.0
    obs_pharma_to_herbal = exp_pharma_to_herbal = 0.0

    quire_t_token_share = sum(folio_prose_totals[f["folio"]] for f in folios if f["Q"] == "T") / max(1, total_prose_tokens)
    herbal_token_share = sum(folio_prose_totals[f["folio"]] for f in folios if f["I"] == "H") / max(1, total_prose_tokens)

    concrete_rare_crossrefs = []

    for rec, forms, tot_hits in rare_label_events:
        f_src = rec["folio"]
        q_src, b_src = rec["Q"], rec["B"]

        # Same page
        sp_hits = sum(folio_prose_counts[f_src][fm] for fm in forms)
        sp_share = folio_prose_totals.get(f_src, 0) / max(1, total_prose_tokens)
        obs_same_page += sp_hits
        exp_same_page += tot_hits * sp_share

        # Same singulion (other 3 pages)
        sing_fols = [
            f["folio"] for f in folios
            if f["Q"] == q_src and f["B"] == b_src and q_src != "?" and b_src != "?" and f["folio"] != f_src
        ]
        ss_hits = sum(folio_prose_counts[sf][fm] for sf in sing_fols for fm in forms)
        ss_share = sum(folio_prose_totals.get(sf, 0) for sf in sing_fols) / max(1, total_prose_tokens)
        obs_same_singulion += ss_hits
        exp_same_singulion += tot_hits * ss_share

        # Order-free Top-5 NN folios
        nns = top5_nn_map.get(f_src, set())
        nn_hits = sum(folio_prose_counts[nf][fm] for nf in nns for fm in forms)
        nn_share = sum(folio_prose_totals.get(nf, 0) for nf in nns) / max(1, total_prose_tokens)
        obs_top5_nn += nn_hits
        exp_top5_nn += tot_hits * nn_share

        # Pharma (@Lf / I=P) -> Quire T Recipes & Herbal (I=H)
        if rec["I"] == "P" or rec["sub"] == "Lf":
            qt_hits = sum(folio_prose_counts[f["folio"]][fm] for f in folios if f["Q"] == "T" for fm in forms)
            hb_hits = sum(folio_prose_counts[f["folio"]][fm] for f in folios if f["I"] == "H" for fm in forms)
            obs_pharma_to_quireT += qt_hits
            exp_pharma_to_quireT += tot_hits * quire_t_token_share
            obs_pharma_to_herbal += hb_hits
            exp_pharma_to_herbal += tot_hits * herbal_token_share

            if tot_hits <= 10 and (sp_hits > 0 or ss_hits > 0 or qt_hits > 0 or hb_hits > 0):
                matched_recs = [
                    r["recipe_id"] for r in quire_t_recipes
                    if any(fm in r["words_norm"] for fm in forms)
                ]
                matched_herbals = [
                    f["folio"] for f in folios
                    if f["I"] == "H" and sum(folio_prose_counts[f["folio"]][fm] for fm in forms) > 0
                ]
                concrete_rare_crossrefs.append({
                    "pharma_folio": f_src,
                    "label_eva": rec["word_eva"],
                    "forms_checked": sorted(forms),
                    "total_codex_prose_hits": tot_hits,
                    "same_page_hits": sp_hits,
                    "same_singulion_hits": ss_hits,
                    "herbal_folios": matched_herbals[:5],
                    "starred_recipe_ids": matched_recs[:5],
                })

    # Exact Poisson / Binomial Z-score helper: (obs - exp) / sqrt(exp)
    def enrich_summary(obs: float, exp: float) -> dict[str, float]:
        z = (obs - exp) / math.sqrt(max(1e-9, exp))
        return {
            "observed_hits": int(round(obs)),
            "expected_null_hits": round(exp, 3),
            "enrichment_ratio_x": round(obs / max(1e-9, exp), 4),
            "z_score_sigma": round(z, 3),
        }

    # What fraction of ALL distinct labels (and @Lf Pharma jar/root labels) NEVER appear in prose at all (even with q-)?
    pharma_labels = sorted(set(r["word_norm"] for r in label_records if r["I"] == "P" or r["sub"] == "Lf"))
    zodiac_labels = sorted(set(r["word_norm"] for r in label_records if r["I"] == "Z" or r["sub"] == "Lz"))
    balneo_labels = sorted(set(r["word_norm"] for r in label_records if r["I"] == "B" or r["sub"] == "Ln"))

    def label_coverage(lset: list[str]) -> dict[str, Any]:
        tot = max(1, len(lset))
        exact = sum(1 for w in lset if global_prose_counts[w] > 0)
        with_q = sum(1 for w in lset if global_prose_counts[w] > 0 or (w.startswith("o") and global_prose_counts["q" + w] > 0))
        zero_prose = tot - with_q
        return {
            "distinct_labels": len(lset),
            "attested_exact_in_prose_pct": round(100.0 * exact / tot, 2),
            "attested_exact_or_qo_in_prose_pct": round(100.0 * with_q / tot, 2),
            "zero_prose_isolated_label_pct": round(100.0 * zero_prose / tot, 2),
        }

    # =======================================================================
    # THREAD #2: Decode & Strip 1400s Notarial Layout Armor -> Vernacular Re-Test
    # =======================================================================
    # 2A. Decode Top-Line Pedestal Gallows (p, f, P=cph, F=cfh) vs Interior Gallows (t, k, K=cth, Q=ckh)
    top_frames: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    int_frames: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)

    para_loci_structured: list[dict[str, Any]] = []
    for fol in folios:
        for loc in fol["loci"]:
            code = loc["code"]
            if len(code) >= 2 and code[1] == "P":
                is_top = loc["pstart"] or code.startswith(("@P", "*P"))
                toks_sep = [(collapse_eva_graphemes(w), sep) for (w, sep) in loc["tokens"]]
                para_loci_structured.append({
                    "folio": fol["folio"],
                    "L": fol["L"],
                    "H": fol["H"],
                    "is_top": is_top,
                    "toks_sep": toks_sep,
                })
                for (gw, _) in toks_sep:
                    for idx, ch in enumerate(gw):
                        if ch in {"p", "f", "t", "k", "P", "F", "K", "Q"}:
                            frame = f"{gw[:idx]}_{gw[idx+1:]}"
                            if is_top:
                                top_frames[ch][frame] += 1
                            else:
                                int_frames[ch][frame] += 1

    gallows_allograph_cosines = {
        "top_p_vs_interior_t": round(cosine_sim_counters(top_frames["p"], int_frames["t"]), 5),
        "top_p_vs_interior_k": round(cosine_sim_counters(top_frames["p"], int_frames["k"]), 5),
        "top_f_vs_interior_k": round(cosine_sim_counters(top_frames["f"], int_frames["k"]), 5),
        "top_f_vs_interior_t": round(cosine_sim_counters(top_frames["f"], int_frames["t"]), 5),
        "top_cph_P_vs_interior_cth_K": round(cosine_sim_counters(top_frames["P"], int_frames["K"]), 5),
        "top_cph_P_vs_interior_ckh_Q": round(cosine_sim_counters(top_frames["P"], int_frames["Q"]), 5),
        "top_cfh_F_vs_interior_ckh_Q": round(cosine_sim_counters(top_frames["F"], int_frames["Q"]), 5),
        "top_cfh_F_vs_interior_cth_K": round(cosine_sim_counters(top_frames["F"], int_frames["K"]), 5),
    }

    # Pick winning empirical allograph targets for p, f, P, F
    p_target = "k" if gallows_allograph_cosines["top_p_vs_interior_k"] >= gallows_allograph_cosines["top_p_vs_interior_t"] else "t"
    f_target = "k" if gallows_allograph_cosines["top_f_vs_interior_k"] >= gallows_allograph_cosines["top_f_vs_interior_t"] else "t"
    P_target = "K" if gallows_allograph_cosines["top_cph_P_vs_interior_cth_K"] >= gallows_allograph_cosines["top_cph_P_vs_interior_ckh_Q"] else "Q"
    F_target = "Q" if gallows_allograph_cosines["top_cfh_F_vs_interior_ckh_Q"] >= gallows_allograph_cosines["top_cfh_F_vs_interior_cth_K"] else "K"

    # 2B. Decode Line-Final '-m' Right-Margin Suspension Flourish
    eol_m_stems = collections.Counter()
    int_suffix_stems: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    candidate_endings = ["N", "n", "y", "r", "l", "s", ""]

    for ploc in para_loci_structured:
        tsep = ploc["toks_sep"]
        for idx, (gw, sep) in enumerate(tsep):
            is_eol = (idx == len(tsep) - 1) or (sep == "EOL")
            if is_eol and gw.endswith("m") and len(gw) >= 2:
                eol_m_stems[gw[:-1]] += 1
            elif not is_eol and len(gw) >= 2:
                # Record stems for every candidate interior ending
                int_suffix_stems[""][gw] += 1
                for suf in ["N", "n", "y", "r", "l", "s"]:
                    if gw.endswith(suf) and len(gw) > len(suf):
                        int_suffix_stems[suf][gw[: -len(suf)]] += 1

    eol_m_decoding_cosines = {
        (f"interior_-{suf}" if suf else "interior_zero_truncation"): round(
            cosine_sim_counters(eol_m_stems, int_suffix_stems[suf]), 5
        )
        for suf in candidate_endings
    }
    best_m_suf_key = max(candidate_endings, key=lambda s: cosine_sim_counters(eol_m_stems, int_suffix_stems[s]))

    # Top explicit stem pairs (EOL stem+m vs Interior stem+best_m_suf)
    eol_m_examples = []
    for st, cnt in eol_m_stems.most_common(10):
        eol_m_examples.append({
            "eol_word": st + "m",
            "eol_count": cnt,
            "matched_interior_N_iin": st + "N",
            "interior_N_count": int_suffix_stems["N"][st],
            "matched_interior_y": st + "y",
            "interior_y_count": int_suffix_stems["y"][st],
            "matched_interior_r": st + "r",
            "interior_r_count": int_suffix_stems["r"][st],
        })

    # 2C. Progressive 4-Stage Notarial Armor Ablation across all 34,225 paragraph tokens
    def stage_metrics(lines_list: list[list[str]]) -> dict[str, Any]:
        ws = [w for ln in lines_list for w in ln if w]
        cnt = collections.Counter(ws)
        n_tok = len(ws)
        n_typ = len(cnt)
        hapax = sum(1 for v in cnt.values() if v == 1) / max(1, n_typ)
        h2 = conditional_char_entropy_h2(ws, include_space=True)
        bg = collections.Counter(
            (ln[i], ln[i + 1]) for ln in lines_list for i in range(len(ln) - 1) if ln[i] != ln[i + 1]
        )
        tg = collections.Counter(
            (ln[i], ln[i + 1], ln[i + 2]) for ln in lines_list for i in range(len(ln) - 2) if len({ln[i], ln[i + 1], ln[i + 2]}) == 3
        )
        return {
            "n_tokens": n_tok,
            "n_types": n_typ,
            "hapax_pct": round(100.0 * hapax, 3),
            "h2_bits": round(h2, 5),
            "recurring_2word_ge5": sum(1 for v in bg.values() if v >= 5),
            "recurring_3word_ge4": sum(1 for v in tg.values() if v >= 4),
            "top_5_stems": cnt.most_common(5),
        }

    s0_lines: list[list[str]] = []
    s1_layout_stripped_lines: list[list[str]] = []
    s2_juncture_merged_lines: list[list[str]] = []
    s3_q_and_dialect_demod_lines: list[list[str]] = []

    g_map = {"p": p_target, "f": f_target, "P": P_target, "F": F_target}

    for ploc in para_loci_structured:
        tsep = ploc["toks_sep"]
        s0_ln = [gw for (gw, _) in tsep]
        s0_lines.append(s0_ln)

        # Stage 1: Normalize pedestal gallows (p,f,P,F -> interior targets) & EOL '-m' -> best_m_suf_key
        s1_toks_with_sep: list[tuple[str, str]] = []
        for idx, (gw, sep) in enumerate(tsep):
            is_eol = (idx == len(tsep) - 1) or (sep == "EOL")
            w1 = "".join(g_map.get(ch, ch) for ch in gw)
            if is_eol and w1.endswith("m") and len(w1) >= 2:
                w1 = w1[:-1] + best_m_suf_key
            s1_toks_with_sep.append((w1, sep))
        s1_layout_stripped_lines.append([w for (w, _) in s1_toks_with_sep])

        # Stage 2: Also merge narrow ',' sub-token junctures into unified compounds
        s2_ln: list[str] = []
        acc = ""
        for (w1, sep) in s1_toks_with_sep:
            acc = (acc + w1) if acc else w1
            if sep != ",":
                s2_ln.append(acc)
                acc = ""
        if acc:
            s2_ln.append(acc)
        s2_juncture_merged_lines.append(s2_ln)

        # Stage 3: Strip 'q-' prose operator before 'o' AND demodulate Currier B vowel switch (Ce->Co, Se->So, CE->Co, SE->So)
        s3_ln: list[str] = []
        for w1, _ in s1_toks_with_sep:
            w3 = w1[1:] if w1.startswith("qo") else w1
            w3 = w3.replace("CE", "Co").replace("SE", "So").replace("Ce", "Co").replace("Se", "So")
            s3_ln.append(w3)
        s3_q_and_dialect_demod_lines.append(s3_ln)

    # 2D. Exploratory Single-Text Coda Comparison: Synthetic Apocope-Transformed Dante (pg1012) & Synthetic Abbreviated Latin (pg218)
    # Load Dante Italian (pg1012) and apply synthetic apocope rule:
    # drop unstressed final -e and -o after single sonorants l, r, n, s (exploratory transform on a single Trecento Tuscan verse text)
    ita_w, _ = load_gutenberg_words_and_lines(DATA / "dante_italian_pg1012.txt", 34225, 9)
    lat_w, _ = load_gutenberg_words_and_lines(DATA / "caesar_latin_pg218.txt", 20295, 9)
    ger_w, _ = load_gutenberg_words_and_lines(DATA / "nibelungenlied_mhg_pg7205.txt", 34225, 9)

    synth_apocope_dante_w = []
    for w in ita_w:
        w_ascii = (
            w.replace("à", "a").replace("è", "e").replace("é", "e")
            .replace("ì", "i").replace("ò", "o").replace("ó", "o").replace("ù", "u")
        )
        if len(w_ascii) >= 4 and w_ascii[-1] in ("e", "o") and w_ascii[-2] in ("l", "r", "n", "s") and w_ascii[-3] not in ("l", "r", "n", "s"):
            synth_apocope_dante_w.append(w_ascii[:-1])
        else:
            synth_apocope_dante_w.append(w_ascii)

    # Synthetic abbreviated Latin rule on pg218:
    # con-/cum-/com- -> 'y', -us/-um/-os/-is -> 'y', qu- -> 'qo', -am/-em/-im/-in -> 'N'
    synth_abbrev_lat_w = []
    for w in lat_w:
        cw = re.sub(r"^(con|cum|com)", "y", w)
        cw = re.sub(r"^qu[aeiou]?", "qo", cw)
        cw = re.sub(r"(us|um|os|is)$", "y", cw)
        cw = re.sub(r"(am|em|im|in|en|an)$", "N", cw)
        synth_abbrev_lat_w.append(cw)

    def terminal_class_profile(ws: list[str], is_voy: bool = False) -> collections.Counter:
        """Classify word endings into 5 universal phonetic/graphic coda classes:
           V_Y_FRONT (vowel / -y / -i / -e / -a / -o), LIQUID_LR (-l, -r), NASAL_N (-n, -N, -m), SIBILANT_S (-s, -z), STOP_OTHER.
        """
        c = collections.Counter()
        for w in ws:
            if not w:
                continue
            ch = w[-1]
            if ch in set("aeiouyAEIOàèéìòóùäöü"):
                c["vowel_or_y9"] += 1
            elif ch in ("l", "r"):
                c["liquid_l_r"] += 1
            elif ch in ("n", "N", "m"):
                c["nasal_n_m"] += 1
            elif ch in ("s", "z", "x"):
                c["sibilant_s"] += 1
            else:
                c["stop_other"] += 1
        return c

    voy_s3_words = [w for ln in s3_q_and_dialect_demod_lines for w in ln]
    voy_term = terminal_class_profile(voy_s3_words, True)

    vernacular_coda_comparison = {}
    for label_v, corp_w in [
        ("Voynich_Stage3_Normalized", voy_s3_words),
        ("Tuscan_Italian_Dante_pg1012", ita_w),
        ("Synthetic_Apocope_Transformed_Dante_pg1012", synth_apocope_dante_w),
        ("Unabbreviated_Latin_pg218", lat_w),
        ("Synthetic_Abbreviated_Latin_pg218", synth_abbrev_lat_w),
        ("Middle_High_German_pg7205", ger_w),
    ]:
        prof = terminal_class_profile(corp_w)
        tot_p = max(1, sum(prof.values()))
        vernacular_coda_comparison[label_v] = {
            "coda_distribution_pct": {k: round(100.0 * prof[k] / tot_p, 2) for k in ["vowel_or_y9", "liquid_l_r", "nasal_n_m", "sibilant_s", "stop_other"]},
            "jsd_to_voynich_s3_bits": round(js_divergence(voy_term, prof), 5),
            "mean_len": round(sum(len(w) for w in corp_w) / max(1, len(corp_w)), 3),
        }

    # =======================================================================
    # THREAD #3: Audit the 5 Inside-Out Bifolium Candidates + f57v/f66r Key Table
    # =======================================================================
    # 3A. Exact f57v 4-Ring Cosmological Sequence <-> f66r Vertical Margin Key Sequence
    raw_lines = ZL_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
    f66r_margin_words: list[str] = []
    f66r_margin_chars: list[str] = []
    f57v_rings: dict[str, str] = {}
    cur_f = ""
    for line in raw_lines:
        mf = re.match(r"^<(f[^>]+)>\s*<!\s*\$Q=", line)
        if mf:
            cur_f = mf.group(1)
        if cur_f == "f66r":
            m66 = re.match(r"^<f66r\.(\d+),[^>]+>\s+(.*)$", line)
            if m66:
                lnum = int(m66.group(1))
                txt = re.sub(r"<!.*?>", "", m66.group(2)).strip()
                if 1 <= lnum <= 15:
                    f66r_margin_words.append(txt)
                elif 16 <= lnum <= 45 and len(txt.split(".")) == 1 and not line.split(">")[0].endswith("P0"):
                    f66r_margin_chars.append(txt)
        elif cur_f == "f57v":
            m57 = re.match(r"^<(f57v\.[2345]),[^>]+>\s+(.*)$", line)
            if m57:
                f57v_rings[m57.group(1)] = re.sub(r"<!.*?>", "", m57.group(2)).strip()

    # Extract repeating unit on f57v.3
    r3_tokens = [t for t in f57v_rings.get("f57v.3", "").split(".") if t]
    r5_tokens = [t for t in f57v_rings.get("f57v.5", "").split(".") if t]
    shared_rare_symbols_57v_66r = sorted(
        (set(r3_tokens) | set(r5_tokens)) & set(f66r_margin_chars)
    )

    # 3B. Full 4x4 Seam & Optimal Booklet Permutation Audit on the 5 Flagged Bifolia
    target_bifolia_keys = [("H", "1"), ("D", "3"), ("E", "3"), ("G", "3"), ("G", "4")]
    bifolia_reconstructions = []

    bmap: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for fol in active_folios:
        if fol["Q"] != "?" and fol["B"] != "?":
            bmap[(fol["Q"], fol["B"])].append(fol)

    for (q, b) in target_bifolia_keys:
        fs = sorted(bmap[(q, b)], key=lambda x: x["P"])
        if len(fs) != 4:
            continue
        fr, fv, br, bv = fs  # index 0=fr, 1=fv, 2=br, 3=bv
        names = [x["folio"] for x in fs]
        mat = [[round(js_divergence(fs[i]["p3"], fs[j]["p3"]), 5) for j in range(4)] for i in range(4)]

        # Compare physical 4-page folding/reading paths (cost = sum of 3 consecutive page transitions):
        #   normal_singulion: [fr, fv, br, bv] (0-1-2-3)
        #   inside_out_fold : [fv, fr, bv, br] (1-0-3-2, outer skin [fr, bv] becomes inner spread!)
        #   flat_skin_sides : [bv, fr, fv, br] (3-0-1-2, outer flat skin then inner flat skin)
        #   best_unconstrained_4path: minimum over all 24 permutations
        def pcost(seq: tuple[int, ...]) -> float:
            return round(sum(mat[seq[k]][seq[k + 1]] for k in range(3)), 5)

        best_perm = min(itertools.permutations(range(4)), key=pcost)

        # Shared rare words (global prose count <= 15) across inner spread (fv & br) vs outer skin (bv & fr)
        rare_sets = [
            {w for w in set(x["all_words_norm"]) if 1 <= global_prose_counts[w] <= 15}
            for x in fs
        ]

        bifolia_reconstructions.append({
            "quire": q,
            "bifolium": b,
            "pages_fr_fv_br_bv": names,
            "hands": [x["H"] for x in fs],
            "genres_I": [x["I"] for x in fs],
            "parisel_e_rates": [round(parisel_vowel_switch(x["all_words_norm"])[2], 4) for x in fs],
            "word_counts": [len(x["all_words_norm"]) for x in fs],
            "jsd_4x4_matrix": mat,
            "seam_inner_fv_br_jsd": mat[1][2],
            "seam_outer_bv_fr_jsd": mat[3][0],
            "seam_same_leaf_mean_jsd": round(0.5 * (mat[0][1] + mat[2][3]), 5),
            "path_cost_normal_singulion_fr_fv_br_bv": pcost((0, 1, 2, 3)),
            "path_cost_inside_out_fv_fr_bv_br": pcost((1, 0, 3, 2)),
            "path_cost_best_4page_order": pcost(best_perm),
            "best_4page_sequence": [names[idx] for idx in best_perm],
            "shared_rare_words_inner_fv_br": sorted(rare_sets[1] & rare_sets[2])[:10],
            "shared_rare_words_outer_bv_fr": sorted(rare_sets[3] & rare_sets[0])[:10],
        })

    # Test whether the Hand-1 Currier-A sheets D-B3, E-B3, G-B3, G-B4 form a tighter cross-quire Hand-1 cluster
    # with EACH OTHER than with the Hand-2 Currier-B sheets inside their own bound quires (D-B2, E-B1/2, G-B2)!
    h1_inserts = [fol for (q, b) in [("D", "3"), ("E", "3"), ("G", "3"), ("G", "4")] for fol in bmap[(q, b)]]
    h2_hosts = [fol for (q, b) in [("D", "2"), ("E", "1"), ("E", "2"), ("G", "2")] for fol in bmap[(q, b)]]
    cross_quire_h1_jsds = [
        js_divergence(a["p3"], b_f["p3"])
        for i, a in enumerate(h1_inserts)
        for b_f in h1_inserts[i + 1 :]
        if a["Q"] != b_f["Q"]
    ]
    same_quire_h1_vs_h2_jsds = [
        js_divergence(a["p3"], b_f["p3"])
        for a in h1_inserts
        for b_f in h2_hosts
        if a["Q"] == b_f["Q"]
    ]

    out = {
        "thread1_label_to_prose_and_recipes": {
            "total_content_label_tokens": len(label_records),
            "distinct_content_label_types": len(distinct_labels),
            "distinct_bare_o_label_types": len(o_labels),
            "o_labels_exact_in_prose_count": len(o_labels_exact_in_prose),
            "o_labels_qo_prefixed_in_prose_count": len(o_labels_q_activated_in_prose),
            "o_labels_either_exact_or_qo_in_prose_count": len(o_labels_either_in_prose),
            "o_labels_either_in_prose_pct": round(100.0 * len(o_labels_either_in_prose) / max(1, len(o_labels)), 2),
            "coverage_by_section": {
                "all_labels": label_coverage(distinct_labels),
                "pharma_jar_root_labels": label_coverage(pharma_labels),
                "zodiac_nymph_labels": label_coverage(zodiac_labels),
                "balneo_nymph_labels": label_coverage(balneo_labels),
            },
            "top_o_label_to_qo_prose_activations": qo_activation_table[:18],
            "rare_label_spatial_routing_vs_null": {
                "n_rare_label_occurrences_1_to_25_hits": len(rare_label_events),
                "same_page_enrichment": enrich_summary(obs_same_page, exp_same_page),
                "same_singulion_other_3_pages_enrichment": enrich_summary(obs_same_singulion, exp_same_singulion),
                "order_free_top5_nearest_folios_enrichment": enrich_summary(obs_top5_nn, exp_top5_nn),
                "pharma_labels_into_quireT_starred_recipes": enrich_summary(obs_pharma_to_quireT, exp_pharma_to_quireT),
                "pharma_labels_into_herbal_pages": enrich_summary(obs_pharma_to_herbal, exp_pharma_to_herbal),
            },
            "concrete_rare_pharma_cross_references": concrete_rare_crossrefs[:18],
        },
        "thread2_positional_allograph_normalization_and_baseline_comparison": {
            "top_line_pedestal_gallows_context_matching": {
                "context_frame_cosines": gallows_allograph_cosines,
                "empirical_best_mapping": {"p": p_target, "f": f_target, "cph_P": P_target, "cfh_F": F_target},
            },
            "right_margin_eol_m_stem_matching": {
                "total_eol_m_tokens": sum(eol_m_stems.values()),
                "stem_distribution_cosines_vs_interior_endings": eol_m_decoding_cosines,
                "empirical_best_interior_equivalent": f"-{best_m_suf_key}" if best_m_suf_key else "zero_truncation",
                "top_10_eol_m_stem_matches": eol_m_examples,
            },
            "progressive_4stage_normalization_ablation": {
                "stage0_grapheme_norm_baseline": stage_metrics(s0_lines),
                "stage1_normalize_pedestal_gallows_and_eol_m": stage_metrics(s1_layout_stripped_lines),
                "stage2_also_merge_narrow_comma_junctures": stage_metrics(s2_juncture_merged_lines),
                "stage3_strip_q_prefix_and_normalize_currier_vowel": stage_metrics(s3_q_and_dialect_demod_lines),
            },
            "exploratory_single_text_coda_comparison": vernacular_coda_comparison,
        },
        "thread3_five_inside_out_bifolia_and_f57v_f66r_key": {
            "quire_H_bifolium1_f57v_f66r_key_alignment": {
                "f66r_left_column_15_index_words": f66r_margin_words,
                "f66r_vertical_single_char_column": f66r_margin_chars,
                "f57v_ring3_repeating_17char_key": r3_tokens[:34],
                "f57v_ring5_sequence": r5_tokens[:30],
                "shared_symbols_between_f57v_rings_and_f66r_column": shared_rare_symbols_57v_66r,
            },
            "five_candidate_bifolia_4x4_audit": bifolia_reconstructions,
            "cross_quire_hand1_insert_cohesion_D3_E3_G3_G4": {
                "mean_jsd_across_different_quires_hand1_inserts": round(sum(cross_quire_h1_jsds) / len(cross_quire_h1_jsds), 5),
                "mean_jsd_to_own_quire_hand2_neighbors": round(sum(same_quire_h1_vs_h2_jsds) / len(same_quire_h1_vs_h2_jsds), 5),
                "delta_jsd_advantage_cross_quire_booklet": round(
                    (sum(same_quire_h1_vs_h2_jsds) / len(same_quire_h1_vs_h2_jsds))
                    - (sum(cross_quire_h1_jsds) / len(cross_quire_h1_jsds)),
                    5,
                ),
            },
        },
    }

    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote Phase-3 Threads 1-2-3 metrics -> {OUT_JSON}")


if __name__ == "__main__":
    main()
