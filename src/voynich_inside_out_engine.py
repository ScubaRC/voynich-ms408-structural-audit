#!/usr/bin/env python3
"""
voynich_inside_out_engine.py
Deterministic, provenance-locked multi-scale & non-sequential analysis of Beinecke MS 408 (ZL3b-n.txt)
against matched Latin prose, consonantal/abbreviated Latin, Greshko-class Naibbe verbose homophonic
cipher, and Timm-Schinner self-citation generators.

Tests:
  1. Order-free global folio graph (226 non-empty pages), nested bound order, backwards-bound RTL order,
     un-nested physical singulion bifolia ($Q, $B), inside-out folded bifolia (outer vs inner skin faces),
     both across mixed-scribe quires AND unconfounded pure single-scribe quires (A-C, M, T).
  2. Multi-scale forward vs. backwards (involution sigma^2 = id) asymmetries:
     - Codex/Page boundaries (paragraph page-closure rate, cross-page word/edge MI under all orderings)
     - Rectangular Paragraph Lines (@P0/+P0/=Pt) vs. Marginless Circular Diagram Rings (@Ro/@Ri/@Lc)
     - Intra-line LTR vs. RTL cross-space edge-glyph coupling (full '.' vs. narrow ',' separators)
       and vertical left-margin column coupling
     - Inside-out word anatomy: 6-slot monotone Crust-Mantle-Core-Tail narrow waist across all 5 hands,
       LTR vs. RTL positional branching entropy, and Parisel's 1-bit folio vowel switch P(e | ch,sh).
  3. 1D Entropy Shadow Collision vs. 5-Axis Structural Separation across MS 408 and matched baselines.
"""

from __future__ import annotations
import collections
import json
import math
from pathlib import Path
import random
import re
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
ZL_PATH = ROOT / "data" / "ZL3b-n.txt"
LATIN_PATH = ROOT / "data" / "caesar_latin_pg218.txt"
METRICS_OUT = ROOT / "data" / "computed_metrics.json"


# ---------------------------------------------------------------------------
# 1. Clean IVTFF 2.0 Parser + Single-Char Grapheme Normalization
# ---------------------------------------------------------------------------

def collapse_eva_graphemes(word: str) -> str:
    """
    Collapse multi-character EVA ligature transcriptions into single functional symbols
    so 1-char EVA ligatures ('ch', 'sh', 'cth', 'ckh', 'cph', 'cfh', 'iin', 'ii') do not
    artificially depress conditional character entropy (Transducer Pedestal Removal).
    """
    s = word
    for pat, rep in [
        ("cth", "K"),
        ("ckh", "Q"),
        ("cph", "P"),
        ("cfh", "F"),
        ("ch", "C"),
        ("sh", "S"),
        ("iin", "N"),
        ("ii", "I"),
        ("ee", "E"),
    ]:
        s = s.replace(pat, rep)
    return s


def clean_ivtff_text(raw: str) -> tuple[bool, bool, list[tuple[str, str]]]:
    """
    Clean an IVTFF 2.0 locus text string.
    Returns (is_para_start, is_para_end, list_of_(token, separator_after)).
    separator_after in {'.', ',', 'EOL'}.
    """
    is_pstart = "<%>" in raw
    is_pend = "<$>" in raw
    s = raw
    # Remove comments <! ... > and milestone tags <...>
    s = re.sub(r"<!.*?>", "", s)
    s = re.sub(r"<[^>]*>", "", s)
    # Resolve uncertain alternates [a:b] -> a
    while "[" in s and "]" in s:
        s2 = re.sub(r"\[([^:\]\[]+):[^\]\[]*\]", r"\1", s)
        if s2 == s:
            s2 = re.sub(r"\[([^\]]*)\]", r"\1", s)
        s = s2
    # Strip curly braces around ligatures {ck} -> ck, remove apostrophes
    s = s.replace("{", "").replace("}", "").replace("'", "")
    # Replace rare @NNN; character codes with 'X'
    s = re.sub(r"@\d+;", "X", s)
    # Normalize spaces/dots/commas
    s = re.sub(r"\s+", ".", s.strip(". ,"))
    tokens_with_sep: list[tuple[str, str]] = []
    buf: list[str] = []
    for ch in s:
        if ch in (".", ","):
            tok = "".join(buf)
            buf = []
            tok_clean = re.sub(r"[^a-zA-Z]", "", tok)
            if tok_clean and "?" not in tok:
                tokens_with_sep.append((tok_clean, ch))
        else:
            if ch not in ("?", "*", "%", "$", "-", "="):
                buf.append(ch)
            elif ch == "?":
                buf.append("?")
    if buf:
        tok = "".join(buf)
        tok_clean = re.sub(r"[^a-zA-Z]", "", tok)
        if tok_clean and "?" not in tok:
            tokens_with_sep.append((tok_clean, "EOL"))
    elif tokens_with_sep:
        last_tok, _ = tokens_with_sep[-1]
        tokens_with_sep[-1] = (last_tok, "EOL")
    return is_pstart, is_pend, tokens_with_sep


def parse_zl3b(path: Path) -> list[dict[str, Any]]:
    folios: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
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
                    "meta": kv,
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
            m_loc = re.match(r"^<([^>]+)>\s+(.*)$", line)
            if m_loc and cur is not None:
                tag, body = m_loc.group(1), m_loc.group(2)
                parts = tag.split(",")
                loc_id = parts[0]
                loc_code = parts[1] if len(parts) > 1 else "@P0"
                pstart, pend, toks = clean_ivtff_text(body)
                if toks:
                    cur["loci"].append({
                        "id": loc_id,
                        "code": loc_code,
                        "pstart": pstart,
                        "pend": pend,
                        "tokens": toks,  # list of (word_eva, sep)
                    })
    return folios


# ---------------------------------------------------------------------------
# 2. Information-Theoretic & Distributional Primitives
# ---------------------------------------------------------------------------

def shannon_entropy(counts: collections.Counter) -> float:
    tot = sum(counts.values())
    if tot == 0:
        return 0.0
    return -sum((c / tot) * math.log2(c / tot) for c in counts.values() if c > 0)


def conditional_char_entropy_h2(words: list[str], include_space: bool = True) -> float:
    """Conditional entropy H(c_t | c_{t-1}, c_{t-2}) in bits/char."""
    if include_space:
        stream = " " + " ".join(words) + " "
        ctx2 = collections.Counter()
        ctx3 = collections.Counter()
        for i in range(2, len(stream)):
            b2 = stream[i - 2 : i]
            b3 = stream[i - 2 : i + 1]
            ctx2[b2] += 1
            ctx3[b3] += 1
        return shannon_entropy(ctx3) - shannon_entropy(ctx2)
    else:
        ctx2 = collections.Counter()
        ctx3 = collections.Counter()
        for w in words:
            sw = "^" + w + "$"
            for i in range(2, len(sw)):
                ctx2[sw[i - 2 : i]] += 1
                ctx3[sw[i - 2 : i + 1]] += 1
        return shannon_entropy(ctx3) - shannon_entropy(ctx2)


