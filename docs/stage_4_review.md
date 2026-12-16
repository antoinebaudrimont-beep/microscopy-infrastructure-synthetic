# Stage 4 review | Synthetic microscopy infrastructure

**Ready for Antoine's review, 16 December 2026.** The five figures and four plotting tables reproduce the approved extraction. All 36 tests passed. No mandatory check remains open.

The eight fictional facilities have 216 distinct instruments and 236 visible instrument-category pairs. Of 996 applicable technical fields, 731 were documented (73.39%). These synthetic counts describe the published listings and documentation. They cannot establish unlisted capabilities, installed equipment at real institutions or market shares.

## Figures and reconciliation

[Plotting tables](../build/stage4/tables/) and [figures](../build/stage4/figures/) are local build outputs. Links resolve in a workspace with the delivered build. All percentages were independently recalculated from [evaluation counts](stage_4_expected_results.json) with absolute tolerance 1e-10 percentage points.

### 1. Geographical scope

[PDF](../build/stage4/figures/figure1_europe_facilities.pdf) · [Facility counts](../build/stage4/tables/facility_counts.csv)

![Simulated facilities at European city centers](../build/stage4/figures/figure1_europe_facilities.png)

All eight counts and configured coordinates matched. The left panel places the simulated assignments at approximate city centers on a spherical Mercator map with equal projected axis scales. Circle area scales with distinct equipment. The right panel follows the configured order.

| Aurora | Meridian | Helix | Nova | Atlas | Horizon | Prism | Spectrum |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | 24 | 41 | 19 | 28 | 15 | 22 | 35 |

The prepared portfolio's 61-feature subset omitted three boundary lines in the wider selection. With approval, only the two official Natural Earth v5.1.2 files listed in its notices were downloaded. Both original SHA-256 values matched. The new local asset retains every reviewed feature and includes the three additional lines. See [provenance, hashes, public-domain terms and font notices](../assets/NOTICES.md). The optional HTML map was omitted because the earlier renderer coupled its interactive export to the earlier layout and data model. The static PNG and PDF require no web services.

### 2. Visible technologies

[PDF](../build/stage4/figures/figure2_technologies_by_facility.pdf) · [Counts and representation](../build/stage4/tables/technology_by_facility.csv)

![Visible technology counts stacked by facility](../build/stage4/figures/figure2_technologies_by_facility.png)

All 88 counts, including zeros, and all 11 category totals matched. Confocal (47) and widefield (40) together account for 87 of 236 associations (36.86%). A cross-listed instrument contributes once to each visible category. The bars retain one-instrument segments but omit their internal labels for legibility.

### 3. Technology profiles

[PDF](../build/stage4/figures/figure3_technologies_percentage_by_facility.pdf) · [Counts and representation](../build/stage4/tables/technology_by_facility.csv)

![Percentage of instruments per facility with each listed technology](../build/stage4/figures/figure3_technologies_percentage_by_facility.png)

Figures 2 and 3 use descending global count with alphabetical ties. Each of the 88 percentages uses the facility's full equipment count. For example, Nova lists spinning disk on 9 of 19 instruments (47% displayed). Multiple categories can push a column total above 100%. The Blues scale spans 0 to 100%.

### 4. Manufacturers

[PDF](../build/stage4/figures/figure4_manufacturer_distribution.pdf) · [Manufacturer counts and shares](../build/stage4/tables/manufacturer_by_facility.csv)

![Eight manufacturer totals and eight facility distributions](../build/stage4/figures/figure4_manufacturer_distribution.png)

All 64 cells and eight totals matched, covering 216 instruments. Every facility's shares sum to 100% within floating-point tolerance. Zeiss (66) and Olympus (57) together represent 123/216, or 56.94%, displayed as 57%. Evident remains a separate label with 13 instruments. Manufacturers use descending count and alphabetical ties.

### 5. Technical documentation

[PDF](../build/stage4/figures/figure5_metadata_completeness.pdf) · [Status counts, numerators and denominators](../build/stage4/tables/metadata_by_facility.csv)

![Documentation among applicable instruments with four gray Horizon cells](../build/stage4/figures/figure5_metadata_completeness.png)

All four status counts matched for every one of the 40 cells. The 1,080 instrument-field groups comprise 585 Reported, 146 Explicitly no, 265 Not reported and 84 Not applicable. The documented numerator is 585 + 146 = 731. The applicable denominator is 1,080 − 84 = 996. An explicit absence provides evidence of documentation, even though the component is absent.

| Check | Documented / applicable | Display |
| --- | ---: | ---: |
| Aurora objectives | 0 / 32 | 0% |
| Horizon illumination, wavelengths, camera and objectives | 0 / 0 each | N/A |
| Horizon other detector | 9 / 15 | 60% |
| Helix wavelengths | 38 / 38 | 100% |

The YlGn scale spans 0 to 100%. Only the four zero-denominator cells have blank CSV percentages and gray N/A labels.

