"""Cria a estrutura do banco e carrega os dados iniciais.

Uso:
    python scripts/seed.py                  # data/polo_moda.db
    python scripts/seed.py --reset          # apaga o banco antes de recriar
    python scripts/seed.py --banco outro.db
"""

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from polo_moda.persistence.carga_inicial import carregar_dados_iniciais  # noqa: E402
from polo_moda.sistema import CAMINHO_BANCO_PADRAO, Sistema  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--banco", default=str(CAMINHO_BANCO_PADRAO))
    parser.add_argument("--reset", action="store_true", help="apaga o banco existente")
    parser.add_argument("--dados", default=str(RAIZ / "data" / "dados_iniciais.json"))
    args = parser.parse_args()

    caminho = Path(args.banco)
    if args.reset and caminho.exists():
        caminho.unlink()
        print(f"Banco removido: {caminho}")

    with Sistema(caminho) as sistema:
        inseridos = carregar_dados_iniciais(sistema.repo_usuarios, sistema.repo_produtos, args.dados)
    print(
        f"Banco pronto em {caminho}: {inseridos['usuarios']} usuários e "
        f"{inseridos['produtos']} produtos inseridos."
    )


if __name__ == "__main__":
    main()
