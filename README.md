# Meus Animes

Ferramenta pessoal em Python para coletar obras sazonais do MyAnimeList desde 2010, enriquecer fichas com dados do AniList e separar títulos pelas regras configuradas.

## Fontes

- Tenrai API: catálogo público não oficial com respostas compatíveis com Jikan v4. Fornece temporadas, títulos, gêneros, temas, demografia, datas, status e classificação etária. O catálogo mantém somente o título romanizado e o título em inglês; não consulta títulos em português, sinônimos ou títulos alternativos adicionais.
- AniList GraphQL: fornece tags, gêneros, protagonistas e país de origem. A regra do catálogo presume japonês (JP/ja) quando não há país confirmado. Quando o AniList indica CN, a produção é classificada como donghua; TW, HK, KR e outros países recebem tipos de animação próprios. CN/TW/HK são tratados como indicador de idioma chinês, não como leitura direta da faixa de áudio. O país confirmado pelo AniList prevalece sobre o padrão. Na ausência de vínculo AniList, etiquetas externas explícitas como Donghua/China, Korean Animation ou French Animation também podem substituir o padrão; a etiqueta detectada e a origem da decisão ficam registradas. A documentação consultada informa uma limitação temporária de 30 requisições por minuto; por isso a coleta aguarda 2,1 segundos entre consultas.
- Sites brasileiros: as categorias de Meus Animes, Goyabu, Animes Online CC e Animes Orion são incluídas pelas planilhas ODS de entrada. O script não faz scraping dos sites de streaming nem pesquisa versões dubladas.

Tenrai não é afiliada ao MyAnimeList e pode apresentar lacunas ou atrasos. Documentação: https://api.tenrai.org/documentation e https://api.tenrai.org/faq.

## Instalação no Ubuntu

    git clone https://github.com/alicedias9189/meus-animes.git
    cd meus-animes
    python3 -m venv .venv
    source .venv/bin/activate
    sudo apt install libreoffice-calc python3-uno
    pip install -r requirements.txt

## Coleta

Teste uma temporada:

    python scripts/meus_animes.py coletar --ano-inicial 2010 --ano-final 2010 --temporadas fall

Coleta de 2010 até 2026:

    python scripts/meus_animes.py coletar --ano-inicial 2010 --ano-final 2026

O programa percorre as quatro temporadas, pagina resultados e remove IDs repetidos. O cache SQLite guarda as listagens sazonais, detalhes do MAL e respostas do AniList. O catálogo JSON é persistente: novas coletas acrescentam apenas IDs ainda ausentes e preservam os registros já baixados. Assim, executar novamente a classificação não consulta as APIs; executar uma nova coleta também reaproveita os dados locais e os caches. As entradas e saídas de planilhas são ODS, geradas e lidas pelo LibreOffice Calc em modo headless. Se os modelos CSV antigos ainda existirem e o ODS correspondente estiver ausente, o programa faz uma migração única para ODS; depois disso passa a ler o ODS. Quando um MAL ID não tem correspondência no AniList, o HTTP 404 é tratado como ausência de cadastro (não como falha da coleta) e o resultado negativo também fica em cache. A obra permanece no catálogo com metadados do MAL; JP/ja é assumido como padrão, salvo se houver etiqueta explícita de outro país. A primeira coleta completa pode demorar. Não execute várias instâncias ao mesmo tempo.

Opções: --sem-anilist pula tags e país de origem (não recomendado); --sem-detalhes-mal usa apenas a ficha da listagem sazonal.

## Classificação e pastas

O histórico dos modos, das regras implementadas e das alterações que afetam a classificação está em [DOCUMENTACAO_CLASSIFICACAO.md](DOCUMENTACAO_CLASSIFICACAO.md). Toda nova regra ou mudança de critério deve ser registrada nesse documento junto com a implementação.

    python scripts/meus_animes.py classificar

Modos seletivos para não reavaliar registros sem necessidade:

