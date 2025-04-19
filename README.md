# Marvel Champions DB (⚡ MCDB)

Repositorio para construir una **base de conocimiento analítica** de
*Marvel Champions: The Card Game*.

> Objetivo inicial: calcular métricas objetivas de villanos y sets
> modulares (tamaño de mazo, iconos de aumento, ATK/SCH medios, etc.).

---

## 📦 Estructura


## 🚀 Setup rápido

```bash
git clone https://github.com/tu_usuario/mcdb.git
cd mcdb
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/load_jsons.py          # genera raw_cards.parquet
python scripts/extract_scenarios.py   # genera scenario.parquet
