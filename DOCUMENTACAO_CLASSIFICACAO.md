# Histórico e versões das regras de classificação

Este documento registra o comportamento dos modos de classificação e as mudanças que alteram quais obras entram, saem ou são encaminhadas para as páginas do catálogo.

A classificação é baseada nos metadados do MyAnimeList (MAL), AniList, sinopse original em inglês do MAL, taxonomia, overrides, categorias externas e regras personalizadas. Ela organiza obras; não verifica a existência de dublagem ou faixas de áudio. O idioma e o país de origem são metadados/inferências descritos abaixo.

## Modos de classificação

Os modos são versões operacionais do processo: cada um define quais registros serão reavaliados. Eles compartilham as regras atuais de avaliação, mas não fazem a mesma seleção de obras.

| Modo | O que reavalia | Quando usar |
|---|---|---|
| `completa` | Todo o catálogo. Reaplica taxonomia, overrides, enriquecimentos e regras personalizadas; atualiza catálogo completo, relatório de categorias extras e planilhas. | Padrão. Use após mudanças amplas, estruturais ou na taxonomia. |
| `exclusoes` | Obras ainda não excluídas que correspondam a um ou mais termos informados; também aceita MAL IDs explícitos. Não reabre obras já excluídas. | Ao acrescentar um novo critério negativo sem reprocessar o catálogo inteiro. Exige `--termo` ou `--mal-id`. |
| `aprovacao` | Somente obras atualmente em `Fora_do_escopo` cujo gênero do personagem seja Homem/Mulher e cujo idioma esteja definido. | Quando uma nova regra positiva pode aprovar obras antes fora do escopo. Não reavalia filas de gênero/idioma nem obras já aprovadas/excluídas. |
| `genero` | Obras com gênero do personagem vazio ou em revisão; também pode receber MAL IDs explícitos. | Depois de corrigir/adicionar dados de gênero do personagem. |
| `idioma` | Obras com idioma desconhecido/vazio; também pode receber MAL IDs explícitos. | Depois de corrigir mapeamentos de país/idioma ou dados de origem. |
| `regras` | Todo o catálogo, reaplicando as regras personalizadas cadastradas no terminal. | Depois de adicionar ou remover regras personalizadas; permite desfazer efeitos de regras removidas. |

Exemplos:

```bash
python scripts/meus_animes.py classificar --modo completa
python scripts/meus_animes.py classificar --modo exclusoes --termo "Idols (Female)"
python scripts/meus_animes.py classificar --modo aprovacao
python scripts/meus_animes.py classificar --modo genero
python scripts/meus_animes.py classificar --modo idioma
python scripts/meus_animes.py classificar --modo regras
```

Para limitar modos seletivos a obras específicas, use `--mal-id 12345`; a opção pode ser repetida. No modo `exclusoes`, `--termo` também pode ser repetido.

## Regras gerais atualmente implementadas

### Exclusões globais

As exclusões são aplicadas antes da aprovação e valem para todas as pastas. A taxonomia contém critérios para horror/terror, thriller/suspense, vingança, Idols (Female), Guro, ecchi, hentai, conteúdo adulto/+18, incesto, kids/kodomo e etiquetas LGBTQIA+ listadas no arquivo de taxonomia.

- A tag AniList `Gore` só exclui quando a relevância é 50/100 ou maior. Se a relevância não vier informada, o bloqueio é mantido por precaução.
- Escola/School não é veto; é informação contextual.
- O termo `idol` é verificado como palavra completa na sinopse e nos títulos candidatos. Isso evita falsos positivos por trechos internos de nomes como `iDOLM@STER` e `Devidol`.
- Uma exclusão sempre prevalece sobre uma aprovação.

### Aprovação e organização

- Romance como primeiro gênero MAL (ou override) é encaminhado para Romance; Romance secundário é excluído por padrão.
- Romance entre raças diferentes só passa pela exceção quando a outra raça assume forma humana, com decisão registrada no override do MAL ID.
- Vampiro, Lobisomem, Demônio e Youkai são pastas isoladas dentro de Homem ou Mulher.
- Principal aceita ação, fantasia, aventura e drama, além dos temas configurados na taxonomia. Temas contextuais não aprovam sozinhos. Alquimia, isoladamente, também não aprova. Comédia é neutra.
- Obras aprovadas sem gênero de personagem confirmado vão para Revisar_genero. Obras com idioma desconhecido vão para Revisar_idioma.
- A origem confirmada pelo AniList tem prioridade. Sem país correspondente, o catálogo presume JP/ja; a situação fica identificada como presunção. CN, TW e HK são tratados como origem chinesa; KR como animação coreana; outros países recebem classificação própria. Isso não confirma a faixa de áudio.

### Análise de sinopse e categorias isoladas

Durante a classificação, o sistema usa a sinopse original em inglês do MAL para procurar termos de exclusão e identificar categorias isoladas configuradas. A sinopse é obtida via Tenrai/Jikan quando ainda não está no catálogo e é guardada em `sinopse_mal_en`; detalhes já presentes no SQLite são reutilizados. A classificação não traduz a sinopse. A busca de sinopse exibida na aplicação web é um processo separado.