- **Nova regra de exclusão:** `python scripts/meus_animes.py classificar --modo exclusoes --termo "Idols (Female)"`. Reavalia apenas itens ainda não excluídos que contenham o termo. Itens já excluídos não são reabertos. Repita `--termo` para acrescentar outros termos na mesma operação.
- **Nova regra de aprovação:** `python scripts/meus_animes.py classificar --modo aprovacao`. Reavalia apenas obras em Fora_do_escopo com gênero de personagem e idioma definidos. As filas Revisar gênero e Revisar idioma, além das obras já aprovadas ou excluídas, ficam de fora.
- **Correção do gênero do personagem:** `python scripts/meus_animes.py classificar --modo genero` reavalia a fila Revisar gênero. Use `--mal-id 12345` para um título específico; a opção pode ser repetida.
- **Correção de idioma/origem:** `python scripts/meus_animes.py classificar --modo idioma` reavalia obras com idioma desconhecido. Use `--mal-id` para títulos específicos.
- **Mudanças amplas ou estruturais:** `python scripts/meus_animes.py classificar --modo completa` reavalia todo o catálogo. Esse também é o modo padrão.

Nos modos seletivos, o JSON completo é salvo, mas apenas as planilhas das páginas cuja composição mudou são regeneradas. A classificação consulta a sinopse original em inglês do MAL via Tenrai/Jikan e a guarda no catálogo para verificar termos proibidos e identificar categorias isoladas, sem traduzir o texto. Os detalhes já presentes no cache SQLite são reaproveitados; quando faltam, a API é consultada. A busca usa palavras completas para evitar falsos positivos dentro de nomes como iDOLM@STER e Devidol. As sinopses exibidas no aplicativo continuam sendo obtidas separadamente.

Ao final, o comando informa o tempo total gasto na classificação, incluindo a geração e formatação das planilhas. O programa cria Homem e Mulher, cada uma com Principal, Romance, Vampiro, Lobisomem, Demonio e Youkai. Cada pasta contém a planilha consolidada `animes.ods` e também uma planilha `animes_ANO.ods` para cada ano presente naquela pasta. Casos sem gênero confirmado vão para Revisar_genero; países conhecidos com idioma ainda não mapeado vão para Revisar_idioma. Quando o país não é conhecido, assume-se JP/ja, com origem_status indicando que é uma presunção. Cada pasta contém animes.ods.

A planilha ODS de personagens já inclui os favoritos informados. Rimuru está marcado como Homem por exceção; Shiraori, Mitsuha e Ellen estão em Mulher.



### Regras personalizadas pelo terminal

Você pode criar regras adicionais sem editar `config/taxonomia.json`. Elas ficam em `config/regras_personalizadas.json` e continuam valendo nas próximas classificações.

Exemplos:

```bash
# Listar regras
python scripts/meus_animes.py regra listar

# Excluir qualquer obra cuja tag AniList contenha o termo
python scripts/meus_animes.py regra adicionar \\
  --nome "Excluir idols femininos" \\
  --campo tags_anilist.nome --operador contem --valor "Idols (Female)" \\
  --acao excluir

# Aprovar em Principal quando o gênero MAL for Comedy
python scripts/meus_animes.py regra adicionar \\
  --nome "Aprovar comédia" --campo generos_mal \\
  --operador contem --valor "Comedy" --acao aprovar --destino Principal

# Direcionar para Romance quando uma condição corresponder
python scripts/meus_animes.py regra adicionar \\
  --nome "Pasta romance por tag" --campo tags_anilist.nome \\
  --operador contem --valor "Romance" --acao adicionar_pasta --destino Romance

# Remover uma regra pelo ID
python scripts/meus_animes.py regra remover --id 1

# Reaplicar todas as regras personalizadas ao catálogo
python scripts/meus_animes.py classificar --modo regras
```

Campos podem ser simples (`idioma_original`, `pais_origem`, `tipo`, `episodios`, `titulo_romanizado`) ou aninhados. Para classificação por conteúdo, use `categorias` (abrange gêneros MAL/AniList, temas MAL, demografia MAL, categorias externas e tags AniList), `generos` ou `generos_mal`, `generos_anilist`, `temas` (atalho para temas MAL), `demografia` (atalho para demografia MAL), `tags_anilist` (nomes das tags AniList) ou o caminho explícito `tags_anilist.nome`. Operadores: `contem`, `igual`, `diferente`, `maior`, `menor`, `existe`, `nao_existe` e `regex`. Ações: `excluir`, `aprovar`, `adicionar_pasta` e `marcar_contextual`. A exclusão sempre prevalece sobre aprovação; `aprovar` só acrescenta a pasta quando a classificação-base ainda não aprovou outra. `adicionar_pasta` permite acrescentar uma pasta extra. Após cadastrar ou remover regras, execute `classificar --modo regras` para reavaliar o catálogo inteiro e também desfazer os efeitos de regras removidas. Esse modo reavalia os registros, mas só regenera as planilhas cuja composição mudou.

