# ZariSQL data and attribution

The five CSVs at this directory's top level are the original **synthetic**
pilot fixtures. The [Phase 01 tables](phase01/tables/) contain one
archive-derived weather series and two fictional factory series for 2025.

## Surat weather

[Weather data by Open-Meteo.com](https://open-meteo.com/) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See
[Open-Meteo's attribution and sources](https://open-meteo.com/en/licence).
This credit covers the [monthly snapshot](snapshots/surat-2025.json.gz),
its derivatives named `surat_gfs_era5_2025`, the corresponding
[analysis](phase01/reports/weather_metrics.csv), the [Surat panel](../artwork/phase02/surat-2025.png)
and its [January 1 diagram](../artwork/phase02/locator.png).

- NOAA National Centers for Environmental Prediction,
  [Global Forecast System](https://www.nco.ncep.noaa.gov/pmb/products/gfs/),
  via the Open-Meteo [Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api).
- Hersbach et al. (2023), [ERA5 hourly data on single levels from 1940
  to present](https://doi.org/10.24381/cds.adbb2d47), ECMWF, via the
  [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api).
  Generated using Copernicus Climate Change Service information for 2025.
  Neither the European Commission nor ECMWF is responsible for this use.
- Zippenfenig (2023), [Open-Meteo.com Weather API](https://doi.org/10.5281/zenodo.7970649).

ZariSQL wrapped and compressed the monthly responses, selected 09:00 UTC,
joined the values to calendar dates, converted temperatures to integer
tenths of a degree Celsius, exported CSV and Parquet and calculated errors
against ERA5 reanalysis. The panel draws those daily integers as stitches.
The diagram magnifies the first day and shows how to read it.
The [manifest](phase01/manifest.json) records the
requests, dates, grids and checksums. Preserve the attribution, licence
link and change notice when reusing the weather data. No endorsement is
implied.

## Synthetic sources and scope

The [fictional plant recipe](provenance/factory_2025.json) is provenance
for local generation only. No employer records are used. The synthetic
pilot rows, factory rows and project code are separate from the weather
data licence. Access to the free API is subject to its own
[non-commercial terms](https://open-meteo.com/en/terms) and
[limits](https://open-meteo.com/en/pricing).

See the [input guide](../docs/INPUTS.md) for field units, time alignment,
nulls, cohort rules and offline reproduction.
