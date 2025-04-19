#!/usr/bin/env python
"""
Crea data/processed/scenario.parquet con mandatory_sets, optional_sets,
standard_variant y expert_variant para cada escenario.
"""
import re, argparse, pandas as pd, pathlib

CONTENTS_RE = re.compile(r"Contents:\s*(.*?)\.\s*Setup:", re.S | re.I)

def parse_contents(txt: str, scenario_id: str):
    if not isinstance(txt, str):
        return [scenario_id], [], "standard", "expert"

    # --- recortar sólo la primera frase (hasta el primer '.') -------------
    first_sent = txt.split(".")[0]
    clean = first_sent.replace("<b>", "").replace("</b>", "")

    # --- separador antes de "Standard" / "Encounter sets" ------------------
    pre_std = re.split(r"Standard.*Encounter sets", clean, flags=re.I)[0]

    # --- lista provisional -------------------------------------------------
    mandatory = re.split(r",\s*| and ", pre_std)
    mandatory = [s.strip().lower() for s in mandatory if s.strip()]

    # --- variantes Standard / Expert --------------------------------------
    std_var = ("standard iii" if "Standard III" in txt else
               "standard ii"  if "Standard II"  in txt else
               "standard")
    exp_var = ("expert ii"    if "Expert II"   in txt else "expert")

    # --- opcionales --------------------------------------------------------
    m_opt = re.search(r"\((.*?)\)", txt)
    optional = re.split(r",\s*", m_opt.group(1)) if m_opt else []

    # --- siempre incluir scenario_id --------------------------------------
    if scenario_id not in mandatory:
        mandatory.insert(0, scenario_id)

    return mandatory, [o.lower() for o in optional], std_var, exp_var



def main(cards: str, out: str):   # <- nombres simplificados
    cards_df = pd.read_parquet(cards)

    mask = (cards_df.type_code == "main_scheme") & (cards_df.stage == 1)
    main_schemes = cards_df.loc[mask]

    rows = []
    for _, row in main_schemes.iterrows():
        mand, opt, std_v, exp_v = parse_contents(row["text"], row["set_code"])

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