## Aplicação web

O catálogo também pode ser navegado em uma interface web local, sem abrir as planilhas. As páginas Homem/Principal, Homem/Romance, Homem/Vampiro, Homem/Lobisomem, Homem/Demonio, Homem/Youkai e suas equivalentes em Mulher substituem a navegação por pastas na interface. Há também páginas para Revisar gênero, Revisar idioma, Fora do escopo e Excluídos. Cada pasta e página possui sua própria subpágina **Não encontrados**, acessível pela navegação dentro do mesmo grupo. O botão em cada card registra o anime somente na lista da página atual; se o anime estiver em mais de uma pasta, a marcação em uma pasta não afeta as demais. O botão muda para **Na lista** e permite desfazer a marcação. As listas independentes são persistidas em `dados/animes_nao_encontrados.json`.

Instale as dependências (Flask será instalado junto):

    pip install -r requirements.txt

Depois de concluir a coleta e executar a classificação ao menos uma vez, inicie o aplicativo:

    python web/app.py

Abra no navegador:

    http://127.0.0.1:8000

O botão **Marcar todos como já vistos** marca todas as obras do filtro atual (página e ano selecionado; também considera a busca textual, quando usada), sem se limitar à página atual da paginação. A marcação é global por anime e permanece ao trocar o ano ou abrir a visualização de todos os anos. Cada card também possui o botão **Já vi a sinopse** para marcar ou desmarcar uma única obra. Animes marcados são exibidos depois dos não marcados, para manter primeiro as obras ainda pendentes. Os IDs são salvos em `dados/animes_sinopses_vistas.json`.

A interface permite pesquisar títulos, gêneros e temas pelo campo no cabeçalho, ao lado do caminho da página; filtrar por ano e navegar em páginas de resultados. Os resultados são ordenados por tipo nesta sequência: TV, ONA, OVA, Special/Especial e Movie; dentro de cada tipo, o ano mais recente aparece primeiro. A lista é paginada e não carrega o catálogo inteiro de uma vez. O aplicativo usa permanentemente o tema escuro, sem opção de alternância. A quantidade total de obras aparece ao lado de “Catálogo pessoal” na barra lateral. Cada card também tem um botão **Sinopse**: o texto fica oculto até o clique. Nesse momento, o servidor tenta obter uma sinopse em português nesta ordem: Eureka Animes, TMDB (opcional), Data & APIs (opcional), AniList, Kitsu e MyAnimeList via Jikan. O TMDB pesquisa o tipo de mídia correspondente, exige correspondência exata de título e ano quando disponível e só aceita a tradução `pt-BR` registrada no endpoint de traduções. Configure `TMDB_API_TOKEN` com o Read Access Token da API; os dados do TMDB ficam em cache por no máximo 180 dias, respeitando o limite de seis meses. O Data & APIs só é consultado quando a variável `DATAANDAPIS_API_KEY` está configurada; a API oferece tradução automática, exige correspondência exata pelo MAL ID e identifica o idioma do resultado antes de aceitá-lo. Depois de esgotar as fontes em português, o app mantém a sinopse original em inglês do MyAnimeList via Jikan, quando disponível, e mostra claramente o idioma. Textos automáticos genéricos como “Segunda temporada de…” são descartados. Para continuações, o servidor percorre as relações explícitas de prequela no MAL e procura a sinopse da primeira temporada da cadeia, em vez de usar a descrição da temporada posterior. O Kitsu é consultado sem chave, com validação exata de título, ano e tipo quando esses dados estão disponíveis; sua sinopse também precisa passar pela validação de idioma. A validação de português foi reforçada para exigir mais evidências linguísticas e reduzir falsos positivos em descrições em inglês. O cache agora revalida o idioma dos textos antigos: sinopses anteriormente armazenadas como português, mas que não passam pela validação atual, são buscadas novamente. O texto é guardado em `dados/sinopses_pt.json` pelo MAL ID da obra exibida e reutilizado nos próximos cliques. O cache antigo com o campo `texto_pt` continua sendo lido. Se nenhuma fonte oferecer uma sinopse com correspondência segura, o app informa isso em vez de associar uma descrição errada. Consulte as condições de uso das fontes antes de disponibilizar o app publicamente.

Para habilitar a fonte opcional Data & APIs, crie uma chave gratuita em https://dataandapis.com/pt/apis/anime e configure a variável de ambiente antes de iniciar o servidor:

    export DATAANDAPIS_API_KEY="SUA_CHAVE"
    python web/app.py

