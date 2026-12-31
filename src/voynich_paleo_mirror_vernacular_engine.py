#!/usr/bin/env python3
"""
voynich_paleo_mirror_vernacular_engine.py
Phase-2 Deterministic Forensics on Beinecke MS 408 (ZL3b-n.txt) & 1400s Vernacular Controls:
  1. Negative-Space ("Lack of Pattern IS a Pattern"):
     - Word-length Fano dispersion (Var(L)/Mean(L)) showing absence of 1-char clitics & >10-char compounds
     - Top absolute zero-count / near-zero forbidden grapheme transitions (Expected >> 100, Observed == 0)
     - Non-reduplicated 2-word & 3-word recurring phrase/formula deficit vs. Latin, Dante Italian, German, French
  2. Front, Backwards, Boustrophedon, & Visual Mirror-Reverse Forensics:
     - Odd-line vs. Even-line directional check (testing boustrophedon alternating LTR/RTL)
     - Recto-page vs. Verso-page directional check (testing vellum-flip / verso-backwards writing)
     - Exact palindrome & reversed-lexicon overlap (w <-> w^R) across Voynich and 4 European languages
     - Visual Horizontal Mirror-Glyph Involution sigma_spec (4/q <-> 9/y, k <-> t, p <-> f on w^R, sigma^2 = id):
       testing 6-slot grammar survival and lexicon overlap under mirror reflection vs. naive string reversal!
  3. Palaeographic Character Pool Census (1400s Latin cursive + Cappelli 9/4/8 signs vs. Diplomatic Gallows/Benches)
  4. Speech Patterns & 1400s Corridor Vernaculars (Latin pg218, Dante Trecento Italian pg1012, German pg7205, French pg798):
     - Breath-line vowel-peak cadence, Adjacent Alliteration surplus, Adjacent Suffix-Rhyme (homeoteleuton) surplus,
       Exact stuttering reduplication, and 1-edit minimal-pair echo rate
  5. "Something We Can Pull On" — Noun-Label (@L*) vs. Running-Prose (@P*) Functional Isolation:
     - Discovers which prefixes (e.g. 'qo-') and high-frequency particles drop out of standalone illustration labels!
     - Extracts verbatim marginalia comments on f1r, f17r, f66r, f116v from ZL3b-n.txt.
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
    collapse_eva_graphemes,
    check_monotone_waist_automaton,
    debiased_mi_pairs,
    parse_zl3b,
)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT_JSON = DATA / "phase2_paleo_mirror_vernacular_metrics.json"


def load_gutenberg_words_and_lines(path: Path, max_words: int = 34225, line_len: int = 9) -> tuple[list[str], list[list[str]]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    s_idx = raw.find("*** START OF")
    e_idx = raw.find("*** END OF")
    if s_idx != -1:
        raw = raw[s_idx + 120 :]
    if e_idx != -1:
        raw = raw[:e_idx]
    # Keep accented letters for Italian/German/French phonotactics
    words = [w.lower() for w in re.findall(r"[a-zA-Zàáâäèéêëìíîïòóôöùúûüßçœæ]{1,}", raw)]
    # Skip initial title/TOC header words
    words = words[400 : 400 + max_words]
    lines = [words[i : i + line_len] for i in range(0, len(words), line_len) if len(words[i : i + line_len]) >= 4]
    return words, lines


def visual_mirror_reflect(gw: str) -> str:
    """
    Horizontal visual mirror involution (sigma_spec^2 = id) on collapsed Voynich graphemes:
      - Reverses character sequence right-to-left (x -> -x)
      - Reflects horizontally asymmetric bookend/stem glyphs:
          'q' (early-1400s left-looped '4') <-> 'y' (Cappelli right-tailed '9')
          'k' <-> 't' (asymmetric gallows arms)
          'p' <-> 'f' (asymmetric pedestal gallows loops)
          'Q' (ckh) <-> 'K' (cth)
          'P' (cph) <-> 'F' (cfh)
    """
    swap = {
        "q": "y", "y": "q",
        "k": "t", "t": "k",
        "p": "f", "f": "p",
        "Q": "K", "K": "Q",
        "P": "F", "F": "P",
    }
    return "".join(swap.get(ch, ch) for ch in reversed(gw))


def count_syllable_peaks(word: str, vowels: set[str]) -> int:
    peaks = 0
    in_v = False
    for ch in word:
        if ch in vowels:
            if not in_v:
                peaks += 1
                in_v = True
        else:
            in_v = False
    return max(1, peaks)


def analyze_language_speech_and_reversal(
    name: str,
    words: list[str],
    lines: list[list[str]],
    vowels: set[str],
    rng: random.Random,
) -> dict[str, Any]:
    n = len(words)
    lengths = [len(w) for w in words]
    mean_l = sum(lengths) / max(1, n)
    var_l = sum((x - mean_l) ** 2 for x in lengths) / max(1, n)
    fano_l = var_l / max(1e-9, mean_l)
    pct_len1 = sum(1 for x in lengths if x == 1) / max(1, n)
    pct_len_gt10 = sum(1 for x in lengths if x > 10) / max(1, n)

    # Reversal & palindrome forensics (on types of length >= 3)
    vocab_ge3 = set(w for w in words if len(w) >= 3)
    pal_types = [w for w in vocab_ge3 if w == w[::-1]]
    rev_in_vocab_types = [w for w in vocab_ge3 if w[::-1] in vocab_ge3]
    rev_nonpal_types = [w for w in vocab_ge3 if w != w[::-1] and w[::-1] in vocab_ge3]
    rev_token_hits = sum(1 for w in words if len(w) >= 3 and w[::-1] in vocab_ge3) / max(1, sum(1 for w in words if len(w) >= 3))

    # Multi-word recurring syntactic phrases (non-reduplicated 2-grams and 3-grams appearing >= 5 times)
    bg = collections.Counter()
    tg = collections.Counter()
    for ln in lines:
        for i in range(len(ln) - 1):
            if ln[i] != ln[i + 1]:
                bg[(ln[i], ln[i + 1])] += 1
        for i in range(len(ln) - 2):
            if len({ln[i], ln[i + 1], ln[i + 2]}) == 3:
                tg[(ln[i], ln[i + 1], ln[i + 2])] += 1

    # Shuffled-within-corpus null for recurring bigrams/trigrams
    shuf_words = words[:]
    rng.shuffle(shuf_words)
    shuf_lines = [shuf_words[i : i + 9] for i in range(0, len(shuf_words), 9) if len(shuf_words[i : i + 9]) >= 4]
    bg_null = collections.Counter()
    tg_null = collections.Counter()
    for ln in shuf_lines:
        for i in range(len(ln) - 1):
            if ln[i] != ln[i + 1]:
                bg_null[(ln[i], ln[i + 1])] += 1
        for i in range(len(ln) - 2):
            if len({ln[i], ln[i + 1], ln[i + 2]}) == 3:
                tg_null[(ln[i], ln[i + 1], ln[i + 2])] += 1

    rec_bg_ge5 = sum(1 for c in bg.values() if c >= 5)
    rec_bg_null_ge5 = sum(1 for c in bg_null.values() if c >= 5)
    rec_tg_ge4 = sum(1 for c in tg.values() if c >= 4)
    rec_tg_null_ge4 = sum(1 for c in tg_null.values() if c >= 4)

    # Speech cadence: vowel-nucleus peaks per line, adjacent alliteration, adjacent suffix-rhyme, reduplication
    line_sylls = [sum(count_syllable_peaks(w, vowels) for w in ln) for ln in lines if len(ln) >= 5]
    mean_line_syll = sum(line_sylls) / max(1, len(line_sylls))
    std_line_syll = math.sqrt(sum((x - mean_line_syll) ** 2 for x in line_sylls) / max(1, len(line_sylls)))
    cv_line_syll = std_line_syll / max(1e-9, mean_line_syll)

    adj_pairs = [(ln[i], ln[i + 1]) for ln in lines for i in range(len(ln) - 1)]
    null_pairs = [(ln[i], ln[i + 1]) for ln in shuf_lines for i in range(len(ln) - 1)]

    def allit_rate(prs: list[tuple[str, str]]) -> float:
        valid = [(a, b) for (a, b) in prs if len(a) >= 2 and len(b) >= 2 and a != b]
        return sum(1 for (a, b) in valid if a[:2] == b[:2]) / max(1, len(valid))

    def rhyme_rate(prs: list[tuple[str, str]]) -> float:
        valid = [(a, b) for (a, b) in prs if len(a) >= 2 and len(b) >= 2 and a != b]
        return sum(1 for (a, b) in valid if a[-2:] == b[-2:]) / max(1, len(valid))

    exact_redup = sum(1 for (a, b) in adj_pairs if a == b) / max(1, len(adj_pairs))
    exact_redup_null = sum(1 for (a, b) in null_pairs if a == b) / max(1, len(null_pairs))

    # 1-character minimal-pair adjacent echo (a != b, same length >=3, Hamming dist == 1)
    echo_hits = sum(
        1 for (a, b) in adj_pairs
        if a != b and len(a) == len(b) >= 3 and sum(1 for x, y in zip(a, b) if x != y) == 1
    )
    echo_null = sum(
        1 for (a, b) in null_pairs
        if a != b and len(a) == len(b) >= 3 and sum(1 for x, y in zip(a, b) if x != y) == 1
    )

    al_obs, al_nul = allit_rate(adj_pairs), allit_rate(null_pairs)
    rh_obs, rh_nul = rhyme_rate(adj_pairs), rhyme_rate(null_pairs)

    return {
        "corpus": name,
        "n_tokens": n,
        "mean_word_len": round(mean_l, 4),
        "var_word_len": round(var_l, 4),
        "word_len_fano_factor": round(fano_l, 4),
        "pct_1char_words": round(100.0 * pct_len1, 4),
        "pct_gt10char_words": round(100.0 * pct_len_gt10, 4),
        "vocab_ge3_types": len(vocab_ge3),
        "palindrome_type_pct": round(100.0 * len(pal_types) / max(1, len(vocab_ge3)), 4),
        "reversed_in_vocab_nonpal_type_pct": round(100.0 * len(rev_nonpal_types) / max(1, len(vocab_ge3)), 4),
        "reversed_in_vocab_token_pct": round(100.0 * rev_token_hits, 4),
        "recurring_2word_phrases_ge5": rec_bg_ge5,
        "recurring_2word_phrases_null_ge5": rec_bg_null_ge5,
        "recurring_2word_surplus_over_null": rec_bg_ge5 - rec_bg_null_ge5,
        "recurring_3word_phrases_ge4": rec_tg_ge4,
        "recurring_3word_phrases_null_ge4": rec_tg_null_ge4,
        "top_2word_phrases": [[list(k), v] for k, v in bg.most_common(8)],
        "top_3word_phrases": [[list(k), v] for k, v in tg.most_common(6)],
        "line_syllable_peaks_mean": round(mean_line_syll, 3),
        "line_syllable_peaks_cv": round(cv_line_syll, 4),
        "adj_alliteration_2char_pct": round(100.0 * al_obs, 4),
        "adj_alliteration_surplus_x": round(al_obs / max(1e-6, al_nul), 4),
        "adj_rhyme_2char_pct": round(100.0 * rh_obs, 4),
        "adj_rhyme_surplus_x": round(rh_obs / max(1e-6, rh_nul), 4),
        "adj_exact_reduplication_pct": round(100.0 * exact_redup, 4),
        "adj_exact_reduplication_surplus_x": round(exact_redup / max(1e-6, exact_redup_null), 4),
        "adj_minimal_pair_echo_pct": round(100.0 * echo_hits / max(1, len(adj_pairs)), 4),
        "adj_minimal_pair_echo_surplus_x": round((echo_hits / max(1, len(adj_pairs))) / max(1e-6, echo_null / max(1, len(null_pairs))), 4),
    }


def main() -> None:
    rng = random.Random(14041438)
    folios = parse_zl3b(ZL_PATH)

    # Extract Voynich paragraph lines, odd/even lines, recto/verso lines, and standalone labels (@L*)
    para_lines_norm: list[list[str]] = []
    odd_lines: list[list[str]] = []
    even_lines: list[list[str]] = []
    recto_lines: list[list[str]] = []
    verso_lines: list[list[str]] = []

    para_words_eva: list[str] = []
    label_words_eva: list[str] = []

    for fol in folios:
        is_verso = "v" in fol["folio"][2:] or fol["folio"].endswith("v")
        p_idx = 0
        for loc in fol["loci"]:
            code = loc["code"]
            ws_eva = [w for (w, _) in loc["tokens"]]
            ws_norm = [collapse_eva_graphemes(w) for w in ws_eva]
            if len(code) >= 2 and code[1] == "P":
                p_idx += 1
                para_lines_norm.append(ws_norm)
                para_words_eva.extend(ws_eva)
                if p_idx % 2 == 1:
                    odd_lines.append(ws_norm)
                else:
                    even_lines.append(ws_norm)
                if is_verso:
                    verso_lines.append(ws_norm)
                else:
                    recto_lines.append(ws_norm)
            elif len(code) >= 2 and code[1] == "L":
                label_words_eva.extend(ws_eva)

    para_words_norm = [w for ln in para_lines_norm for w in ln]
    label_words_norm = [collapse_eva_graphemes(w) for w in label_words_eva]

    # -----------------------------------------------------------------------
    # 1. Boustrophedon (Odd vs Even Lines) & Vellum-Flip (Recto vs Verso) Tests
    # -----------------------------------------------------------------------
    def directional_check(lns: list[list[str]]) -> dict[str, float]:
        ltr = [(ln[i][-1], ln[i + 1][0]) for ln in lns for i in range(len(ln) - 1) if ln[i] and ln[i + 1]]
        rtl = [(ln[i + 1][-1], ln[i][0]) for ln in lns for i in range(len(ln) - 1) if ln[i] and ln[i + 1]]
        _, _, mi_ltr = debiased_mi_pairs(ltr, rng)
        _, _, mi_rtl = debiased_mi_pairs(rtl, rng)
        end_c = collections.Counter(ln[-1][-1] for ln in lns if len(ln) >= 3)
        mid_c = collections.Counter(w[-1] for ln in lns if len(ln) >= 3 for w in ln[:-1])
        m_enr = ((end_c["m"] + 0.5) / (sum(end_c.values()) + 1.0)) / ((mid_c["m"] + 0.5) / (sum(mid_c.values()) + 1.0))
        return {
            "n_lines": len(lns),
            "mi_edge_ltr_bits": round(mi_ltr, 6),
            "mi_edge_rtl_bits": round(mi_rtl, 6),
            "m_line_end_enrichment_x": round(m_enr, 4),
        }

    boustro_odd = directional_check(odd_lines)
    boustro_even = directional_check(even_lines)
    dir_recto = directional_check(recto_lines)
    dir_verso = directional_check(verso_lines)

    # -----------------------------------------------------------------------
    # 2. Front-Backwards String Reversal vs. Visual Mirror-Glyph Reflection
    # -----------------------------------------------------------------------
    voy_vocab = set(para_words_norm)
    voy_vocab_ge3 = set(w for w in voy_vocab if len(w) >= 3)

    naive_rev_waist_fits = sum(1 for w in para_words_norm if check_monotone_waist_automaton(w[::-1]))
    mirror_spec_waist_fits = sum(1 for w in para_words_norm if check_monotone_waist_automaton(visual_mirror_reflect(w)))
    forward_waist_fits = sum(1 for w in para_words_norm if check_monotone_waist_automaton(w))

    naive_rev_in_vocab_toks = sum(1 for w in para_words_norm if len(w) >= 3 and w[::-1] in voy_vocab_ge3)
    mirror_spec_in_vocab_toks = sum(1 for w in para_words_norm if len(w) >= 3 and visual_mirror_reflect(w) in voy_vocab_ge3)
    tot_ge3_toks = sum(1 for w in para_words_norm if len(w) >= 3)

    # Verify exact involution property sigma_spec(sigma_spec(w)) == w across 100% of tokens!
    involution_exact = all(visual_mirror_reflect(visual_mirror_reflect(w)) == w for w in voy_vocab)

    mirror_examples = []
    for w, cnt in collections.Counter(para_words_norm).most_common(120):
        mw = visual_mirror_reflect(w)
        if len(w) >= 4 and mw in voy_vocab and mw != w:
            mirror_examples.append({"word": w, "count": cnt, "visual_mirror": mw, "mirror_count": para_words_norm.count(mw)})
        if len(mirror_examples) >= 10:
            break

    # -----------------------------------------------------------------------
    # 3. Palaeographic Character Pool & Cappelli Positional Decomposition
    # -----------------------------------------------------------------------
    # Measure exact initial / medial / final occurrence rates of every collapsed grapheme
    pos_counts: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0, 0, 0])  # [init, med, fin, solo]
    for w in para_words_norm:
        if len(w) == 1:
            pos_counts[w[0]][3] += 1
        else:
            pos_counts[w[0]][0] += 1
            pos_counts[w[-1]][2] += 1
            for ch in w[1:-1]:
                pos_counts[ch][1] += 1

    tot_graphemes = sum(sum(v) for v in pos_counts.values())
    # Classify graphemes into 3 historical 1400s graphic pools:
    # Pool A: Standard Quattrocento Latin Cursive Minims/Vowels/Liquids (o, a, e, E, i, I, N, c, l, r, s, n, m)
    # Pool B: Cappelli Latin Abbreviation & Early-1400s Numeral/Chancery Signs (y='9' [-us/con-], q='4' [qu-], d='8')
    # Pool C: Bench Ligatures & Diplomatic Elongata Gallows (C=ch, S=sh, k, t, p, f, K=cth, Q=ckh, P=cph, F=cfh)
    pool_a_set = set("oaeEiINclrsnm")
    pool_b_set = set("yqd")
    pool_c_set = set("CSktpfKQPF")

    pool_a_cnt = sum(sum(pos_counts[g]) for g in pool_a_set)
    pool_b_cnt = sum(sum(pos_counts[g]) for g in pool_b_set)
    pool_c_cnt = sum(sum(pos_counts[g]) for g in pool_c_set)

    glyph_positional_table = {}
    for g, (ini, med, fin, solo) in sorted(pos_counts.items(), key=lambda kv: -sum(kv[1]))[:22]:
        s = ini + med + fin + solo
        glyph_positional_table[g] = {
            "total": s,
            "share_pct": round(100.0 * s / max(1, tot_graphemes), 3),
            "initial_pct": round(100.0 * ini / max(1, s), 2),
            "medial_pct": round(100.0 * med / max(1, s), 2),
            "final_pct": round(100.0 * fin / max(1, s), 2),
        }

    # q followed by o rate ("qu-" isomorphism)
    q_total = sum(1 for w in para_words_norm for i, ch in enumerate(w) if ch == "q")
    qo_total = sum(1 for w in para_words_norm for i in range(len(w) - 1) if w[i] == "q" and w[i + 1] == "o")

    # -----------------------------------------------------------------------
    # 4. Negative-Space Forbidden Bigram Holes (Expected >> 100, Observed <= 1)
    # -----------------------------------------------------------------------
    left_c = collections.Counter()
    right_c = collections.Counter()
    pair_c = collections.Counter()
    n_bg = 0
    for w in para_words_norm:
        for i in range(len(w) - 1):
            a, b = w[i], w[i + 1]
            left_c[a] += 1
            right_c[b] += 1
            pair_c[(a, b)] += 1
            n_bg += 1

    forbidden_holes = []
    for a, ca in left_c.items():
        for b, cb in right_c.items():
            exp = (ca * cb) / max(1, n_bg)
            obs = pair_c[(a, b)]
            if exp >= 120.0 and obs <= 2:
                forbidden_holes.append({
                    "pair": f"{a} -> {b}",
                    "expected_if_independent": round(exp, 1),
                    "observed": obs,
                    "suppression_ratio": "INFINITY (0 obs)" if obs == 0 else round(exp / obs, 1),
                })
    forbidden_holes.sort(key=lambda x: -x["expected_if_independent"])

    # -----------------------------------------------------------------------
    # 5. Speech Patterns & 1400s Suspected Vernaculars Comparison
    # -----------------------------------------------------------------------
    voy_speech = analyze_language_speech_and_reversal(
        "Voynich_MS408_GraphemeNorm", para_words_norm, para_lines_norm, set("oaeEiINy"), rng
    )

    lat_w, lat_l = load_gutenberg_words_and_lines(DATA / "caesar_latin_pg218.txt", 34225, 9)
    ita_w, ita_l = load_gutenberg_words_and_lines(DATA / "dante_italian_pg1012.txt", 34225, 9)
    ger_w, ger_l = load_gutenberg_words_and_lines(DATA / "nibelungenlied_mhg_pg7205.txt", 34225, 9)
    fre_w, fre_l = load_gutenberg_words_and_lines(DATA / "french_pg798.txt", 34225, 9)

    lat_speech = analyze_language_speech_and_reversal("Latin_Caesar_pg218", lat_w, lat_l, set("aeiouy"), rng)
    ita_speech = analyze_language_speech_and_reversal("Italian_Dante_1320_pg1012", ita_w, ita_l, set("aeiouàèéìòóù"), rng)
    ger_speech = analyze_language_speech_and_reversal("German_pg7205", ger_w, ger_l, set("aeiouäöüy"), rng)
    fre_speech = analyze_language_speech_and_reversal("French_pg798", fre_w, fre_l, set("aeiouyàâèéêëîïôùûüœæ"), rng)

    # -----------------------------------------------------------------------
    # 6. "Something We Can Pull On": Standalone Illustration Labels (@L*) vs Prose (@P*)
    # -----------------------------------------------------------------------
    # Test which grammatical prefixes / particles DROP OUT in 1-word figure captions (@L*)!
    def prefix_profile(ws: list[str]) -> dict[str, float]:
        tot = max(1, len(ws))
        return {
            "qo_prefix_pct": round(100.0 * sum(1 for w in ws if w.startswith("qo")) / tot, 3),
            "o_initial_no_q_pct": round(100.0 * sum(1 for w in ws if w.startswith("o")) / tot, 3),
            "ch_sh_initial_pct": round(100.0 * sum(1 for w in ws if w.startswith(("C", "S"))) / tot, 3),
            "d_initial_pct": round(100.0 * sum(1 for w in ws if w.startswith("d")) / tot, 3),
            "y_initial_pct": round(100.0 * sum(1 for w in ws if w.startswith("y")) / tot, 3),
            "y_final_pct": round(100.0 * sum(1 for w in ws if w.endswith("y")) / tot, 3),
            "aiin_iin_final_pct": round(100.0 * sum(1 for w in ws if w.endswith(("N", "n"))) / tot, 3),
            "ol_or_al_ar_final_pct": round(100.0 * sum(1 for w in ws if w.endswith(("ol", "or", "al", "ar"))) / tot, 3),
            "mean_grapheme_len": round(sum(len(w) for w in ws) / tot, 3),
            "hapax_pct_within_set": round(100.0 * sum(1 for c in collections.Counter(ws).values() if c == 1) / max(1, len(set(ws))), 2),
        }

    prose_prof = prefix_profile(para_words_norm)
    label_prof = prefix_profile(label_words_norm)

    # Within-same-folio paired Red-Team control (comparing @P* vs @L* on the EXACT same folios!)
    same_page_p: list[str] = []
    same_page_l: list[str] = []
    currier_b_page_p: list[str] = []
    currier_b_page_l: list[str] = []
    func_set = {"daN", "ol", "Cedy", "Sedy", "aN", "Col", "or", "Cey", "qokEy", "qokEdy", "qokaN"}
    for fol in folios:
        pw_f, lw_f = [], []
        for loc in fol["loci"]:
            c_loc = loc["code"]
            ws_n = [collapse_eva_graphemes(w) for (w, _) in loc["tokens"]]
            if len(c_loc) >= 2 and c_loc[1] == "P":
                pw_f.extend(ws_n)
            elif len(c_loc) >= 2 and c_loc[1] == "L":
                lw_f.extend(ws_n)
        if pw_f and lw_f:
            same_page_p.extend(pw_f)
            same_page_l.extend(lw_f)
            if fol["L"] == "B":
                currier_b_page_p.extend(pw_f)
                currier_b_page_l.extend(lw_f)

    def pinch_stats(ws: list[str]) -> dict[str, float]:
        t = max(1, len(ws))
        return {
            "n": len(ws),
            "qo_pct": round(100.0 * sum(1 for w in ws if w.startswith("qo")) / t, 3),
            "o_bare_pct": round(100.0 * sum(1 for w in ws if w.startswith("o")) / t, 3),
            "CS_init_pct": round(100.0 * sum(1 for w in ws if w.startswith(("C", "S"))) / t, 3),
            "function_core_pct": round(100.0 * sum(1 for w in ws if w in func_set) / t, 3),
        }

    within_folio_pinch = {
        "within_same_folios_prose": pinch_stats(same_page_p),
        "within_same_folios_labels": pinch_stats(same_page_l),
        "within_currier_B_same_folios_prose": pinch_stats(currier_b_page_p),
        "within_currier_B_same_folios_labels": pinch_stats(currier_b_page_l),
    }

    # Exact words that are top-15 in Prose (@P*) vs their rate in Labels (@L*), and top Label words!
    p_cnt = collections.Counter(para_words_eva)
    l_cnt = collections.Counter(label_words_eva)
    prose_vs_label_top = []
    for w, c in p_cnt.most_common(12):
        p_rate = 100.0 * c / len(para_words_eva)
        l_rate = 100.0 * l_cnt[w] / max(1, len(label_words_eva))
        prose_vs_label_top.append({
            "word_eva": w,
            "prose_count": c,
            "prose_pct": round(p_rate, 3),
            "label_count": l_cnt[w],
            "label_pct": round(l_rate, 3),
            "prose_to_label_ratio_x": round(p_rate / max(0.01, l_rate), 2),
        })

    # Extract verbatim non-Voynich marginalia / crib notes documented inside ZL3b-n.txt!
    marginalia_notes: dict[str, list[str]] = collections.defaultdict(list)
    cur_f = ""
    with ZL_PATH.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            mf = re.match(r"^<(f[^>]+)>\s*<!\s*\$Q=", line)
            if mf:
                cur_f = mf.group(1)
            if cur_f in ("f1r", "f17r", "f66r", "f70v2", "f71r", "f72r1", "f73r", "f116v"):
                if line.startswith("#") or "<!" in line:
                    marginalia_notes[cur_f].append(line[:140])

    out = {
        "boustrophedon_and_vellum_flip_checks": {
            "odd_paragraph_lines": boustro_odd,
            "even_paragraph_lines": boustro_even,
            "recto_pages": dir_recto,
            "verso_pages": dir_verso,
        },
        "front_backwards_and_visual_mirror_reflection": {
            "visual_mirror_involution_exact_sigma2_id": involution_exact,
            "forward_6slot_waist_fit_pct": round(100.0 * forward_waist_fits / len(para_words_norm), 3),
            "naive_backwards_string_rev_6slot_fit_pct": round(100.0 * naive_rev_waist_fits / len(para_words_norm), 3),
            "visual_mirror_reflection_6slot_fit_pct": round(100.0 * mirror_spec_waist_fits / len(para_words_norm), 3),
            "naive_backwards_in_attested_vocab_token_pct": round(100.0 * naive_rev_in_vocab_toks / tot_ge3_toks, 3),
            "visual_mirror_in_attested_vocab_token_pct": round(100.0 * mirror_spec_in_vocab_toks / tot_ge3_toks, 3),
            "visual_mirror_gain_over_naive_reversal_x": round(mirror_spec_in_vocab_toks / max(1, naive_rev_in_vocab_toks), 3),
            "attested_visual_mirror_word_pairs": mirror_examples,
        },
        "author_coded_graphic_similarity_pools": {
            "classification_scope": "exploratory_author_defined_graphic_similarity_grouping_no_blind_multi_coder_assignment_or_inter_rater_kappa",
            "pool_A_cursive_vowel_minim_liquid_analogs_pct": round(100.0 * pool_a_cnt / tot_graphemes, 3),
            "pool_B_numeral_abbreviation_analogs_9_4_8_pct": round(100.0 * pool_b_cnt / tot_graphemes, 3),
            "pool_A_plus_B_combined_grapheme_share_pct": round(100.0 * (pool_a_cnt + pool_b_cnt) / tot_graphemes, 3),
            "pool_C_bench_and_gallows_graphemes_pct": round(100.0 * pool_c_cnt / tot_graphemes, 3),
            "q_followed_by_o_rate_pct": round(100.0 * qo_total / max(1, q_total), 3),
            "top_grapheme_positional_profiles": glyph_positional_table,
        },
        "negative_space_forbidden_holes": {
            "total_intra_word_bigrams": n_bg,
            "top_zero_or_nearzero_transitions": forbidden_holes[:16],
        },
        "speech_cadence_and_1400s_vernacular_comparison": {
            "voynich_ms408": voy_speech,
            "latin_pg218": lat_speech,
            "italian_dante_1320_pg1012": ita_speech,
            "german_pg7205": ger_speech,
            "french_pg798": fre_speech,
        },
        "pullable_threads_labels_vs_prose_and_marginalia": {
            "prose_tokens_n": len(para_words_norm),
            "standalone_label_tokens_n": len(label_words_norm),
            "prose_morphological_profile": prose_prof,
            "label_morphological_profile": label_prof,
            "top_prose_particles_in_labels": prose_vs_label_top,
            "top_standalone_labels_eva": l_cnt.most_common(15),
            "within_same_folio_red_team_pinch": within_folio_pinch,
            "zl3b_documented_marginalia_cribs": dict(marginalia_notes),
        },
    }

    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote Phase-2 forensics -> {OUT_JSON}")


if __name__ == "__main__":
    main()
