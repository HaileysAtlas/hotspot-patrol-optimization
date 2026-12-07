# Calls for service as alternative demand

Supports the "Calls for Service as Alternative Demand" (Methods) and "Calls for Service as Demand" (Results) sections of Paper 2.

## Data

`SellingNarcotics_911Calls_2023_by_Beat.csv`: dispatched 911 calls with the call type **SELLING NARCOTICS**, January 1 to December 31, 2023, by police beat (`beat`, `calls`).

- **Source**: City of Chicago Office of Inspector General, *911 Calls by Geography* dashboard (geographic detail: Beat; call type: SELLING NARCOTICS; timeframe 1/1/2023 to 12/31/2023), data last updated December 6, 2026, read December 7, 2026. The dashboard reports calls received by the Office of Emergency Management and Communications for which a public safety unit was dispatched.
- **How the counts were obtained**: the dashboard has no download option, so the counts were read from its beat table. Most entries were checked against the table's calls-per-100,000 and population columns. The 266 beats listed sum to 11,698 of the 11,700 calls the dashboard reports citywide; beats not listed (for example 1431, 1432, 1813 and the O'Hare beats 1650-1655) had no calls.
- **Limits**: calls are counted when a unit is dispatched, so one location can generate several calls; calls cannot be linked to the incidents that followed; counts are beat totals for one year.

## Analysis

`calls_vs_incidents.py` (run from the repository root; needs `data/raw/Crimes_2023.csv`):

1. Checks that the Python Gi\* reproduces the annual incident hot spots and demand in Table 2.
2. Computes Gi\* with call counts under the same seven spatial relationships (distance threshold 17,820.73 ft).
3. Solves the beat-level MCLP (15,000 ft; one and two teams) by enumeration, with hotspot-weighted and unweighted demand, for incidents and for calls.
4. Writes `Paper2_911_Calls_vs_Incidents_2023.xlsx` (sheets `Beats`, `HotSpots_MCLP`, `GiValidation`).

Where several selections are equally optimal, the script reports the one covering the most hot spot beats, with ties broken by the lowest beat number; for two teams, the pair reported can differ from the equally optimal pair listed in Table 2.