A página da API informa 500 tokens gratuitos por mês e custo de 2 tokens por chamada. Uma consulta bem-sucedida do app normalmente usa duas chamadas (busca + detalhe), ou cerca de 4 tokens por sinopse; o plano gratuito comporta aproximadamente 125 sinopses consultadas com sucesso, sem contar tentativas sem correspondência. As sinopses em português dessa fonte são traduzidas automaticamente, portanto o app a identifica como tal. Sem a chave, as outras fontes continuam funcionando normalmente.

Para habilitar o TMDB, crie uma conta em https://www.themoviedb.org/ e gere um **API Read Access Token** nas configurações de desenvolvedor. Configure-o antes de iniciar o servidor:

    export TMDB_API_TOKEN="SEU_READ_ACCESS_TOKEN"
    python web/app.py

O token é usado somente no servidor e não deve ser colocado no JavaScript do navegador. A API do TMDB usa o cabeçalho `Authorization: Bearer` e aceita `pt-BR` como idioma. Consulte https://developer.themoviedb.org/docs/languages e https://developer.themoviedb.org/docs/authentication-application.

A atribuição exigida pelo TMDB deve aparecer na seção Sobre/Créditos do aplicativo, acompanhada do aviso: “This product uses the TMDB API but is not endorsed or certified by TMDB.” Se o aplicativo for publicado, inclua também o logotipo oficial do TMDB conforme as diretrizes de marca.

### Remover um anime de uma página

O botão de lixeira remove o resultado somente da página atual. A remoção é registrada em `dados/removidos_paginas.json` usando o MAL ID e o identificador da página. O classificador consulta esse arquivo em toda execução, então o anime não volta à mesma página quando as regras são alteradas ou uma nova classificação é gerada. Se a obra estiver em outra página, continuará aparecendo nela até ser removida também daquela página.

O registro original em `dados/catalogo_animes.json`, os detalhes em cache e os dados das fontes são preservados; a remoção é uma exclusão de exibição por página, não uma eliminação irreversível dos metadados. Faça backup de `dados/removidos_paginas.json` junto com o catálogo e o cache SQLite: esse arquivo contém as escolhas de remoção feitas pela interface. O servidor escuta apenas em `127.0.0.1` por padrão.

## Regras iniciais

1. As exclusões são globais para todas as pastas: horror/terror, thriller/suspense, vingança/revenge, Idols (Female), Guro, ecchi, hentai, conteúdo adulto/+18, incesto, kids/kodomo e todas as etiquetas LGBTQIA+ listadas na taxonomia (BL, Yaoi, Gei Comi/Bara, GL/Yuri, Class S, Otokonoko, Dansō, trans, Gender Bender, Omegaverse, subtexto queer etc.). A tag Gore do AniList só exclui quando sua relevância é 50/100 ou maior; abaixo de 50/100 ela não bloqueia. Sem relevância informada, o bloqueio é mantido por precaução. Escola/School não é mais um veto; funciona apenas como informação contextual.
2. Romance como primeiro gênero MAL (ou override) vai para Romance. Romance secundário é excluído por padrão.
3. Romance entre raças diferentes só passa pela exceção quando a outra raça assume forma humana. Registre a decisão no override do MAL ID.
4. Vampiro, Lobisomem, Demônio e Youkai vão para pastas isoladas dentro de Homem ou Mulher. A categoria Youkai reconhece youkai/yokai e mononoke nas categorias e na sinopse em inglês do MAL.
5. Principal aceita ação, fantasia, aventura e drama, além de temas como magia, isekai, superpoderes, shounen, artes marciais, alquimia, reencarnação, administração de reino, dungeon, swordplay e domesticação de criaturas. Royal Affairs, Politics, Survival, Medicine/Healing e Found Family são contextuais: aparecem na ficha de uma obra já compatível, mas não aprovam sozinhos. Alquimia não vale sozinha como categoria principal. Comédia não é motivo de exclusão: sua presença é neutra e não aprova nem reprova uma obra por si só.
6. JP/ja é o padrão quando não há evidência de outro país. CN é classificado como donghua; TW e HK também são tratados como origem chinesa. KR é classificado como animação coreana e outros países recebem rótulo próprio. A regra considera o país de criação informado pelo AniList, não a faixa de áudio real. Casos sem correspondência no AniList recebem JP/ja presumido, com essa incerteza registrada.
7. Shounen é demografia; Dungeon e Reencarnação são temas. Os campos ficam separados.
8. O primeiro gênero MAL é apenas uma aproximação de categoria principal; corrija casos ambíguos no arquivo de overrides.


