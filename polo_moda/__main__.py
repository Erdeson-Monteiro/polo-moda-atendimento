"""Inicia a aplicação: ``python -m polo_moda [--banco caminho.db]``."""

import argparse

from polo_moda.cli import InterfaceTerminal
from polo_moda.persistence.carga_inicial import carregar_dados_iniciais
from polo_moda.services import CanalConsole
from polo_moda.sistema import CAMINHO_BANCO_PADRAO, Sistema


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Sistema de Atendimento e Vendas pelo WhatsApp – Polo Moda")
    parser.add_argument(
        "--banco", default=str(CAMINHO_BANCO_PADRAO), help="arquivo SQLite (padrão: data/polo_moda.db)"
    )
    args = parser.parse_args(argv)

    with Sistema(args.banco, canal=CanalConsole()) as sistema:
        if len(sistema.repo_usuarios) == 0:
            inseridos = carregar_dados_iniciais(sistema.repo_usuarios, sistema.repo_produtos)
            print(
                f"Banco novo: carga inicial com {inseridos['usuarios']} usuários "
                f"e {inseridos['produtos']} produtos."
            )
        try:
            InterfaceTerminal(sistema).executar()
        except (EOFError, KeyboardInterrupt):
            print("\nAplicação encerrada.")


if __name__ == "__main__":
    main()
