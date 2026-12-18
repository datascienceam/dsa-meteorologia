import argparse
import zipfile
from pathlib import Path
import pandas as pd
import unicodedata

PROCESSED_DIR = Path("data/processed")

COLUNAS = [
    "data", "hora_utc", "precipitacao_mm", "pressao_estacao_mb",
    "pressao_max_mb", "pressao_min_mb", "radiacao_global_kj_m2",
    "temperatura_ar_c", "temperatura_orvalho_c", "temperatura_max_c",
    "temperatura_min_c", "orvalho_max_c", "orvalho_min_c",
    "umidade_max_pct", "umidade_min_pct", "umidade_relativa_pct",
    "vento_direcao_gr", "vento_rajada_ms", "vento_velocidade_ms",
]

def numero(texto: str) -> float:
    return float(texto.replace(",", "."))

def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.upper().strip()

def ler_estacao(zip_path: Path, codigo: str, fuso: str) -> pd.DataFrame:
    with zipfile.ZipFile(zip_path) as zf:
        candidatos = [
            nome for nome in zf.namelist()
            if f"_{codigo}_" in nome and nome.upper().endswith(".CSV")
        ]
        if not candidatos:
            raise SystemExit(f"Estação {codigo} não encontrada em {zip_path}.")
        nome = candidatos[0]

        # 1) metadados das 8 primeiras linhas
        meta = {}
        with zf.open(nome) as arquivo:
            for _ in range(8):
                linha = arquivo.readline().decode("latin-1").strip().lstrip("\ufeff")
                chave, _sep, valor = linha.partition(":")
                meta[normalizar(chave)] = valor.strip(" ;")

        # 2) tabela de dados
        with zf.open(nome) as arquivo:
            df = pd.read_csv(
                arquivo,
                sep=";",
                decimal=",",
                encoding="latin-1",
                skiprows=8,
                na_values=["-9999", ""],
                index_col=False,
            )

    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
    if len(df.columns) != len(COLUNAS):
        raise SystemExit(
            f"Layout inesperado: {len(df.columns)} colunas (esperado {len(COLUNAS)})."
        )
    df.columns = COLUNAS

    hora = df["hora_utc"].str.replace(r"\D", "", regex=True).str[:4]
    df["datetime_utc"] = pd.to_datetime(
        df["data"] + " " + hora,
        format="%Y/%m/%d %H%M",
        utc=True,
    )

    df["datetime_local"] = df["datetime_utc"].dt.tz_convert(fuso)

    df["estacao"] = meta["ESTACAO"]
    df["codigo"] = meta["CODIGO (WMO)"]
    df["latitude"] = numero(meta["LATITUDE"])
    df["longitude"] = numero(meta["LONGITUDE"])
    df["altitude_m"] = numero(meta["ALTITUDE"])
    return df.drop(columns=["data", "hora_utc"])
    print(nome)
    print(meta)

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ano", type=int, required=True)
    parser.add_argument("--estacao", default="A101")
    parser.add_argument("--fuso", default="America/Manaus")
    parser.add_argument("--zip", type=Path, default=None)
    args = parser.parse_args()

    zip_path = args.zip or Path(f"data/raw/inmet_{args.ano}.zip")
    df = ler_estacao(zip_path, args.estacao, args.fuso)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    saida = PROCESSED_DIR / f"inmet_{args.estacao.lower()}_{args.ano}.parquet"
    df.to_parquet(saida, index=False)
    print(f"{len(df)} linhas salvas em {saida}")


if __name__ == "__main__":
    main()