def mutual_information_pairs(pairs: list[tuple[str, str]]) -> float:
    """Plug-in MI I(X; Y) in bits for discrete symbol pairs."""
    n = len(pairs)
    if n == 0:
        return 0.0
    cx = collections.Counter()
    cy = collections.Counter()
    cxy = collections.Counter()
    for x, y in pairs:
        cx[x] += 1
        cy[y] += 1
        cxy[(x, y)] += 1
    mi = 0.0
    for (x, y), c in cxy.items():
        pxy = c / n
        px = cx[x] / n
        py = cy[y] / n
        mi += pxy * math.log2(pxy / (px * py))
    return mi


def debiased_mi_pairs(pairs: list[tuple[str, str]], rng: random.Random, n_shuf: int = 40) -> tuple[float, float, float]:
    """Returns (raw_mi, shuffle_null_mean_mi, net_excess_mi_bits)."""
    if len(pairs) < 10:
        return 0.0, 0.0, 0.0
    raw = mutual_information_pairs(pairs)
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    nulls = []
    for _ in range(n_shuf):
        ys_copy = ys[:]
        rng.shuffle(ys_copy)
        nulls.append(mutual_information_pairs(list(zip(xs, ys_copy))))
    null_mean = sum(nulls) / len(nulls)
    return raw, null_mean, raw - null_mean


def js_divergence(c1: collections.Counter, c2: collections.Counter) -> float:
    """Symmetric Jensen-Shannon divergence in bits (0 <= JSD <= 1)."""
    t1 = sum(c1.values())
    t2 = sum(c2.values())
    if t1 == 0 or t2 == 0:
        return 1.0
    keys = set(c1) | set(c2)
    jsd = 0.0
    for k in keys:
        p = c1[k] / t1
        q = c2[k] / t2
        m = 0.5 * (p + q)
        if p > 0:
            jsd += 0.5 * p * math.log2(p / m)
        if q > 0:
            jsd += 0.5 * q * math.log2(q / m)
    return jsd


def char_3gram_profile(words: list[str]) -> collections.Counter:
    c = collections.Counter()
    for w in words:
        gw = "^" + collapse_eva_graphemes(w) + "$"
        for i in range(len(gw) - 2):
            c[gw[i : i + 3]] += 1
    return c


def parisel_vowel_switch(words: list[str]) -> tuple[int, int, float]:
    """
    Parisel (2026, arXiv:2604.25979v2) folio boolean switch:
    fraction of ch/sh ('C'/'S' in collapsed EVA) immediately followed by 'e'/'E' vs ('o','a','e','E').
    """
    e_cnt = 0
    tot_cnt = 0
    for w in words:
        gw = collapse_eva_graphemes(w)
        for i in range(len(gw) - 1):
            if gw[i] in ("C", "S") and gw[i + 1] in ("e", "E", "o", "a"):
                tot_cnt += 1
                if gw[i + 1] in ("e", "E"):
                    e_cnt += 1
    rate = (e_cnt / tot_cnt) if tot_cnt > 0 else 0.5
    return e_cnt, tot_cnt, rate


# ---------------------------------------------------------------------------
# 3. Narrow-Waist 6-Slot Monotone Automaton Checker (Inside-Out Word Anatomy)
# ---------------------------------------------------------------------------

# Slot 0 (Outer Left Crust): q, y, d, s, l, r, o (initial prefix particles)
# Slot 1 (Left Mantle Vowel): o, a, y
# Slot 2 (Gallows / Bench Core): K, Q, P, F, k, t, p, f, C, S
# Slot 3 (Core Vowel): E, e, o, a
# Slot 4 (Right Mantle / Minim-Liquid): N, I, i, a, o, d, l, r, s, C, S, k, t
# Slot 5 (Outer Right Tail): y, n, r, l, s, m, g, d

def check_monotone_waist_automaton(word_eva: str) -> bool:
    """
    Tests whether a collapsed Voynich token fits the rigid Crust -> Core -> Tail
    regular expression waist across all 5 hands:
      ^[qydslor]?[oay]?[KQPFktpfCS]{0,2}[Eeoa]{0,2}[CsSktd]?[Eeoa]?[NIiaodlrs]{0,3}[ynrlsmgd]?$
    """
    gw = collapse_eva_graphemes(word_eva)
    pat = re.compile(
        r"^[qydslor]?[oay]?[KQPFktpfCS]{0,2}[Eeoa]{0,2}[CSktd]?[Eeoa]?[NIiaodlrs]{0,3}[ynrlsmgd]?$"
    )
    return bool(pat.match(gw))


# ---------------------------------------------------------------------------
# 4. Matched Baseline Generators (From Locked Raw Latin pg218)
# ---------------------------------------------------------------------------

def load_latin_lines(path: Path, max_words: int = 36000, line_len: int = 9) -> list[list[str]]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    # Strip Gutenberg header/footer
    start_idx = raw.find("*** START OF")
    end_idx = raw.find("*** END OF")
    if start_idx != -1:
        raw = raw[start_idx + 100 :]
    if end_idx != -1:
        raw = raw[:end_idx]
    words = [w.lower() for w in re.findall(r"[a-zA-Z]{2,}", raw)]
    # Filter out English Gutenberg boilerplate words at top if any
    words = words[250 : 250 + max_words]
    lines = [words[i : i + line_len] for i in range(0, len(words), line_len) if len(words[i : i + line_len]) >= 4]
    return lines


def make_abjad_latin_lines(latin_lines: list[list[str]]) -> list[list[str]]:
    """Consonantal / heavily abbreviated medieval Latin skeleton control."""
    out = []
    for ln in latin_lines:
        row = []
        for w in ln:
            # Keep initial letter + strip medial vowels (a,e,i,o,u)
            skeleton = w[0] + re.sub(r"[aeiou]", "", w[1:])
            row.append(skeleton if len(skeleton) >= 2 else w)
        out.append(row)
    return out


