# load_jsons.py
import zipfile, json, pandas as pd, pathlib, argparse

def main(zip_path: str, out: str):
    cards = []
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            cards.extend(json.loads(z.read(name)))
    pd.DataFrame(cards).to_parquet(out)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", default="data/raw/cards.zip")
    parser.add_argument("--out", default="data/processed/raw_cards.parquet")
    main(**vars(parser.parse_args()))

