# Synthetic data specification

## Scope and reproducibility

The simulation uses the ordered facility list and parameters in `config/generation.json` and the allowed combinations in `config/equipment_catalogue.json`. The generator has no private inventory input. During catalogue preparation, the reference inventory was read only for its header and distinct manufacturer/model spellings. All 16 selected pairs matched exactly, including legacy names and capitalization. Profile choices and local assignments were made independently.

One `random.Random` instance uses the configured integer seed or the CLI override. The test seed is exercised separately. Input order, ordered catalogue entries, a fixed group order and a fixed CSV schema determine draw and output order. Sets serve only for membership or validation. For byte reproduction use unchanged files and the same Python version as the [review](stage_1_review.md). A change in one facility can affect later draws. Identifiers link records within a run. Their positions across seeds have no scientific meaning.

## Sampling

1. Set aside two positions per mandatory same-model pair and one per required cross-listing. Reserve one primary per global technology from the remaining capacity, starting with the fewest eligible facilities. Ties follow configuration order. Select a facility proportional to its remaining free positions times its locally normalized weight for that technology.
2. Within each facility, select a primary by relative weight, then a profile uniformly within that class, then a model uniformly within the profile. A reserved pair shares this draw. Cross-listing reservations restrict the weighted choice to classes with at least one secondary tag and then to eligible profiles. Fill remaining slots by ordinary weighted sampling. Zero weights exclude primary assignments only.
3. Shuffle positions locally. Select one permitted illumination bundle and one objective set independently and uniformly for each optical instrument, including both members of a pair. Camera, other detector and tag lists are fixed by the profile. Electron profiles skip all optical draws.
4. Sample actual cross-listings without replacement among all eligible instruments and choose one secondary tag uniformly. Select duplicates without replacement from the remaining instruments. Assign a shuffled sequence of station labels within each facility. Emit the primary first, followed by any extra listing.
5. For each applicable group on each listing, draw independently against that facility's configured probability. No draw is made for a non-applicable group. A documented group contains its complete present value or an explicit absence. A group can be omitted on one listing and documented on another.

Reservations change the marginal frequencies. Weights do not guarantee local representation of a class. A small catalogue also creates many incidental same-model pairs. This sampler requires disjoint reservations for coverage, pairs and cross-listing capacity. It rejects insufficient free slots and does not search for alternative allocations in unusually tight user-modified configurations. The supplied configuration has ample capacity.

## Data dictionary

CSV files have a header, comma delimiters, UTF-8 without BOM and LF terminators. Multi-valued cells use JSON arrays. Empty arrays are known empty sets of applicable components. Blank equipment cells denote non-applicability. There are no unknown physical values in this simulation. A blank reporting value must be interpreted using its status.

### facilities.csv

| Column | Meaning |
|---|---|
| facility_id | Unique fictional facility key |
| name | Configured fictional facility name |
| city, country | Geographic labels only |
| focus | Configured descriptive emphasis, with no additional sampling effect |
| html_layout | Inert configuration label reserved for later review |

### equipment_truth.csv

One row per physical instrument. Optical refers to the modeled imaging path. Electron lenses and electron sources are outside this optical schema.

| Column | Meaning |
|---|---|
| equipment_id | Unique physical key |
| facility_id | Foreign key to facilities |
| manufacturer, model | Exact commercial label pair selected from the profile |
| configuration_label | Key in the catalogue's profiles object, shared by instruments with the same simulated design |
| primary_technology | Single class used for physical counts |
| technology_tags | Primary first, then all supported secondary classes, without repeats |
| technique_tags, workflow_tags | Distinct method and use labels in separate arrays |
| illumination_sources | Array of optical source classes |
| excitation_nm | Discrete excitation lines or nominal LED channel centers in nm |
| excitation_ranges_nm | Continuous tunable intervals as [lower, upper] pairs in nm, lower strictly below upper |
| sted_depletion_nm | STED depletion wavelengths in nm, excluded from discrete excitation and tuning intervals |
| laser_power_mw | Synthetic nominal source powers in mW, one per laser line, then tuning interval, then depletion line, in array order. No LED powers or sample-plane doses |
| camera_types | Optical camera classes. An empty array indicates no camera in this imaging path |
| other_detector_types | Detectors outside the optical camera field, including electron imaging sensors |
| objectives | Array of objects with magnification (dimensionless factor), numerical_aperture (dimensionless) and immersion_medium (air, water or oil) |

