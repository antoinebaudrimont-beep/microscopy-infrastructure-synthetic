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
