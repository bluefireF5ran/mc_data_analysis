#!/usr/bin/env python
"""
Crea data/processed/scenario.parquet con mandatory_sets, optional_sets,
standard_variant y expert_variant para cada escenario.
"""
import re, argparse, pandas as pd, pathlib

CONTENTS_RE = re.compile(r"Contents:\s*(.*?)\.\s*Setup:", re.S | re.I)

def parse_contents(txt: str):
    """Devuelve (mandatory, optional, std_var, exp_var)."""
    # --- caso texto vacío o NaN -------------------------------------------
    if not isinstance(txt, str):
        return [], [], "standard", "expert"

    txt = txt.replace("<b>", "").replace("</b>", "")
    m = CONTENTS_RE.search(txt)
    if not m:
        return [], [], "standard", "expert"
    contents = m.group(1)

    # --- opcionales, variantes, mandatory (igual que antes) ---------------
    opt_match = re.search(r"\((.*?)\)", contents)
    optional = re.split(r",\s*", opt_match.group(1)) if opt_match else []

    std_var = ("standard iii" if "Standard III" in contents else
               "standard ii"  if "Standard II"  in contents else
               "standard")
    exp_var = ("expert ii"    if "Expert II"   in contents else
               "expert")

    mand_text = contents.split("Standard")[0]
    mandatory = re.split(r",\s*| and ", mand_text)
    mandatory = [s.strip() for s in mandatory if s.strip()]

    return [s.lower() for s in mandatory], \
           [s.lower() for s in optional], \
           std_var, exp_var


def main(cards: str, out: str):   # <- nombres simplificados
    cards_df = pd.read_parquet(cards)

    mask = (cards_df.type_code == "main_scheme") & (cards_df.stage == 1)
    main_schemes = cards_df.loc[mask]

    rows = []
    for _, row in main_schemes.iterrows():
        mand, opt, std_v, exp_v = parse_contents(row["text"])
        rows.append({
            "scenario_id"      : row["set_code"],
            "name"             : row["name"],
            "mandatory_sets"   : mand + [std_v],
            "optional_sets"    : opt,
            "standard_variant" : std_v,
            "expert_variant"   : exp_v,
        })

    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(out, index=False)
    print(f"✅  Escenarios procesados: {len(rows)} → {out}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", default="data/processed/raw_cards.parquet")
    ap.add_argument("--out",   default="data/processed/scenario.parquet")
    main(**vars(ap.parse_args()))