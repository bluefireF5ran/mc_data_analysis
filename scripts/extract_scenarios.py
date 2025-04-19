#!/usr/bin/env python
"""
Extrae información de cada escenario (mandatory_sets, optional_sets, etc.)
y la guarda en data/processed/scenario.parquet
"""
import re, argparse, pathlib, pandas as pd

# Bloque entero entre Contents: ... Setup:
CONTENTS_RE = re.compile(r"Contents:\s*(.*?)\s*Setup:", re.S | re.I)

def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())

def parse_contents(txt: str, scenario_id: str):
    """
    Devuelve:
        mandatory_sets : list[str]
        optional_sets  : list[str]
        standard_var   : str   (standard | standard ii | standard iii)
        expert_var     : str   (expert   | expert ii)
    """
    txt = (txt or "")
    txt = (txt.replace("<b>", "").replace("</b>", "")
               .replace("<i>", "").replace("</i>", ""))

    # -------- valores por defecto
    default = ([scenario_id], [], "standard", "expert")
    m = CONTENTS_RE.search(txt)
    if not m:
        return default

    block = m.group(1)                           # TODO entero hasta Setup

    # -------- detectar Standard / Expert variantes
    std_var = ("standard iii" if "Standard III" in block else
               "standard ii"  if "Standard II"  in block else
               "standard")
    exp_var = ("expert ii"    if "Expert II"   in block else
               "expert")

    # -------- mandatory: todo antes de la palabra Standard Encounter set
    pre_std = re.split(r"Standard Encounter set", block, flags=re.I)[0]

    raw_mand = re.split(r",\s*| and ", pre_std)
    mandatory = []
    for token in raw_mand:
        token = token.strip().lower()
        if (token
            and not re.match(r".*\(i{0,3}\)$", token)  # filtra (I), (II)…
            and "instead" not in token):               # filtra frases alternativas
            mandatory.append(token)

    # Asegura que el escenario y la Standard estén presentes
    if scenario_id not in mandatory:
        mandatory.insert(0, scenario_id)
    if std_var not in mandatory:
        mandatory.append(std_var)

    # ---------- opcionales ----------------------------------------------
    OPT_RE = re.compile(
        r"(?:One|Two|Three|Four)\s+modular(?:\s+\w+)*\s+set[s]?"      # permite "encounter"
        r"\s*(?:\(([^)]+)\)|:?\s*([^.]+))",                           # () o texto tras :
        re.I
    )
    opt_match = OPT_RE.search(block)
    optional = []
    if opt_match:
        opt_raw = opt_match.group(1) or opt_match.group(2)
        opt_raw = re.sub(r"[()]", "", opt_raw)
        optional = []
        for o in re.split(r",\s*| and ", opt_raw):
            o = o.strip().lower()
            if o.startswith("recommended:"):
                o = o.split("recommended:", 1)[1].strip()
            if o:
                optional.append(o)

    return mandatory, optional, std_var, exp_var


def main(cards: str, out: str):
    cards_df = pd.read_parquet(cards)
    main1 = cards_df[(cards_df.type_code == "main_scheme") & (cards_df.stage == 1)]

    rows = []
    for _, row in main1.iterrows():
        mand, opt, std_v, exp_v = parse_contents(row["text"], row["set_code"])
        rows.append({
            "scenario_id"      : row["set_code"],
            "name"             : row["name"],
            "mandatory_sets"   : mand,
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
