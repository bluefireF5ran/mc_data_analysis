# -- extract_scenarios.py
import re, pandas as pd
main = df[(df.type_code=="main_scheme") & (df.stage==1)]
scen_rows = []
for _, row in main.iterrows():
    txt = row['text']          # campo del JSON
    mand, rec, std_var, exp_var = parse_contents(txt)
    scen_rows.append({"scenario_id": row['set_code'],
                      "name": row['name'],
                      "mandatory_sets": mand,
                      "recommended_sets": rec,
                      "standard_variant": std_var,
                      "expert_variant": exp_var})
pd.DataFrame(scen_rows).to_parquet("scenario.parquet")
