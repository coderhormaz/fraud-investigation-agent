"""One-off: legit cases must have empty connected_* fields."""
import glob
import json

bad = 0
for f in sorted(glob.glob("cases/*.json")):
    c = json.load(open(f))["case"]
    if c["verdict"] == "legitimate":
        ok = not c["connected_card_ids"] and not c["connected_device_profiles"]
        bad += not ok
        print(f.split("\\")[-1], "connected clean:", ok,
              c["connected_card_ids"], c["connected_device_profiles"])
print("LEGIT CLEAN" if bad == 0 else f"{bad} DIRTY")
