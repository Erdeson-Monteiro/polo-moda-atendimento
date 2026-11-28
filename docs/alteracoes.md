# Registro de alterações entre a especificação e a implementação

A implementação segue o Documento Formal de Requisitos (baseline 1.0) e o
Modelo Conceitual de Dados (Figura 10). As decisões abaixo **acrescentam ou
detalham** elementos necessários à implementação; nenhuma remove requisito ou
entidade do modelo.

| ID | Alteração | Justificativa técnica | Itens relacionados |
|---|---|---|---|
| ALT-IMP-01 | Criada a classe abstrata `Pessoa`, base de `Cliente` e `Usuario` | Ambos possuem `nome` com a mesma regra de validação; a abstração evita duplicação e define o contrato polimórfico `identificacao()` | Figura 10 (Cliente, Usuário) |
| ALT-IMP-02 | O atributo `perfil` de `Usuário` virou as subclasses `Administrador`, `Atendente` e `Gestor` | As permissões do Quadro 15 viram métodos sobrescritos (polimorfismo), o que elimina condicionais por perfil espalhadas. No banco, `perfil` continua sendo uma coluna | RF18, RN07, Quadro 15 |
| ALT-IMP-03 | Criado o mixin `IdentificavelMixin` (herança múltipla) | O identificador é atribuído pela persistência uma única vez; o mixin reaproveita essa regra em `Cliente`, `Usuario`, `Produto` e `Atendimento` sem misturá-la à hierarquia de `Pessoa` | Projeto físico |
| ALT-IMP-04 | Criada a classe `Mensagem` (composição de `Atendimento`) | O UC03 exige exibir "o histórico da conversa", e o RF09 exige identificar as respostas automáticas (`automatica=True`) | UC03, RF09 |
| ALT-IMP-05 | Integração com o WhatsApp representada pela abstração `CanalMensagem`, com `CanalConsole` (aplicação) e `CanalMemoria` (testes) | A Cloud API da Meta (RNF10) exige conta comercial verificada, número dedicado e servidor HTTPS público, o que está fora do alcance do ambiente de laboratório. O contrato permite incluir `CanalWhatsAppCloudAPI` sem alterar os serviços (RNF07) | RNF07, RNF10 |
| ALT-IMP-06 | O painel web (RF15, RNF06) foi implementado como interface de terminal | O foco da disciplina é a camada orientada a objetos, a persistência e os testes. As regras ficam nos serviços, que podem ser reutilizados por uma interface web futura | RF15, RNF06 |
| ALT-IMP-07 | Motivos de encaminhamento `FALHA_INTEGRACAO` e `REGISTRO_MANUAL` | Tornam rastreáveis os atendimentos da contingência manual do RN10 | RN10, RF17 |
| ALT-IMP-08 | Código não localizado **oferece** atendente; o encaminhamento ocorre se o cliente aceitar (motivo `código não localizado`) | Concilia o RN05/UC01-A1 ("solicitar correção e oferecer atendimento") com a Figura 9, que lista "código não localizado" como evento de entrada da fila | RN05, UC01, Figura 9 |
| ALT-IMP-09 | Exclusão física de produto apenas se ele nunca foi consultado; caso contrário, deve ser despublicado | Garante que o código "não seja reutilizado enquanto houver referência" | RF07, RN01, UC06-A3 |
| ALT-IMP-10 | Disponibilidade apresentada ao cliente (`disponibilidade_atual`) considera também as variações | Se todas as variações estiverem indisponíveis, o produto não pode ser apresentado como disponível | RN03, RF13 |
| ALT-IMP-11 | Identificação da necessidade (RF10) por palavras-chave e opções numéricas (1, 2, 3) | Interpretação por IA está fora do escopo do MVP (seção 3.6, P3) | RF10 |
| ALT-IMP-12 | Persistência em SQLite | Atende ao "banco de dados" da seção 5.5.2 sem exigir servidor ou dependência externa | 5.5.2, RNF07 |

## Requisitos verificáveis apenas no piloto

Os RNFs abaixo dependem de usuários reais ou de infraestrutura de produção e
não são verificáveis por testes de unidade. A implementação fornece a base
para eles:

- **RNF01 / RNF09** (tempo de cadastro/atualização): fluxo de cadastro em um único menu.
- **RNF02** (até 5 s): a resposta é calculada localmente, em milissegundos; a latência da rede depende da Cloud API.
- **RNF03** (HTTPS): aplica-se ao painel web futuro. Senhas com hash PBKDF2-SHA256 e expiração de sessão **estão implementadas e testadas**.
- **RNF05 / RNF06**: dependem da implantação.
