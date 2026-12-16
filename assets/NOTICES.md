# Stage 4 third-party notices

## Natural Earth

Made with Natural Earth. The 1:110 million land and admin-0 land boundaries are public-domain Natural Earth vector data. See the [terms of use](https://www.naturalearthdata.com/about/terms-of-use/) and [Natural Earth Vector v5.1.2](https://github.com/nvkelso/natural-earth-vector/releases/tag/v5.1.2). Lines reflect the upstream representation at this scale.

The reviewed subset in `european-microscopy-analytics` covered 11° W to 25° E and 37° N to 56° N. For the wider Stage 4 extent, the two full layers were obtained once with approval. Their SHA-256 values matched the sibling project's `THIRD_PARTY_NOTICES.md` before processing.

| Official GeoJSON | SHA-256 of download |
| --- | --- |
| [Land](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_110m_land.geojson) | `9e0729ee253ca7d7a5c4ae9395fb1902264c5377c52e224d13dd85010e2835d9` |
| [National land boundaries](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_110m_admin_0_boundary_lines_land.geojson) | `d42479fd79552cca4eec7f85fcdca717a790d29ff06be7676f1af0568c6d3f7c` |

The [bundled GeoJSON](natural_earth_110m_europe.geojson) retains polygons and individual line parts whose bounding boxes intersect 12° W to 26° E and 36° N to 59° N. It preserves coordinates and ring structure, replaces attributes with layer names and stores land first, then boundaries in source order. All 61 previously reviewed features matched exactly. The wider selection adds three boundary lines. The map clips the seven polygons and 57 lines to the configured extent at render time. The bundle SHA-256 is `e05cea9f02e2e1a7fbb715f3cabdde63efa560c2b1906080ddff8c43d1c5fb16`.

## Typography and colors

The PDFs embed subsets of DejaVu Sans supplied by Matplotlib. The [font notice](DejaVu.txt) retains the copyright and permission text from the prepared portfolio. The configured facility colors include values from the [Okabe and Ito palette](https://jfly.uni-koeln.de/color/).