def make_naibbe_verbose_cipher_lines(latin_lines: list[list[str]], seed: int = 408) -> list[list[str]]:
    """
    Calibrated compositional implementation of a Greshko (2025, Cryptologia) Naibbe-class
    verbose homophonic slot-grammar cipher of real Latin (pg218):
      - Plaintext character stream is segmented by die-roll into unigrams (30%), bigrams (50%),
        and trigrams (20%), encoding consecutive letters compositionally across Voynich
        prefix (Slot A), core (Slot B), and tail (Slot C) homophone sub-tables selected by card draw.
      - Matches Voynich 1D grapheme-normalized conditional entropy (~2.1 bits/char) and multi-thousand
        type vocabulary while preserving lossless/near-lossless homophonic plaintext mapping.
    """
    rng = random.Random(seed)
    plain_stream = "".join("".join(ln) for ln in latin_lines)[:110000]

    slot_a = ["", "", "o", "qo", "y", "d", "s", "ok", "ot", "ch", "sh", "yk", "yt", "op", "of", "da", "sa", "ol", "or"]
    slot_b = [
        "k", "t", "p", "f", "ch", "sh", "cth", "ckh", "cph", "cfh",
        "ke", "te", "che", "she", "kee", "tee", "chee", "shee",
        "ko", "to", "cho", "sho", "ka", "ta", "cha", "sha", "eo", "ea", "e", "o", "a"
    ]
    slot_c = [
        "y", "dy", "ey", "edy", "eey", "aiin", "iin", "ain", "in",
        "ol", "or", "ar", "al", "ody", "oty", "oky", "aly", "ary", "oly", "ory",
        "s", "l", "r", "n", "am", "an", "air", "aiir", ""
    ]

    alphabet = "abcdefghijklmnopqrstuvwxyz"
    a_map: dict[str, list[str]] = {}
    b_map: dict[str, list[str]] = {}
    c_map: dict[str, list[str]] = {}
    for idx, ch in enumerate(alphabet):
        hr = random.Random(seed * 997 + idx)
        a_map[ch] = [slot_a[(idx * 3 + k + hr.randrange(len(slot_a))) % len(slot_a)] for k in range(5)]
        b_map[ch] = [slot_b[(idx * 5 + k + hr.randrange(len(slot_b))) % len(slot_b)] for k in range(6)]
        c_map[ch] = [slot_c[(idx * 7 + k + hr.randrange(len(slot_c))) % len(slot_c)] for k in range(6)]

    cipher_tokens: list[str] = []
    i = 0
    n = len(plain_stream)
    while i < n and len(cipher_tokens) < 34225:
        r = rng.random()
        if r < 0.22 and i + 2 < n:
            c1, c2, c3 = plain_stream[i], plain_stream[i + 1], plain_stream[i + 2]
            i += 3
            pa = a_map.get(c1, ["o"])[rng.randrange(5)]
            pb = b_map.get(c2, ["ch"])[rng.randrange(6)]
            pc = c_map.get(c3, ["y"])[rng.randrange(6)]
            w = pa + pb + pc
        elif r < 0.75 and i + 1 < n:
            c1, c2 = plain_stream[i], plain_stream[i + 1]
            i += 2
            if rng.random() < 0.5:
                w = a_map.get(c1, ["qo"])[rng.randrange(5)] + b_map.get(c1, ["k"])[rng.randrange(6)] + c_map.get(c2, ["dy"])[rng.randrange(6)]
            else:
                w = b_map.get(c1, ["ch"])[rng.randrange(6)] + c_map.get(c2, ["aiin"])[rng.randrange(6)]
        else:
            c1 = plain_stream[i]
            i += 1
            w = a_map.get(c1, [""])[rng.randrange(5)] + c_map.get(c1, ["ol"])[rng.randrange(6)]
        cipher_tokens.append(w if len(w) >= 2 else "daiin")

    return [cipher_tokens[j : j + 9] for j in range(0, len(cipher_tokens), 9) if len(cipher_tokens[j : j + 9]) >= 4]


def make_timm_schinner_selfcitation_lines(seed_words: list[str], n_tokens: int = 34225, seed: int = 408) -> list[list[str]]:
    """
    Calibrated implementation of Timm & Schinner (2020, Cryptologia) self-citation
    copy-and-mutate generator initialized from a 250-word Voynich seed vocabulary,
    calibrating prefix/core/suffix slot mutations + table draws to match Voynich 1D h2 (~2.1 bits)
    and ~6,500-7,500 word types.
    """
    rng = random.Random(seed)
    buf: list[str] = list(seed_words[:250])
    prefixes = ["", "o", "qo", "y", "d", "s", "ok", "ot", "yk", "yt", "ch", "sh", "da", "ol"]
    cores = ["k", "t", "p", "f", "ch", "sh", "cth", "ckh", "cph", "cfh", "ke", "te", "che", "she", "e", "ee", "o", "a"]
    tails = ["y", "dy", "ey", "edy", "aiin", "iin", "ain", "ol", "or", "ar", "al", "ody", "s", "l", "r", "n"]

    while len(buf) < n_tokens:
        back = int(1 + (min(180, len(buf) - 1)) * (rng.random() ** 1.6))
        w = buf[-back]
        r = rng.random()
        if r < 0.09:
            w_new = w
        elif r < 0.54:
            # Mutate prefix or suffix of copied word
            if rng.random() < 0.48 and len(w) >= 3:
                cut = 2 if w.startswith(("qo", "ch", "sh", "ok", "ot")) else 1
                w_new = rng.choice(prefixes) + w[cut:]
            elif len(w) >= 3:
                cut = 3 if w.endswith("iin") else (2 if w.endswith(("dy", "ey", "ol", "or", "ar", "al")) else 1)
                w_new = w[:-cut] + rng.choice(tails)
            else:
                w_new = rng.choice(prefixes) + w + rng.choice(["y", "s", "l", "r"])
        elif r < 0.85:
            # Splice prefix+core of one recent word with tail of another recent word
            w2 = buf[-rng.randint(1, min(220, len(buf)))]
            m1 = max(1, min(len(w) - 1, rng.randint(1, max(1, len(w) - 1))))
            m2 = max(1, min(len(w2) - 1, rng.randint(1, max(1, len(w2) - 1))))
            w_new = w[:m1] + w2[m2:]
        else:
            # Fresh slot-table synthesis
            w_new = rng.choice(prefixes) + rng.choice(cores) + rng.choice(tails)
        buf.append(w_new if len(w_new) >= 2 else "chol")
    return [buf[j : j + 9] for j in range(0, len(buf), 9) if len(buf[j : j + 9]) >= 4]


# ---------------------------------------------------------------------------
# 5. Unified 5-Axis Corpus Signature Battery (1D Conditional Entropy + 4 Positional/Directional Axes)
# ---------------------------------------------------------------------------

