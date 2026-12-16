# Stage 3 output dictionary

The nine CSVs in `build/stage3/` use a header row, UTF-8 without BOM and LF endings. All IDs are local to the reconstruction. `RAW-` numbers follow sorted (source_path, anchor) locators. `INST-` numbers follow sorted (facility_slug, station_label) keys. Numbers can change if the set of keys changes. The station key identifies an instrument even when other stations share its manufacturer and model.

| CSV | Unique key | Other columns and meaning |
| --- | --- | --- |
| facilities.csv | facility_slug | The first public path segment is the slug. name, city and country come from the facility index. |
| crawl_log.csv | source_path | Root-relative HTML path without a leading slash. http_status is the HTTP response code and sha256 covers the received bytes. The stylesheet is checked separately. |
| raw_listings.csv | raw_id | facility_slug and the unique source_path, anchor pair locate a listing. display_name_raw includes station_raw. category_raw is the displayed category. technical_html_raw is the parsed technical fragment serialized by BeautifulSoup. technical_text_raw joins its visible text nodes with spaces. |
| normalized_listings.csv | raw_id | facility_slug, station_label, manufacturer, model and technology_category after whitespace, station and alias normalization. |
| equipment_mapping.csv | raw_id | equipment_id links each listing to one instrument. Several listings may link to the same instrument. |
| equipment.csv | equipment_id | facility_slug, station_label, manufacturer, model and technology_tags, a sorted JSON array of distinct listed categories. |
| technology_associations.csv | equipment_id, technology | One row per visible category in technology_tags, including cross-listings. |
| listing_metadata.csv | raw_id, field | status, value_json and evidence_text. The span is copied from technical_text_raw and is empty only for omissions. |
| equipment_metadata.csv | equipment_id, field | status, value_json and evidence_raw_ids. This sorted JSON array includes every contributing listing ID and is empty for omissions. |

Raw HTML retains visible content and structure. Serialization can normalize tag syntax and attributes. Use the source locator and crawl hash to inspect exact page bytes. Each metadata table uses the [configured field order](../config/extraction.json) within each ID.

## Evidence and values

| Status | Meaning | value_json |
| --- | --- | --- |
| Reported | Actual value disclosed | JSON as below |
| Explicitly no | Explicit absence | Blank |
| Not reported | No statement | Blank |
| Not applicable | Explicit modality exclusion | Blank |

- `illumination`, `camera` and `other_detector` hold arrays of component strings. Electron detection remains in `other_detector`.
- `wavelengths` holds an object with `excitation_nm`, `excitation_ranges_nm` and `sted_depletion_nm`. Discrete excitation and depletion are arrays of numbers. Each tuning interval is a lower and upper endpoint pair. Empty arrays are retained. The parser converts µm with decimal arithmetic and accepts whole-nm results for these sites.
- `objectives` holds an array of objects. Each keeps `magnification` (factor), `numerical_aperture` and `immersion_medium` together in source order.

The name splitter recognizes Akoya Biosciences, Evident, FEI, Femtonics, Leica, Miltenyi Biotec, Olympus and Zeiss. It accepts both manufacturer-first and station-first names. ZEISS maps to Zeiss, EVID. to Evident, Akoya Bio. to Akoya Biosciences and s-CMOS to sCMOS. Raw text retains the displayed spelling. Station numbers use at least two digits.

Integration ignores omissions when other listings provide evidence. All remaining statuses and complete normalized values must agree. Disagreements stop the run. A documented applicable field has status Reported or Explicitly no. Exclude Not applicable from the denominator. No primary technology, latent capabilities, power or imputed values are supplied.
