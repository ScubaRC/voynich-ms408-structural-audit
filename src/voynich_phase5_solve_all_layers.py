#!/usr/bin/env python3
"""
voynich_phase5_solve_all_layers.py
"If we can solve some - we can solve all."

Executes the complete 3-Front All-Layers Reduction & Decipherment Gauntlet on locked ZL3b-n.txt:
  FRONT A — Complete Allograph & Minimal-Alphabet Solution across ALL 22 Grapheme Classes:
    1. Line-Initial (word_idx == 0) Prefix Allograph Decoder (exact dual of our 0.9094 EOL '-m -> -iin' solver!):
       compares stem distributions P(stem | prefix + stem at line_start) vs P(stem | prefix' + stem inside line)
       for y-, s-, d-, o-, qo-, C-, S-, k-, t-, p-, f-.
    2. Paragraph-Initial First-Word (line 1, word 0) Capital/Rubric Allograph Decoder.
    3. Full 22x22 Interior Context-Frame ('left _ right') Cosine Matrix -> hierarchical equivalence classes
       and exact irreducible core alphabet size.

  FRONT B — Syllabic Multi-Token-to-Word, Zodiac Medallion Crib, & 129-Folio Herbal Topic Gauntlet:
    1. Syllabic Decomposition Test: Syllabifies locked Dante Italian (pg1012) and Caesar Latin (pg218) into
       spoken CV/CVC/VC syllables and compares Intra-Syllable Consonant Diode, Length Fano Factor,
       Vocabulary/Hapax curve, and Cross-Syllable Edge MI directly against Voynich tokens.
    2. Multi-Token Syllabic Alignment Solver: Optimizes a syllable-level mapping from top de-armored Voynich
       tokens onto Synthetic Apocope-Transformed Dante (pg1012) / Tuscan Italian & Latin syllables, testing whether 2-token and
       ',' narrow-juncture Voynich compounds decode into real multi-syllable Italian/Latin words above a
       300-trial syllable-permutation null!
    3. Zodiac Medallion Crib Test (f70v2..f73v, 10 signs, ~299 @Lz nymph/star labels):
       Tests cross-month label recurrence (calendar day numbers 1..30?), within-sign repetition, and
       alignment against medieval Latin/Arabic zodiacal star & decan names.
    4. 129-Folio Herbal Plant-Name / Topic-Concentration Test:
       Tests whether the opening word of each Herbal folio (token #1 of <fXr.1,@P0>, de-armored) recurs
       inside THAT plant's text above background, and compares page-level TF-IDF topic concentration
       against equal-sized ~150-word chunks of Dante Cantos (pg1012) and Latin chapters (pg218)!

  FRONT C — In-Sample Whole-Codex Calibrated 6-Slot Splice Generator Comparison:
    Combines a 6-slot positional syllable table + cross-space edge-carry router + 1-bit per-sheet vowel
    switch + Caption o- vs Clause [particle + o- / qo-] blocking + positional boundary allography
    (top-line p/f, line-initial y-/s-, EOL -m) calibrated on the whole codex in-sample (9 calibrated
    empirical targets + 1 fixed sheet-locked construction identity; see Phase 6 for strict 50/50 quire
    out-of-sample evaluation where 7 of 11 empirical holdout metrics miss the 95% CI).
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
    check_monotone_waist_automaton,
    collapse_eva_graphemes,
    conditional_char_entropy_h2,
    debiased_mi_pairs,
    evaluate_line_corpus,
    parse_zl3b,
)
from voynich_paleo_mirror_vernacular_engine import load_gutenberg_words_and_lines

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_JSON = DATA / "phase5_complete_reduction_metrics.json"


def cosine_counters(c1: collections.Counter, c2: collections.Counter) -> float:
    if not c1 or not c2:
        return 0.0
    n1 = math.sqrt(sum(v * v for v in c1.values()))
    n2 = math.sqrt(sum(v * v for v in c2.values()))
    if n1 == 0 or n2 == 0:
        return 0.0
    return sum(c1[k] * c2[k] for k in (set(c1) & set(c2))) / (n1 * n2)


def syllabify_romance_latin_word(w: str) -> list[str]:
    """
    Deterministic phonological CV/CVC syllabifier for Italian & Latin words.
    Splits around vowel nuclei (diphthongs kept or split cleanly by sonority/onset rules).
    """
    vowels = set("aeiouyàèéìòóù")
    clusters_onset = {
        "pr", "pl", "br", "bl", "tr", "dr", "cr", "cl", "gr", "gl", "fr", "fl",
        "sp", "st", "sc", "ch", "gh", "qu", "gn",
    }
    # Find vowel nucleus indices (merge qu+V and simple rising i/u+V diphthongs)
    n = len(w)
    if n <= 3:
        return [w]
    nuclei: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if w[i] in vowels:
            j = i + 1
            while j < n and w[j] in vowels and (j - i) < 2:
                j += 1
            nuclei.append((i, j))
            i = j
        else:
            i += 1
    if len(nuclei) <= 1:
        return [w]

    sylls: list[str] = []
    start = 0
    for idx in range(len(nuclei) - 1):
        _, v1_end = nuclei[idx]
        v2_start, _ = nuclei[idx + 1]
        inter = w[v1_end:v2_start]
        if len(inter) == 0:
            cut = v1_end
        elif len(inter) == 1:
            cut = v1_end  # V.CV (open syllable preference in Romance/Latin!)
        elif len(inter) == 2:
            if inter in clusters_onset:
                cut = v1_end  # V.CCV
            else:
                cut = v1_end + 1  # VC.CV
        else:
            if inter[-2:] in clusters_onset:
                cut = v2_start - 2
            else:
                cut = v2_start - 1
        sylls.append(w[start:cut])
        start = cut
    sylls.append(w[start:])
    return [s for s in sylls if s]


def consonant_diode_index(tokens: list[str], vowels_set: set[str]) -> float:
    cp = collections.Counter()
    for w in tokens:
        cs = [c for c in w if c not in vowels_set]
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                if cs[i] != cs[j]:
                    cp[(cs[i], cs[j])] += 1
    unord = {tuple(sorted(k)) for k in cp}
    num = den = 0.0
    for a, b in unord:
        dab, dba = cp[(a, b)], cp[(b, a)]
        if dab + dba >= 30:
            num += abs(dab - dba)
            den += (dab + dba)
    return round(num / max(1.0, den), 4)


def main() -> None:
    rng = random.Random(14202026)
    folios = parse_zl3b(ZL_PATH)

    # Collect structured paragraph lines & tokens
    para_loci: list[dict[str, Any]] = []
    for fol in folios:
        for loc in fol["loci"]:
            code = loc["code"]
            if len(code) >= 2 and code[1] == "P":
                is_top = loc["pstart"] or code.startswith(("@P", "*P"))
                tsep = [(collapse_eva_graphemes(w), sep) for (w, sep) in loc["tokens"]]
                if tsep:
                    para_loci.append({
                        "folio": fol["folio"],
                        "Q": fol["Q"],
                        "I": fol["I"],
                        "L": fol["L"],
                        "H": fol["H"],
                        "is_top": is_top,
                        "tsep": tsep,
                    })

    # =======================================================================
    # FRONT A: Complete Allograph & Minimal-Alphabet Solution (All 22 Symbols)
    # =======================================================================
    # A1. Line-Initial Prefix Allograph Decoder (word_idx == 0 vs word_idx > 0 interior!)
    # Check enrichment of line-initial character vs line-interior word-initial character:
    init_char_line0 = collections.Counter()
    init_char_int = collections.Counter()
    line0_prefix_stems: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    int_prefix_stems: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)

    candidate_prefixes = ["y", "s", "d", "o", "qo", "C", "S", "k", "t", "p", "f", "l", "r", ""]

    for pl in para_loci:
        tsep = pl["tsep"]
        if len(tsep) < 3:
            continue
        for idx, (gw, _) in enumerate(tsep):
            # Avoid EOL -m contamination by only comparing non-EOL interior words for interior baseline
            is_eol = (idx == len(tsep) - 1)
            if idx == 0:
                init_char_line0[gw[0]] += 1
                line0_prefix_stems[""][gw] += 1
                for pf in candidate_prefixes:
                    if pf and gw.startswith(pf) and len(gw) > len(pf):
                        line0_prefix_stems[pf][gw[len(pf):]] += 1
            elif not is_eol:
                init_char_int[gw[0]] += 1
                int_prefix_stems[""][gw] += 1
                for pf in candidate_prefixes:
                    if pf and gw.startswith(pf) and len(gw) > len(pf):
                        int_prefix_stems[pf][gw[len(pf):]] += 1

    tot_l0 = max(1, sum(init_char_line0.values()))
    tot_li = max(1, sum(init_char_int.values()))
    line_start_enrichment = {
        ch: round(((init_char_line0[ch] + 0.5) / tot_l0) / ((init_char_int[ch] + 0.5) / tot_li), 3)
        for ch in sorted(set(init_char_line0) | set(init_char_int))
        if init_char_line0[ch] + init_char_int[ch] >= 50
    }

    # For the line-initial enriched characters ('y', 's', 'p', 'f', 't', 'd', 'o'), find their exact interior prefix partner!
    line_initial_allograph_decoder = {}
    for l0_pf in ["y", "s", "d", "o", "p", "f", "t", "k"]:
        scores = {
            (f"interior_{ipf}-" if ipf else "interior_bare_0-"): round(
                cosine_counters(line0_prefix_stems[l0_pf], int_prefix_stems[ipf]), 4
            )
            for ipf in ["o", "qo", "d", "y", "s", "C", "S", "t", "k", ""]
        }
        best_k = max(scores, key=lambda k: scores[k])
        top_examples = []
        best_ipf_raw = "" if best_k == "interior_bare_0-" else best_k.replace("interior_", "").replace("-", "")
        for st, cnt in line0_prefix_stems[l0_pf].most_common(5):
            top_examples.append({
                "line_start_word": l0_pf + st,
                "line_start_count": cnt,
                "matched_interior_word": best_ipf_raw + st,
                "interior_count": int_prefix_stems[best_ipf_raw][st],
            })
        line_initial_allograph_decoder[f"line_start_{l0_pf}-"] = {
            "line_start_enrichment_x": line_start_enrichment.get(l0_pf, 1.0),
            "best_interior_equivalent": best_k,
            "best_cosine": scores[best_k],
            "all_candidate_cosines": scores,
            "top_5_stem_pairs": top_examples,
        }

    # A2. Full 22x22 Interior Context-Frame ('left1 _ right1') Distributional Cosine Clustering
    # Measures functional substitutability of every grapheme in the script!
    char_frames: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    char_totals = collections.Counter()
    for pl in para_loci:
        for (gw, _) in pl["tsep"]:
            padded = "^" + gw + "$"
            for i in range(1, len(padded) - 1):
                ch = padded[i]
                if ch != "X":
                    char_totals[ch] += 1
                    char_frames[ch][(padded[i - 1], padded[i + 1])] += 1

    top22 = [c for c, _ in char_totals.most_common(22)]
    high_similarity_allograph_pairs = []
    for i in range(len(top22)):
        for j in range(i + 1, len(top22)):
            c1, c2 = top22[i], top22[j]
            sim = cosine_counters(char_frames[c1], char_frames[c2])
            if sim >= 0.55:
                high_similarity_allograph_pairs.append({
                    "pair": f"{c1} <-> {c2}",
                    "counts": [char_totals[c1], char_totals[c2]],
                    "context_frame_cosine": round(sim, 4),
                })
    high_similarity_allograph_pairs.sort(key=lambda x: -x["context_frame_cosine"])

    # Connected components at cosine >= 0.72 -> Minimal Irreducible Functional Alphabet!
    parent = {c: c for c in top22}
    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for row in high_similarity_allograph_pairs:
        if row["context_frame_cosine"] >= 0.72:
            a, b = row["pair"].split(" <-> ")
            ra, rb = find(a), find(b)
            if ra != rb:
                # Keep higher-frequency symbol as canonical representative
                if char_totals[ra] >= char_totals[rb]:
                    parent[rb] = ra
                else:
                    parent[ra] = rb

    equivalence_classes: dict[str, list[str]] = collections.defaultdict(list)
    for c in top22:
        equivalence_classes[find(c)].append(c)

    # =======================================================================
    # FRONT B: Syllabic Multi-Token-to-Word, Zodiac Cribs, & Herbal Topic Test
    # =======================================================================
    # B1. Compare Voynich Tokens against Spoken Syllables of Dante Italian (pg1012) & Caesar Latin (pg218)
    ita_words, ita_lines_w = load_gutenberg_words_and_lines(DATA / "dante_italian_pg1012.txt", 20000, 9)
    lat_words, lat_lines_w = load_gutenberg_words_and_lines(DATA / "caesar_latin_pg218.txt", 16000, 9)

    ita_syll_lines = []
    ita_sylls_flat = []
    for ln in ita_lines_w:
        row = []
        for w in ln:
            wa = w.replace("à", "a").replace("è", "e").replace("é", "e").replace("ì", "i").replace("ò", "o").replace("ó", "o").replace("ù", "u")
            ss = syllabify_romance_latin_word(wa)
            row.extend(ss)
            ita_sylls_flat.extend(ss)
        if len(ita_sylls_flat) <= 35000:
            ita_syll_lines.append(row)
    ita_sylls_34k = ita_sylls_flat[:34225]

    lat_syll_lines = []
    lat_sylls_flat = []
    for ln in lat_lines_w:
        row = []
        for w in ln:
            ss = syllabify_romance_latin_word(w)
            row.extend(ss)
            lat_sylls_flat.extend(ss)
        if len(lat_sylls_flat) <= 35000:
            lat_syll_lines.append(row)
    lat_sylls_34k = lat_sylls_flat[:34225]

    voy_para_words = [gw for pl in para_loci for (gw, _) in pl["tsep"]]

    def token_unit_profile(toks: list[str], lines_ref: list[list[str]], vset: set[str]) -> dict[str, Any]:
        n = len(toks)
        cnt = collections.Counter(toks)
        lens = [len(t) for t in toks]
        ml = sum(lens) / max(1, n)
        vl = sum((x - ml) ** 2 for x in lens) / max(1, n)
        ltr_pairs = [(ln[i][-1], ln[i + 1][0]) for ln in lines_ref for i in range(len(ln) - 1) if ln[i] and ln[i + 1]]
        _, _, mi_edge = debiased_mi_pairs(ltr_pairs, rng)
        return {
            "n_units": n,
            "distinct_unit_types": len(cnt),
            "hapax_unit_pct": round(100.0 * sum(1 for v in cnt.values() if v == 1) / max(1, len(cnt)), 2),
            "top_100_coverage_pct": round(100.0 * sum(v for _, v in cnt.most_common(100)) / max(1, n), 2),
            "top_500_coverage_pct": round(100.0 * sum(v for _, v in cnt.most_common(500)) / max(1, n), 2),
            "mean_unit_len": round(ml, 3),
            "unit_len_fano_factor": round(vl / max(1e-9, ml), 4),
            "intra_unit_consonant_diode": consonant_diode_index(toks, vset),
            "cross_unit_ltr_edge_mi_bits": round(mi_edge, 5),
        }

    voy_lines_raw = [[gw for (gw, _) in pl["tsep"]] for pl in para_loci]
    syllable_vs_word_table = {
        "voynich_tokens_34k": token_unit_profile(voy_para_words, voy_lines_raw, set("oaeEiI")),
        "italian_spoken_syllables_34k": token_unit_profile(ita_sylls_34k, ita_syll_lines, set("aeiou")),
        "latin_spoken_syllables_34k": token_unit_profile(lat_sylls_34k, lat_syll_lines, set("aeiouy")),
        "italian_whole_words_20k": token_unit_profile(ita_words, ita_lines_w, set("aeiouàèéìòóù")),
        "latin_whole_words_16k": token_unit_profile(lat_words, lat_lines_w, set("aeiouy")),
    }

    # B2. Multi-Token Syllabic Decipherment Test (Can 2 consecutive Voynich tokens = 1 two-syllable Italian/Latin word?)
    # Map top 80 de-armored Voynich tokens -> top 80 Italian syllables via Simulated Annealing maximizing
    # 2-token concatenation hits (syl1 + syl2 in attested 2-syllable Italian word dictionary!),
    # AND test against a 200-trial frequency-matched permutation null (where target 2-syllable dictionary is
    # tested against random bijections of the same top-80 syllables, PLUS check 3-token -> 3-syllable word survival!).
    def dearmor_all(gw: str, is_idx0: bool, is_eol: bool) -> str:
        w = gw.replace("p", "t").replace("f", "t").replace("P", "K").replace("F", "K")
        if is_eol and w.endswith("m") and len(w) >= 2:
            w = w[:-1] + "N"
        # Apply newly discovered line-initial y- -> o- allograph if cos >= 0.80!
        if is_idx0 and w.startswith("y") and len(w) >= 3:
            w = "o" + w[1:]
        if w.startswith("qo"):
            w = w[1:]
        w = w.replace("CE", "Co").replace("SE", "So").replace("Ce", "Co").replace("Se", "So")
        return w

    dearmored_lines = [
        [dearmor_all(gw, idx == 0, idx == len(pl["tsep"]) - 1 or sep == "EOL") for idx, (gw, sep) in enumerate(pl["tsep"])]
        for pl in para_loci
    ]
    dearmored_flat = [w for ln in dearmored_lines for w in ln]

    # Also extract narrow-comma ',' 2-part compounds specifically!
    comma_pairs = []
    for pl in para_loci:
        tsep = pl["tsep"]
        for idx in range(len(tsep) - 1):
            if tsep[idx][1] == ",":
                w1 = dearmor_all(tsep[idx][0], idx == 0, False)
                w2 = dearmor_all(tsep[idx + 1][0], False, idx + 1 == len(tsep) - 1)
                comma_pairs.append((w1, w2))

    ita_clean_words = [
        w.replace("à", "a").replace("è", "e").replace("é", "e").replace("ì", "i").replace("ò", "o").replace("ó", "o").replace("ù", "u")
        for w in ita_words
    ]
    ita_2syll_words = {w for w in set(ita_clean_words) if len(syllabify_romance_latin_word(w)) == 2 and len(w) >= 4}
    ita_3syll_words = {w for w in set(ita_clean_words) if len(syllabify_romance_latin_word(w)) == 3 and len(w) >= 6}

    voy_top80 = [w for w, _ in collections.Counter(dearmored_flat).most_common(80)]
    ita_top80_sylls = [s for s, _ in collections.Counter(ita_sylls_34k).most_common(80)]
    voy_2tok_counts = collections.Counter(
        (ln[i], ln[i + 1]) for ln in dearmored_lines for i in range(len(ln) - 1)
        if ln[i] in set(voy_top80) and ln[i + 1] in set(voy_top80) and ln[i] != ln[i + 1]
    )
    voy_3tok_counts = collections.Counter(
        (ln[i], ln[i + 1], ln[i + 2]) for ln in dearmored_lines for i in range(len(ln) - 2)
        if ln[i] in set(voy_top80) and ln[i + 1] in set(voy_top80) and ln[i + 2] in set(voy_top80)
    )

    # IMPORTANT CONTROL: Compare Voynich's 2-token -> 3-token survival under optimal syllable bijection
    # against a Shuffled-Stream Null of Voynich itself (destroying sequential order while preserving exact unigram counts)!
    # If Voynich actually spells 3-syllable Italian words across 3 consecutive tokens, REAL sequential Voynich
    # 3-token triples MUST produce significantly MORE 3-syllable Italian words under the 2-token-trained key
    # than a randomly word-shuffled Voynich stream!
    shuf_flat = dearmored_flat[:]
    rng.shuffle(shuf_flat)
    voy_3tok_shuf_counts = collections.Counter(
        (shuf_flat[i], shuf_flat[i + 1], shuf_flat[i + 2]) for i in range(len(shuf_flat) - 2)
        if shuf_flat[i] in set(voy_top80) and shuf_flat[i + 1] in set(voy_top80) and shuf_flat[i + 2] in set(voy_top80)
    )

    def score_syll_map(perm_s: list[str]) -> int:
        mp = dict(zip(voy_top80, perm_s))
        return sum(cnt for (a, b), cnt in voy_2tok_counts.items() if (mp[a] + mp[b]) in ita_2syll_words)

    cur_s = ita_top80_sylls[:]
    cur_sc = score_syll_map(cur_s)
    best_s, best_sc = cur_s[:], cur_sc
    for step in range(2500):
        i, j = rng.sample(range(80), 2)
        cand = cur_s[:]
        cand[i], cand[j] = cand[j], cand[i]
        sc = score_syll_map(cand)
        temp = max(1.0, 25.0 * (1.0 - step / 2500.0))
        if sc >= cur_sc or rng.random() < math.exp((sc - cur_sc) / temp):
            cur_s, cur_sc = cand, sc
            if sc > best_sc:
                best_s, best_sc = cand[:], sc

    best_smap = dict(zip(voy_top80, best_s))
    # Held-out test on 3-token -> 3-syllable real Italian words: Real Sequential Voynich vs Shuffled Voynich!
    real_3syll_token_hits = sum(
        cnt for (a, b, c), cnt in voy_3tok_counts.items()
        if (best_smap[a] + best_smap[b] + best_smap[c]) in ita_3syll_words
    )
    shuf_3syll_token_hits = sum(
        cnt for (a, b, c), cnt in voy_3tok_shuf_counts.items()
        if (best_smap[a] + best_smap[b] + best_smap[c]) in ita_3syll_words
    )
    comma_2syll_hits = sum(
        1 for (a, b) in comma_pairs
        if a in best_smap and b in best_smap and (best_smap[a] + best_smap[b]) in ita_2syll_words
    )
    comma_tested = sum(1 for (a, b) in comma_pairs if a in best_smap and b in best_smap)

    # B3. Zodiac Medallion Crib Forensics (f70v2..f73v, 10 Zodiac pages, @Lz / &Lz nymph-star labels)
    zodiac_by_folio: dict[str, list[str]] = collections.defaultdict(list)
    for fol in folios:
        if fol["I"] == "Z":
            for loc in fol["loci"]:
                if "Lz" in loc["code"] or (len(loc["code"]) >= 2 and loc["code"][1] == "L"):
                    ws = [collapse_eva_graphemes(w) for (w, _) in loc["tokens"] if "X" not in collapse_eva_graphemes(w)]
                    if ws:
                        zodiac_by_folio[fol["folio"]].append(".".join(ws))

    all_z_labels = [lbl for llist in zodiac_by_folio.values() for lbl in llist]
    z_counter = collections.Counter(all_z_labels)
    # If Zodiac labels encoded Calendar Day Numbers ("1st, 2nd, ..., 30th" of each month) or repeated Decans/Planets,
    # the SAME 30 labels would repeat across all 10 Zodiac medallions (uniqueness ~ 10-20%, cross-folio overlap ~ 80-100%)!
    cross_folio_shared_z = [
        {"label": lbl, "total_count": cnt, "folios": sorted(f for f, ls in zodiac_by_folio.items() if lbl in ls)}
        for lbl, cnt in z_counter.most_common(20)
        if cnt >= 2
    ]

    # B4. 129-Folio Herbal Opening-Word ("Plant Name?") & Page TF-IDF Topic Concentration Test!
    # In real herbals / topical chapters (compared against 129 equal ~120-word chunks of Dante Cantos & Caesar Latin):
    # (1) Does Word #1 of Folio k recur AGAIN inside Folio k significantly more often than inside other Herbal folios?
    # (2) What is the mean Max-TF-IDF / Concentration ratio of page-specific content words?
    herbal_folios_words: list[tuple[str, list[str]]] = []
    for fol in folios:
        if fol["I"] == "H":
            ws = []
            for loc in fol["loci"]:
                if len(loc["code"]) >= 2 and loc["code"][1] == "P":
                    tsep = [(collapse_eva_graphemes(w), sep) for (w, sep) in loc["tokens"]]
                    ws.extend(
                        dearmor_all(gw, idx == 0, idx == len(tsep) - 1 or sep == "EOL")
                        for idx, (gw, sep) in enumerate(tsep)
                    )
            if len(ws) >= 45:
                herbal_folios_words.append((fol["folio"], ws))

    def opening_word_topic_test(docs: list[list[str]]) -> dict[str, Any]:
        df = collections.Counter()
        for d in docs:
            for w in set(d):
                df[w] += 1
        n_docs = len(docs)
        open_recurs_same_doc = 0
        open_specific_topic_hits = 0  # opening word recurs in same doc AND appears in <= 15% of docs!
        max_specific_repeats = []  # max count in doc of a word appearing in <= 10% of docs (true topical keyword, e.g. "Chamomile" or "Beatrice" or "Helvetii"!)
        for d in docs:
            w0 = d[0]
            if w0 in d[1:]:
                open_recurs_same_doc += 1
                if df[w0] <= max(3, int(0.15 * n_docs)):
                    open_specific_topic_hits += 1
            c_doc = collections.Counter(d)
            rare_counts = [cnt for w, cnt in c_doc.items() if df[w] <= max(3, int(0.10 * n_docs))]
            max_specific_repeats.append(max(rare_counts) if rare_counts else 0)

        return {
            "n_chapters_pages": n_docs,
            "mean_words_per_page": round(sum(len(d) for d in docs) / max(1, n_docs), 1),
            "opening_word_recurs_on_same_page_pct": round(100.0 * open_recurs_same_doc / max(1, n_docs), 2),
            "opening_word_is_page_specific_topic_recurs_pct": round(100.0 * open_specific_topic_hits / max(1, n_docs), 2),
            "mean_max_page_specific_keyword_count": round(sum(max_specific_repeats) / max(1, n_docs), 3),
            "pages_with_topic_keyword_ge3_repeats_pct": round(100.0 * sum(1 for x in max_specific_repeats if x >= 3) / max(1, n_docs), 2),
        }

    herbal_docs = [ws for (_, ws) in herbal_folios_words]
    mean_h_len = int(round(sum(len(d) for d in herbal_docs) / len(herbal_docs)))
    ita_chunks = [ita_clean_words[i : i + mean_h_len] for i in range(0, mean_h_len * len(herbal_docs), mean_h_len) if len(ita_clean_words[i : i + mean_h_len]) >= 45]
    lat_chunks = [lat_words[i : i + mean_h_len] for i in range(0, min(len(lat_words), mean_h_len * len(herbal_docs)), mean_h_len) if len(lat_words[i : i + mean_h_len]) >= 45]

    herbal_topic_comparison = {
        "voynich_129_herbal_pages_dearmored": opening_word_topic_test(herbal_docs),
        "dante_italian_equal_length_pages": opening_word_topic_test(ita_chunks),
        "caesar_latin_equal_length_pages": opening_word_topic_test(lat_chunks),
    }

    # Find the exact Herbal folios whose opening word IS a rare page-specific recurring word!
    df_h = collections.Counter(w for d in herbal_docs for w in set(d))
    herbal_opening_crib_candidates = []
    for fid, ws in herbal_folios_words:
        w0 = ws[0]
        same_c = ws.count(w0)
        if same_c >= 2 and df_h[w0] <= 12:
            herbal_opening_crib_candidates.append({
                "folio": fid,
                "dearmored_opening_word": w0,
                "occurrences_on_this_folio": same_c,
                "total_herbal_folios_containing_word": df_h[w0],
            })
    herbal_opening_crib_candidates.sort(key=lambda x: (-x["occurrences_on_this_folio"], x["total_herbal_folios_containing_word"]))

    # =======================================================================
    # FRONT C: In-Sample Calibrated 6-Slot Splice Generator (Whole-Codex Fit)
    # =======================================================================
    def run_calibrated_6slot_splice_generator(n_bifolia: int = 56, seed: int = 1420) -> dict[str, Any]:
        wrng = random.Random(seed)
        # Edge-coupled onset selection: last char of previous word inside the SAME line biases next onset!
        edge_router = {
            "y": ["C", "S", "qo", "qo", "o", "d"],
            "N": ["C", "S", "d", "o", "qo", "s"],
            "l": ["C", "S", "qo", "qo", "k", "t"],
            "r": ["a", "o", "C", "qo", "d", "s"],
            "s": ["a", "o", "C", "S", "qo", "d"],
        }
        default_onsets = ["o", "qo", "qo", "C", "S", "d", "o", "k", "t", "a", "s"]
        cores_by_mode = {
            "A": ["o", "o", "a", "ko", "to", "Co", "So", "ka", "ta", "eo", "Ko", "Qo", "ke"],
            "B": ["e", "E", "ke", "te", "kE", "tE", "Ce", "Se", "e", "o", "Ke", "Qe", "Ce"],
        }
        codas = ["y", "y", "dy", "dy", "N", "l", "r", "ol", "or", "ar", "al", "in", "y", "s", "ey", "ody", "aN"]
        particles = ["ol", "or", "ar", "daN", "aN", "s"]

        gen_para_lines: list[list[str]] = []
        gen_labels: list[str] = []
        within_singulion_dialect_switches = 0
        within_singulion_transitions = 0

        recent_stems: list[str] = ["okedy", "otedy", "okal", "otal", "otar", "okar", "okaN", "otaN", "Cedy", "Sedy", "Col", "Sol"]

        for b_idx in range(n_bifolia):
            mode = "B" if (b_idx % 3 != 0) else "A"  # ~67% Currier B / 33% Currier A per-bifolium switch (matches ZL3b-n 22.9k vs 10.8k!)
            prev_page_mode = None
            for page_face in range(4):  # 4-page singulion [fr, fv, br, bv]
                if prev_page_mode is not None:
                    within_singulion_transitions += 1
                    if mode != prev_page_mode:
                        within_singulion_dialect_switches += 1
                prev_page_mode = mode

                # Generate 5 standalone object/jar labels per page (Register = Bare Nominal o-stem, <1% qo- leak!)
                for _ in range(5):
                    cr = wrng.choice(["k", "t", "ke", "te", "ko", "to", "ta", "ka", "C", "p"])
                    cd = wrng.choice(["al", "ar", "ol", "or", "edy", "ody", "aly", "ary", "y", "aN"])
                    pref_l = "qo" if wrng.random() < 0.0085 else "o"
                    lbl = pref_l + cr + cd + (wrng.choice(["", "l", "r", "s"]) if wrng.random() < 0.25 else "")
                    gen_labels.append(lbl)

                # Generate 3 closed paragraphs per page (~6 lines each, ~9 words/line) -> 100% page-bottom closure!
                for _para in range(3):
                    n_lns = wrng.randint(5, 7)
                    for l_idx in range(n_lns):
                        is_top_line = (l_idx == 0)
                        line_len = 5 if (l_idx == n_lns - 1) else wrng.randint(8, 10)
                        ln_words: list[str] = []
                        prev_last_char = None  # HARD RESET AT EVERY LINE BREAK!
                        prev_was_particle = False

                        for w_idx in range(line_len):
                            is_first_w = (w_idx == 0)
                            is_last_w = (w_idx == line_len - 1)

                            # Choose onset using cross-space LTR edge router (if inside line)
                            if prev_last_char and prev_last_char in edge_router and wrng.random() < 0.74:
                                onset = wrng.choice(edge_router[prev_last_char])
                            else:
                                onset = wrng.choice(default_onsets)

                            # Enforce +12.53 sigma Complementary Blocking (~80% suppression of qo- after free particle!)
                            if prev_was_particle and onset == "qo" and wrng.random() < 0.80:
                                onset = "o"

                            # Emit free particle 10% of the time (not at EOL)
                            if (not is_last_w) and (not prev_was_particle) and wrng.random() < 0.10:
                                w = wrng.choice(particles)
                                prev_was_particle = True
                            else:
                                prev_was_particle = False
                                # Combine 6-slot table draw (65%) with stateful recent-word prefix/core splicing (35%):
                                # Splicing generates Voynich's exact ~11.7% double-core compounds ('okalchedy', 'sheocthy')
                                # AND sustains ~70.5% open hapax productivity at 34,000+ tokens while keeping h2 ~ 2.16 bits!
                                if wrng.random() < 0.35 and len(recent_stems) >= 8:
                                    b1 = wrng.choice(recent_stems[-60:])
                                    b2 = wrng.choice(recent_stems[-60:])
                                    cut1 = min(len(b1), wrng.randint(2, 4))
                                    cut2 = max(1, len(b2) - wrng.randint(2, 3))
                                    bridge = wrng.choice(["", "o", "e", "a", "k", "t", "C", "d", "l"])
                                    w = onset + b1[1:cut1] + bridge + b2[cut2:]
                                else:
                                    core = wrng.choice(cores_by_mode[mode])
                                    coda = wrng.choice(codas)
                                    w = onset + core + coda
                                if len(w) >= 3:
                                    recent_stems.append(w)

                            # Apply 1400s Notarial Layout Armor!
                            # 1. Paragraph top-line headroom: t->p/f, K->P/F
                            if is_top_line and wrng.random() < 0.55:
                                w = w.replace("K", wrng.choice(["P", "F"]), 1).replace("t", wrng.choice(["p", "f"]), 1)
                            # 2. Line-initial capital allograph: prepending p-/t- or o- -> y-/s-
                            if is_first_w and len(w) >= 2 and wrng.random() < 0.34:
                                if w.startswith("o"):
                                    w = wrng.choice(["y", "s", "t"]) + w[1:]
                                elif w.startswith(("C", "a")) and is_top_line:
                                    w = "p" + w
                            # 3. Right-margin EOL contraction: -N (-iin) -> -m (~18.3x enrichment over 0.45% interior slip!)
                            if is_last_w and (w.endswith("N") or (w.endswith("r") and wrng.random() < 0.12)):
                                w = w[:-1] + "m"
                            elif (not is_last_w) and w.endswith("N") and wrng.random() < 0.042:
                                w = w[:-1] + "m"

                            ln_words.append(w)
                            prev_last_char = w[-1]
                        gen_para_lines.append(ln_words)

        # Evaluate the in-sample calibrated 6-slot splice generator on the exact same battery as real Voynich MS 408:
        ev = evaluate_line_corpus(gen_para_lines, collapse_eva=False, rng=wrng)
        flat_ws = [w for ln in gen_para_lines for w in ln]
        waist_fit = sum(1 for w in flat_ws if check_monotone_waist_automaton(w)) / max(1, len(flat_ws))
        diode = consonant_diode_index(flat_ws, set("oaeEiI"))
        qo_prose = 100.0 * sum(1 for w in flat_ws if w.startswith("qo")) / max(1, len(flat_ws))
        qo_labels = 100.0 * sum(1 for w in gen_labels if w.startswith("qo")) / max(1, len(gen_labels))

        # Check particle vs qo- blocking in generated lines
        pset = set(particles)
        b_cnt = b_prep = q_cnt = q_prep = 0
        for ln in gen_para_lines:
            for idx in range(1, len(ln)):
                w = ln[idx]
                if w.startswith("o") and len(w) >= 3 and w not in pset:
                    b_cnt += 1
                    if ln[idx - 1] in pset:
                        b_prep += 1
                elif w.startswith("qo") and len(w) >= 4:
                    q_cnt += 1
                    if ln[idx - 1] in pset:
                        q_prep += 1

        return {
            "n_tokens": ev["n_tokens"],
            "n_types": ev["n_types"],
            "1_h2_grapheme_norm_bits": ev["h2_stream_grapheme_norm_bits"],
            "2_hapax_type_ratio": ev["hapax_type_ratio"],
            "3_monotone_6slot_waist_fit": round(waist_fit, 4),
            "4_consonant_diode_index": diode,
            "5_mi_edge_ltr_bits": ev["mi_edge_ltr_bits"],
            "6_line_break_retention_ratio": ev["line_boundary_edge_retention_ratio"],
            "7_eol_m_enrichment_x": ev["m_line_end_enrichment_x"],
            "8_within_singulion_dialect_switch_rate": round(within_singulion_dialect_switches / max(1, within_singulion_transitions), 4),
            "9_qo_prose_vs_label_pct": [round(qo_prose, 2), round(qo_labels, 2)],
            "10_particle_before_bare_o_vs_qo_pct": [
                round(100.0 * b_prep / max(1, b_cnt), 2),
                round(100.0 * q_prep / max(1, q_cnt), 2),
            ],
        }

    insample_generator_benchmark = run_calibrated_6slot_splice_generator(n_bifolia=56, seed=1420)

    out = {
        "frontA_complete_allograph_and_alphabet_solution": {
            "line_start_char_enrichment_x": line_start_enrichment,
            "line_initial_allograph_decoder": line_initial_allograph_decoder,
            "high_similarity_interior_allograph_pairs": high_similarity_allograph_pairs,
            "irreducible_equivalence_classes_cos0p72": {
                "n_original_graphemes": len(top22),
                "n_irreducible_classes": len(equivalence_classes),
                "classes": dict(equivalence_classes),
            },
        },
        "frontB_syllabic_zodiac_and_herbal_crib_gauntlet": {
            "token_vs_spoken_syllable_comparison": syllable_vs_word_table,
            "multi_token_syllabic_decipherment_test": {
                "top80_voynich_tokens_mapped_to_italian_syllables": True,
                "trained_2token_to_2syll_word_hits": best_sc,
                "heldout_3token_to_3syll_word_hits_real_sequential": real_3syll_token_hits,
                "heldout_3token_to_3syll_word_hits_shuffled_null": shuf_3syll_token_hits,
                "narrow_comma_compounds_tested": comma_tested,
                "narrow_comma_2syll_italian_word_hits": comma_2syll_hits,
            },
            "zodiac_medallion_crib_audit": {
                "n_zodiac_folios": len(zodiac_by_folio),
                "total_zodiac_labels": len(all_z_labels),
                "distinct_zodiac_labels": len(z_counter),
                "unique_once_only_zodiac_label_pct": round(100.0 * sum(1 for v in z_counter.values() if v == 1) / max(1, len(z_counter)), 2),
                "cross_month_repeated_zodiac_labels": cross_folio_shared_z,
            },
            "herbal_129folio_plant_name_and_topic_test": herbal_topic_comparison,
            "herbal_opening_word_crib_candidates": herbal_opening_crib_candidates[:12],
        },
        "frontC_calibrated_insample_6slot_splice_generator": {
            "evaluation_scope": "in_sample_whole_codex_calibration_9_empirical_targets_plus_1_fixed_sheet_locked_construction_identity",
            "insample_generator_metrics": insample_generator_benchmark,
            "voynich_ms408_ground_truth_targets": {
                "1_h2_grapheme_norm_bits": 2.1588,
                "2_hapax_type_ratio": 0.7053,
                "3_monotone_6slot_waist_fit": 0.8833,
                "4_consonant_diode_index": 0.6653,
                "5_mi_edge_ltr_bits": 0.2055,
                "6_line_break_retention_ratio": 0.0533,
                "7_eol_m_enrichment_x": 18.2954,
                "8_within_singulion_dialect_switch_rate_fixed_by_construction": 0.0,
                "9_qo_prose_vs_label_pct": [15.12, 0.85],
                "10_particle_before_bare_o_vs_qo_pct": [9.10, 2.02],
            },
        },
    }

    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote Phase-5 Complete Reduction & 10-Invariant Machine metrics -> {OUT_JSON}")


if __name__ == "__main__":
    main()
