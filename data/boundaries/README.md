# Area boundaries for Question 4

Question 4 compares traffic stops with injury collisions across areas of Berkeley. Neither the stop data nor the collision data comes with an area code, so this folder holds the two maps we use to assign each stop and collision to an area. Both files were downloaded on December 7, 2026.

| File | What it is | Areas | Source |
| --- | --- | --- | --- |
| `police_beats.geojson` | Berkeley Police Department patrol beats (`Balanced_Beats_V2`) | 14 | [BPD Transparency Hub](https://www.arcgis.com/home/item.html?id=7b1491d61e424674972f98c582afc374) |
| `census_tracts_2010.geojson` | 2010 U.S. Census tracts covering Berkeley | 33 | [City of Berkeley Open Data](https://data.cityofberkeley.info/d/r8ss-h3nd) |

[`sources.csv`](sources.csv) lists the download link, retrieval date, number of areas, and SHA-256 checksum for each file.

## Why we use both

- **Census tracts are the main unit for the statistics.** With 33 areas, there are enough data points for a rank correlation and a count regression. The `totalpop` column gives each tract's 2010 population, which we use as a control.
- **Police beats are the unit BPD patrols by.** Findings such as "Beat 7 gets fewer stops than its crashes would predict" are easier to act on. With only 14 beats, though, the statistics are weak, so we use beats for maps and to check that the tract results hold.

If the conclusions agree at both scales, they are less likely to depend on where the boundaries happen to be drawn.

## Key columns

- `police_beats.geojson`: `Sector` is the beat number (1 to 14). The `areasqmile` and `lengthmile` columns are blank for most beats and are not used.
- `census_tracts_2010.geojson`: `tractce10` is the tract code, `geoid10` is the full census ID, and `totalpop` is the 2010 population.

## Coordinates

Both files use latitude and longitude (WGS84, EPSG:4326), the same system as the stop data. The collision data uses Web Mercator x/y (EPSG:3857), so the collision points are converted to latitude and longitude before they are matched to these areas.

## Checksums

ArcGIS and Socrata build these GeoJSON files on request, so downloading them again may give a file that differs byte for byte even if the boundaries are unchanged. The checksums identify the copies used in our analysis. To check that your files match:

```bash
shasum -a 256 data/boundaries/*.geojson
```

Compare the output with the `sha256` column in `sources.csv`.
