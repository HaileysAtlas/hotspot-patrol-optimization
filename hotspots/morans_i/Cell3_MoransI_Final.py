# ===================== CELL 3 (final): Moran's I + General G on the exact Gi* layers =====================
import arcpy, os, time
import pandas as pd

arcpy.env.overwriteOutput = True
arcpy.env.workspace = arcpy.mp.ArcGISProject("CURRENT").defaultGeodatabase
OUT_XLSX = r"C:\Users\hnric\Box\CrimeClustering\Morans I\MoransI_GeneralG_2023_Results.xlsx"

INPUTS = [  # (unit, window, feature class, count field) -- District month is run separately in Cell 4
    ("Point", "Year", "points_FDB", "count"),
    ("Beat", "Week", "Beats_Week_FDB", "Sum_of_Beat_Week"),
    ("Beat", "Month", "Beats_Month_FDB", "Sum_of_Beat_Month"),
    ("Beat", "Year", "Beats_Year_FDB", "Sum_of_Beat_2023"),
    ("District", "Week", "Dis_Week_FDB", "Week_Totals"),
    ("District", "Year", "Dis_Year_FDB", "F2023_total"),
]
THRESHOLD_FT = {"Point": 9926.66, "Beat": 17820.73, "District": 31494.86}
K_LIST = {"Point": [4, 8, 12], "Beat": [4], "District": [4]}
SPECS = [("Inverse Distance", "INVERSE_DISTANCE", True),
         ("Inverse Distance Squared", "INVERSE_DISTANCE_SQUARED", True),
         ("Fixed Distance Band", "FIXED_DISTANCE_BAND", True),
         ("Zone of Indifference", "ZONE_OF_INDIFFERENCE", True),
         ("K-Nearest Neighbor", "KNN", False),
         ("Contiguity Edges", "CONTIGUITY_EDGES_ONLY", False),
         ("Contiguity Edges/Corners", "CONTIGUITY_EDGES_CORNERS", False)]

rows = []
for unit, window, fc, field in INPUTS:
    tmp = os.path.join(arcpy.env.scratchGDB, f"mi_{unit}_{window}_{int(time.time())}")   # unique name avoids schema locks
    arcpy.management.CopyFeatures(fc, tmp)
    arcpy.management.AddField(tmp, "MI_ID", "LONG")
    oid = arcpy.Describe(tmp).OIDFieldName
    arcpy.management.CalculateField(tmp, "MI_ID", f"!{oid}!", "PYTHON3")
    n = int(arcpy.management.GetCount(tmp)[0])
    total = sum(r[0] or 0 for r in arcpy.da.SearchCursor(tmp, [field]))
    print(f"\n{unit} {window} ({fc}): n = {n}, incidents = {total:,.0f}")
    runs = []
    for label, concept, uses_dist in SPECS:
        if concept.startswith("CONTIGUITY") and unit == "Point":
            continue
        if concept == "KNN":
            for k in K_LIST[unit]:
                swm = os.path.join(arcpy.env.scratchFolder, f"knn{k}_{unit}_{window}_{int(time.time())}.swm")
                arcpy.stats.GenerateSpatialWeightsMatrix(tmp, "MI_ID", swm, "K_NEAREST_NEIGHBORS", "EUCLIDEAN",
                                                         1, None, k, "ROW_STANDARDIZATION")
                runs.append((f"{label} (k = {k})",
                             ("GET_SPATIAL_WEIGHTS_FROM_FILE", "EUCLIDEAN_DISTANCE", "ROW", None, swm), None, k))
        else:
            d = THRESHOLD_FT[unit] if uses_dist else None
            runs.append((label, (concept, "EUCLIDEAN_DISTANCE", "ROW", d, None), d, None))
    for label, args, d, k in runs:
        row = {"Unit": unit, "Window": window, "Layer": fc, "Spatial relationship": label, "n": n,
               "Incidents": total, "Threshold_ft": d, "k": k, "Expected_I": -1 / (n - 1)}
        try:
            mi = arcpy.stats.SpatialAutocorrelation(tmp, field, "NO_REPORT", *args)
            gg = arcpy.stats.HighLowClustering(tmp, field, "NO_REPORT", *args)
            row.update({"Morans_I": float(mi.getOutput(0)), "Moran_z": float(mi.getOutput(1)),
                        "Moran_p": float(mi.getOutput(2)), "GeneralG": float(gg.getOutput(0)),
                        "GeneralG_z": float(gg.getOutput(1)), "GeneralG_p": float(gg.getOutput(2)),
                        "Warnings": (arcpy.GetMessages(1) or "")[:250]})
            print(f"  {label:<27} I={row['Morans_I']:7.4f} z={row['Moran_z']:6.2f} p={row['Moran_p']:.4f}"
                  f" | General G z={row['GeneralG_z']:6.2f} p={row['GeneralG_p']:.4f}")
        except arcpy.ExecuteError:
            row["Warnings"] = "ERROR: " + arcpy.GetMessages(2)[:250]
            print(f"  {label:<27} ERROR: {arcpy.GetMessages(2)[:150]}")
        rows.append(row)
    pd.DataFrame(rows).to_excel(OUT_XLSX, index=False)   # save after each layer

pd.DataFrame(rows).to_excel(OUT_XLSX, index=False)
print("\nSaved:", OUT_XLSX)
