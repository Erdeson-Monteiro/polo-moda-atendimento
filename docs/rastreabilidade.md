# Matriz de rastreabilidade: requisito → código → teste

Os identificadores RF, RN e UC são os do Documento Formal de Requisitos
(baseline 1.0). Os caminhos são relativos à raiz do repositório.

## Requisitos funcionais

| RF | Requisito | Implementação | Testes |
|---|---|---|---|
| RF01 | Cadastro de produtos (Administrador) | `ServicoCatalogo.cadastrar_produto`; validações em `Produto` | `test_services_catalogo.TestCatalogo.test_administrador_cadastra_e_publica`, `test_atendente_e_gestor_nao_cadastram_rn07`; `test_models_produto.TestCriacaoProduto` |
| RF02 | Alteração de produtos reflete na consulta seguinte | `ServicoCatalogo.editar_produto` | `test_edicao_reflete_na_consulta_seguinte_rn04` |
| RF03 | Uma ou mais fotos; ao menos uma para publicar | `Produto.adicionar_imagem`, `Produto.publicar`, `Produto.remover_imagem` | `TestPublicacaoEImagens`; `test_publicar_sem_imagem_e_impedido_uc06_a2` |
| RF04 | Preço vigente | `Produto.preco` (setter com validação), `ServicoCatalogo.editar_produto` | `test_preco_*`; `test_edicao_com_preco_invalido_nao_grava` |
| RF05 | Tamanhos e cores | `Produto.adicionar_variacao`, `Variacao` | `TestVariacoes`; `test_imagens_e_variacoes_restritas_ao_administrador` |
| RF06 | Disponibilidade por Administrador e Atendente (produto ou variação) | `ServicoCatalogo.alterar_disponibilidade` | `test_atendente_altera_disponibilidade_*`, `test_gestor_nao_altera_disponibilidade` |
| RF07 | Código único, sem reutilização enquanto referenciado | `Produto.codigo` (somente leitura), `RepositorioProdutos.excluir`, `UNIQUE` em `schema.sql` | `test_codigo_duplicado_e_rejeitado_rf07`, `test_codigo_de_produto_despublicado_continua_reservado`, `test_produto_consultado_nao_pode_ser_excluido_rf07` |
| RF08 | Localizar produto pelo código | `ServicoCatalogo.consultar_por_codigo` | `test_consulta_por_codigo_valida_formato`, `test_produto_despublicado_nao_e_consultavel` |
| RF09 | Resposta automática identificada | `FormatadorResposta.PREFIXO`, `ServicoAtendimento.receber_mensagem`, `Mensagem.automatica` | `test_primeira_mensagem_cria_atendimento_e_responde_automaticamente_rf09` |
| RF10 | Identificar consulta, atendente ou compra | `ClassificadorNecessidade.classificar` | `test_services_atendimento.TestClassificador` |
| RF11 | Bloco único com nome, preço, tamanhos, cores e disponibilidade | `FormatadorResposta.bloco_produto` | `test_envia_bloco_unico_fotos_e_opcoes_rf11_rf12` |
| RF12 | Envio das fotografias | `ServicoAtendimento._apresentar_produto` → `CanalMensagem.enviar_imagem` | `test_envia_bloco_unico_fotos_e_opcoes_rf11_rf12` |
| RF13 | Informar disponibilidade sem prometer reserva | `FormatadorResposta.bloco_produto`, `Produto.disponibilidade_atual` | `test_produto_indisponivel_sem_promessa_de_reserva_rn03_rf13` |
| RF14 | Encaminhar à fila (pedido ou intenção de compra) avisando o cliente | `Atendimento.encaminhar`, `ServicoAtendimento._encaminhar` | `TestEncaminhamento` |
| RF15 | Buscar, filtrar e manter o catálogo | `ServicoCatalogo.buscar`, `pre_visualizar`, `InterfaceTerminal` | `test_buscar_por_nome_codigo_e_filtros`, `test_busca_ignora_acentos`, `test_previa_da_mensagem_uc06` |
| RF16 | Registrar retirada/entrega após pagamento | `Atendimento.registrar_recebimento`, `RegistroRecebimento` | `test_fluxo_de_compra_e_recebimento_uc04`, `test_recebimento_sem_pagamento_confirmado_rn08` |
| RF17 | Registro básico com filtros por período e status | `RepositorioAtendimentos`, `ServicoRegistros.filtrar` | `test_services_acesso.TestRegistros`, `test_consulta_registra_produto_no_atendimento_rf17` |
| RF18 | Autenticação e perfis | `ServicoAutenticacao`, `Sessao`, subclasses de `Usuario`, `ServicoUsuarios` | `TestAutenticacao`, `TestUsuarios`, `TestPermissoesPolimorficas` |

