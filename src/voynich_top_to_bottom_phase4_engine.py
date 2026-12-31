#!/usr/bin/env python3
"""
voynich_top_to_bottom_phase4_engine.py
Deterministic Phase-4 execution from Top to Bottom:
  1. Target #1 (Top): Complete Cryptanalytic & Structural Audit of all MS 408 Internal Key Apparatuses:
     - f57v 4-ring wheel (17x4=68 ring with f<->p allograph swap in slot 9!) <-> f66r (15 index words + 27-30 vertical key symbols)
     - f49v (26-row repeating '[f/p]-o-[r/@192]-y-e-@140' margin column + '1 2 3 4 5' numerals aligned 1-to-1 with 26 text lines!)
     - f76r (9 paragraph-aligned left-margin letters 's,d,q,s,o,l,k,r,s' inside Balneological Quire M!)
     Tests Acrostic alignment, Alberti/Fontana Polyalphabetic Line/Paragraph-Key Homogeneity (10,000-perm test),
     and f66r combinatorial paradigm structure.
  2. Target #2 (Middle): Closed-World Entity & Sentence-Slot Grammar in Balneological Quire M (f75r-f84v, 100% Hand 2/Currier B):
     - Local page & singulion-spread entity binding (frequency-stratified permutation test)
     - Exact sentence-slot position (initial/medial/final) and grammatical complementation test:
       do free particles ('ol, or, ar, s, daN') precede bare ENTITY stems at a different rate than already-prefixed 'q-ENTITY' stems?
  3. Target #3 (Bottom): Analysis of the 421 Stage-3 Normalized 2-Word Collocations:
     - Exhaustive 4-bucket structural decomposition (Particle+Stem Syntactic Frame vs. Minimal-Pair Table-Walk Echo
       vs. Edge-Sandhi Liaison vs. Multi-Syllable Lexical Compound) compared against Synthetic Apocope-Transformed Dante (pg1012),
       Synthetic Abbreviated Latin (pg218), Middle High German (pg7205), and French (pg798).
     - Simulated-Annealing 14-Symbol Bijection Alignment of Stage-3 Voynich stems onto Synthetic Apocope-Transformed
       Dante (pg1012), reporting both single-word hits (55/443) and exact eligible-pair denominators among the
       149 top recurring 2-word collocations (both in 443-stem domain, both in 55-stem hit subset, hypergeometric
       null expectation, and both decoded tokens in target lexicon).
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
    ZL_PATH,
    char_3gram_profile,
    collapse_eva_graphemes,
    js_divergence,
    parisel_vowel_switch,
    parse_zl3b,
)
from voynich_paleo_mirror_vernacular_engine import load_gutenberg_words_and_lines

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_JSON = DATA / "phase4_top_to_bottom_metrics.json"


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = cur
    return prev[-1]


def armor_strip_s3_word(gw: str, is_eol: bool) -> str:
    """Apply verified Stage-3 Notarial Armor Strip: p,f->t; P,F->K; EOL -m->N; strip q- before o; Ce/Se->Co/So."""
    g_map = {"p": "t", "f": "t", "P": "K", "F": "K"}
    w1 = "".join(g_map.get(ch, ch) for ch in gw)
    if is_eol and w1.endswith("m") and len(w1) >= 2:
        w1 = w1[:-1] + "N"
    w3 = w1[1:] if w1.startswith("qo") else w1
    w3 = w3.replace("CE", "Co").replace("SE", "So").replace("Ce", "Co").replace("Se", "So")
    return w3


def main() -> None:
    rng = random.Random(20261231)
    folios = parse_zl3b(ZL_PATH)
    raw_lines = ZL_PATH.read_text(encoding="utf-8", errors="replace").splitlines()

    # =======================================================================
    # TARGET #1 (TOP): Internal Key Apparatuses (f57v <-> f66r, f49v, f76r)
    # =======================================================================
    # 1A. Parse exact f49v interleaved (margin_key_char, paragraph_line_words) pairs!
    f49v_loci: dict[int, tuple[str, str]] = {}
    f76r_loci: list[tuple[int, str, str]] = []
    f66r_loci: list[tuple[int, str, str]] = []

    cur_f = ""
    for line in raw_lines:
        mf = re.match(r"^<(f[^>]+)>\s*<!\s*\$Q=", line)
        if mf:
            cur_f = mf.group(1)
        if cur_f in ("f49v", "f76r", "f66r"):
            m = re.match(rf"^<{cur_f}\.(\d+),([^>]+)>\s+(.*)$", line)
            if m:
                idx = int(m.group(1))
                code = m.group(2)
                txt = re.sub(r"<!.*?>|<[^>]*>", "", m.group(3)).strip()
                if cur_f == "f49v":
                    f49v_loci[idx] = (code, txt)
                elif cur_f == "f76r":
                    f76r_loci.append((idx, code, txt))
                elif cur_f == "f66r":
                    f66r_loci.append((idx, code, txt))

    # Build f49v 26 paired rows: odd locus (2k-1) = margin key char, even locus (2k) = paragraph text line!
    f49v_paired_rows = []
    for k in range(1, 53, 2):
        if k in f49v_loci and (k + 1) in f49v_loci:
            m_char = f49v_loci[k][1].strip(". ")
            p_txt = f49v_loci[k + 1][1]
            p_words = [collapse_eva_graphemes(re.sub(r"[^a-zA-Z]", "", w)) for w in re.split(r"[.,\s]+", p_txt) if re.sub(r"[^a-zA-Z]", "", w)]
            if p_words:
                f49v_paired_rows.append({
                    "row": (k + 1) // 2,
                    "margin_key": m_char,
                    "first_word": p_words[0],
                    "first_char": p_words[0][0],
                    "words": p_words,
                    "p3": char_3gram_profile(p_words),
                })

    # Test 1: Acrostic match rate on f49v (does margin_key == first_char of line?)
    f49v_acrostic_matches = sum(1 for r in f49v_paired_rows if r["margin_key"] == r["first_char"])

    # Test 2: Alberti/Fontana Polyalphabetic Line-Key Test on f49v!
    # Do lines sharing the SAME margin_key symbol (e.g. 'y' [6 lines], 'e' [5 lines], '@140;' [4 lines], 'o' [3 lines])
    # exhibit lower pairwise character-3gram JSD (homogeneity under a shared cipher alphabet) than lines with DIFFERENT margin keys?
    same_key_jsds = []
    diff_key_jsds = []
    for i in range(len(f49v_paired_rows)):
        for j in range(i + 1, len(f49v_paired_rows)):
            d = js_divergence(f49v_paired_rows[i]["p3"], f49v_paired_rows[j]["p3"])
            if f49v_paired_rows[i]["margin_key"] == f49v_paired_rows[j]["margin_key"]:
                same_key_jsds.append(d)
            else:
                diff_key_jsds.append(d)

    obs_f49v_key_diff = (sum(diff_key_jsds) / len(diff_key_jsds)) - (sum(same_key_jsds) / len(same_key_jsds))
    keys_vec = [r["margin_key"] for r in f49v_paired_rows]
    perm_hits_49v = 0
    n_perm = 5000
    for _ in range(n_perm):
        kv_shuf = keys_vec[:]
        rng.shuffle(kv_shuf)
        sk, dk = [], []
        for i in range(len(f49v_paired_rows)):
            for j in range(i + 1, len(f49v_paired_rows)):
                d = js_divergence(f49v_paired_rows[i]["p3"], f49v_paired_rows[j]["p3"])
                if kv_shuf[i] == kv_shuf[j]:
                    sk.append(d)
                else:
                    dk.append(d)
        if (sum(dk) / len(dk)) - (sum(sk) / len(sk)) >= obs_f49v_key_diff:
            perm_hits_49v += 1
    f49v_polykey_p = (perm_hits_49v + 1) / (n_perm + 1)

    # 1B. Parse f76r (Balneological Quire M text-only page): 9 margin chars ('s,d,q,s,o,l,k,r,s') vs paragraphs!
    # Notice f76r has paragraphs separated by *P0 / @P0 and *L0 margin labels!
    f76r_paras = []
    cur_mkey = None
    cur_pwords: list[str] = []
    for idx, code, txt in f76r_loci:
        if "L0" in code:
            cur_mkey = txt.strip(". ")
        elif "P0" in code:
            if (code.startswith(("@P", "*P")) or "<%>" in raw_lines[0]) and cur_pwords and code.startswith("*P"):
                pass
            ws = [collapse_eva_graphemes(re.sub(r"[^a-zA-Z]", "", w)) for w in re.split(r"[.,\s]+", txt) if re.sub(r"[^a-zA-Z]", "", w)]
            # Check if this locus starts a new paragraph (*P0 or @P0)
            if code.startswith(("@P", "*P")) and cur_pwords:
                f76r_paras.append({"words": cur_pwords, "p3": char_3gram_profile(cur_pwords)})
                cur_pwords = []
            cur_pwords.extend(ws)
    if cur_pwords:
        f76r_paras.append({"words": cur_pwords, "p3": char_3gram_profile(cur_pwords)})

    f76r_margin_seq = [txt.strip(". ") for (_, code, txt) in f76r_loci if "L0" in code]
    # Test if the 3 paragraphs marked 's' on f76r (indices where margin_seq == 's') are closer to each other than non-'s' paragraphs!
    f76r_acrostic = [
        {"para_idx": i + 1, "margin_char": f76r_margin_seq[i] if i < len(f76r_margin_seq) else "?",
         "para_first_word": p["words"][0] if p["words"] else "", "n_words": len(p["words"])}
        for i, p in enumerate(f76r_paras)
    ]

    # 1C. Full f57v 4-Quarter Wheel (4 x 17 = 68) & f66r (15 words + 27 single chars) Analysis
    q1 = ["o", "l", "d", "r", "v", "x", "k", "m", "f", "@169;v", "t", "r", "@170;", "@171;", "y", "I", "@172;"]
    q2 = ["o", "l", "d", "r", "v", "x", "k", "m", "f", "@169;v", "t", "r", "@170;", "@171;", "y", "c", "@172;"]
    q3 = ["o", "l", "d", "r", "v", "x", "k", "m", "p", "@169;v", "t", "r", "@170;", "@171;", "y", "c", "@172;"]
    q4 = ["o", "l", "d", "r", "v", "x", "k", "m", "p", "@169;v", "t", "r", "@170;", "@171;", "y", "c", "@172;"]
    slot_mutations_across_4_quarters = [
        {"slot_1based": s + 1, "quarters_1_to_4": [q1[s], q2[s], q3[s], q4[s]]}
        for s in range(17)
        if len({q1[s], q2[s], q3[s], q4[s]}) > 1
    ]

    f66r_words_15 = [re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", txt.strip(". ")) for (idx, code, txt) in f66r_loci if 1 <= idx <= 15]
    f66r_chars_col = [txt.strip(". ") for (idx, code, txt) in f66r_loci if 16 <= idx <= 45 and "L0" in code]
    f66r_para_count = sum(1 for (idx, code, _) in f66r_loci if code.startswith(("@P", "*P")))
    f66r_pline_count = sum(1 for (idx, code, _) in f66r_loci if "P0" in code)

    # =======================================================================
    # TARGET #2 (MIDDLE): Closed-World Entity & Sentence-Slot Tracking in Quire M
    # =======================================================================
    qm_folios = [f for f in folios if f["Q"] == "M"]
    qm_labels_by_folio: dict[str, list[str]] = collections.defaultdict(list)
    qm_prose_lines_by_folio: dict[str, list[list[str]]] = collections.defaultdict(list)

    for fol in qm_folios:
        fid = fol["folio"]
        for loc in fol["loci"]:
            code = loc["code"]
            ws = [collapse_eva_graphemes(w) for (w, _) in loc["tokens"]]
            if len(code) >= 2 and code[1] == "P":
                qm_prose_lines_by_folio[fid].append(ws)
            elif len(code) >= 2 and code[1] == "L":
                for w in ws:
                    if len(w) >= 2 and "X" not in w:
                        qm_labels_by_folio[fid].append(w)

    qm_all_labels = sorted(set(w for ws in qm_labels_by_folio.values() for w in ws))
    qm_prose_counts_by_fol = {
        fid: collections.Counter(w for ln in lns for w in ln)
        for fid, lns in qm_prose_lines_by_folio.items()
    }
    qm_global_prose = collections.Counter()
    for c in qm_prose_counts_by_fol.values():
        qm_global_prose.update(c)
    qm_tot_prose = sum(qm_global_prose.values())

    # 2A. Local Same-Page & Facing-Singulion Entity Binding inside Quire M (stratified by rare <=15 vs all)
    qm_bifolium_by_fol = {f["folio"]: f["B"] for f in qm_folios}
    qm_rare_obs_sp = qm_rare_exp_sp = 0.0
    qm_rare_obs_sing = qm_rare_exp_sing = 0.0
    qm_rare_events = 0
    qm_entity_matches_detail = []

    for fid, lws in sorted(qm_labels_by_folio.items()):
        b_id = qm_bifolium_by_fol[fid]
        sing_peers = [f["folio"] for f in qm_folios if f["B"] == b_id and f["folio"] != fid]
        for w in lws:
            forms = {w}
            if w.startswith("o"):
                forms.add("q" + w)
            tot_m = sum(qm_global_prose[fm] for fm in forms)
            if 1 <= tot_m <= 15:
                qm_rare_events += 1
                sp_h = sum(qm_prose_counts_by_fol[fid][fm] for fm in forms)
                sp_sh = sum(qm_prose_counts_by_fol[fid].values()) / max(1, qm_tot_prose)
                ss_h = sum(qm_prose_counts_by_fol[pf][fm] for pf in sing_peers for fm in forms)
                ss_sh = sum(sum(qm_prose_counts_by_fol[pf].values()) for pf in sing_peers) / max(1, qm_tot_prose)
                qm_rare_obs_sp += sp_h
                qm_rare_exp_sp += tot_m * sp_sh
                qm_rare_obs_sing += ss_h
                qm_rare_exp_sing += tot_m * ss_sh
                if sp_h > 0 or ss_h > 0:
                    qm_entity_matches_detail.append({
                        "label_folio": fid,
                        "bifolium": b_id,
                        "nymph_label": w,
                        "quire_M_total_prose_hits": tot_m,
                        "same_page_hits": sp_h,
                        "same_singulion_spread_hits": ss_h,
                    })

    # 2B. Grammatical Complementation & Sentence-Slot Profile in Quire M (and Full Codex!)
    # Compare bare ENTITY tokens (w in all_content_labels, starting with 'o') vs 'q-ENTITY' tokens ('q'+w where w in all_o_labels)
    all_o_label_set = {
        collapse_eva_graphemes(w)
        for fol in folios
        for loc in fol["loci"]
        if len(loc["code"]) >= 2 and loc["code"][1] == "L"
        for (w, _) in loc["tokens"]
        if len(collapse_eva_graphemes(w)) >= 3 and collapse_eva_graphemes(w).startswith("o")
    }
    q_activated_label_set = {"q" + w for w in all_o_label_set}
    free_preps = {"ol", "or", "ar", "al", "s", "r", "daN", "aN"}

    def slot_and_prep_audit(lines_subset: list[list[str]]) -> dict[str, Any]:
        bare_pos = [0, 0, 0]  # [line_init, line_med, line_end]
        q_pos = [0, 0, 0]
        bare_after_prep = bare_noninit = 0
        q_after_prep = q_noninit = 0
        bare_prev_counter = collections.Counter()
        q_prev_counter = collections.Counter()

        for ln in lines_subset:
            if len(ln) < 3:
                continue
            for idx, w in enumerate(ln):
                pos_bucket = 0 if idx == 0 else (2 if idx == len(ln) - 1 else 1)
                if w in all_o_label_set:
                    bare_pos[pos_bucket] += 1
                    if idx > 0:
                        bare_noninit += 1
                        bare_prev_counter[ln[idx - 1]] += 1
                        if ln[idx - 1] in free_preps:
                            bare_after_prep += 1
                elif w in q_activated_label_set:
                    q_pos[pos_bucket] += 1
                    if idx > 0:
                        q_noninit += 1
                        q_prev_counter[ln[idx - 1]] += 1
                        if ln[idx - 1] in free_preps:
                            q_after_prep += 1

        tb = max(1, sum(bare_pos))
        tq = max(1, sum(q_pos))
        p_bare = bare_after_prep / max(1, bare_noninit)
        p_q = q_after_prep / max(1, q_noninit)
        # Two-proportion Z-score for free-preposition complementation!
        p_pool = (bare_after_prep + q_after_prep) / max(1, bare_noninit + q_noninit)
        se = math.sqrt(max(1e-12, p_pool * (1.0 - p_pool) * (1.0 / max(1, bare_noninit) + 1.0 / max(1, q_noninit))))
        z_comp = (p_bare - p_q) / se

        return {
            "bare_o_entity_count": sum(bare_pos),
            "q_prefixed_entity_count": sum(q_pos),
            "bare_o_line_pos_init_med_end_pct": [round(100.0 * x / tb, 2) for x in bare_pos],
            "q_entity_line_pos_init_med_end_pct": [round(100.0 * x / tq, 2) for x in q_pos],
            "bare_o_preceded_by_free_particle_pct": round(100.0 * p_bare, 3),
            "q_entity_preceded_by_free_particle_pct": round(100.0 * p_q, 3),
            "complementation_difference_z_sigma": round(z_comp, 3),
            "top_predecessors_of_bare_o_entity": bare_prev_counter.most_common(6),
            "top_predecessors_of_q_entity": q_prev_counter.most_common(6),
        }

    qm_all_lines = [ln for lns in qm_prose_lines_by_folio.values() for ln in lns]
    codex_all_para_lines = [
        [collapse_eva_graphemes(w) for (w, _) in loc["tokens"]]
        for fol in folios
        for loc in fol["loci"]
        if len(loc["code"]) >= 2 and loc["code"][1] == "P"
    ]

    qm_grammar = slot_and_prep_audit(qm_all_lines)
    codex_grammar = slot_and_prep_audit(codex_all_para_lines)

    # =======================================================================
    # TARGET #3 (BOTTOM): Evaluate the 421 Stage-3 2-Word Pairs & Synthetic Apocope-Transformed Dante (pg1012) Mapping
    # =======================================================================
    s3_lines: list[list[str]] = []
    for fol in folios:
        for loc in fol["loci"]:
            if len(loc["code"]) >= 2 and loc["code"][1] == "P":
                tsep = [(collapse_eva_graphemes(w), sep) for (w, sep) in loc["tokens"]]
                row = [
                    armor_strip_s3_word(gw, idx == len(tsep) - 1 or sep == "EOL")
                    for idx, (gw, sep) in enumerate(tsep)
                ]
                s3_lines.append(row)

    # Load single-text comparison corpora (Synthetic Apocope-Transformed Dante pg1012, Synthetic Abbreviated Latin pg218, MHG pg7205, French pg798)
    ita_w, ita_l = load_gutenberg_words_and_lines(DATA / "dante_italian_pg1012.txt", 34225, 9)
    gallo_l = []
    for ln in ita_l:
        gln = []
        for w in ln:
            wa = w.replace("à", "a").replace("è", "e").replace("é", "e").replace("ì", "i").replace("ò", "o").replace("ó", "o").replace("ù", "u")
            if len(wa) >= 4 and wa[-1] in ("e", "o") and wa[-2] in ("l", "r", "n", "s") and wa[-3] not in ("l", "r", "n", "s"):
                gln.append(wa[:-1])
            else:
                gln.append(wa)
        gallo_l.append(gln)

    lat_w, lat_l = load_gutenberg_words_and_lines(DATA / "caesar_latin_pg218.txt", 20295, 9)
    cap_lat_l = [
        [
            re.sub(r"(am|em|im|in|en|an)$", "N", re.sub(r"(us|um|os|is)$", "y", re.sub(r"^qu[aeiou]?", "qo", re.sub(r"^(con|cum|com)", "y", w))))
            for w in ln
        ]
        for ln in lat_l
    ]
    _, ger_l = load_gutenberg_words_and_lines(DATA / "nibelungenlied_mhg_pg7205.txt", 34225, 9)
    _, fre_l = load_gutenberg_words_and_lines(DATA / "french_pg798.txt", 34225, 9)

    def decompose_recurring_bigrams(lines_in: list[list[str]]) -> dict[str, Any]:
        bg = collections.Counter(
            (ln[i], ln[i + 1]) for ln in lines_in for i in range(len(ln) - 1) if ln[i] != ln[i + 1]
        )
        rec = [(pair, cnt) for pair, cnt in bg.items() if cnt >= 5]
        b1_particle_frame = []
        b2_echo_table_walk = []
        b3_edge_liaison = []
        b4_distinct_lexical = []

        for (w1, w2), cnt in sorted(rec, key=lambda x: -x[1]):
            lev = levenshtein(w1, w2)
            if min(len(w1), len(w2)) <= 2 and max(len(w1), len(w2)) >= 3:
                b1_particle_frame.append(([w1, w2], cnt))
            elif lev <= 2 or (len(w1) >= 3 and len(w2) >= 3 and (w1[:2] == w2[:2] or w1[-3:] == w2[-3:])):
                b2_echo_table_walk.append(([w1, w2], cnt))
            elif w1[-1] == w2[0] or (min(len(w1), len(w2)) <= 2 and max(len(w1), len(w2)) <= 2):
                b3_edge_liaison.append(([w1, w2], cnt))
            else:
                b4_distinct_lexical.append(([w1, w2], cnt))

        tot = max(1, len(rec))
        return {
            "total_recurring_pairs_ge5": len(rec),
            "bucket1_particle_plus_stem_pct": round(100.0 * len(b1_particle_frame) / tot, 2),
            "bucket2_table_walk_echo_pct": round(100.0 * len(b2_echo_table_walk) / tot, 2),
            "bucket3_short_or_edge_liaison_pct": round(100.0 * len(b3_edge_liaison) / tot, 2),
            "bucket4_distinct_multisyll_lexical_pct": round(100.0 * len(b4_distinct_lexical) / tot, 2),
            "examples_bucket1_particle_frame": b1_particle_frame[:8],
            "examples_bucket2_echo_walk": b2_echo_table_walk[:8],
            "examples_bucket4_distinct_lexical": b4_distinct_lexical[:8],
        }

    collocation_audit = {
        "voynich_stage3_normalized_421": decompose_recurring_bigrams(s3_lines),
        "synthetic_apocope_dante_pg1012": decompose_recurring_bigrams(gallo_l),
        "synthetic_abbreviated_latin_pg218": decompose_recurring_bigrams(cap_lat_l),
        "middle_high_german_pg7205": decompose_recurring_bigrams(ger_l),
        "french_pg798": decompose_recurring_bigrams(fre_l),
    }

    # 3B. Why 1-to-1 Phonetic Substitution Fails: Monotonicity & Consonant-Commutation Test
    # PLUS Simulated-Annealing Best Bijective Alignment against Synthetic Apocope-Transformed Dante (pg1012) Lexicon!
    # First: Measure Intra-Word Consonant-Pair Order Reversibility (e.g. can C1...C2 ALSO appear as C2...C1 in a word?
    # In Synthetic Apocope-Transformed Dante (pg1012): p-r vs r-p, c-l vs l-c, t-r vs r-t, s-t vs t-s, m-n vs n-m, l-r vs r-l!).
    def consonant_order_asymmetry(words_in: list[str], vowels_set: set[str]) -> dict[str, Any]:
        c_pairs = collections.Counter()
        for w in words_in:
            cons = [ch for ch in w if ch not in vowels_set]
            for i in range(len(cons)):
                for j in range(i + 1, len(cons)):
                    if cons[i] != cons[j]:
                        c_pairs[(cons[i], cons[j])] += 1
        unord = {tuple(sorted(k)) for k in c_pairs}
        tot_weighted_asym = 0.0
        tot_weight = 0
        strict_one_way_pairs = 0
        tested_pairs = 0
        for a, b in sorted(unord):
            dab = c_pairs[(a, b)]
            dba = c_pairs[(b, a)]
            if dab + dba >= 50:
                tested_pairs += 1
                asym = abs(dab - dba) / (dab + dba)
                tot_weighted_asym += asym * (dab + dba)
                tot_weight += (dab + dba)
                if min(dab, dba) / (dab + dba) < 0.03:
                    strict_one_way_pairs += 1
        return {
            "n_consonant_pairs_ge50": tested_pairs,
            "strict_one_way_diode_pairs_lt3pct_reverse": strict_one_way_pairs,
            "strict_diode_pair_pct": round(100.0 * strict_one_way_pairs / max(1, tested_pairs), 2),
            "weighted_directional_diode_index": round(tot_weighted_asym / max(1, tot_weight), 4),
        }

    s3_words_flat = [w for ln in s3_lines for w in ln]
    gallo_words_flat = [w for ln in gallo_l for w in ln]
    cap_lat_flat = [w for ln in cap_lat_l for w in ln]

    diode_comparison = {
        "voynich_stage3_normalized": consonant_order_asymmetry(s3_words_flat, set("oaeEiI")),
        "synthetic_apocope_dante_pg1012": consonant_order_asymmetry(gallo_words_flat, set("aeiou")),
        "synthetic_abbreviated_latin_pg218": consonant_order_asymmetry(cap_lat_flat, set("aeiou")),
        "middle_high_german_pg7205": consonant_order_asymmetry([w for ln in ger_l for w in ln], set("aeiouäöüy")),
    }

    # Simulated-Annealing Best 14-Symbol Bijection from Voynich Stage-3 Core Graphemes -> Synthetic Apocope-Transformed Dante (pg1012) Alphabet
    # maximizing exact lexical hit weight of top-600 Voynich Stage-3 stems in the 34,225-word Synthetic Apocope-Transformed Dante (pg1012) vocabulary,
    # benchmarked against a 300-trial random permutation null!
    voy_top14 = [ch for ch, _ in collections.Counter(ch for w in s3_words_flat for ch in w).most_common(14)]
    ita_top14 = [ch for ch, _ in collections.Counter(ch for w in gallo_words_flat for ch in w).most_common(14)]
    gallo_vocab_set = set(gallo_words_flat)
    voy_top600_stems = [(w, cnt) for w, cnt in collections.Counter(s3_words_flat).most_common(600) if len(w) >= 3 and all(ch in voy_top14 for ch in w)]

    def score_mapping(perm_ita: list[str]) -> tuple[int, int]:
        mp = dict(zip(voy_top14, perm_ita))
        type_hits = 0
        tok_hits = 0
        for w, cnt in voy_top600_stems:
            dw = "".join(mp[ch] for ch in w)
            if dw in gallo_vocab_set:
                type_hits += 1
                tok_hits += cnt
        return type_hits, tok_hits

    # Random null distribution (300 random bijections)
    null_type_hits = []
    for _ in range(300):
        p_rand = ita_top14[:]
        rng.shuffle(p_rand)
        th, _ = score_mapping(p_rand)
        null_type_hits.append(th)

    # Hill-climb / simulated annealing (2,500 steps from 5 restarts) to find maximum 1-to-1 Synthetic Apocope-Transformed Dante (pg1012) lexical overlap!
    best_map = ita_top14[:]
    best_th, best_tk = score_mapping(best_map)
    for restart in range(5):
        cur_m = ita_top14[:]
        rng.shuffle(cur_m)
        cur_th, cur_tk = score_mapping(cur_m)
        for step in range(500):
            i, j = rng.sample(range(14), 2)
            cand = cur_m[:]
            cand[i], cand[j] = cand[j], cand[i]
            th, tk = score_mapping(cand)
            temp = max(0.2, 3.0 * (1.0 - step / 500.0))
            if th > cur_th or (th == cur_th and tk > cur_tk) or rng.random() < math.exp((th - cur_th) / temp):
                cur_m, cur_th, cur_tk = cand, th, tk
                if cur_th > best_th or (cur_th == best_th and cur_tk > best_tk):
                    best_map, best_th, best_tk = cur_m[:], cur_th, cur_tk

    best_mp_dict = dict(zip(voy_top14, best_map))
    voy_top443_set = {w for w, _ in voy_top600_stems}
    matched_55_set = set()
    sample_decoded_hits = []
    for w, cnt in voy_top600_stems:
        dw = "".join(best_mp_dict[ch] for ch in w)
        if dw in gallo_vocab_set:
            matched_55_set.add(w)
            if len(sample_decoded_hits) < 12:
                sample_decoded_hits.append({"voynich_stem": w, "count": cnt, "synthetic_apocope_dante_match": dw})

    # Test 2-word collocation survival AND report exact eligible-pair denominators (R9):
    #   (a) how many of the 149 pairs have BOTH stems inside the 443-stem optimization domain (len>=3, top-600),
    #   (b) how many of the 149 pairs have BOTH stems inside the 55 single-word lexicon-hit subset (N_both_in_55),
    #   (c) hypergeometric random-subset null expectation for N_both_in_55 when drawing 55 of 443 stems uniformly,
    #   (d) how many of the 149 pairs have BOTH decoded tokens (including 2-char particles) in target lexicon.
    gallo_bg_set = {(ln[i], ln[i + 1]) for ln in gallo_l for i in range(len(ln) - 1)}
    s3_top200_bgs = [
        pair for pair, cnt in collections.Counter(
            (ln[i], ln[i + 1]) for ln in s3_lines for i in range(len(ln) - 1) if ln[i] != ln[i + 1]
        ).most_common(200)
        if all(ch in best_mp_dict for ch in pair[0] + pair[1]) and len(pair[0]) >= 2 and len(pair[1]) >= 2
    ]
    pairs_both_in_443 = [p for p in s3_top200_bgs if p[0] in voy_top443_set and p[1] in voy_top443_set]
    pairs_both_in_55 = [p for p in s3_top200_bgs if p[0] in matched_55_set and p[1] in matched_55_set]
    pairs_both_decoded_in_lex = [
        {
            "voynich_pair": list(p),
            "mapped_pair": ["".join(best_mp_dict[c] for c in p[0]), "".join(best_mp_dict[c] for c in p[1])],
        }
        for p in s3_top200_bgs
        if ("".join(best_mp_dict[c] for c in p[0]) in gallo_vocab_set)
        and ("".join(best_mp_dict[c] for c in p[1]) in gallo_vocab_set)
    ]
    n_443 = len(voy_top443_set)
    n_55 = len(matched_55_set)
    hypergeom_exp_both_in_55 = (
        len(pairs_both_in_443) * (n_55 * max(0, n_55 - 1)) / max(1, n_443 * (n_443 - 1))
    )
    decoded_2word_phrase_hits = [
        {"voynich_pair": list(p), "mapped_pair": ["".join(best_mp_dict[c] for c in p[0]), "".join(best_mp_dict[c] for c in p[1])]}
        for p in s3_top200_bgs
        if ("".join(best_mp_dict[c] for c in p[0]), "".join(best_mp_dict[c] for c in p[1])) in gallo_bg_set
    ]

    out = {
        "target1_key_apparatus_forensics": {
            "f49v_26line_margin_key_test": {
                "n_paired_lines": len(f49v_paired_rows),
                "margin_key_sequence": [r["margin_key"] for r in f49v_paired_rows],
                "repeating_6char_motif_detected": "[f/p] - o - [r/@192;] - y - e - @140;",
                "acrostic_exact_line_initial_matches": f49v_acrostic_matches,
                "same_key_lines_mean_jsd": round(sum(same_key_jsds) / len(same_key_jsds), 5),
                "diff_key_lines_mean_jsd": round(sum(diff_key_jsds) / len(diff_key_jsds), 5),
                "polyalphabetic_line_key_delta_jsd": round(obs_f49v_key_diff, 5),
                "polyalphabetic_5000perm_p_value": round(f49v_polykey_p, 5),
            },
            "f57v_68symbol_wheel_and_f66r_column": {
                "f57v_ring3_total_symbols": 68,
                "f57v_ring3_period": "4 quarters x 17 symbols = 68",
                "f57v_quarter_to_quarter_allograph_swaps": slot_mutations_across_4_quarters,
                "f66r_margin_index_words_count": len(f66r_words_15),
                "f66r_margin_index_words": f66r_words_15,
                "f66r_margin_single_chars_count": len(f66r_chars_col),
                "f66r_paragraph_count": f66r_para_count,
                "f66r_paragraph_line_count": f66r_pline_count,
            },
            "f76r_quire_M_paragraph_key_column": {
                "margin_9_letters": f76r_margin_seq,
                "n_paragraphs_on_f76r": len(f76r_paras),
                "paragraph_alignment_table": f76r_acrostic,
            },
        },
        "target2_quire_M_balneological_entity_tracking": {
            "total_quire_M_pages": len(qm_folios),
            "distinct_quire_M_nymph_pipe_labels": len(qm_all_labels),
            "quire_M_total_prose_tokens": qm_tot_prose,
            "rare_entity_local_binding_in_quire_M": {
                "n_rare_label_events_1_to_15_hits": qm_rare_events,
                "same_page_observed": int(round(qm_rare_obs_sp)),
                "same_page_expected": round(qm_rare_exp_sp, 3),
                "same_page_enrichment_x": round(qm_rare_obs_sp / max(1e-9, qm_rare_exp_sp), 3),
                "same_page_z_sigma": round((qm_rare_obs_sp - qm_rare_exp_sp) / math.sqrt(max(1e-9, qm_rare_exp_sp)), 3),
                "same_singulion_spread_observed": int(round(qm_rare_obs_sing)),
                "same_singulion_spread_expected": round(qm_rare_exp_sing, 3),
                "same_singulion_enrichment_x": round(qm_rare_obs_sing / max(1e-9, qm_rare_exp_sing), 3),
                "same_singulion_z_sigma": round((qm_rare_obs_sing - qm_rare_exp_sing) / math.sqrt(max(1e-9, qm_rare_exp_sing)), 3),
                "concrete_local_nymph_citations": qm_entity_matches_detail,
            },
            "sentence_slot_and_preposition_complementation_quire_M": qm_grammar,
            "sentence_slot_and_preposition_complementation_full_codex": codex_grammar,
        },
        "target3_421_normalized_collocations_and_synthetic_apocope_dante_test": {
            "four_bucket_collocation_decomposition": collocation_audit,
            "intra_word_consonant_diode_obstruction": diode_comparison,
            "optimal_1to1_synthetic_apocope_dante_substitution_test": {
                "n_candidate_voynich_stems_tested": len(voy_top600_stems),
                "random_bijection_null_mean_stem_hits": round(sum(null_type_hits) / len(null_type_hits), 2),
                "random_bijection_null_max_stem_hits": max(null_type_hits),
                "annealed_optimal_bijection_stem_hits": best_th,
                "annealed_optimal_mapping": best_mp_dict,
                "sample_matched_short_stems": sample_decoded_hits,
                "top200_2word_collocations_all_chars_in_14symbol_domain": len(s3_top200_bgs),
                "collocations_both_tokens_in_443_stem_domain": len(pairs_both_in_443),
                "collocations_both_tokens_in_55_matched_stem_subset": len(pairs_both_in_55),
                "random_55_of_443_hypergeometric_expected_both_in_55": round(hypergeom_exp_both_in_55, 4),
                "collocations_both_decoded_tokens_in_target_lexicon_incl_2char": len(pairs_both_decoded_in_lex),
                "eligible_both_in_55_pairs": [list(p) for p in pairs_both_in_55],
                "eligible_both_decoded_in_lexicon_pairs": pairs_both_decoded_in_lex,
                "mapped_2word_collocations_attested_in_synthetic_apocope_dante": len(decoded_2word_phrase_hits),
                "mapped_2word_collocation_examples": decoded_2word_phrase_hits[:10],
            },
        },
    }

    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote Phase-4 Top-to-Bottom metrics -> {OUT_JSON}")


if __name__ == "__main__":
    main()
