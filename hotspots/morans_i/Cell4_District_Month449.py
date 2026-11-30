# ===================== CELL 4: District monthly Gi* + Moran's I on corrected counts (449 incidents) =====================
import arcpy, os
import pandas as pd
from collections import Counter

arcpy.env.overwriteOutput = True
gdb = arcpy.mp.ArcGISProject("CURRENT").defaultGeodatabase
arcpy.env.workspace = gdb
OUT_XLSX = r"C:\Users\hnric\Box\CrimeClustering\Morans I\District_Month_Corrected_2023.xlsx"
THR = 31494.86   # ISA distance for Districts (feet)
K = 4            # KNN neighbors used for District Gi*


def dkey(v):
    try:
        return int(float(str(v).strip()))
    except (TypeError, ValueError):
        return None


def bins(fc):
    return dict(sorted(Counter(r[0] for r in arcpy.da.SearchCursor(fc, ["Gi_Bin"])).items()))


def gi(in_fc, field, out_fc, concept, thr):
    nn = K if concept == "K_NEAREST_NEIGHBORS" else None
    return arcpy.stats.HotSpots(in_fc, field, out_fc, concept, "EUCLIDEAN_DISTANCE", "NONE",
                                thr, None, None, "NO_FDR", nn)


# 1. 22 Districts with corrected monthly counts from the Month point layer
month_counts = Counter(dkey(r[0]) for r in arcpy.da.SearchCursor("Month", ["District"]))
print("Month layer incidents:", sum(month_counts.values()), "| without District:", month_counts.get(None, 0))

dist = os.path.join(gdb, "Districts_Month449")
arcpy.management.CopyFeatures("Districts_ExportFeatures", dist)
with arcpy.da.UpdateCursor(dist, ["District"]) as cur:      # drop the 3 features without a District ID
    for (d,) in cur:
        if dkey(d) is None:
            cur.deleteRow()
arcpy.management.AddField(dist, "Month_449", "LONG")
with arcpy.da.UpdateCursor(dist, ["District", "Month_449"]) as cur:
    for d, _ in cur:
        cur.updateRow([d, month_counts.get(dkey(d), 0)])
arcpy.management.AddField(dist, "MI_ID", "LONG")
oid = arcpy.Describe(dist).OIDFieldName
arcpy.management.CalculateField(dist, "MI_ID", f"!{oid}!", "PYTHON3")
vals = [r[0] for r in arcpy.da.SearchCursor(dist, ["Month_449"])]
print(f"Districts: {len(vals)} | monthly incidents assigned: {sum(vals)}")

SPECS = [("IVD", "INVERSE_DISTANCE", THR),
         ("IVD2", "INVERSE_DISTANCE_SQUARED", THR),
         ("FDB", "FIXED_DISTANCE_BAND", THR),
         ("ZOID", "ZONE_OF_INDIFFERENCE", THR),
         ("KNN", "K_NEAREST_NEIGHBORS", None),
         ("CE", "CONTIGUITY_EDGES_ONLY", None),
         ("CEC", "CONTIGUITY_EDGES_CORNERS", None)]

# 2. Validation: re-run ANNUAL District Gi* and compare with the existing Dis_Year_* layers
print("\nValidation (annual Districts): re-run vs. existing Dis_Year_*")
all_match = True
for tag, concept, thr in SPECS:
    out = os.path.join(arcpy.env.scratchGDB, f"chk_Year_{tag}")
    gi(dist, "F2023_total", out, concept, thr)
    new, old = bins(out), bins(f"Dis_Year_{tag}")
    all_match = all_match and new == old
    print(f"  {tag:<5} re-run {new}  existing {old}  {'MATCH' if new == old else 'DIFFERENT'}")
print("All settings reproduce the original Gi*:", all_match)

# 3. Corrected monthly District Gi* (saved as Dis_Month449_<spec>) + Moran's I / General G
swm = os.path.join(arcpy.env.scratchFolder, "knn4_District_Month449.swm")
arcpy.stats.GenerateSpatialWeightsMatrix(dist, "MI_ID", swm, "K_NEAREST_NEIGHBORS", "EUCLIDEAN",
                                         1, None, K, "ROW_STANDARDIZATION")
print("\nCorrected monthly District results (hot/cold = 95%+ bins):")
rows = []
for tag, concept, thr in SPECS:
    out = os.path.join(gdb, f"Dis_Month449_{tag}")
    gi(dist, "Month_449", out, concept, thr)
    b = bins(out)
    hot = b.get(2, 0) + b.get(3, 0)
    cold = b.get(-2, 0) + b.get(-3, 0)
    if concept == "K_NEAREST_NEIGHBORS":
        args = ("GET_SPATIAL_WEIGHTS_FROM_FILE", "EUCLIDEAN_DISTANCE", "ROW", None, swm)
    else:
        args = (concept, "EUCLIDEAN_DISTANCE", "ROW", thr, None)
    mi = arcpy.stats.SpatialAutocorrelation(dist, "Month_449", "NO_REPORT", *args)
    gg = arcpy.stats.HighLowClustering(dist, "Month_449", "NO_REPORT", *args)
    mi_i, mi_z, mi_p = float(mi.getOutput(0)), float(mi.getOutput(1)), float(mi.getOutput(2))
    gg_z, gg_p = float(gg.getOutput(1)), float(gg.getOutput(2))
    rows.append({"Spec": tag, "Gi_Bin": str(b), "Hot (95%+)": hot, "Cold (95%+)": cold,
                 "Morans_I": mi_i, "Moran_z": mi_z, "Moran_p": mi_p, "GeneralG_z": gg_z, "GeneralG_p": gg_p})
    print(f"  {tag:<5} hot={hot} cold={cold} {b} | I={mi_i:.4f} z={mi_z:.2f} p={mi_p:.4f} | G z={gg_z:.2f} p={gg_p:.4f}")

pd.DataFrame(rows).to_excel(OUT_XLSX, index=False)
print("\nSaved:", OUT_XLSX, "| hotspot layers saved as Dis_Month449_<spec>")
