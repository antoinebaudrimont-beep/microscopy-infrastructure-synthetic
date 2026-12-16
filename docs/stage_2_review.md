# Stage 2 review checkpoint

**All mandatory checks passed on 16 December 2026.** The eight local fixtures contain 246 authoritative listings across 66 HTML pages including the shared index. One local stylesheet completes the public tree. The server is stopped. Stage 3 has not started.

## Minimum independent review

Use this report, the [site index](../websites/index.html) with the samples below and [stylesheet](../websites/style.css), and the [evaluation manifest](../data/website_truth/listing_locations.csv). For the automated evidence, inspect [the tests](../tests/test_websites.py) and [the independent HTML checks](../tests/website_oracle.py). Rerunning them requires the complete local tree and frozen inputs.

| Site and example | HTML pages | Listings | Structure |
|---|---:|---:|---|
| [Aurora](../websites/aurora/index.html) | 1 | 35 | Grouped table headers and multiline cells |
| [Meridian cards](../websites/meridian/index.html) and [detail](../websites/meridian/instrument-01.html) | 29 | 28 | Preview cards lead to individual descriptions |
| [Helix index](../websites/helix/index.html) and [Confocal](../websites/helix/category-01.html) | 10 | 48 | Nine linked category pages with lists of fields |
| [Nova](../websites/nova/index.html) | 1 | 21 | Headings and prose with alternating nm and µm notation |
| [Atlas](../websites/atlas/index.html#item-06) | 1 | 33 | Definition lists containing technical tables |
| [Horizon index](../websites/horizon/index.html) and [instrument](../websites/horizon/instrument-01.html) | 17 | 16 | Individual electron microscopy pages |
| [Prism page 2](../websites/prism/page-2.html) | 5 | 25 | Five entries per page with previous and next links |
| [Spectrum](../websites/spectrum/index.html) | 1 | 40 | Repeating table, card and prose sequence |
| [Shared index](../websites/index.html) | 1 | 0 | Eight local links |
| **Total** | **66** | **246** | |

## Reconciliation

The tests parsed the saved HTML and resolved all 246 unique manifest paths and anchors. Each name, manufacturer, model, station and category matched its listing after reversing presentation aliases. Facility and station jointly identified 216 instruments, including distinct stations with the same model. The extra records comprised 20 cross-listings and 10 duplicates. Only 236 of the 342 supported instrument/category pairs appeared as listing categories. The other 106 remained unstated.

| Listing field outcome | Parsed and matched |
|---|---:|
| Reported | 651 |
| Explicitly no | 161 |
| Not reported | 326 |
| Not applicable | 92 |
| **Total** | **1,230** |

Reported values and explicit negatives documented **812 listing groups**. Combining evidence per station yielded **731 documented groups out of 996 applicable**. All 35 Aurora listings omitted objectives. Each of the 16 Horizon records marked four optical groups inapplicable. The detector field was checked separately for all electron records.

Five cross-listed pairs contributed different documented fields in both directions. For example, Aurora Station 25 shows fixed laser illumination under [Super-resolution](../websites/aurora/index.html#item-20) and an sCMOS camera under [Spinning disk](../websites/aurora/index.html#item-22). Both state that there are no additional detectors. Each omits the field disclosed only by its counterpart.

## Verification and limits

- The generator verified the four SHA-256 digests in [websites.json](../config/websites.json) before and after rendering. A separate before/after checksum comparison covered the frozen Stage 1 code, tests, configuration, catalogue, specifications, review and CSVs. All matched. Two fresh CLI runs each matched the delivered 67 public files and one manifest byte for byte.
- The independent checks decoded every reported value, including exact unit conversions, continuous intervals, discrete excitation, STED depletion and complete objective tuples. They accounted for all five fields per listing, including omissions, and checked remaining page text and previews separately. Seven in-memory content mutations and two attribute leaks were rejected. These included real omitted objectives, changed wavelengths, wrong units, a merged depletion line and a changed aperture.
- A crawl followed 257 relative references including stylesheets. All pages were reachable, with valid local paths, unique locators and the configured notice. File, markup, attribute, text, CSS and UTF-8 checks found no hidden keys, powers, unexpected files, external resources or invisible formatting characters. The review used the approved synthetic sources only. No private project was accessed for comparison.
- A restricted run skipped the loopback bind. The authorized final run fetched all 67 public files over HTTP on 127.0.0.1, checked status 200 and byte equality, and shut down the temporary server. All 13 tests passed with zero skips, comprising six Stage 1 tests and seven Stage 2 tests. Output safety tests also rejected overlapping paths, symlinks, unrelated content and changed inputs.
- Visual inspection covered nine desktop screenshots in headless Chrome 159.0.8154.59 at 1280 × 920, using local files with external host resolution blocked. The shared index and one example per site showed readable notices, navigation and records. Inspection covered the first viewport of each sample. Other viewports, browsers and assistive technologies were not assessed.
- The presentation seed 20261218 shuffles listing order within facilities. Prism uses ZEISS for Zeiss, EVID. for Evident, Akoya Bio. for Akoya Biosciences and s-CMOS for sCMOS. No other detector class was positively reported there. The inverse checks are specific to these templates and this frozen dataset. Commercial product compatibility remains unverified.

## Files and commands

```text
README.md
config/websites.json
synthetic/
  generate_websites.py
  html_templates.py
  style.css
websites/
  index.html
  style.css
  aurora/  meridian/  helix/  nova/  atlas/  horizon/  prism/  spectrum/
data/
  ground_truth/                 (frozen inputs)
  website_truth/listing_locations.csv
tests/
  test_websites.py
  website_oracle.py
docs/
  stage_2_specification.md
  stage_2_review.md
```

Executed from the project root with Python 3.15.2, Ruff 0.17.5 and Pyright 1.1.414. Ruff lint and formatting passed. Pyright reported zero errors, warnings or information messages.

```sh
python3 -m synthetic.generate_websites --config config/websites.json --truth-dir data/ground_truth --output-dir websites --evaluation-dir data/website_truth
python3 -m unittest discover -s tests -v
ruff check .
ruff format --check .
pyright synthetic tests
```

For manual review, run the following command and open [the local index](http://127.0.0.1:8000/). Stop with Ctrl+C.

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory websites
```

The evaluation manifest stays outside the served directory. No commit, push or publication was performed. Awaiting Antoine's Stage 2 review.
