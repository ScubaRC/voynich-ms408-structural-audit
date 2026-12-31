# Container-Aware Structural Benchmark and Falsifiable Production Conjecture for Beinecke MS 408 (Voynich Manuscript)

**Timothy Herbin** ([ORCID: `0009-0003-3707-1216`](https://orcid.org/0009-0003-3707-1216)) · **Phonta Williams Sr.** ([ORCID: `0009-0001-9902-0225`](https://orcid.org/0009-0001-9902-0225)) · **David Gonzalez** ([ORCID: `0009-0007-9292-222X`](https://orcid.org/0009-0007-9292-222X))
*Scuba Research Collective* · Correspondence: `research@scubaresearchcollective.com` · Stage-1 Reproducible Benchmark & Working Paper (`v1.0.0`)

[![Typeset Manuscript](https://img.shields.io/badge/Manuscript-PDF%20%28paper%2F%29-blue)](./paper/voynich_ms408_structural_yardstick.pdf)
[![Pinned Summary Statistics](https://img.shields.io/badge/Pinned%20Summary%20Statistics-156%20%2F%20156-success)](./certificates/)
[![Pinned Inputs](https://img.shields.io/badge/SHA--256%20Pinned%20Inputs-68%20%2F%2068-success)](./data/dependency_inventory_all_inputs.json)
[![Negative Controls](https://img.shields.io/badge/Fail--Closed%20Negative%20Controls-12%20%2F%2012-success)](./src/test_verify_negative_controls.py)

> [!IMPORTANT]
> ### Explicit Scope Boundaries, Non-Claims & Statistical Conditioning
> 1. **Numeric-Only Provenance Certificates (`156 / 156` Pinned Summary Statistics):** All seven machine-checked provenance certificates ([`certificates/provenance_certificate*.json`](./certificates/), partitioning `25 + 17 + 19 + 19 + 20 + 40 + 16 = 156` pinned summary statistics stored under the underlying JSON schema field `"claims"` in [`certificates/*claims.json`](./certificates/)) verify **deterministic numerical reproduction from `68` SHA-256-locked input files only—and do not certify physical, codicological, historical, paleographic, or linguistic interpretations**. Every summary-statistic label and note is mechanically linted by [`src/verify_provenance.py`](./src/verify_provenance.py) (`FORBIDDEN_INTERPRETIVE_CLAIM_LABEL_RE`, `exit 1` on interpretive buzzwords).
> 2. **Zero Plaintext Decipherment Claim:** This repository makes **no** claim to translate or decipher Beinecke MS 408 into natural-language prose (`0 / 8` attested 2-word collocations in the 55-stem optimal single-word substitution subset [hypergeometric expectation `1.3803`], `0 / 13` including 2-character particles, and `0 / 91` across the 443-stem domain; `Quire M` same-page nymph citation null `H14` $Z_{\text{cluster}} = +0.044, \hat{p} = 0.97930$; `3.23%` Herbal opening-word recurrence vs. `33.87%` Dante; `89.96%` once-only Zodiac labels).
> 3. **Zero Solved Out-of-Sample Generative Model Claim (`3` Informative Hits / `7` Misses):** Across `11` empirical out-of-sample metrics on held-out quires `Holdout_Quires = {B,D,F,H,J,L,N,Q,T}`, our train-fitted 6-slot sheet-locked splice generator achieves **`3` informative 95% CI hits** (`hapax`, `consonant asymmetry`, `particle before qo-`), **`1` uninformative wide-interval hit** (`line-break retention`: `[-6.87%, +8.49%]`), and **`7` out-of-sample misses** (`within-singulion churn = 0.00%` is excluded as an architectural construction identity, and design-level leakage from Phases 1–5 is explicitly disclosed). Neither margin-blind homophonic ciphers (`Naibbe`) nor our simple 6-slot splice baseline reproduces the full out-of-sample joint distribution of MS 408.
> 4. **Zero Physical Colorimetry or Single-Leaf Fore-Edge Proof from Uncalibrated IIIF JPEGs:** Scan-margin measurements are strictly **uncalibrated `sRGB`-derived pseudo-`L*b*` proxies** showing **insufficient evidence of a same-face vs. opposite-face pseudo-`b*` difference** across `n = 10` Quires D/E/G bifolia (`H16`: $\hat{p} = 0.50495$, Holm FWER $\tilde{p}_{\text{Holm}} = 1.000$—absence of evidence against the null, not a formal equivalence proof), **accompanied by a point-estimate sign reversal (`+0.2334 -> -0.5119`) on the matched outer-margin control strip**. Bound-volume overhead photographs ([Presentation Plate 3](./paper/plate3_presentation_neutral.jpg), updating the sub-banner of archived Phase-7 benchmark output [`figures/plate3_waney_fore_edges_and_bifolium_codicology.jpg`](./figures/plate3_waney_fore_edges_and_bifolium_codicology.jpg) [`SHA-256: 3106c9b1...`], whose older raster phrase `"grey conservation support strip"` is superseded) enclose stacked underlying text-block edges and, on `f38r/v`, underlying folio `f39r` (on `f38r`) plus an external vertical border band extending into the top and bottom scan border (consistent with a scanner/backdrop artifact rather than a confirmed physical fixture or conservation material), precluding single-leaf perimeter or material conclusions from digital photographs.
> 5. **Statistical Conditioning Caveats:** Across the `M = 16` primary hypothesis tests (`H01–H16`), `15` multi-folio tests (`H01–H14`, `H16`) resample folio or bifolium cluster units while `H15` permutes the `26` paired lines on single folio `f49v`. `Holm–Bonferroni` FWER control ($\tilde{p}_{\text{Holm}}$, where `0.00160 = 16 / 10,001` is the discrete $B = 10,000$ plus-one Holm floor at `k = 0` exceedances) holds under arbitrary dependence among test statistics given per-test null exchangeability, whereas `Benjamini–Hochberg` FDR control ($q_{\text{BH}}$) requires independence or `PRDS`. All scientific inference remains conditioned on per-test null exchangeability, post-hoc hypothesis formulation on a single historical codex (with inner-vs-outer crease contrast `H02` $\tilde{p}_{\text{Holm}} = 0.1680$ flagged exploratory), and upstream IVTFF/IIIF source provenance.

---

## Overview & Two-Part Architecture

First-order and 1D character-entropy statistics of Beinecke MS 408 ($h_2 \approx 2.0\text{--}2.27\text{ bits/char}$) are non-identifiable: verbose homophonic ciphers (Greshko 2025) and self-citation copy processes (Timm & Schinner 2020) match specific 1D projections while failing container-level, line-boundary, and within-folio register constraints by orders of magnitude (Parisel 2026; Rozanova & Temerev 2026; Zhang & Sheng 2026).

To separate machine-checked empirical measurements from interpretive synthesis, both the typeset manuscript ([`paper/voynich_ms408_structural_yardstick.pdf`](./paper/voynich_ms408_structural_yardstick.pdf)) and this repository enforce a strict **Two-Part Architecture**:

### Part I — Locked Container-Aware Empirical Benchmark (`156` Pinned Summary Statistics)

Every metric in Part I is computed deterministically offline from `68` SHA-256-pinned files across **three dependent transliterations of one manuscript**—René Zandbergen's EVA [`ZL3b-n.txt`](./data/ZL3b-n.txt), Takeshi Takahashi's EVA [`VT0e-n.txt`](./data/VT0e-n.txt), and Glen Claston's native non-EVA single-character-per-glyph `v101` [`GC2a-n.txt`](./data/GC2a-n.txt) (`40,701` raw tokens = `40,106` surviving + `595` dropped; `@P*` `36,703 = 36,239 + 464`)—plus Yale Beinecke IIIF surrogates (`2002046`) and locked Project Gutenberg baselines.

*Table 1: Cross-transliteration benchmark summary across three dependent readings of one manuscript (`ZL3b-n`, `VT0e-n`, and `GC2a-n` — testing transcriber and single- vs. multi-character encoding sensitivity, not independent corpus samples).*

| Benchmark Axis (Part I Empirical Findings) | `ZL3b-n` (EVA; Dependent Reading 1) | `VT0e-n` (EVA; Dependent Reading 2) | `GC2a-n` (Native `v101`; Dependent Reading 3) | Cluster-Robust Inference (`B = 10,000` Plus-One $\hat{p}$, `M = 16` Holm FWER) & Scope |
| :--- | :---: | :---: | :---: | :--- |
| **Clean Paragraph (`@P*`) Tokens / Types** | `34,225` / `7,483` | `34,486` / `7,090` | `36,239` / `8,238` | Exact `v101` conservation audited (`0` `[a:b]` brackets in `-n`; hand-mapped test classes disclosed) |
| **Normalized Conditional Entropy $h_2$ / Hapax** | `2.159 bits` / `70.53%` | `2.127 bits` / `67.81%` | `2.281 bits` / `69.93%` | Naibbe cipher matches Currier A $h_2$ (`2.2639` vs. `2.2666`) but drops to `38.81%` hapax |
| **Bifolium (`Singulion`) vs. Bound Neighbor JSD** | `0.29234` vs. `0.33016` | `0.28245` vs. `0.31940` | `0.32087` vs. `0.35245` | **`H01` (`16` pure-scribe pairs):** $\Delta = +0.03961$ bits, $Z_{\text{cluster}} = +8.73$, **$\tilde{p}_{\text{Holm}} = 0.00180$** (`0/58` within-sheet Currier switches vs. `25.35%` bound). Outer-vs-inner `H02` ($\tilde{p}_{\text{Holm}} = 0.1680$) is **exploratory** |
| **Intra-Line `LTR / RTL` Cross-Space Edge MI**\* | `21.97×` (`0.20570 / 0.00936`, pooled `Δ = +0.19634` bits) | `21.27×` (`0.18298 / 0.00860`) | `21.07×` (`0.23599 / 0.01120`) | **`H03` (`207` folios):** $\Delta = +0.19622$ bits, $Z_{\text{cluster}} = +24.95$, **$\tilde{p}_{\text{Holm}} = 0.00160$** (`5.33%` line-break retention; `+0.0814` bits word-internal RTL advantage) |
| **Positional Line & Pre-`<->` Tag Associations (IVTFF)** | `18.30×` EOL `-m`; `16.60×` top `p/f` | `17.91×` EOL `-m` | `18.65×` EOL `p` | **`H09` top-line pedestals:** $Z_{\text{cluster}} = +24.34$, **$\tilde{p}_{\text{Holm}} = 0.00160$**. **`H08` pre-`<->` tag `-m` (`111` folios):** `2.22×` (`2.42%` vs. `1.09%`), **$\tilde{p}_{\text{Holm}} = 0.00780$** (`-m <-> -iin` stem cosine `0.90935`; positional IVTFF statistical association only) |
| **Within-Folio `@P*` vs. `@L*` `qo-` & Particle Gate**\† | `15.11%` vs. `0.93%`; `9.03%` vs. `2.19%` | `15.06%` vs. `0.94%`; `8.60%` vs. `2.26%` | `14.20%` vs. `0.94%`; `10.42%` vs. `2.88%` | **`H04` (`33` dual folios):** $\tilde{p}_{\text{Holm}} = 0.00160$ (**`H05` Currier B:** $\tilde{p}_{\text{Holm}} = 0.00490$). **`H06–H07` particle before `o-` vs. `qo-`:** $\tilde{p}_{\text{Holm}} = 0.00160$. **`H10–H13` rare-label routing:** **`H10: 0.00160`**, **`H11: 0.00480`**, **`H12: 0.01750`**, **`H13: 0.00160`** |
| **European Collocation & Local Entity Controls** | `0 / 8` (`0 / 91`) 2-word hits | — | — | Single-text `Synthetic Apocope-Transformed Dante (pg1012)` baseline caveat; **`H14` `Quire M` nymph same-page citation null** ($Z_{\text{cluster}} = +0.044, \hat{p} = 0.97930$); **`H15` `f49v` margin key null** ($\hat{p} = 0.62214$) |
| **50/50 Quire Holdout (`Train` -> `Holdout`)** | **`3` hits / `1` wide / `7` misses** | — | — | Train-fitted 6-slot splice model (`200` seeds) misses $h_2$, 6-slot fit, LTR edge MI, EOL `-m`, prose/label `qo-`, and post-particle `o-` on `Holdout_Quires` |
| **Phase-7 Uncalibrated `sRGB` Pseudo-`L*b*` Control** | `+0.2334` (`-0.5119` outer) | — | — | **`H16` (`10` D/E/G bifolia):** $\hat{p} = 0.50495$, $\tilde{p}_{\text{Holm}} = 1.000$ (non-rejection / absence of evidence) + outer-margin control sign reversal |

\* *Table 1 Precision Note:* Stored `LTR / RTL` edge-MI ratios (`21.97×`, `21.27×`, `21.07×` in `data/phase6_referee_hardening_metrics.json`) are computed from unrounded full-precision mutual-information estimates prior to 5-decimal display rounding; on `ZL3b-n`, pooled `Δ = 0.20570 − 0.00936 = +0.19634` bits (Phase-1 single-pass `0.205506 − 0.009082 = +0.196424` bits) is distinct from **`H03`'s** whole-folio-flip folio-cluster estimate `Δ = +0.19622` bits (`+0.196223` across `207` paragraph folios, $Z_{\text{cluster}} = +24.95$; whereas **`H01`** tests pure-scribe bound-minus-inner-spread JSD `+0.03961` bits).  
\† *Discrete Permutation Floor:* Across the `M = 16` primary hypothesis family with $B = 10,000$ Monte Carlo trials, **`0.00160 = 16 / 10,001`** (`0.00159984` rounded to 5 decimals) is the discrete plus-one Holm–Bonferroni floor when `k = 0` exceedances are observed.  
*Part I Boundary & Stage-1 Facsimile Closure Note:* In Part I, both line-final and pre-`<->` `-m` enrichments (`H08`) are reported strictly as **positional statistical associations in IVTFF transcriptions**. Stage-1 human visual codicology review closed at `7 / 12` planned outer-edge faces and `0 / 12` planned drawing-intersection faces (`7 / 24` total) because Stage-1 withdraws all physical edge-cutting and ink-vs.-pigment chronology claims and scopes `<->` strictly to symbolic IVTFF transcription markup. Any illustrations-first production sequence is formulated exclusively inside **Part II (`Working Conjecture`)** below.

---

### Part II — Working Conjecture & Three Falsifiable Benchmark Challenges *(Outside Numeric Certificate Scope)*

> [!NOTE]
> ***Working Conjecture (Outside Numeric Certificate Scope — Not an Established Proof or Translation)***
> Part II (Section 7 of [`paper/voynich_ms408_structural_yardstick.pdf`](./paper/voynich_ms408_structural_yardstick.pdf) and Section 21 of [`VOYNICH_MS408_AUDIT_DOSSIER.md`](./VOYNICH_MS408_AUDIT_DOSSIER.md)) formulates a two-part interpretive working hypothesis strictly outside the scope of the `156` numeric provenance certificates. None of the statements below claim an established historical proof, author identification, or natural-language translation.

1. **Conjectured Historical Function (Privately Commissioned 15th-Century Healer's / Medical-Astrological Practitioner's Manual):** We propose that Beinecke MS 408 was produced on early-15th-century calfskin vellum (`1404–1438 CE` radiocarbon 95% CI, Hodgins et al. 2009; non-invasive eZooMS methodology, Fiddyment et al. 2015; MS 408 calfskin identification from the Nov. 2014 Beinecke workshop reported in Clemens, ed., 2016) as an expensive, privately commissioned early-15th-century healer's or medical-astrological practitioner's manual integrating botanical remedies, therapeutic balneology/bathing diagrams, astrological/cosmological timing charts, and pharmaceutical compounding vessels. This functional setting is consistent with the codex's four-part visual program and its documented late-16th/early-17th-century custody in Paracelsian and court medical circles—specifically **Carl Widemann's March 1599 Imperial *Hofkammer* sale of a book lot to Emperor Rudolf II for `500` silver thalers / `600` Rhenish gold florins (Guzy 2022/2023), within which individual itemization of MS 408 remains undemonstrated**, and Imperial physician **Jacobus Horčický de Tepenecz's post-`1608` `f1r` ownership inscription**—while explicitly noting that the original 15th-century commissioner remains unknown, later physician custody does not prove original 15th-century function, and alternative technical or esoteric compendium genres are not excluded.
2. **Conjectured Production & Textual Mechanism (Illustrations-First, Sheet-Locked Formulaic / Tabular / Performative Inscription):** Rather than encoding continuous word-for-word European descriptive prose (`0 / 8` and `0 / 91` attested 2-word collocations; `H14` local nymph citation null; `89.96%` once-only Zodiac labels; `3.23%` Herbal opening-word recurrence), we conjecture that scribes inscribed the text **bifolium-by-bifolium (`4`-page folded calfskin sheets) around pre-executed illustrations** using a **stateful, layout-adaptive formulaic, tabular, or performative practitioner register** (or layout-coupled nomenclator). Under this conjectured workflow, sheet-level session settings govern local vowel and register homogeneity (`H01`, `H11`), while line-initial (`qo-` in `@P*` paragraphs vs. bare `o-` in `@L*` captions, `H04–H07`; top-line pedestals `H09`) and line-final / contour-approaching (`-m` vs. mid-line `-iin`, `H08`, `0.90935` stem cosine) conventions dynamically adapt token shapes to physical margins and pre-drawn figure outlines (`H03` intra-line `LTR` carry resetting across line breaks). Added non-Voynich marginalia (`f116v`, `f17r`, `f66r`, and Zodiac month glosses `f70v–f73v`) are strictly quarantined as uncalibrated additions of unestablished contemporaneity.

| Open Benchmark Challenge | What Would Refute or Supersede the Working Conjecture Using This Yardstick |
| :--- | :--- |
| **1. Blind Quire-Holdout Invertible Decipherment** | A pre-registered invertible cipher/homophonic mapping calibrated solely on `Train_Quires` that decodes `Holdout_Quires` into a documented historical language with statistically significant contiguous multi-word collocation survival *and* non-null page-local label-to-body grounding (overcoming the `0/8` [`0/91`] collocation and `H14` barriers without post-hoc tuning). |
| **2. Design-Blind Out-of-Sample Generator (`>= 10 / 11` Holdout CIs)** | An explicit generative model—fitted strictly on `Train_Quires` without holdout metadata conditioning or full-codex architectural leakage—that brackets **`>= 10 / 11`** empirical holdout 95% confidence intervals simultaneously (including $h_2$, `89.62%` 6-slot fit, `+0.2104` bits LTR edge MI, `26.66×` EOL `-m`, and prose/label `qo-` & particle rates). |
| **3. Non-Destructive / Conservator-Approved Physical Stratigraphy** | Non-destructive stereomicroscopy or multispectral imaging demonstrating illustration pigment applied *over* terminal `-m` ink at `<->` junctions (refuting the conjectured illustrations-first sequence), or non-contact scanning micro-XRF ink ratios (`Cu/Fe, Zn/Fe, Mn/Fe`), `50 μm` raking-light follicle maps, and conservator-approved biomolecular analyses clustering across bound cross-sheet neighbors rather than physical bifolia. **All physical, optical, or material examination requires strictly non-destructive imaging or formal library and conservator approval under Beinecke Rare Book & Manuscript Library stewardship.** |

---

## Quickstart: 1-Command Offline Reproduction & Reference Runtime Pin

- **Python Floor & Cross-Platform Numerical Equality (`Python >= 3.11` Full Pipeline; `Python >= 3.10` Pure-Stdlib Checks):** Full-pipeline `--cold-rerun` execution with **`Pillow==13.0.0`** requires **`Python >= 3.11`** (`Pillow 13.0.0` dropped Python 3.10 support in October 2026), while pure-stdlib JSON lineage, certificate, and hygiene checks without `--cold-rerun` run on `Python >= 3.10`. Across standard `Python >= 3.11` platforms, all `7` deterministic JSON metrics (`data/*metrics*.json`), all `156 / 156` pinned summary statistics (`certificates/provenance_certificate*.json`), internal bundle verification, and all `12 / 12` negative controls hold identically.
- **Byte-for-Byte JPEG Plate SHA-256 Pin (`Linux x86_64`) & `Pillow==13.0.0` Security Note:** Exact byte-for-byte SHA-256 reproduction on the `3` archived composite JPEG plates (`figures/plate1..3*.jpg`, checked by `verify-bundle` during `--cold-rerun`) and `paper/plate3_presentation_neutral.jpg` (`src/render_presentation_plate3.py --check`) was generated and verified under **`Linux x86_64` (`glibc 2.39` / Ubuntu 24.04)**, **`Python 3.12.3`**, and **`Pillow==13.0.0`** prebuilt `manylinux_2_28_x86_64` wheel (`python3 -m pip install --only-binary=:all: "Pillow==13.0.0"`, bundling **`libjpeg-turbo 3.2.0`** [JPEG ABI `6.2`, `libjpeg-6dc8d115.so.62.4.0`] and **`FreeType 2.14.3`** [`libfreetype-57f805ba.so.6.20.6`] inside `pillow.libs`). Non-`x86_64` architectures or source-built `Pillow` linked against a different system `libjpeg`/`FreeType` preserve JSON numerical and `156 / 156` summary-statistic equality while re-encoded JPEG bytes may differ at the sub-bit Huffman level. For downstream `pip-audit` users, `Pillow==13.0.0` is pinned for deterministic `libjpeg-turbo 3.2.0` JPEG encoding; this repository's scripts open only the `56` SHA-256-verified JPEG surrogates and do not import or invoke `PIL.ImageMath` (referencing `CVE-2026-137940`). Zero network access is used or permitted during reproduction and verification.

```bash
# 1. Verify committed checkout (internal self-verification; pass --require-outer-manifest
#    when an externally supplied ../COMPLETE_CANDIDATE_MANIFEST.sha256 accompanies a release archive):
./reproduce_and_verify_all.sh
python3 -B src/render_presentation_plate3.py --check

# 2. Cold-rerun all 7 deterministic engines from the 68 SHA-256-locked inputs
#    and verify all 156 pinned summary statistics + figure & inventory SHA-256 pins:
./reproduce_and_verify_all.sh --cold-rerun

# 3. Run the 12-fault fail-closed negative-control suite (operates in disposable temp copies):
python3 -B src/test_verify_negative_controls.py

# 4. Run the public repository hygiene selftest & full-tree allowlist check:
python3 -B src/verify_public_repo_hygiene.py --selftest
python3 -B src/verify_public_repo_hygiene.py
```

For full two-seed determinism checks (`PYTHONHASHSEED=0` vs. `PYTHONHASHSEED=1003`) inside a Linux kernel network-isolated namespace (`unshare -n` with empirical `ENETUNREACH` verification), see [`MECHANICAL_VERIFICATION.md`](./MECHANICAL_VERIFICATION.md).

---

## Authors, Contribution Roles, Source Acknowledgments & AI-Assistance Declaration

- **Timothy Herbin** — *Scuba Research Collective* — ORCID: [`https://orcid.org/0009-0003-3707-1216`](https://orcid.org/0009-0003-3707-1216) (Correspondence: `research@scubaresearchcollective.com`)
  - *Contribution Role:* Research Lead & Project Direction — conceptualization, container-aware benchmark design, deterministic provenance, reproducibility & verification governance, primary facsimile & release validation, and manuscript preparation.
- **Phonta Williams Sr.** — *Scuba Research Collective* — ORCID: [`https://orcid.org/0009-0001-9902-0225`](https://orcid.org/0009-0001-9902-0225)
  - *Contribution Role:* Independent Transcription-Robustness Control (Completed Scope) — preregistered `Quires A–H` calibration $\to$ `Quires M–T` held-out narrow-space (`,`) merge and reading-uncertainty robustness evaluation across `ZL3b-n`, `VT0e-n`, and `GC2a-n` (including Currier-A line-reversal control boundary analysis; desk-audited for arithmetic/group consistency on the three dependent transliterations of MS 408).
- **David Gonzalez** — *Scuba Research Collective* — ORCID: [`https://orcid.org/0009-0007-9292-222X`](https://orcid.org/0009-0007-9292-222X)
  - *Contribution Role:* Visual Codicology Observations (Partial-Closed Scope) — independent human high-resolution Beinecke facsimile review across `7 / 12` planned outer-edge faces (`6` target faces and `1` matched control `f27r`, `71` recorded views; `0 / 12` planned drawing-intersection faces reviewed, `7 / 24` total planned faces), documenting the `f30r`/`f27r` clean-edge negative-control pair and bilateral `f38r/v` vertical border-band classification ambiguity without extrapolating systematic edge, cutting, repair-material, ink-drawing clearance/overlap, ring, or chronology conclusions. Stage-1 human visual codicology review closed at `7 / 12` outer-edge faces and `0 / 12` drawing-intersection faces (`7 / 24` total) because Stage-1 withdraws all physical edge/chronology claims and scopes `<->` strictly to symbolic IVTFF markup.

- **Archival Source Credit & Non-Endorsement Notice:** Digitized surrogates courtesy of the Beinecke Rare Book and Manuscript Library, Yale University (MS 408); Yale University does not endorse this study or its interpretations.

> *AI-Assistance & Human Accountability Declaration: Gemini 4 Carbon and additional commercial large language models assisted with code development, analysis, review, and manuscript drafting under the direction of the human researchers. No artificial intelligence system is listed as an author. The human authors directed the research design, conducted primary facsimile and control checks, and bear sole responsibility for validation, scope boundaries, conclusions, and the final manuscript. AI-assisted code development and review are distinct from the deterministic numerical measurements reproduced by the pinned scripts and do not constitute independent human paleographic or laboratory certification.*

---

## Repository Layout

```text
voynich-ms408-structural-audit/
├── README.md                                  # Overview, scope/non-claims box, Part I & Part II summary, quickstart
├── paper/
│   ├── voynich_ms408_structural_yardstick.tex # Journal-grade two-part LaTeX manuscript source
│   ├── voynich_ms408_structural_yardstick.pdf # Compiled PDF manuscript (with embedded Plates 1-3)
│   └── plate3_presentation_neutral.jpg        # Neutral presentation Plate 3 (updates archived Plate 3 sub-banner)
├── VOYNICH_MS408_AUDIT_DOSSIER.md             # Full 22-section technical reference dossier & complete data tables
├── MECHANICAL_VERIFICATION.md                 # Two-seed offline replay, runtime tuple, unshare -n, & 5 checks
├── LICENSE                                    # MIT (software/scripts) + CC-BY-4.0 (manuscript/docs/certificates)
├── DATA_LICENSES.md                           # Third-party attributions (Beinecke IIIF + non-endorsement, CC0, PG)
├── CITATION.cff                               # Citation metadata (CFF 1.2.0, v1.0.0, 3 human authors + ORCIDs)
├── reproduce_and_verify_all.sh                # Deterministic 7-engine cold-rerun & 3-stage fail-closed verifier
├── .github/workflows/
│   └── verify-voynich-yardstick.yml           # Ubuntu 24.04 x86_64 CI (Python 3.12.3, Pillow==13.0.0, 2-seed, 12 NCs)
├── src/
│   ├── voynich_inside_out_engine.py           # Phase 1: Bifolium topology, directionality, 6-slot template, 1D baselines
│   ├── voynich_paleo_mirror_vernacular_engine.py # Phase 2: Boustrophedon/mirror checks, surface repetition, @P* vs @L*
│   ├── voynich_threads_1_2_3_engine.py        # Phase 3: Label-to-prose spatial routing, -m/-iin cosine, f57v-f66r spread
│   ├── voynich_top_to_bottom_phase4_engine.py # Phase 4: Margin apparatuses, Quire M entity/particle tests, 2-word collocations
│   ├── voynich_phase5_solve_all_layers.py     # Phase 5: 22-grapheme context frames, syllabic/crib audits, in-sample splice
│   ├── voynich_phase6_hardening_engine.py     # Phase 6: Triple transliteration (v101), 50/50 holdout, M=16 Holm/BH battery
│   ├── voynich_phase7_visual_iiif_engine.py   # Phase 7: IIIF <-> gradient, uncalibrated pseudo-L*b* controls, Plates 1-3
│   ├── render_presentation_plate3.py          # Deterministic standalone renderer for paper/plate3_presentation_neutral.jpg
│   ├── verify_provenance.py                   # SHA-256 lineage, 68-input inventory, finite-float & label neutrality verifier
│   ├── test_verify_negative_controls.py       # 12 single-fault fail-closed negative controls
│   └── verify_public_repo_hygiene.py          # Fail-closed org-email allowlist, path, & build-artifact hygiene linter
├── data/                                      # 12 primary/derived inputs, 2 manifests, and 7 deterministic *_metrics.json
├── certificates/                              # 7 *claims.json (156 pinned summary statistics) & 7 provenance_certificate*.json
├── figures/                                   # 3 archived deterministic composite analytical JPEG plates (Plates 1-3)
└── scans/                                     # 56 SHA-256-pinned Beinecke MS 408 IIIF full-folio scans and detail crops
```

## License & Citation

Original software is licensed under the **MIT License** and original manuscript/documentation under **CC-BY-4.0** ([`LICENSE`](./LICENSE)); bundled archival surrogates (courtesy of the Beinecke Rare Book and Manuscript Library, Yale University; Yale University does not endorse this study or its interpretations), IVTFF transliterations (`CC0` via `https://www.voynich.nu/roadmap.html`), and Project Gutenberg reference corpora retain their upstream terms ([`DATA_LICENSES.md`](./DATA_LICENSES.md)). Citation metadata is provided in [`CITATION.cff`](./CITATION.cff).