## Reproduction

The tested environment was macOS 27.2.1 arm64, Python 3.15.2, Matplotlib 3.11.2 (Agg), NumPy 2.5.4 and Pillow 13.0.0. The visualization code uses the standard library and [Matplotlib](../requirements-visualization.txt). The frozen tests also used requests 2.34.2 and beautifulsoup4 4.15.0. Checks used Ruff 0.17.5, Pyright 1.1.414, macOS sips and Poppler 26.10.0.

From the project root, the main commands were

```sh
export PATH="$HOME/venvs/course/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$(mktemp -d)"
python create_figures.py --config config/visualization.json --input-dir build/stage3 --build-dir build/stage4
python -m unittest discover -s tests -v
ruff check .
ruff format --check .
pyright --pythonpath "$(which python)" run_pipeline.py create_figures.py src tests synthetic
```

The first generation used a fresh directory. A deliberate repeat at the occupied destination exited 1. Choose a new direct child, for example `--build-dir build/stage4-repeat`, for another run. The nine approved inputs were present, so extraction was unnecessary. If the entire Stage 3 directory is absent, run the [existing extraction command](../README.md#stage-3-reconstruction) first. Investigate any input hash mismatch before proceeding.

```text
build/stage4/
  tables/
    facility_counts.csv
    technology_by_facility.csv
    manufacturer_by_facility.csv
    metadata_by_facility.csv
  figures/
    figure1_europe_facilities.{png,pdf}
    figure2_technologies_by_facility.{png,pdf}
    figure3_technologies_percentage_by_facility.{png,pdf}
    figure4_manufacturer_distribution.{png,pdf}
    figure5_metadata_completeness.{png,pdf}
```

The [runner](../create_figures.py) checks all nine hashes in the [configuration](../config/visualization.json) before processing and again before moving the fresh output into place. Only facilities, equipment, technology associations and integrated equipment metadata are parsed. The [aggregation module](../src/visualization/tables.py) checks facility, equipment, station and pair keys, visible tag agreement, complete field coverage and valid statuses. CSVs use configured facility order, UTF-8 without BOM, LF and Python's shortest round-tripping float strings. Calculations retain full precision. Only display labels use whole percentages, with ties to even.

## Acceptance evidence

- **36 tests passed, zero failures, errors or skips** in the final suite. This includes 24 prior tests, five [aggregation and safety tests](../tests/test_visualization.py), four [reconciliation and isolation tests](../tests/test_stage4_acceptance.py) and three [figure tests](../tests/test_stage4_figures.py). The initial restricted run had three errors and one skip from blocked loopback binds. The authorized rerun allowed the earlier HTTP fixtures on 127.0.0.1. Ruff lint passed, all 39 files passed the latest formatting check and Pyright reported zero errors, warnings or information messages.
- **Recheck after delivery.** One of 36 tests failed when Finder added `.DS_Store` under `build/stage4/`. An independent fresh build matched all 14 deliverables byte for byte. The Stage 4 test now excludes only files named `.DS_Store` when comparing the delivered directory. Fresh builds and frozen inputs still use exact file lists. All 36 tests then passed with the Finder file in place.
- **Preservation.** All 119 pre-existing files in the baseline checksum list matched after generation and testing, including configurations, the supplied evaluation reference, frozen sources, truth, tests, all 67 website files and the nine Stage 3 tables. The existing README is an intact prefix. The pre-existing AGENTS.md change and supplied Stage 4 files were left untouched.
- **Isolation.** Two fresh standalone CLI runs used the nine CSVs, visualization config, local asset and runtime code. A third standalone run exercised aggregation and rendering with only the four analytical CSVs after removing the temporary nine-file copy. Python audit hooks rejected socket events, reads of the expected-results JSON, original project or sibling repositories, and local truth, website, generator, documentation and test paths. No prohibited access occurred. Evaluation loaded the reference separately.
- **Reproduction.** SHA-256 comparisons matched the delivered four CSVs, five PNGs and five PDFs byte for byte in all three standalone runs. The PDFs omit the creation date. Byte identity was tested in this environment only. Independent small fixtures exercised changed manufacturer, technology and reporting values, bad keys and statuses, missing and duplicate pairs, zero denominators, changed hashes and unsafe destinations.
- **Rendered content.** Tests checked marker area ratios and colors, bar widths and totals, all 64 donut proportions, both legends, heatmap limits, headings and all 128 heatmap cell labels. PNG headers confirmed 300 dpi. Each PDF contained one page, its configured title and exact synthetic notice. I inspected each export at 1,200 pixels wide using `sips -Z 1200` for PNGs and `pdftoppm -singlefile -r 100 -png` for PDFs, with `pdftotext -layout` for text checks. The map labels were separated, the titles aligned, and labels, captions, legends and notices were legible with no visible clipping or overlap.

Work stops at Stage 4 review. No formal robustness or AI benchmark, commit, push or publication was performed.
