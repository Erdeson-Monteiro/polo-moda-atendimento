# Diagrama de Classes UML – implementação

Este diagrama foi derivado do **Modelo Conceitual de Dados (Figura 10)** e do
**Diagrama de Estados do Atendimento (Figura 9)** do Documento Formal de
Requisitos. As diferenças em relação ao modelo conceitual estão justificadas em
[alteracoes.md](alteracoes.md).

> O GitHub e o VS Code (com extensão Mermaid) renderizam o diagrama abaixo.

## 1. Camada de modelo (`polo_moda/models`)

```mermaid
classDiagram
    direction LR

    class Pessoa {
        <<abstract>>
        -_nome: str
        +nome: str
        +identificacao()* str
        +__str__() str
    }
    class IdentificavelMixin {
        +id: int
        +atribuir_id(valor)
    }
    class Cliente {
        -_numero_whatsapp: str
        +numero_whatsapp: str
        +numero_mascarado: str
        +normalizar_numero(numero)$ str
        +identificacao() str
        +__eq__() / __hash__() / __repr__()
    }
    class Usuario {
        <<abstract>>
        -_login: str
        -_senha_hash: str
        +ativo: bool
        +perfil*: Perfil
        +definir_senha(senha)
        +verificar_senha(senha) bool
        +pode_manter_catalogo() bool
        +pode_alterar_disponibilidade() bool
        +pode_atender() bool
        +pode_consultar_registros() bool
        +pode_gerenciar_usuarios() bool
        +exigir(permitido, acao)
        +__eq__() / __hash__() / __repr__()
    }
    class Administrador
    class Atendente
    class Gestor

    class Produto {
        -_codigo: str
        +nome: str
        +descricao: str
        +preco: Decimal
        +disponibilidade: Disponibilidade
        +publicado: bool
        +disponibilidade_atual: Disponibilidade
        +publicar()
        +despublicar()
        +adicionar_imagem(arquivo, ordem) Imagem
        +remover_imagem(arquivo)
        +adicionar_variacao(tamanho, cor, disp) Variacao
        +obter_variacao(tamanho, cor) Variacao
        +remover_variacao(tamanho, cor)
        +__eq__() / __hash__() / __str__() / __repr__()
    }
    class Variacao {
        +tamanho: str
        +cor: str
        +disponibilidade: Disponibilidade
        +__eq__() / __str__() / __repr__()
    }
    class Imagem {
        +arquivo: str
        +ordem_exibicao: int
        +__eq__() / __lt__() / __repr__()
    }
    class Atendimento {
        +TRANSICOES: dict
        -_inicio: datetime
        -_fim: datetime
        -_status: StatusAtendimento
        -_motivo: MotivoEncaminhamento
        +registrar_mensagem(autor, texto)
        +registrar_consulta(produto)
        +encaminhar(motivo)
        +assumir(usuario)
        +confirmar_pagamento(usuario)
        +registrar_recebimento(tipo, usuario) RegistroRecebimento
        +encerrar()
        +__len__() / __eq__() / __str__() / __repr__()
    }
    class RegistroRecebimento {
        -_tipo: TipoRecebimento
        -_data_hora: datetime
        -_atendente: Usuario
    }
    class Mensagem {
        <<dataclass>>
        +autor: str
        +texto: str
        +data_hora: datetime
        +automatica: bool
    }

    Pessoa <|-- Cliente
    Pessoa <|-- Usuario
    IdentificavelMixin <|-- Cliente
    IdentificavelMixin <|-- Usuario
    IdentificavelMixin <|-- Produto
    IdentificavelMixin <|-- Atendimento
    Usuario <|-- Administrador
    Usuario <|-- Atendente
    Usuario <|-- Gestor

    Produto "1" *-- "0..*" Variacao : composição
    Produto "1" *-- "1..*" Imagem : composição
    Cliente "1" -- "0..*" Atendimento : inicia
    Atendimento "0..*" --> "0..*" Produto : consultado em
    Usuario "0..1" -- "0..*" Atendimento : assume
    Atendimento "1" *-- "0..1" RegistroRecebimento : composição
    Atendimento "1" *-- "0..*" Mensagem : composição
    RegistroRecebimento --> Usuario : atendente responsável
```