## Regras de negócio

| RN | Implementação | Testes |
|---|---|---|
| RN01 | `Produto.publicar`, `ServicoCatalogo.cadastrar_produto` | `test_codigo_duplicado_*`, `test_publicar_exige_ao_menos_uma_imagem` |
| RN02 | `Produto.normalizar_codigo`, `ServicoCatalogo.consultar_por_codigo` | `test_codigo_invalido_e_rejeitado`, `test_consulta_por_codigo_valida_formato` |
| RN03 | `Produto.disponibilidade_atual` | `TestDisponibilidadeAtual` |
| RN04 | Toda consulta lê o produto do banco | `test_resposta_usa_dados_atuais_do_catalogo_rn04` |
| RN05 | `FormatadorResposta.codigo_nao_localizado`, `Atendimento.registrar_codigo_nao_localizado` | `test_codigo_nao_localizado_rn05`, `test_atendente_apos_codigo_nao_localizado` |
| RN06 | `FormatadorResposta.opcoes` após cada resposta; "atendente" é aceito em qualquer etapa | `test_pedido_de_atendente_em_qualquer_etapa`, `test_opcao_2_do_menu` |
| RN07 | `Usuario.pode_*`, `Usuario.exigir` | `TestPermissoesPolimorficas`, `test_atendente_nao_altera_preco_uc05_a1` |
| RN08 | `Atendimento.registrar_recebimento` exige `COMPRA_CONFIRMADA` | `test_recebimento_sem_pagamento_confirmado_rn08` |
| RN09 | `Cliente.numero_mascarado`, `RegistroAtendimento` | `test_numero_do_cliente_e_mascarado_rn09` |
| RN10 | `ServicoAtendimento._enviar`, `registrar_atendimento_manual` | `TestContingencia` |
| RN11 | O sistema só registra a confirmação informada pelo atendente (`confirmar_pagamento`) | `test_fluxo_de_compra_e_recebimento_uc04` |
| RN12 | `FormatadorResposta.aviso_transferencia` | `test_pedido_de_atendente_em_qualquer_etapa` |
| RN13 | `Necessidade.COMPRAR` → `MotivoEncaminhamento.COMPRA_PAGAMENTO` | `test_intencao_de_compra_rn13` |

## Casos de uso

| UC | Serviço / método | Testes |
|---|---|---|
| UC01 Consultar produto por código | `ServicoAtendimento.receber_mensagem` | `TestConsultaAutomatica` |
| UC02 Solicitar atendimento humano | `ServicoAtendimento._encaminhar` | `TestEncaminhamento` |
| UC03 Assumir conversa | `ServicoAtendimento.listar_fila`, `assumir` | `TestFilaHumana`, `test_conversa_ja_assumida_uc03_a1` |
| UC04 Registrar forma de recebimento | `confirmar_pagamento`, `registrar_recebimento` | `test_fluxo_de_compra_e_recebimento_uc04` |
| UC05 Atualizar disponibilidade | `ServicoCatalogo.alterar_disponibilidade` | `test_atendente_altera_disponibilidade_*` |
| UC06 Manter produto e imagens | `ServicoCatalogo` (cadastrar, editar, imagens, publicar) | `TestCatalogo` |
| UC07 Consultar registros | `ServicoRegistros.filtrar` | `TestRegistros` |
| UC08 Autenticar usuário | `ServicoAutenticacao.autenticar` | `TestAutenticacao` |

## Entidades da Figura 10 → classes e tabelas

| Entidade (Figura 10) | Classe | Tabela |
|---|---|---|
| Produto | `models/produto.py::Produto` | `produtos` |
| Variação | `models/variacao.py::Variacao` | `variacoes` |
| Imagem | `models/imagem.py::Imagem` | `imagens` |
| Cliente | `models/cliente.py::Cliente` | `clientes` |
| Atendimento | `models/atendimento.py::Atendimento` | `atendimentos`, `atendimento_produtos`, `mensagens` |
| Registro de recebimento | `models/registro_recebimento.py::RegistroRecebimento` | `registros_recebimento` |
| Usuário | `models/usuario.py::Usuario` (+ 3 subclasses) | `usuarios` |