A categoria Youkai reconhece atualmente `youkai`, `yokai` e `mononoke` na taxonomia. `Youkai` é uma categoria logo abaixo de Demônio nas pastas. Observação de manutenção: `yokai` e `youkai` são grafias variantes; `mononoke` é um termo relacionado, mas mais amplo e não deve ser tratado automaticamente como sinônimo exato sem uma decisão explícita.

## Registro de alterações que afetam a classificação

> Regra de manutenção: toda implementação futura que acrescente ou altere pelo menos uma regra, fonte de dados, limiar, exceção, prioridade, critério de aprovação/exclusão ou encaminhamento de página deve acrescentar uma entrada nesta seção no mesmo commit da alteração do código/configuração.

### 2026-12-10 — Análise da sinopse MAL durante a classificação e refinamento de Youkai/Idol

- Passou a carregar a sinopse original em inglês do MAL quando ela ainda não existe no catálogo, aproveitando o cache SQLite.
- A sinopse é examinada para termos de exclusão e para detectar categorias isoladas configuradas, sem tradução automática.
- A detecção de `idol` usa correspondência de palavra completa, evitando acionar por substrings em nomes como `iDOLM@STER` e `Devidol`.
- Também foi incluída a verificação de `idol` nos títulos candidatos.
- Youkai foi incluído como pasta isolada e reconhecido por termos configurados na taxonomia.
- Impacto: uma obra pode passar a ser excluída ou encaminhada a uma pasta isolada por conteúdo explícito na sinopse, mesmo quando o termo não aparece nos gêneros/tags; a regra de palavra completa reduz falsos positivos em títulos.

### Histórico anterior consolidado

As regras gerais acima representam o comportamento atual consolidado no repositório. Alterações antigas sem registro individual foram resumidas aqui; não se atribuem datas ou números de versão que não estejam confirmados no histórico do código.

## Relatório de movimentação por classificação

Ao final de cada execução, o terminal informa, para cada página/pasta:

- total atual de obras;
- quantidade que entrou desde a classificação anterior (`+N adicionados`);
- quantidade que saiu desde a classificação anterior (`-N excluídos`).

A comparação é feita por MAL ID e pela composição de cada página. Uma saída significa que a obra deixou aquela página — por mudança de classificação, gênero, regra ou remoção persistente da página — e não necessariamente que foi globalmente excluída do catálogo. Uma mesma obra pode entrar em uma página e sair de outra na mesma execução.

O resumo geral apresenta o total de entradas e saídas somadas entre páginas (movimentações de página) e também a quantidade de MAL IDs distintos envolvidos. Por isso, os totais de movimentação podem ser maiores que o número de obras distintas.

Na primeira classificação sem histórico anterior, o processo estabelece a linha de base e mostra zero adições/saídas, em vez de considerar todo o catálogo como recém-adicionado.

## Como registrar a próxima alteração

Copie este modelo e preencha no mesmo commit da implementação:

```markdown
### AAAA-MM-DD — Nome curto da mudança

- Regra/detalhe novo:
- Fonte/campo/limiar afetado:
- Como altera aprovação, exclusão ou destino:
- Possíveis efeitos colaterais/falsos positivos:
- Modo recomendado para reaplicar: completa / exclusoes / aprovacao / genero / idioma / regras
```

Se a mudança alterar apenas apresentação, desempenho ou interface e não modificar a composição das páginas, não precisa entrar no histórico de regras; pode ser registrada no changelog geral do projeto.


## Recursos da interface que não alteram a classificação

### Decidir depois

A página especial **Decidir depois** guarda temporariamente obras sobre as quais o usuário ainda não decidiu. O botão no card registra o MAL ID e a página de origem em `dados/animes_decidir_depois.json`, retira a obra das páginas normais e a exibe na fila. **Voltar à página** remove o registro temporário e restaura a obra na página original. Essa decisão não modifica `classificacao` nem `pastas_aprovadas` e não deve ser tratada como regra de classificação.

### Sinopses do aplicativo

- A única fonte automática é o Eureka Animes; a única alternativa é o cadastro manual de uma tradução em português.
- Um processo em segundo plano percorre as páginas em ordem visual, começando por Homem/Principal, e processa uma obra por vez. Só entram na fila obras com `pastas_aprovadas` preenchido e cuja `classificacao` não seja `Excluido`; páginas de excluídos e fora do escopo nunca geram consultas. Obras aprovadas que estejam em revisão ou em Decidir depois continuam elegíveis.
- A fila aplica pausas entre requisições e grava cada resultado no arquivo `dados/sinopses_pt.json` antes de seguir para a próxima obra.
- Resultados encontrados e ausências confirmadas são persistidos para não repetir consultas a cada abertura. Falhas temporárias de rede permanecem pendentes para uma tentativa futura ou reinício do servidor.
- A interface não apresenta sinopses em inglês nem consulta TMDB, Data & APIs, AniList, Kitsu ou Jikan para preencher cards.

### Lista de não encontrados e remoção sem recarga

A lista de não encontrados é persistida por página em `dados/animes_nao_encontrados.json`. Sua exibição é independente da remoção por lixeira e da fila Decidir depois: uma marcação não deve desaparecer apenas porque o card foi retirado da página principal. Remover um card ou movê-lo para Decidir depois atualiza o card e os contadores sem reconstruir toda a lista do navegador.
