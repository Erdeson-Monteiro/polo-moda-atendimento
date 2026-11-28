"""Suíte de testes de unidade.

O hash de senha usa 100 000 iterações em produção (RNF03). Nos testes o valor é
reduzido apenas para acelerar a execução; o algoritmo continua o mesmo.
"""

from polo_moda.models import Usuario

Usuario.ITERACOES_HASH = 1_000
