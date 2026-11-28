# Sistema de Atendimento e Vendas pelo WhatsApp – Polo Moda Masculina

Projeto integrador – **TED 04 – Algoritmos e Programação Avançada** (UNIBALSAS, 2026).

O sistema centraliza o catálogo da loja e automatiza as consultas feitas pelo
WhatsApp. O cliente envia o código do produto divulgado no Instagram e recebe
automaticamente fotos, preço, tamanhos, cores e disponibilidade. Quando ele
pede um atendente ou decide comprar, a conversa vai para a fila humana. O
atendente assume a conversa, registra a confirmação do pagamento e a forma de
recebimento (retirada na loja ou entrega pela loja).

A implementação segue o **Documento Formal de Requisitos** (18 RF, 10 RNF,
13 RN, 8 casos de uso) e o **Modelo Conceitual de Dados (Figura 10)**.

## Integrantes

| Integrante | RA |
|---|---|
| Ana Clara Ribeiro Quixabeira | 26.1.13720 |
| Erdeson Monteiro Candeias | 26.1.13373 |
| Gérson Resplandes de Sá Sousa | 26.1.13332 |
| Katariny de Jesus Barreto | 26.1.13712 |
| Marcos Jean dos Santos Araujo | 22.2.75200 |

## Requisitos para execução

- **Python 3.10 ou superior** (testado com 3.12).
- **Nenhuma dependência externa**: o projeto usa apenas a biblioteca padrão
  (`sqlite3`, `unittest`, `hashlib`, `abc`, `dataclasses`...).

```bash
git clone https://github.com/Erdeson-Monteiro/polo-moda-atendimento.git
cd polo-moda-atendimento
pip install -r requirements.txt   # opcional: o arquivo não exige pacotes
```

## Como executar

```bash
# 1. (opcional) cria o banco data/polo_moda.db com a carga inicial
python scripts/seed.py            # use --reset para recriar do zero

# 2. inicia a aplicação (se o banco estiver vazio, a carga inicial é feita automaticamente)
python -m polo_moda

# demonstração automática do fluxo completo, em banco na memória
python scripts/demo.py
```

No Windows, use `py` no lugar de `python` se necessário.

### Usuários da carga inicial

| Perfil | Login | Senha | Pode |
|---|---|---|---|
| Administrador | `admin` | `admin123` | tudo (catálogo, fila, registros, usuários) |
| Atendente | `atendente` | `atende123` | fila de atendimentos e disponibilidade |
| Gestor | `gestor` | `gestor123` | consultar registros de atendimento |

### Roteiro rápido de demonstração

1. Menu **1 – Simular cliente no WhatsApp** → número `99 98888-7777`.
2. Envie `Tenho interesse no produto 1042` → resposta automática com bloco do produto e fotos.
3. Envie `9999` → código não localizado (RN05). Envie `Quero comprar` → conversa vai para a fila.
4. `voltar` → **2 – Painel interno** com `atendente` / `atende123`.
5. **Fila de atendimentos** → **Assumir conversa** → **Confirmar pagamento** → **Registrar retirada/entrega**.
6. Entre como `gestor` / `gestor123` → **Consultar registros** (número do cliente aparece mascarado).

Produtos da carga inicial: `1042` (disponível), `1043` (baixo estoque),
`1044` (indisponível), `1045` (com variação indisponível) e `1046` (não publicado).

## Como executar os testes

```bash
python -m unittest discover -s tests -t . -v
```

Resultado esperado: **196 testes, todos aprovados** (cerca de 1 segundo). Os mesmos testes rodam com
`pytest`, caso ele esteja instalado (`pip install pytest && pytest`).

Cobertura de código (opcional, requer `pip install ".[dev]"`):

```bash
coverage run -m unittest discover -s tests -t .
coverage report        # cobertura atual: 96% (linhas e desvios)
```

| Arquivo | O que valida |
|---|---|
| `tests/test_models_produto.py` | Produto, Variação, Imagem: validações, composição, publicação, RN03, dunders |
| `tests/test_models_pessoas.py` | Abstração, herança (múltipla), polimorfismo das permissões, hash de senha |
| `tests/test_models_atendimento.py` | Máquina de estados (Figura 9), associações, RN08, `__len__` |
| `tests/test_services_catalogo.py` | RF01–RF08, RF15, RN07, UC05, UC06 |
| `tests/test_services_atendimento.py` | UC01–UC04, RF09–RF14, RN05, RN10, RN12, RN13, classificador (RF10) |
| `tests/test_services_acesso.py` | Autenticação e sessão (RF18, RNF03), usuários, registros (RF17, RN09) |
| `tests/test_persistence.py` | CRUD SQLite, cascata/restrição, persistência após fechar, carga inicial |
| `tests/test_cli.py` | Fluxos completos pelos menus (cliente, atendente, administrador) e `python -m polo_moda` |

## Qualidade de código

| Ferramenta | Comando | Situação |
|---|---|---|
| Ruff (estilo PEP 8, boas práticas, ordenação de imports) | `ruff check . && ruff format --check .` | sem avisos |
| Mypy (verificação estática de tipos) | `mypy` | sem erros |
| Coverage | `coverage report` | 96% |

As ferramentas são instaladas com `pip install ".[dev]"` e configuradas no
`pyproject.toml`. O workflow [`.github/workflows/qualidade.yml`](.github/workflows/qualidade.yml)
executa testes (Python 3.10 a 3.13), lint, tipos e cobertura a cada *push*.

### Decisões de projeto

