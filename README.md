# Synthetic microscopy inventories

Stage 1 simulates equipment, listings and documentation at eight fictional facilities. No facility represents an actual institution. Product labels are real. All installations, components, frequencies and reporting choices are synthetic.

Run from the project root with Python 3.10+ and the standard library. The generator replaces the four named CSVs in the selected directory. Use a separate directory for experiments.

```sh
python3 -m synthetic.generate_inventory --config config/generation.json --output-dir data/ground_truth
python3 -m unittest discover -s tests -v
```

Omit `--seed` to use the configured seed. An integer override applies to one run only. The tests use temporary directories and require no private files or network. Ruff and Pyright are optional development checks.

- [Input contract](docs/stage_1_specification.md) and [simulation parameters](config/generation.json)
- [Data dictionary and scientific assumptions](docs/synthetic_data_specification.md) and [catalogue](config/equipment_catalogue.json)
- [Stage 1 review, commands and realized distributions](docs/stage_1_review.md)
- [Generated ground truth](data/ground_truth/)

Keep these CSVs separate from any future acquisition inputs. Stage 1 ends at review. Further work requires Antoine's approval.

## Stage 2 local websites

Stage 1 is approved and frozen. Keep the existing CSVs unchanged. From the project root, generate the eight fixtures, run the acceptance suite and serve only the public directory on loopback.

```sh
python3 -m synthetic.generate_websites --config config/websites.json --truth-dir data/ground_truth --output-dir websites --evaluation-dir data/website_truth
python3 -m unittest discover -s tests -v
python3 -m http.server 8000 --bind 127.0.0.1 --directory websites
```

Open [the local index](http://127.0.0.1:8000/) and stop the server with Ctrl+C. The HTTP test uses its own temporary loopback port and closes it. Check for a skipped test if the environment restricts local sockets.

Generation verifies the four input hashes. Use separate, fresh output and evaluation directories for experiments. Identical runs can reuse their existing files. The generator rejects symlinks, overlapping roots, changed files and unrelated content. Keep `data/website_truth/` and `data/ground_truth/` outside the served tree and out of any future acquisition code.

See the [Stage 2 review](docs/stage_2_review.md) for examples and verification. Stage 2 ends at review.

## Stage 3 reconstruction

Use an environment with the [runtime dependencies](requirements.txt) installed. From the project root, run acquisition and then the separate evaluation suite. Both need ephemeral HTTP sockets on 127.0.0.1.

```sh
python run_pipeline.py --config config/extraction.json --build-dir build/stage3
python -m unittest discover -s tests -v
```

The runner accepts a new or empty directory directly under `build/`. For a repeat run, choose a fresh name such as `build/stage3-repeat`. Keep [build/.gitignore](build/.gitignore) in place. The evaluator runs production in fresh directories and checks the delivered `build/stage3/` if present.

See the [Stage 3 review](docs/stage_3_review.md), [output dictionary](docs/stage_3_dictionary.md) and [specification](docs/stage_3_specification.md). Stage 3 stops for Antoine's review.

## Stage 4 analytical figures

With the approved nine CSVs in `build/stage3/` and the [visualization dependency](requirements-visualization.txt) installed, run the following from the project root using a fresh destination.

```sh
python create_figures.py --config config/visualization.json --input-dir build/stage3 --build-dir build/stage4
```

The runner verifies all nine hashes before and after generation. It writes four plotting tables and five synthetic figures in PNG and PDF, using the [bundled map](assets/NOTICES.md) offline. Use a new direct child such as `build/stage4-repeat` for another run. See the [Stage 4 review](docs/stage_4_review.md) for the figures, denominators and acceptance checks. Work stops here for Antoine's review.

## Stage 5 rule-based benchmark

The [Stage 5 review](docs/stage_5_review.md) reports 1,230/1,230 exact baseline fields and 200/300 exact valid challenge fields. The frozen extractor rejected all 20 unseen paraphrases and all 10 invalid cases. Run the offline benchmark from the project root using a fresh direct child of `build/`.

```sh
python run_benchmark.py --config config/benchmark.json --build-dir build/stage5-repeat
```

See the [specification](docs/stage_5_specification.md) and [delivered metrics](build/stage5/cohort_metrics.csv). Work stops at Stage 5 review.