### listing_truth.csv

| Column | Meaning |
|---|---|
| listing_id | Unique listing key |
| equipment_id, facility_id | Physical and facility foreign keys that must agree |
| listing_kind | primary, cross_listing or duplicate |
| visible_instrument_label | Local station label shared by all listings of exactly one instrument in a facility |
| display_name | Product and station text. Duplicate listings reorder the name |
| technology_category | Primary for primary and duplicate listings, distinct supported secondary for cross-listings |

### reporting_truth.csv

The composite key is (listing_id, field). Each listing_id references a listing and occurs five times. The status column controls the meaning of value_json.

| field | Source for a Reported value_json |
|---|---|
| illumination | illumination_sources array |
| wavelengths | Object with excitation_nm, excitation_ranges_nm and sted_depletion_nm arrays. Empty subarrays are retained when another subarray has a value |
| camera | camera_types array |
| other_detector | other_detector_types array |
| objectives | objectives array of objects |

| status | Interpretation | value_json |
|---|---|---|
| Reported | Applicable, documented and present | JSON as above |
| Explicitly no | Applicable and documented as absent, including a completely empty wavelength group | Blank |
| Not reported | Applicable, documentation omitted regardless of actual presence | Blank |
| Not applicable | Outside the modeled modality | Blank |

Laser power stays in equipment truth only. The reporting table has no optional fields. Aurora has zero probability of reporting objectives. For electron instruments only other_detector is applicable, even when optical reporting probabilities are positive.

For any later evaluation, combine visible evidence per instrument across listings, retaining explicit negatives. An omission on another listing provides no contrary evidence. Keep truth keys, hidden equipment fields and evaluator files out of acquisition inputs. Only the local station label is intended as visible identity evidence.

## Compatibility and review boundaries

A catalogue profile permits only its listed models, fixed tags and detector arrays, and the Cartesian product of its listed whole illumination bundles and whole objective sets. Each objective references a complete curated tuple. No numerical field is drawn independently. Tests bound aperture below 1.00 for air, 1.33 for water and 1.52 for oil. The wavelength and power bounds in tests are sanity checks for this catalogue only.

| Profile | Optical design or electron imaging mode | Permitted secondary listing |
|---|---|---|
| Epifluorescence | Multichannel LEDs, optical camera | None |
| Point scanning | Fixed lasers, photomultiplier tube (PMT) | None |
| Depletion imaging | Separate excitation and depletion lasers, hybrid detector, oil objective | Confocal |
| Transmission EM, Scanning EM | Electron imaging sensor or secondary electron detector respectively, all optical cells blank | None |
| Disk scanning | Fixed lasers, camera, high-NA oil option | Confocal or Super-resolution |
| Plane illumination | Fixed lasers, camera, low-power water objective | None |
| Two-photon scanning | Tunable pulsed laser, non-descanned PMT, water objective | None |
| Slide digitization | LED fluorescence, camera, dry objectives | Widefield |
| Macro zoom | LED fluorescence and low magnification | None |
| Multiplex imaging | LED fluorescence and multispectral tissue workflow | Slide scanning |
| Stereo zoom | Reflected white LED light, camera, no fluorescence excitation channels | None |

Selected modality checks include the [Evident IXplore brochure](https://adobeassets.evidentscientific.com/content/dam/mis/ix83/brochures/N8601530_IXplore_EN_Brochure_2024_03_Web.pdf#page=9), [Leica STED overview](https://downloads.leica-microsystems.com/TCS%20SP8/Brochure%20or%20Flyer/Leica%20TCS%20SP8%20STED%203X-Flyer_EN.pdf#page=3), [Miltenyi light-sheet manual](https://static.miltenyibiotec.com/asset/150655405641/document_fhp8d82blt1kf6ufnkmf1mj41g?content-disposition=inline#page=15) and [Akoya slide imaging manual](https://www.akoyabio.com/wp-content/uploads/2020/04/PolarisUserManual_1_0_10_rev0.pdf#page=15). These support broad modality choices only.

Review the simplifications before interpreting results. All primary super-resolution examples use STED. The spatial class represents a multiplex tissue workflow. A white-light stereo profile has an applicable but empty fluorescence group. Optical absence refers only to the simulated path and excludes auxiliary hardware. Objective compatibility with a specific stand, immersion system or clearing medium, detector options, power values and tunable limits have not been verified for the named products. No product specification, market share or real facility capability can be inferred.