- **Identidade imutável**: atributos usados em `__eq__`/`__hash__` (código do produto,
  número do cliente, login, tamanho/cor da variação, arquivo da imagem) são somente leitura,
  o que mantém o hash estável em `set` e `dict`.
- **`Atendimento` não é hashável** (`__hash__ = None`): é uma entidade mutável cujo `id` só
  existe após a persistência; a igualdade é por `id`.
- **Transições de estado em tabela imutável** (`MappingProxyType` + `frozenset`): qualquer
  mudança fora da Figura 9 lança `ErroTransicaoInvalida`.
- **Exceções de domínio** com hierarquia própria (`ErroSistema` → `ErroValidacao`,
  `ErroPermissaoNegada`...), herdando também da exceção padrão equivalente (`ValueError`,
  `PermissionError`, `LookupError`).
- **Injeção de dependências**: serviços recebem repositórios, canal e relógio no construtor;
  os testes usam banco em memória, `CanalMemoria` e um relógio controlável.
- **Segurança**: senha com PBKDF2-SHA256 e sal aleatório; comparação em tempo constante
  (`hmac.compare_digest`); login inexistente também calcula hash, para que o tempo de resposta
  não revele quais usuários existem; sessão expira por inatividade.

## Estrutura do projeto

```
polo-moda-atendimento/
├── README.md
├── .github/workflows/qualidade.yml  # CI: testes, lint, tipos, cobertura
├── pyproject.toml / requirements.txt
├── polo_moda/
│   ├── __main__.py          # python -m polo_moda
│   ├── cli.py               # interface de terminal (WhatsApp simulado + painel)
│   ├── sistema.py           # monta banco, repositórios e serviços
│   ├── exceptions.py        # exceções de domínio
│   ├── models/              # entidades da Figura 10 (POO)
│   │   ├── base.py          # Pessoa (abstrata) e IdentificavelMixin
│   │   ├── cliente.py, usuario.py, produto.py, variacao.py, imagem.py
│   │   ├── atendimento.py   # máquina de estados da Figura 9
│   │   ├── registro_recebimento.py, mensagem.py, enums.py
│   ├── services/            # regras de negócio e casos de uso
│   │   ├── catalogo.py, atendimento.py, autenticacao.py, usuarios.py, registros.py
│   │   ├── classificador.py # RF10
│   │   ├── formatador.py    # textos das respostas automáticas
│   │   └── canal.py         # abstração do WhatsApp (RNF10)
│   └── persistence/
│       ├── schema.sql       # script de criação do banco
│       ├── database.py      # conexão SQLite
│       ├── repositorio.py   # Repositorio abstrato (CRUD)
│       ├── repositorios.py  # implementações SQLite
│       └── carga_inicial.py
├── data/dados_iniciais.json # carga inicial
├── scripts/seed.py, demo.py
├── tests/                   # suíte unittest
└── docs/
    ├── diagrama_classes.md  # diagrama de classes UML (Mermaid)
    ├── rastreabilidade.md   # RF/RN/UC → código → teste
    └── alteracoes.md        # alterações justificadas em relação à especificação
```

## Programação Orientada a Objetos no projeto

| Pilar | Onde |
|---|---|
| **Encapsulamento** | Atributos privados (`_preco`, `_status`...) com `@property` e setters validados; código do produto e número do cliente somente leitura; coleções expostas como tuplas; status muda só pelos métodos de negócio |
| **Herança** | `Pessoa` → `Cliente`, `Usuario`; `Usuario` → `Administrador`, `Atendente`, `Gestor`; `Repositorio` → 4 repositórios; `CanalMensagem` → 2 canais. Herança múltipla: `Cliente(Pessoa, IdentificavelMixin)` |
| **Polimorfismo** | `pode_manter_catalogo()`, `pode_atender()`... sobrescritos em cada perfil (o menu do painel é montado a partir deles); `identificacao()` em `Cliente` e `Usuario`; `enviar_texto()` em cada canal |
| **Abstração** | Classes abstratas `Pessoa`, `Usuario`, `Repositorio[T]` e `CanalMensagem` (`ABC` + `@abstractmethod`) |
| **Métodos especiais** | `__str__`, `__repr__`, `__eq__`/`__hash__` (Produto, Cliente, Usuario, Variacao, Atendimento), `__len__` (mensagens do Atendimento; registros do Repositório), `__lt__` (ordenação de Imagem), `__contains__` (Repositório), `__enter__`/`__exit__` (BancoDeDados, Sistema) |

Relacionamentos (associação, agregação, composição, herança) e o diagrama
completo: [docs/diagrama_classes.md](docs/diagrama_classes.md).

## Persistência

Banco **SQLite** em `data/polo_moda.db`, criado pelo script
[`polo_moda/persistence/schema.sql`](polo_moda/persistence/schema.sql).
Os repositórios oferecem `salvar` (inserir/atualizar), `obter`, `listar` e
`excluir`. A composição é aplicada com `ON DELETE CASCADE` (variações, imagens,
mensagens, recebimento), e a associação "produto consultado em atendimento" usa
`ON DELETE RESTRICT`, o que impede excluir produto já consultado (RF07).

## Rastreabilidade e alterações

- Requisito → classe/método → teste: [docs/rastreabilidade.md](docs/rastreabilidade.md)
- Diferenças justificadas em relação à especificação (ex.: canal do WhatsApp
  simulado, painel em terminal, perfis como subclasses): [docs/alteracoes.md](docs/alteracoes.md)