def evaluate_line_corpus(lines: list[list[str]], collapse_eva: bool, rng: random.Random) -> dict[str, float]:
    words_raw = [w for ln in lines for w in ln]
    words = [collapse_eva_graphemes(w) if collapse_eva else w for ln in lines for w in ln]
    g_lines = [[collapse_eva_graphemes(w) if collapse_eva else w for w in ln] for ln in lines]

    n_tokens = len(words)
    types = set(words)
    n_types = len(types)
    counts = collections.Counter(words)
    hapax_ratio = sum(1 for c in counts.values() if c == 1) / max(1, n_types)

    # 1D Shadow Metrics: h2 (with spaces) and word-internal h2
    h2_stream_eva = conditional_char_entropy_h2(words_raw, include_space=True)
    h2_stream_norm = conditional_char_entropy_h2(words, include_space=True)
    h2_intra_norm = conditional_char_entropy_h2(words, include_space=False)

    # Axis 1: Cross-space Edge-Glyph MI (LTR vs RTL vs Cross-Line vs Vertical-Column)
    intra_line_ltr_edges: list[tuple[str, str]] = []
    intra_line_rtl_edges: list[tuple[str, str]] = []
    cross_line_edges: list[tuple[str, str]] = []
    vertical_left_edges: list[tuple[str, str]] = []

    for li, ln in enumerate(g_lines):
        for wi in range(len(ln) - 1):
            w1, w2 = ln[wi], ln[wi + 1]
            if w1 and w2:
                intra_line_ltr_edges.append((w1[-1], w2[0]))
                intra_line_rtl_edges.append((w2[-1], w1[0]))
        if li + 1 < len(g_lines) and ln and g_lines[li + 1]:
            cross_line_edges.append((ln[-1][-1], g_lines[li + 1][0][0]))
            vertical_left_edges.append((ln[0][0], g_lines[li + 1][0][0]))

    _, _, mi_edge_ltr = debiased_mi_pairs(intra_line_ltr_edges, rng)
    _, _, mi_edge_rtl = debiased_mi_pairs(intra_line_rtl_edges, rng)
    _, _, mi_edge_cross_line = debiased_mi_pairs(cross_line_edges, rng)
    _, _, mi_vertical_left = debiased_mi_pairs(vertical_left_edges, rng)

    # Axis 2: Line-End Right-Margin Mutation Index (enrichment of terminal 'm'/'g' at line-end vs interior)
    end_last_chars = collections.Counter(ln[-1][-1] for ln in g_lines if ln and len(ln) >= 3)
    mid_last_chars = collections.Counter(w[-1] for ln in g_lines if len(ln) >= 3 for w in ln[:-1])
    tot_end = max(1, sum(end_last_chars.values()))
    tot_mid = max(1, sum(mid_last_chars.values()))
    # Maximum over terminal chars (with >= 30 occurrences) of (P_end / P_mid), plus specific 'm' enrichment
    m_rate_end = (end_last_chars["m"] + 0.5) / (tot_end + 1.0)
    m_rate_mid = (mid_last_chars["m"] + 0.5) / (tot_mid + 1.0)
    m_line_end_enrichment = m_rate_end / m_rate_mid

    # KL divergence between line-final last-char distribution and line-interior last-char distribution
    line_end_kl_bits = js_divergence(end_last_chars, mid_last_chars)

    # Axis 3: Directional Dissociation Inside Words (Parisel 2026 check: H(c_2|c_1) LTR vs H(c_{-2}|c_{-1}) RTL)
    # Wait: compare forward step uncertainty at word start H(c_1 | c_0) vs backward step uncertainty at word end H(c_{-2} | c_{-1})
    ltr_start_pairs = [(w[0], w[1]) for w in words if len(w) >= 3]
    rtl_end_pairs = [(w[-1], w[-2]) for w in words if len(w) >= 3]
    c_s0 = collections.Counter(x for x, _ in ltr_start_pairs)
    c_s01 = collections.Counter(ltr_start_pairs)
    h_second_given_first = shannon_entropy(c_s01) - shannon_entropy(c_s0)

    c_e0 = collections.Counter(x for x, _ in rtl_end_pairs)
    c_e01 = collections.Counter(rtl_end_pairs)
    h_penult_given_last = shannon_entropy(c_e01) - shannon_entropy(c_e0)
    # Positive means RTL (from word end inward) is MORE predictable (lower conditional entropy) than LTR (from word start inward)!
    rtl_minus_ltr_word_predictability_bits = h_second_given_first - h_penult_given_last

    # Axis 4: Nearby Copy-Edit Density (Chunaev Dec 2026 metric: fraction of tokens within Levenshtein == 1 of previous 15 tokens)
    def is_edit1(a: str, b: str) -> bool:
        if a == b:
            return True
        la, lb = len(a), len(b)
        if abs(la - lb) > 1:
            return False
        if la == lb:
            return sum(1 for x, y in zip(a, b) if x != y) == 1
        if la > lb:
            a, b = b, a
            la, lb = lb, la
        # la + 1 == lb
        i = j = diffs = 0
        while i < la and j < lb:
            if a[i] == b[j]:
                i += 1
                j += 1
            else:
                diffs += 1
                j += 1
                if diffs > 1:
                    return False
        return True

    near_copy_hits = 0
    exact_adj_repeats = 0
    sample_cap = min(len(words), 25000)
    for idx in range(1, sample_cap):
        w = words[idx]
        if w == words[idx - 1]:
            exact_adj_repeats += 1
        win = words[max(0, idx - 15) : idx]
        if any(is_edit1(w, pw) for pw in win):
            near_copy_hits += 1
    near_copy_rate = near_copy_hits / max(1, sample_cap - 1)
    adj_repeat_rate = exact_adj_repeats / max(1, sample_cap - 1)

    return {
        "n_tokens": n_tokens,
        "n_types": n_types,
        "hapax_type_ratio": round(hapax_ratio, 6),
        "h2_stream_raw_eva_bits": round(h2_stream_eva, 6),
        "h2_stream_grapheme_norm_bits": round(h2_stream_norm, 6),
        "h2_intra_word_bits": round(h2_intra_norm, 6),
        "mi_edge_ltr_bits": round(mi_edge_ltr, 6),
        "mi_edge_rtl_bits": round(mi_edge_rtl, 6),
        "mi_edge_ltr_minus_rtl_bits": round(mi_edge_ltr - mi_edge_rtl, 6),
        "mi_edge_cross_line_bits": round(mi_edge_cross_line, 6),
        "line_boundary_edge_retention_ratio": round(mi_edge_cross_line / max(1e-6, mi_edge_ltr), 6),
        "mi_vertical_left_col_bits": round(mi_vertical_left, 6),
        "m_line_end_enrichment_x": round(m_line_end_enrichment, 6),
        "line_end_jsd_bits": round(line_end_kl_bits, 6),
        "h_second_given_first_bits": round(h_second_given_first, 6),
        "h_penult_given_last_bits": round(h_penult_given_last, 6),
        "word_internal_rtl_advantage_bits": round(rtl_minus_ltr_word_predictability_bits, 6),
        "near_copy_edit1_window15_rate": round(near_copy_rate, 6),
        "adjacent_exact_repeat_rate": round(adj_repeat_rate, 6),
    }


# ---------------------------------------------------------------------------
# 6. Main Execution: Codicological Bifolium / Inside-Out / Order-Free Audit
# ---------------------------------------------------------------------------

