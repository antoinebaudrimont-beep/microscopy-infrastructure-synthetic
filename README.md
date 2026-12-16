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
