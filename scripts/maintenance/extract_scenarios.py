#!/usr/bin/env python
"""
Extrae info de cada escenario (mandatory_sets, optional_sets, etc.)
y la guarda en data/processed/scenario.parquet
"""
import re, argparse, pathlib, pandas as pd

# --------------------------------------------------  RegEx globales
CONTENTS_RE = re.compile(r"Contents:\s*(.*?)\s*Setup:", re.S | re.I)
OPT_RE      = re.compile(
    r"(?:One|Two|Three|Four)\s+modular(?:\s+\w+)*\s+set[s]?"
    r"\s*(?:\(([^)]+)\)|:?\s*([^.]+))", re.I
)
ENV_RE      = re.compile(
    r"Put (?:the )?([\w\s'-]+?) environment[s]? into play", re.I
)
SS_RE       = re.compile(
    r"Put the ([\w\s!',-]+?) side schemes? into play", re.I
)

def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())

def parse_contents(txt: str, scenario_id: str):
    """
    Devuelve siempre 7 valores:
      mandatory_sets, optional_sets,
      standard_var, expert_var,
      starting_envs, starting_sides,
      multi_deck (bool)
    """
    txt = (txt or "")
    # limpiar tags básicos
    for tag in ("<b>","</b>","<i>","</i>"):
        txt = txt.replace(tag, "")
    m = CONTENTS_RE.search(txt)
    if not m:
        # Sin bloque Contents → valores por defecto
        return [scenario_id], [], "standard", "expert", [], [], False

    block = m.group(1).strip()

    # 1) Detectar multi_deck (Wrecking Crew)
    multi_deck = (
        "encounter decks" in block.lower() and
        "wrecker" in block.lower() and
        "thunderball" in block.lower()
    )
    if multi_deck:
        # Extraer la PRIMERA frase (hasta primer punto) 
        first_sent = block.split(".", 1)[0]
        # Quitar el sufijo "as villains" y la letra A/B
        parts = re.split(r",\s*| and ", first_sent)
        villains = []
        for p in parts:
            p = p.strip()
            # eliminar "as villains" y "A"/"B"
            p = re.sub(r"\s*as villains.*", "", p, flags=re.I)
            p = re.sub(r"\s+[AB]$",   "", p)
            if p:
                villains.append(p.lower())
        mandatory = [scenario_id] + villains
        # No hay standard o variants en multi_deck
        return mandatory, [], "standard", "expert", [], [], True

    # 2) Variables normal/expert
    std_var = ("standard iii" if "Standard III" in block else
               "standard ii"  if "Standard II"  in block else
               "standard")
    exp_var = ("expert ii"    if "Expert II"   in block else
               "expert")
 
    # ——— 3) EXTRAER MANDATORY ———
    ## 1) quitamos TODO lo que haya entre paréntesis (incluyendo paréntesis anidados)
    no_paren = re.sub(r'\([^()]*\)', '', block)
    # Repetir para eliminar paréntesis anidados restantes
    no_paren = re.sub(r'\([^()]*\)', '', no_paren)
    # Limpiar cualquier paréntesis restante
    no_paren = no_paren.replace('(', '').replace(')', '')

    ## 2) cogemos hasta “encounter sets”
    before_enc = no_paren.lower().split('encounter sets', 1)[0]

    ## 3) descartamos hasta el último punto para quitar trozos previos
    if '.' in before_enc:
        mandatory_part = before_enc.rsplit('.', 1)[-1]
    else:
        mandatory_part = before_enc

    ## 4) tokenizamos por comas o la palabra “and”
    tokens = re.split(r',\s*|\s+and\s+', mandatory_part)

    ## 5) limpiamos y filtramos
    mandatory = []
    for t in tokens:
        t = t.strip()
        if not t or t == scenario_id:
            continue
        mandatory.append(t)

    ## 6) garantizamos el orden y sin duplicados, con scenario_id siempre al inicio
    mandatory = [scenario_id] + list(dict.fromkeys(mandatory))



    # 4) Opcionales
    optional = []
    m_opt = OPT_RE.search(block)
    if m_opt:
        raw = m_opt.group(1) or m_opt.group(2)
        raw = re.sub(r"[()]", "", raw)
        # Partimos y limpiamos cada token
        for o in re.split(r',\s*| and ', raw):
            o = o.strip().lower()
            # si viene con 'recommended:' lo quitamos
            if o.startswith("recommended:"):
                o = o.split("recommended:",1)[1].strip()
            # quitamos un 'and ' sobrante al principio
            o = re.sub(r'^and\s+', '', o)
            if o:
                optional.append(o)

    # 5) Environments iniciales
    start_envs = []
    for env in ENV_RE.findall(block):
        for name in re.split(r",\s*| and ", env):
            start_envs.append(_slug(name))

    # 6) Side‑schemes iniciales
    start_ss = []
    for ss in SS_RE.findall(block):
        for name in re.split(r",\s*| and ", ss):
            start_ss.append(_slug(name))

    return mandatory, optional, std_var, exp_var, start_envs, start_ss, False


def main(cards: str, out: str):
    cards_df = pd.read_parquet(cards)
    # Solo Stage 1 A
    main1 = cards_df[
        (cards_df.type_code == "main_scheme") &
        ((cards_df.stage == 1) | (cards_df.stage.astype(str).str.startswith("1"))) &
        (cards_df.code.str.endswith("a"))
    ]

    rows = []
    for _, row in main1.iterrows():
        mand, opt, std_v, exp_v, envs, sides, multi = parse_contents(
            row["text"], row["set_code"]
        )

        # En escenarios normales, añadir standard si falta
        if not multi and std_v not in mand:
            mand = mand + [std_v]

        rows.append({
            "scenario_id"      : row["set_code"],
            "name"             : row["name"],
            "mandatory_sets"   : mand,
            "optional_sets"    : opt,
            "standard_variant" : std_v,
            "expert_variant"   : exp_v,
            "starting_envs"    : envs,
            "starting_sides"   : sides,
            "multi_deck"       : multi,
        })

    out_path = pathlib.Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(out_path, index=False)
    print(f"✅  Escenarios procesados: {len(rows)} → {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", default="data/processed/raw_cards.parquet")
    ap.add_argument("--out",   default="data/processed/scenario.parquet")
    main(**vars(ap.parse_args()))