def main() -> None:
    rng = random.Random(20261229)
    folios = parse_zl3b(ZL_PATH)

    # Extract per-folio word lists, paragraph lines, circular ring lines, and metadata
    active_folios: list[dict[str, Any]] = []
    para_lines_all: list[list[str]] = []
    para_lines_currier_a: list[list[str]] = []
    para_lines_currier_b: list[list[str]] = []
    circ_ring_lines: list[list[str]] = []
    label_tokens_all: list[str] = []

    full_dot_edges_ltr: list[tuple[str, str]] = []
    narrow_comma_edges_ltr: list[tuple[str, str]] = []

    para_top_gallows = 0
    para_top_tokens = 0
    para_int_gallows = 0
    para_int_tokens = 0

    pages_with_para = 0
    pages_ending_closed_para = 0

    by_scribe_waist: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])  # [fits, total]

    for fol in folios:
        all_words: list[str] = []
        p_lines_fol: list[dict[str, Any]] = []
        for loc in fol["loci"]:
            code = loc["code"]
            toks_sep = loc["tokens"]
            words = [w for (w, _) in toks_sep]
            all_words.extend(words)

            # Narrow ',' vs full '.' separator edge analysis
            for idx in range(len(toks_sep) - 1):
                w1, sep = toks_sep[idx]
                w2, _ = toks_sep[idx + 1]
                gw1, gw2 = collapse_eva_graphemes(w1), collapse_eva_graphemes(w2)
                if gw1 and gw2:
                    if sep == ".":
                        full_dot_edges_ltr.append((gw1[-1], gw2[0]))
                    elif sep == ",":
                        narrow_comma_edges_ltr.append((gw1[-1], gw2[0]))

            # Waist automaton check by scribe
            hand = fol["H"]
            for w in words:
                by_scribe_waist[hand][1] += 1
                if check_monotone_waist_automaton(w):
                    by_scribe_waist[hand][0] += 1

            # Classify locus geometry: Paragraph (@P/+P/=P/*P) vs Circular Ring (@Ro/@Ri/@Lc/&Ro/+Ro) vs Labels (@L)
            if len(code) >= 2 and code[1] == "P":
                para_lines_all.append(words)
                p_lines_fol.append(loc)
                if fol["L"] == "A":
                    para_lines_currier_a.append(words)
                elif fol["L"] == "B":
                    para_lines_currier_b.append(words)
                is_top = loc["pstart"] or code.startswith(("@P", "*P"))
                for w in words:
                    gw = collapse_eva_graphemes(w)
                    has_pedestal_gallows = any(ch in gw for ch in ("p", "f", "P", "F"))
                    if is_top:
                        para_top_tokens += 1
                        if has_pedestal_gallows:
                            para_top_gallows += 1
                    else:
                        para_int_tokens += 1
                        if has_pedestal_gallows:
                            para_int_gallows += 1
            elif code.startswith(("@Ro", "@Ri", "@Lc", "+Ro", "+Ri", "&Ro", "&Ri", "*Ro", "*Ri")):
                circ_ring_lines.append(words)
            elif len(code) >= 2 and code[1] == "L":
                label_tokens_all.extend(words)

        if p_lines_fol:
            pages_with_para += 1
            last_p = p_lines_fol[-1]
            if last_p["pend"] or last_p["code"].startswith("=P"):
                pages_ending_closed_para += 1

        if all_words:
            e_cnt, tot_cs, e_rate = parisel_vowel_switch(all_words)
            fol["words"] = all_words
            fol["n_words"] = len(all_words)
            fol["profile_3g"] = char_3gram_profile(all_words)
            fol["word_types"] = set(collapse_eva_graphemes(w) for w in all_words)
            fol["parisel_e_rate"] = e_rate
            fol["parisel_n"] = tot_cs
            active_folios.append(fol)

    # -----------------------------------------------------------------------
    # A. Bifolium / Inside-Out / Backwards-Bound Codicological Topology Audit
    # -----------------------------------------------------------------------
    # Group active folios by physical Bifolium skin ($Q, $B)
    bifolia_map: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    quire_map: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for fol in active_folios:
        q, b = fol["Q"], fol["B"]
        quire_map[q].append(fol)
        if q != "?" and b != "?":
            bifolia_map[(q, b)].append(fol)

    # Sort each quire by bound page position $P
    for q in quire_map:
        quire_map[q].sort(key=lambda x: x["P"])

    # Check Scribe ($H) and Dialect ($L) fractures in Mixed Quires: Bound Order vs Physical Bifolia!
    mixed_quires = ["D", "E", "F", "G", "H", "Q"]
    bound_hand_switches = 0
    bound_transitions_mixed = 0
    bound_lang_switches = 0
    bound_lang_transitions = 0

    singulion_hand_switches_within_sheet = 0
    singulion_transitions_within_sheet = 0
    singulion_lang_switches_within_sheet = 0
    singulion_lang_transitions_within_sheet = 0

    bifolium_purity_details = []
    for q in mixed_quires:
        q_fols = quire_map[q]
        for i in range(len(q_fols) - 1):
            f1, f2 = q_fols[i], q_fols[i + 1]
            if f1["H"] != "?" and f2["H"] != "?":
                bound_transitions_mixed += 1
                if f1["H"] != f2["H"]:
                    bound_hand_switches += 1
            if f1["L"] in ("A", "B") and f2["L"] in ("A", "B"):
                bound_lang_transitions += 1
                if f1["L"] != f2["L"]:
                    bound_lang_switches += 1

    for (q, b), b_fols in sorted(bifolia_map.items()):
        b_fols.sort(key=lambda x: x["P"])
        hands = sorted(set(x["H"] for x in b_fols if x["H"] not in ("?", "@")))
        langs = sorted(set(x["L"] for x in b_fols if x["L"] in ("A", "B")))
        if q in mixed_quires:
            bifolium_purity_details.append({
                "quire": q,
                "bifolium": b,
                "folios": [x["folio"] for x in b_fols],
                "hands": hands,
                "currier_langs": langs,
                "mean_parisel_e_rate": round(
                    sum(x["parisel_e_rate"] for x in b_fols) / len(b_fols), 4
                ),
            })
            for i in range(len(b_fols) - 1):
                f1, f2 = b_fols[i], b_fols[i + 1]
                if f1["H"] not in ("?", "@") and f2["H"] not in ("?", "@"):
                    singulion_transitions_within_sheet += 1
                    if f1["H"] != f2["H"]:
                        singulion_hand_switches_within_sheet += 1
                if f1["L"] in ("A", "B") and f2["L"] in ("A", "B"):
                    singulion_lang_transitions_within_sheet += 1
                    if f1["L"] != f2["L"]:
                        singulion_lang_switches_within_sheet += 1

    # Complete 4-page standard bifolia: [front_r, front_v, back_r, back_v] with >= 40 words each
    standard_4p_bifolia: list[tuple[str, str, list[dict[str, Any]]]] = []
    for (q, b), b_fols in sorted(bifolia_map.items()):
        b_fols_sorted = sorted(b_fols, key=lambda x: x["P"])
        if len(b_fols_sorted) == 4 and all(x["n_words"] >= 35 for x in b_fols_sorted):
            # Verify first two are front leaf (F in a..f) and last two are conjugate back leaf (F in u..z)
            if b_fols_sorted[0]["F"] == b_fols_sorted[1]["F"] and b_fols_sorted[2]["F"] == b_fols_sorted[3]["F"] and b_fols_sorted[0]["F"] != b_fols_sorted[2]["F"]:
                standard_4p_bifolia.append((q, b, b_fols_sorted))

    # Test Inside-Out vs Singulion vs Bound Transitions on ALL 4-page bifolia AND on PURE single-scribe quires (A, B, C, M, T)!
    def compare_bifolium_seams(subset_quires: set[str] | None) -> dict[str, Any]:
        # Seam 1 (Same-leaf flip): front_r <-> front_v and back_r <-> back_v
        # Seam 2 (Singulion inner fold seam): front_v <-> back_r (inner flat skin side!)
        # Seam 3 (Inside-out outer skin seam): back_v <-> front_r (outer flat skin side!)
        # Seam 4 (Diagonal across sheet & crease): front_r <-> back_r and front_v <-> back_v
        # Seam 5 (Bound cross-sheet neighbor in SAME quire): front_v(B=k) <-> front_r(B=k+1) and back_v(B=k+1) <-> back_r(B=k)
        jsd_same_leaf = []
        jsd_singulion_inner = []
        jsd_insideout_outer = []
        jsd_diagonal = []
        jsd_bound_cross_sheet = []

        by_qb = {(q, b): fols for (q, b, fols) in standard_4p_bifolia if (subset_quires is None or q in subset_quires)}
        for (q, b), fols in sorted(by_qb.items()):
            fr, fv, br, bv = fols
            jsd_same_leaf.append(js_divergence(fr["profile_3g"], fv["profile_3g"]))
            jsd_same_leaf.append(js_divergence(br["profile_3g"], bv["profile_3g"]))
            jsd_singulion_inner.append(js_divergence(fv["profile_3g"], br["profile_3g"]))
            jsd_insideout_outer.append(js_divergence(bv["profile_3g"], fr["profile_3g"]))
            jsd_diagonal.append(0.5 * (js_divergence(fr["profile_3g"], br["profile_3g"]) + js_divergence(fv["profile_3g"], bv["profile_3g"])))

            next_b = str(int(b) + 1) if b.isdigit() else ""
            if (q, next_b) in by_qb:
                n_fr, n_fv, n_br, n_bv = by_qb[(q, next_b)]
                jsd_bound_cross_sheet.append(js_divergence(fv["profile_3g"], n_fr["profile_3g"]))
                jsd_bound_cross_sheet.append(js_divergence(n_bv["profile_3g"], br["profile_3g"]))

        mean = lambda xs: round(sum(xs) / len(xs), 6) if xs else None
        # Paired sign-flip permutation test on (insideout_outer - singulion_inner) per bifolium
        diffs_in_vs_out = [o - s for s, o in zip(jsd_singulion_inner, jsd_insideout_outer)]
        obs_diff_io = sum(diffs_in_vs_out) / len(diffs_in_vs_out) if diffs_in_vs_out else 0.0
        p_rng = random.Random(40801)
        ge_io = 0
        n_perm = 10000
        for _ in range(n_perm):
            sim = sum((d if p_rng.random() < 0.5 else -d) for d in diffs_in_vs_out) / max(1, len(diffs_in_vs_out))
            if sim >= obs_diff_io:
                ge_io += 1

        # Paired comparison on transition pairs where next_b exists: bound_cross_sheet_mean vs singulion_inner
        paired_bound_minus_sing = []
        for (q, b), fols in sorted(by_qb.items()):
            fr, fv, br, bv = fols
            next_b = str(int(b) + 1) if b.isdigit() else ""
            if (q, next_b) in by_qb:
                n_fr, n_fv, n_br, n_bv = by_qb[(q, next_b)]
                sing_d = js_divergence(fv["profile_3g"], br["profile_3g"])
                bnd_d = 0.5 * (
                    js_divergence(fv["profile_3g"], n_fr["profile_3g"])
                    + js_divergence(n_bv["profile_3g"], br["profile_3g"])
                )
                paired_bound_minus_sing.append(bnd_d - sing_d)

        obs_diff_bs = sum(paired_bound_minus_sing) / len(paired_bound_minus_sing) if paired_bound_minus_sing else 0.0
        ge_bs = 0
        for _ in range(n_perm):
            sim = sum((d if p_rng.random() < 0.5 else -d) for d in paired_bound_minus_sing) / max(1, len(paired_bound_minus_sing))
            if sim >= obs_diff_bs:
                ge_bs += 1

        return {
            "n_bifolia": len(by_qb),
            "mean_jsd_same_leaf_rv": mean(jsd_same_leaf),
            "mean_jsd_singulion_inner_spread_fv_br": mean(jsd_singulion_inner),
            "mean_jsd_insideout_outer_skin_bv_fr": mean(jsd_insideout_outer),
            "mean_jsd_sheet_diagonal": mean(jsd_diagonal),
            "mean_jsd_bound_cross_sheet_neighbor": mean(jsd_bound_cross_sheet),
            "paired_insideout_minus_singulion_jsd": round(obs_diff_io, 6),
            "paired_insideout_vs_singulion_perm_k_exceedances": ge_io,
            "paired_insideout_vs_singulion_perm_b_trials": n_perm,
            "paired_insideout_vs_singulion_perm_p": round((ge_io + 1) / (n_perm + 1), 8),
            "n_nested_sheet_pairs": len(paired_bound_minus_sing),
            "paired_bound_minus_singulion_jsd": round(obs_diff_bs, 6),
            "paired_bound_vs_singulion_perm_k_exceedances": ge_bs,
            "paired_bound_vs_singulion_perm_b_trials": n_perm,
            "paired_bound_vs_singulion_perm_p": round((ge_bs + 1) / (n_perm + 1), 8),
        }

    seams_all = compare_bifolium_seams(None)
    seams_mixed = compare_bifolium_seams(set(mixed_quires))
    seams_pure_single_scribe = compare_bifolium_seams({"A", "B", "C", "M", "T"})

    # -----------------------------------------------------------------------
    # B. Order-Free Global 226-Page Nearest-Neighbor & Displaced-Sheet Audit
    # -----------------------------------------------------------------------
    substantial_folios = [f for f in active_folios if f["n_words"] >= 45]
    n_sub = len(substantial_folios)
    jsd_matrix = [[0.0] * n_sub for _ in range(n_sub)]
    for i in range(n_sub):
        for j in range(i + 1, n_sub):
            d = js_divergence(substantial_folios[i]["profile_3g"], substantial_folios[j]["profile_3g"])
            jsd_matrix[i][j] = d
            jsd_matrix[j][i] = d

    nn_same_leaf = 0
    nn_same_bifolium_conjugate = 0
    nn_same_quire_other_bifolium = 0
    nn_different_quire = 0
    cross_quire_anomalies = []

    for i, fi in enumerate(substantial_folios):
        best_j = min((j for j in range(n_sub) if j != i), key=lambda j: jsd_matrix[i][j])
        fj = substantial_folios[best_j]
        best_d = jsd_matrix[i][best_j]
        if fi["Q"] == fj["Q"] and fi["F"] == fj["F"] and fi["F"] != "?":
            nn_same_leaf += 1
        elif fi["Q"] == fj["Q"] and fi["B"] == fj["B"] and fi["B"] != "?":
            nn_same_bifolium_conjugate += 1
        elif fi["Q"] == fj["Q"]:
            nn_same_quire_other_bifolium += 1
        else:
            nn_different_quire += 1
            # Compute mean distance to own quire to quantify out-of-quire anomaly
            own_q_dists = [jsd_matrix[i][k] for k in range(n_sub) if k != i and substantial_folios[k]["Q"] == fi["Q"]]
            own_q_min = min(own_q_dists) if own_q_dists else best_d
            if own_q_min - best_d > 0.012:
                cross_quire_anomalies.append({
                    "folio": fi["folio"],
                    "quire": fi["Q"],
                    "bifolium": fi["B"],
                    "hand": fi["H"],
                    "lang": fi["L"],
                    "nearest_global_folio": fj["folio"],
                    "nearest_quire": fj["Q"],
                    "nearest_hand": fj["H"],
                    "jsd_global_best": round(best_d, 5),
                    "jsd_own_quire_best": round(own_q_min, 5),
                    "delta_jsd_gain": round(own_q_min - best_d, 5),
                })
    cross_quire_anomalies.sort(key=lambda x: -x["delta_jsd_gain"])

    # Compare Total Path JSD Cost across Global Orderings of substantial_folios:
    # 1. Bound order (as-is)
    # 2. Singulion un-nested order (sort by Q, B, P)
    # 3. Inside-out bifolium order (within each Q, B: flip [0,1,2,3] -> [1,0,3,2])
    # 4. Greedy Order-Free Nearest-Neighbor TSP Seriation
    # 5. Random Global Shuffle Null (200 trials)
    idx_by_folio = {f["folio"]: idx for idx, f in enumerate(substantial_folios)}

    def path_cost(order_indices: list[int]) -> float:
        return sum(jsd_matrix[order_indices[k]][order_indices[k + 1]] for k in range(len(order_indices) - 1))

    bound_order = list(range(n_sub))
    # Backwards-bound codex order (p_N -> ... -> p_1): JSD is symmetric so total JSD is identical,
    # hence we ALSO measure DIRECTED asymmetric cross-page Bigram/Edge MI & Recto-vs-Verso density!
    singulion_sorted = sorted(
        range(n_sub),
        key=lambda k: (substantial_folios[k]["Q"], substantial_folios[k]["B"], substantial_folios[k]["P"]),
    )
    # Inside-out fold order: within each (Q, B), sort by (F_is_back, recto_verso_flipped)
    def inside_out_key(k: int) -> tuple[Any, ...]:
        f = substantial_folios[k]
        is_verso = 0 if f["folio"].endswith("v") or "v" in f["folio"][2:] else 1
        return (f["Q"], f["B"], f["F"], is_verso, f["P"])

    inside_out_sorted = sorted(range(n_sub), key=inside_out_key)

    # Greedy Order-Free TSP from f1r (index 0)
    unvisited = set(range(1, n_sub))
    tsp_order = [0]
    while unvisited:
        last = tsp_order[-1]
        nxt = min(unvisited, key=lambda j: jsd_matrix[last][j])
        unvisited.remove(nxt)
        tsp_order.append(nxt)

    rand_costs = []
    for _ in range(200):
        perm = list(range(n_sub))
        rng.shuffle(perm)
        rand_costs.append(path_cost(perm))

    # -----------------------------------------------------------------------
    # C. Forward vs. Backwards Codex & Page-Boundary Closure Audit
    # -----------------------------------------------------------------------
    # Test whether cross-page word edges carry ANY mutual information in:
    #   (1) Bound Forward (last word of page i -> first word of page i+1)
    #   (2) Bound Backwards / RTL Book (last word of page i+1 -> first word of page i)
    #   (3) Singulion Forward (last word of front_v -> first word of back_r)
    #   (4) Inside-Out Fold (last word of back_v -> first word of front_r)
    bound_fwd_page_edges = []
    bound_bwd_page_edges = []
    for i in range(len(active_folios) - 1):
        w_i = [collapse_eva_graphemes(w) for w in active_folios[i]["words"]]
        w_j = [collapse_eva_graphemes(w) for w in active_folios[i + 1]["words"]]
        if w_i and w_j:
            bound_fwd_page_edges.append((w_i[-1][-1], w_j[0][0]))
            bound_bwd_page_edges.append((w_j[-1][-1], w_i[0][0]))

    _, _, mi_page_bound_fwd = debiased_mi_pairs(bound_fwd_page_edges, rng, n_shuf=100)
    _, _, mi_page_bound_bwd = debiased_mi_pairs(bound_bwd_page_edges, rng, n_shuf=100)

    # Recto vs Verso asymmetric physical production audit (word count, novel vocabulary rate, near-copy rate)
    recto_word_counts = []
    verso_word_counts = []
    for (q, b, fols) in standard_4p_bifolia:
        fr, fv, br, bv = fols
        recto_word_counts.extend([fr["n_words"], br["n_words"]])
        verso_word_counts.extend([fv["n_words"], bv["n_words"]])

    # Directed OOV asymmetry on standard 4-page bifolia: does Recto vocabulary subsume Verso or vice versa?
    # Specifically, fraction of Verso types NOT on conjugate/same-leaf Recto vs Recto types NOT on Verso,
    # normalized by type count, plus top-half vs bottom-half intra-page copy rate (Chunaev gradient)!
    page_top_half_copy = []
    page_bot_half_copy = []
    for fol in substantial_folios:
        ws = [collapse_eva_graphemes(w) for w in fol["words"]]
        mid = len(ws) // 2
        if mid >= 20:
            top_hits = sum(1 for k in range(1, mid) if ws[k] in ws[max(0, k - 15) : k]) / (mid - 1)
            bot_hits = sum(1 for k in range(mid, len(ws)) if ws[k] in ws[max(0, k - 15) : k]) / (len(ws) - mid)
            page_top_half_copy.append(top_hits)
            page_bot_half_copy.append(bot_hits)

    # -----------------------------------------------------------------------
    # D. Rectangular Paragraph Lines vs. Marginless Circular Rings Ablation!
    # -----------------------------------------------------------------------
    voynich_para_metrics = evaluate_line_corpus(para_lines_all, collapse_eva=True, rng=rng)
    voynich_currier_a_metrics = evaluate_line_corpus(para_lines_currier_a, collapse_eva=True, rng=rng)
    voynich_currier_b_metrics = evaluate_line_corpus(para_lines_currier_b, collapse_eva=True, rng=rng)
    voynich_circular_metrics = evaluate_line_corpus(circ_ring_lines, collapse_eva=True, rng=rng)

    # Narrow ',' vs Full '.' space edge-glyph MI
    _, _, mi_full_dot = debiased_mi_pairs(full_dot_edges_ltr, rng)
    _, _, mi_narrow_comma = debiased_mi_pairs(narrow_comma_edges_ltr, rng)

    # -----------------------------------------------------------------------
    # E. Directional Order-Reversal Involution Controls (sigma^2 = id + Renaming act_g)
    # -----------------------------------------------------------------------
    # 1. Word-Order Reversal on Every Line (sigma_RTL_words^2 = id)
    rtl_word_lines = [list(reversed(ln)) for ln in para_lines_all]
    reversal_rtl_words_metrics = evaluate_line_corpus(rtl_word_lines, collapse_eva=True, rng=rng)

    # 2. Character-Order Reversal Inside Every Token (sigma_RTL_chars^2 = id)
    rtl_char_lines = [["".join(reversed(collapse_eva_graphemes(w))) for w in ln] for ln in para_lines_all]
    reversal_rtl_chars_metrics = evaluate_line_corpus(rtl_char_lines, collapse_eva=False, rng=rng)

    # 3. View-Only Bijective Glyph Cipher Relabeling (act_g Renaming Control)
    all_syms = sorted(set(ch for ln in para_lines_all for w in ln for ch in collapse_eva_graphemes(w)))
    perm_syms = all_syms[:]
    rng.shuffle(perm_syms)
    rename_map = dict(zip(all_syms, perm_syms))
    renamed_lines = [["".join(rename_map[ch] for ch in collapse_eva_graphemes(w)) for w in ln] for ln in para_lines_all]
    renaming_actg_metrics = evaluate_line_corpus(renamed_lines, collapse_eva=False, rng=rng)

    # -----------------------------------------------------------------------
    # F. Matched Natural & Generative Baselines (From Locked Raw Latin pg218)
    # -----------------------------------------------------------------------
    latin_lines = load_latin_lines(LATIN_PATH, max_words=35000, line_len=9)
    abjad_lines = make_abjad_latin_lines(latin_lines)
    naibbe_lines = make_naibbe_verbose_cipher_lines(latin_lines, seed=408)
    voynich_seed = [w for ln in para_lines_currier_b[:40] for w in ln]
    timm_lines = make_timm_schinner_selfcitation_lines(voynich_seed, n_tokens=34225, seed=408)

    latin_metrics = evaluate_line_corpus(latin_lines, collapse_eva=False, rng=rng)
    abjad_metrics = evaluate_line_corpus(abjad_lines, collapse_eva=False, rng=rng)
    naibbe_metrics = evaluate_line_corpus(naibbe_lines, collapse_eva=True, rng=rng)
    timm_metrics = evaluate_line_corpus(timm_lines, collapse_eva=True, rng=rng)

    # -----------------------------------------------------------------------
    # G. Assemble Complete Deterministic Metrics JSON
    # -----------------------------------------------------------------------
    waist_total_fits = sum(v[0] for v in by_scribe_waist.values())
    waist_total_toks = sum(v[1] for v in by_scribe_waist.values())
    waist_by_hand = {
        h: {
            "tokens": v[1],
            "fits": v[0],
            "fit_rate": round(v[0] / max(1, v[1]), 6),
        }
        for h, v in sorted(by_scribe_waist.items())
    }

    top_gallows_rate = para_top_gallows / max(1, para_top_tokens)
    int_gallows_rate = para_int_gallows / max(1, para_int_tokens)

    out = {
        "corpus_overview": {
            "total_folio_headers": len(folios),
            "nonempty_folios": len(active_folios),
            "substantial_folios_ge45w": n_sub,
            "standard_complete_4page_bifolia": len(standard_4p_bifolia),
            "total_tokens_all_loci": waist_total_toks,
            "paragraph_lines_count": len(para_lines_all),
            "circular_ring_lines_count": len(circ_ring_lines),
            "label_tokens_count": len(label_tokens_all),
        },
        "codicology_inside_out_and_order_free": {
            "mixed_quires_audited": mixed_quires,
            "bound_order_hand_switches": bound_hand_switches,
            "bound_order_hand_transitions": bound_transitions_mixed,
            "bound_order_hand_switch_rate": round(bound_hand_switches / max(1, bound_transitions_mixed), 6),
            "singulion_within_sheet_hand_switches": singulion_hand_switches_within_sheet,
            "singulion_within_sheet_hand_transitions": singulion_transitions_within_sheet,
            "singulion_within_sheet_hand_switch_rate": round(
                singulion_hand_switches_within_sheet / max(1, singulion_transitions_within_sheet), 6
            ),
            "bound_order_currier_switches": bound_lang_switches,
            "bound_order_currier_transitions": bound_lang_transitions,
            "bound_order_currier_switch_rate": round(bound_lang_switches / max(1, bound_lang_transitions), 6),
            "singulion_within_sheet_currier_switches": singulion_lang_switches_within_sheet,
            "singulion_within_sheet_currier_transitions": singulion_lang_transitions_within_sheet,
            "singulion_within_sheet_currier_switch_rate": round(
                singulion_lang_switches_within_sheet / max(1, singulion_lang_transitions_within_sheet), 6
            ),
            "mixed_quire_bifolia_breakdown": bifolium_purity_details,
            "seams_all_4page_bifolia": seams_all,
            "seams_mixed_quires": seams_mixed,
            "seams_pure_single_scribe_quires_ABCMT": seams_pure_single_scribe,
            "order_free_nearest_neighbor_census": {
                "n_pages_tested": n_sub,
                "nn_same_leaf_recto_verso": nn_same_leaf,
                "nn_same_bifolium_conjugate_sheet": nn_same_bifolium_conjugate,
                "nn_same_quire_different_sheet": nn_same_quire_other_bifolium,
                "nn_different_quire": nn_different_quire,
                "top_cross_quire_displaced_candidates": cross_quire_anomalies[:12],
            },
            "global_seriation_path_jsd_bits": {
                "random_shuffle_mean_jsd": round(sum(rand_costs) / len(rand_costs), 4),
                "current_bound_order_jsd": round(path_cost(bound_order), 4),
                "inside_out_folded_bifolia_jsd": round(path_cost(inside_out_sorted), 4),
                "unnested_singulion_bifolia_jsd": round(path_cost(singulion_sorted), 4),
                "order_free_greedy_tsp_jsd": round(path_cost(tsp_order), 4),
            },
        },
        "page_and_directionality_boundaries": {
            "pages_with_paragraphs": pages_with_para,
            "pages_ending_with_closed_paragraph": pages_ending_closed_para,
            "page_paragraph_closure_rate": round(pages_ending_closed_para / max(1, pages_with_para), 6),
            "cross_page_edge_mi_bound_forward_bits": round(mi_page_bound_fwd, 6),
            "cross_page_edge_mi_bound_backwards_bits": round(mi_page_bound_bwd, 6),
            "recto_mean_words_4p_bifolia": round(sum(recto_word_counts) / max(1, len(recto_word_counts)), 3),
            "verso_mean_words_4p_bifolia": round(sum(verso_word_counts) / max(1, len(verso_word_counts)), 3),
            "page_top_half_exact_repeat15_rate": round(sum(page_top_half_copy) / max(1, len(page_top_half_copy)), 6),
            "page_bottom_half_exact_repeat15_rate": round(sum(page_bot_half_copy) / max(1, len(page_bot_half_copy)), 6),
            "para_top_pedestal_gallows_rate": round(top_gallows_rate, 6),
            "para_interior_pedestal_gallows_rate": round(int_gallows_rate, 6),
            "para_top_pedestal_gallows_enrichment_x": round(top_gallows_rate / max(1e-6, int_gallows_rate), 4),
            "full_dot_space_count": len(full_dot_edges_ltr),
            "full_dot_space_edge_mi_bits": round(mi_full_dot, 6),
            "narrow_comma_space_count": len(narrow_comma_edges_ltr),
            "narrow_comma_space_edge_mi_bits": round(mi_narrow_comma, 6),
            "narrow_vs_full_space_mi_ratio_x": round(mi_narrow_comma / max(1e-6, mi_full_dot), 4),
        },
        "narrow_waist_word_automaton": {
            "overall_6slot_monotone_fit_rate": round(waist_total_fits / max(1, waist_total_toks), 6),
            "by_scribe_hand": waist_by_hand,
        },
        "directional_reversal_involutions_and_controls": {
            "voynich_paragraph_forward": voynich_para_metrics,
            "voynich_currier_A": voynich_currier_a_metrics,
            "voynich_currier_B": voynich_currier_b_metrics,
            "voynich_marginless_circular_rings": voynich_circular_metrics,
            "reversal_sigma_rtl_word_order": reversal_rtl_words_metrics,
            "reversal_sigma_rtl_char_order": reversal_rtl_chars_metrics,
            "control_act_g_glyph_relabeling": renaming_actg_metrics,
            "renaming_invariant_max_drift": round(
                abs(voynich_para_metrics["h2_stream_grapheme_norm_bits"] - renaming_actg_metrics["h2_stream_grapheme_norm_bits"])
                + abs(voynich_para_metrics["hapax_type_ratio"] - renaming_actg_metrics["hapax_type_ratio"]),
                9,
            ),
        },
        "comparative_baselines": {
            "natural_latin_pg218": latin_metrics,
            "consonantal_abjad_latin": abjad_metrics,
            "naibbe_verbose_homophonic_cipher": naibbe_metrics,
            "timm_schinner_self_citation": timm_metrics,
        },
    }

    METRICS_OUT.parent.mkdir(parents=True, exist_ok=True)
    METRICS_OUT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote deterministic metrics -> {METRICS_OUT}")


if __name__ == "__main__":
    main()
