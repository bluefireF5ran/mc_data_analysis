# Marvel Champions DB (⚡ MCDB)

Repositorio para construir una **base de conocimiento analítica** de
*Marvel Champions: The Card Game*.

> Objetivo inicial: calcular métricas objetivas de villanos y sets
> modulares (tamaño de mazo, iconos de aumento, ATK/SCH medios, etc.).

---

## 📦 Estructura


## 🚀 Setup rápido

```bash
git clone https://github.com/bluefireF5ran/mc_data_analysis.git
python -m venv .venv 
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/load_jsons.py          # genera raw_cards.parquet
python scripts/extract_scenarios.py   # genera scenario.parquet
