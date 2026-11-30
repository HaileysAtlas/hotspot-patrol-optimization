# From Hot Spots to Patrol

Code, derived data, and results for:

> Richardson, H. N., & Curtin, K. M. *From Hot Spots to Patrol: Optimizing Drug Enforcement Resource Allocation.* Manuscript in preparation for submission to *Policing: An International Journal*.

This repository supports Paper 2 (Local scale) of the dissertation *Geographic Approaches to Intelligence-Based Law Enforcement Resource Allocation Across Spatial Scales* (Richardson, The University of Alabama, 2027).

## What the study does

Hot spot maps show where recorded drug activity is concentrated but not where a drug enforcement unit should be based or how its patrol time should be spent. Using 2023 narcotics incidents in Chicago, the study links three steps:

1. **Hot spot identification.** Getis-Ord Gi\* under seven spatial relationships for incident points, police beats, and police districts, in weekly, monthly, and annual windows, with global Moran's I and General G.
2. **Task-force placement.** A maximal covering location problem (MCLP) with hotspot-weighted demand, solved with Gurobi across resource budgets and coverage radii.
3. **Directed patrol.** A team orienteering problem (Chao, Golden & Wasil, 1996) that routes patrol vehicles through the highest-risk street segments of Beat 1122 within a fixed patrol time. The 189 scenarios were confirmed with Gurobi 13.0.1. Network spatial autocorrelation of the segments is computed in R with `spdep`.

## Repository layout

| Folder | Contents |
|---|---|
| `hotspots/tables/` | Gi\* results exported from ArcGIS Pro for each spatial relationship (CE, CEC, FDB, IVD/IDV, IVD2/IDV2, KNN, ZOID), by unit and window (`Beats_2023`, `Beats_Month`, `Beats_Week`, `Districts_*`, `Points`), and the combined `Master_HS_Table.xlsx`, `beats_Year.xlsx`, `districts_year.xlsx` |
| `hotspots/morans_i/` | Global Moran's I and General G scripts (ArcGIS Pro) and results, including the corrected monthly district table |
| `mclp/` | `Local_MCLP_Hotspot_Demand.ipynb`: ArcGIS Pro notebook that builds hotspot-weighted demand and solves the MCLP with Gurobi |
| `patrol/` | Team orienteering solver (`top_lib.py`), Gurobi confirmation scripts, and the pipeline in `patrol/scripts/` (`s1_rank` incident ranking, `s2_net`/`s2b_contract` street network, `s3_assign` incident-to-segment assignment, `s4_risk` segment risk, `s6_grid` scenario grid, `m_maps`/`m_routes` figures) |
| `patrol/data/` | Beat 1122 street segments with risk scores (`.gpkg`) and the solver bundle (`Patrol_Bundle_1122.npz`) |
| `patrol/results/` | Scenario grid, results workbook, and Gurobi confirmation outputs |
| `patrol/network_autocorrelation/` | R script, spatial weights (contiguity, 500 ft, 1,000 ft network), global and local statistics, and the ArcGIS Pro notebook |
| `figures/` | Manuscript figures |

## Data sources

- **Chicago narcotics incidents, 2023 (and 2015–2024 for patrol risk)**: City of Chicago Data Portal, *Crimes – 2001 to Present* (dataset `ijzp-q8t2`), https://data.cityofchicago.org/Public-Safety/Crimes-2001-to-Present/ijzp-q8t2, primary type NARCOTICS.
- **Police beats, districts, and stations**: City of Chicago Data Portal (*Boundaries – Police Beats*, *Boundaries – Police Districts*, *Police Stations*).
- **Streets**: U.S. Census Bureau, TIGER/Line 2022 roads, Cook County, IL (`tl_2022_17031_roads`).

Raw downloads are not included. Place them under `data/raw/` (and the TIGER and station shapefiles under `gis/`) using the file names in the scripts.

## Reproducing the results

- **Hot spots and Moran's I**: run the scripts in `hotspots/morans_i/` inside ArcGIS Pro (3.5) with the project layers; the exported Gi\* tables are provided in `hotspots/tables/`.
- **MCLP**: open `mclp/Local_MCLP_Hotspot_Demand.ipynb` in an ArcGIS Pro notebook, set `MASTER_EXCEL` to `hotspots/tables/Master_HS_Table.xlsx`, and run the cells (Gurobi 12.0.2 was used).
- **Patrol**: from `patrol/`, run `python scripts/s1_rank.py`, then `python scripts/s2_net.py 1122`, `s2b_contract.py 1122`, `s3_assign.py 1122`, `s4_risk.py 1122`, and `s6_grid.py 1122 120`. To confirm the reported scenarios without rebuilding the network, run `Confirm_Gurobi_Patrol_Standalone.py` with `Patrol_Bundle_1122.npz` and `Patrol_TOP_Grid_1122.csv` in the same folder.
- **Network autocorrelation**: `Rscript patrol/network_autocorrelation/Network_Autocorrelation_Beat1122.R`.

The scripts use paths relative to their working folder; adjust them if your layout differs.

## Software

ArcGIS Pro 3.5; Python 3 with NumPy, pandas, SciPy, GeoPandas, Shapely, NetworkX, Matplotlib, and `gurobipy`; Gurobi 12.0.2 (MCLP) and 13.0.1 (patrol confirmation); R with `spdep`.

## License

Code is released under the MIT License (see `LICENSE`). Derived data, results, and figures are released under CC BY 4.0. The underlying crime records remain subject to the City of Chicago Data Portal terms. A Gurobi license is required to solve the optimization models.

## Contact

Hailey N. Richardson, Laboratory for Location Science, Department of Geography and the Environment, The University of Alabama.