## Lista de referência e pesquisa de categorias

A lista de 34 animes, sem comentários nem nomes de personagens, está em `referencias/lista_animes_referencia.txt`. A análise inicial dos gêneros, temas recorrentes e fontes externas está em `referencias/analise_generos_e_fontes.md`; a avaliação dos temas candidatos e as decisões implementadas estão em `referencias/resultado_teste_temas.md`. A proposta para exclusão automática de franquias, com estimativa de custo e critérios para evitar falsos positivos, está em `referencias/estrategia_exclusao_franquias.md`. O plano para carregar e traduzir sinopses somente quando o botão for clicado, fora da coleta/classificação, está em `referencias/estrategia_sinopses_app.md`.

## Ajustes manuais

Abra as planilhas no LibreOffice Calc:

- Categorias de Meus Animes, Goyabu, Animes Online CC etc.: dados/categorias_externas.ods; separe várias etiquetas com ponto e vírgula.
- Gênero do personagem central: dados/genero_personagem.ods; aceita MAL ID ou título romanizado. A fila Revisar gênero se refere ao protagonista ou à predominância do elenco, com base em tags como Male Protagonist, Female Protagonist, Primarily Male Cast e Primarily Female Cast. Não é o gênero narrativo do anime nem a demografia Shounen/Shoujo. Quando as fontes não indicam uma predominância clara, o título fica nessa fila.
- Exceções: config/overrides.json. Campos úteis: genero_personagem, categoria_principal, pais_origem, idioma_original, romance_entre_racas_diferentes, outra_raca_assume_forma_humana e racas.
- Marcadores de origem: config/taxonomia.json, em origem.marcadores_pais; etiquetas externas como Donghua/China podem identificar a produção mesmo sem correspondência AniList.

## Planilhas geradas

### Colunas do catálogo

A ordem inicial das colunas é:

1. `titulo_romanizado`
2. `titulo_ingles`
3. `categorias` — nome curto para as categorias desejadas encontradas.
4. `generos` — separa os blocos MAL e AniList em linhas distintas dentro da mesma célula.
5. `tema_mal`
6. `demografia_mal`
7. `ano_temporada` — por exemplo, `2010 fall`.

Depois vêm tipo, episódios, status, datas, classificação etária e dados de origem. Os campos técnicos de classificação, URLs, IDs, motivos internos, tags completas e pastas aprovadas permanecem apenas no JSON interno e não aparecem nas planilhas. O gênero usado para separar Homem/Mulher também continua interno.

- `catalogo_animes.ods` na raiz: somente obras aprovadas para a pasta Principal (agregado Homem + Mulher).
- `dados/catalogo_completo.ods`: catálogo completo, inclusive obras excluídas e fora do escopo.
- `biblioteca/Homem/Principal/animes.ods` e `biblioteca/Mulher/Principal/animes.ods`: aprovados da pasta Principal.
- As pastas Romance, Vampiro, Lobisomem e Demonio também recebem `animes.ods` com apenas as obras aprovadas para cada categoria, além dos arquivos anuais `animes_ANO.ods`.
- Quando uma obra entra em uma pasta desde a classificação anterior (por uma nova regra, override ou nova coleta), ela aparece no topo e com fonte azul. A primeira classificação cria a linha de base e não marca todo o catálogo como novo. O histórico de presença por pasta fica em `dados/historico_classificacao.json`.
- `dados/excluidos.ods`, `dados/fora_do_escopo.ods`, `dados/revisar_genero.ods`, `dados/revisar_idioma.ods`.
- `dados/relatorio_categorias_extras.ods` e o resumo textual .md.

Todos os arquivos de cada pasta usam o mesmo cabeçalho e as mesmas colunas. O CSV é utilizado apenas como arquivo temporário no processo interno de conversão; não é mantido como saída. Todas as células das planilhas ODS ficam alinhadas horizontal e verticalmente ao centro. A largura de cada coluna é ajustada automaticamente pelo LibreOffice com base no cabeçalho e no maior conteúdo daquela coluna; a quebra automática de linha fica desativada para manter os títulos em uma única linha e exibir os valores por inteiro, sem larguras fixas desnecessárias.

