# Third-Party Data Provenance, Attribution & Licensing (`DATA_LICENSES.md`)

To guarantee 100% deterministic, zero-network offline reproducibility across all `68` SHA-256-pinned input files inventoried in [`data/dependency_inventory_all_inputs.json`](./data/dependency_inventory_all_inputs.json) and [`data/provenance_manifest.json`](./data/provenance_manifest.json), this repository bundles frozen copies of three categories of third-party archival and literary inputs. Upstream ownership, attribution, and usage terms are preserved below.

---

## 1. Yale University Beinecke Rare Book & Manuscript Library — MS 408 IIIF Digital Surrogates

- **Files:**
  - `data/yale_ms408_iiif_manifest_2002046.json` (`SHA-256: 317d58fd9ea90392a83d9858a91eada3d0b41416a3c835857dc0154bd123a309`, source URI: `https://collections.library.yale.edu/manifests/2002046`)
  - `data/yale_iiif_canvas_index.json` (deterministic canvas-dimension and service-URI index projected from `yale_ms408_iiif_manifest_2002046.json`)
  - `scans/*.jpg` (`48` full-folio resolution-scaled IIIF JPEG scans and `8` detail crops derived from Beinecke MS 408 canvases, plus composite analytical plates `figures/plate1*.jpg`, `figures/plate2*.jpg`, `figures/plate3*.jpg`, and presentation-banner update `paper/plate3_presentation_neutral.jpg`)
- **Attribution, Non-Endorsement & Rights Status:**
  - **Credit Line & Yale Non-Endorsement Notice:** Beinecke Rare Book and Manuscript Library, Yale University — General Collection Manuscript 408 (*Voynich Manuscript*, call number `MS 408`, digital object ID `2002046`). Digitized surrogates courtesy of the Beinecke Rare Book and Manuscript Library, Yale University (MS 408); Yale University does not endorse this study or its interpretations.
  - **Public Domain / Open Access Policy:** Beinecke MS 408 is a fifteenth-century manuscript in the public domain; Yale University Library provides open access to public-domain digital surrogates via its IIIF Presentation v3 / Image v2 endpoints without restriction.
  - **Methodological Limitation:** As documented in `data/dependency_inventory_all_inputs.json`, staged JPEGs carry nominal `IEC 61966-2.1 sRGB` encoding without in-frame physical colorimetric targets and are pinned strictly for deterministic offline pixel reproduction.

---

## 2. Voynich Manuscript IVTFF 2.0 Transliterations (`voynich.nu` — CC0 Public Domain Dedication)

- **Files:**
  - `data/ZL3b-n.txt` (`SHA-256: bf5b6d4ac1e3a51b1847a9c388318d609020441ccd56984c901c32b09beccafc`, source URI: `https://www.voynich.nu/data/ZL3b-n.txt`) — European Voynich Alphabet (`EVA`) pre-normalized IVTFF 2.0 transliteration compiled and maintained by **René Zandbergen** (building on the Landini–Zandbergen interlinear archive and contributor readings).
  - `data/VT0e-n.txt` (`SHA-256: e13ba5e073cae54722bc095db8eb9a1aa9c7105f45a70f66a0aad236077f2426`, source URI: `https://www.voynich.nu/data/VT0e-n.txt`) — Independent `EVA` pre-normalized IVTFF 2.0 full-manuscript transliteration originally authored by **Takeshi Takahashi** and formatted in IVTFF 2.0 by **René Zandbergen**.
  - `data/GC2a-n.txt` (`SHA-256: b09570cb6c993bc2d87134d115e60a978650a8a6495483ddbb1f6005a586096f`, source URI: `https://www.voynich.nu/data/GC2a-n.txt`) — Native non-EVA single-character-per-glyph **`v101`** pre-normalized IVTFF 2.0 transliteration authored by **Glen Claston** and formatted in IVTFF 2.0 by **René Zandbergen**.
- **CC0 Public-Domain Dedication & Scholarly Attribution:**
  - Released under an explicit **CC0 (Creative Commons Zero 1.0 Public Domain Dedication)** as documented by René Zandbergen at **`https://www.voynich.nu/roadmap.html`** and distributed via *The Voynich Manuscript* transliteration archive (`https://www.voynich.nu/transcr.html`). In accordance with scholarly attribution norms, this repository retains full credit to the respective transcribers (**René Zandbergen**, **Takeshi Takahashi**, and **Glen Claston**) and preserves all upstream IVTFF header notices intact.

---

## 3. Project Gutenberg Historical Reference Corpora

- **Files:**
  - `data/caesar_latin_pg218.txt` (`pg218`, Julius Caesar, *C. Iuli Caesaris Commentariorum De Bello Gallico*, source URI: `https://www.gutenberg.org/cache/epub/218/pg218.txt`)
  - `data/dante_italian_pg1012.txt` (`pg1012`, Dante Alighieri, *La Divina Commedia*, source URI: `https://www.gutenberg.org/cache/epub/1012/pg1012.txt`)
  - `data/nibelungenlied_mhg_pg7205.txt` (`pg7205`, *Der Nibelunge Not*, Middle High German, source URI: `https://www.gutenberg.org/cache/epub/7205/pg7205.txt`)
  - `data/french_pg798.txt` (`pg798`, French prose control corpus, source URI: `https://www.gutenberg.org/cache/epub/798/pg798.txt`)
  - `data/apicius_latin_recipes_pg29728.txt` (`pg29728`, Apicius, *De Re Coquinaria*, staged context baseline `consumed_by_phases: []`, source URI: `https://www.gutenberg.org/cache/epub/29728/pg29728.txt`)
  - `data/lucretius_latin_pg785.txt` (`pg785`, Lucretius, *De Rerum Natura*, staged context baseline `consumed_by_phases: []`, source URI: `https://www.gutenberg.org/cache/epub/785/pg785.txt`)
  - `data/mhg_pg7321.txt` (`pg7321`, Middle High German context baseline `consumed_by_phases: []`, source URI: `https://www.gutenberg.org/cache/epub/7321/pg7321.txt`)
- **Attribution & Terms:**
  - Underlying literary works are in the public domain; verbatim files retain their full Project Gutenberg header/footer notices and are redistributed unmodified under the **Project Gutenberg License** (`https://www.gutenberg.org/policy/license.html`) so exact byte lengths and SHA-256 digests remain intact.