Enumerações (`models/enums.py`): `Disponibilidade` (Disponível, Baixo estoque,
Indisponível), `StatusAtendimento` (5 estados da Figura 9), `MotivoEncaminhamento`,
`TipoRecebimento` (Retirada na loja, Entrega pela loja), `Perfil` e `Necessidade`.

## 2. Máquina de estados do `Atendimento` (Figura 9)

```mermaid
stateDiagram-v2
    [*] --> AtendimentoAutomatico
    AtendimentoAutomatico --> AguardandoAtendente : encaminhar(motivo)
    AtendimentoAutomatico --> Encerrado : encerrar()
    AguardandoAtendente --> EmAtendimentoHumano : assumir(usuario)
    EmAtendimentoHumano --> CompraConfirmada : confirmar_pagamento(usuario)
    EmAtendimentoHumano --> Encerrado : encerrar()
    CompraConfirmada --> Encerrado : registrar_recebimento(tipo, usuario)
    Encerrado --> [*]
```

Qualquer outra transição lança `ErroTransicaoInvalida`.

## 3. Serviços e persistência

```mermaid
classDiagram
    direction TB
    class Repositorio~T~ {
        <<abstract>>
        +salvar(entidade)* T
        +obter(chave)* T
        +listar()* list
        +excluir(chave)*
        +__len__() / __contains__()
    }
    class RepositorioUsuarios
    class RepositorioProdutos
    class RepositorioClientes
    class RepositorioAtendimentos
    class BancoDeDados {
        +criar_estrutura()
        +transacao()
        +__enter__() / __exit__()
    }
    class CanalMensagem {
        <<abstract>>
        +enviar_texto(numero, texto)*
        +enviar_imagem(numero, arquivo, legenda)*
    }
    class CanalConsole
    class CanalMemoria
    class ServicoCatalogo
    class ServicoAtendimento
    class ServicoAutenticacao
    class Sessao {
        +token: str
        +ativa: bool
        +usuario_autenticado() Usuario
        +encerrar()
    }
    class ServicoUsuarios
    class ServicoRegistros
    class ClassificadorNecessidade
    class FormatadorResposta
    class Sistema

    Repositorio <|-- RepositorioUsuarios
    Repositorio <|-- RepositorioProdutos
    Repositorio <|-- RepositorioClientes
    Repositorio <|-- RepositorioAtendimentos
    Repositorio o-- BancoDeDados
    CanalMensagem <|-- CanalConsole
    CanalMensagem <|-- CanalMemoria

    ServicoCatalogo o-- RepositorioProdutos
    ServicoAtendimento o-- RepositorioAtendimentos
    ServicoAtendimento o-- ServicoCatalogo
    ServicoAtendimento o-- CanalMensagem
    ServicoAtendimento *-- ClassificadorNecessidade
    ServicoAtendimento o-- FormatadorResposta
    ServicoAutenticacao ..> Sessao : cria
    ServicoUsuarios o-- RepositorioUsuarios
    ServicoRegistros o-- RepositorioAtendimentos
    Sistema *-- BancoDeDados
    Sistema *-- ServicoAtendimento
    Sistema *-- ServicoCatalogo
```

## 4. Como cada relacionamento UML aparece no código

| Relacionamento | Exemplo | Implementação |
|---|---|---|
| **Herança** | `Usuario` → `Administrador`, `Atendente`, `Gestor` | Subclasses sobrescrevem `perfil` e os métodos `pode_*()` |
| **Herança múltipla** | `Cliente(Pessoa, IdentificavelMixin)` | O mixin acrescenta somente o `id` atribuído pela persistência |
| **Abstração** | `Pessoa`, `Usuario`, `Repositorio`, `CanalMensagem` | `ABC` + `@abstractmethod`; instanciar lança `TypeError` |
| **Composição** | `Produto ◆ Variacao/Imagem`, `Atendimento ◆ RegistroRecebimento` | O todo cria as partes (`adicionar_imagem`, `registrar_recebimento`) e as expõe como tupla; no banco, `ON DELETE CASCADE` |
| **Agregação** | `ServicoAtendimento ◇ CanalMensagem`, `Repositorio ◇ BancoDeDados` | O objeto recebe a parte pronta no construtor; a parte existe independentemente |
| **Associação** | `Atendimento → Produto` ("consultado em"), `Usuario — Atendimento` ("assume") | Referência ao objeto; no banco, tabela `atendimento_produtos` com `ON DELETE RESTRICT` |
