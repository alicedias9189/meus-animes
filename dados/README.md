# Planilhas ODS de entrada e saída

Edite as planilhas de entrada no LibreOffice Calc:

- `categorias_externas.ods`: colunas `mal_id`, `titulo`, `fonte`, `categorias`, `tipo`, `url`, `observacoes`. Separe várias etiquetas com ponto e vírgula.
- `genero_personagem.ods`: correção manual do gênero do protagonista por MAL ID ou título romanizado.

Não é mais coletado nem utilizado título em português, título japonês ou lista de sinônimos. O catálogo conserva somente o título romanizado e o título em inglês.

Os modelos CSV antigos de categorias externas e gênero de personagem são aceitos apenas para migração: na primeira execução, se o ODS não existir, o script importa o CSV antigo e cria o ODS correspondente. Depois, o ODS passa a ser a fonte de entrada.

O cache SQLite e o JSON interno preservam os dados necessários para reclassificação sem baixar tudo novamente.

## Colunas das planilhas de animes

1. `titulo_romanizado`
2. `titulo_ingles`
3. `categorias` — categorias desejadas encontradas.
4. `generos` — gêneros MAL e AniList na mesma coluna, separados por rótulos de fonte.
5. `tema_mal`
6. `demografia_mal`
7. `ano_temporada` — ano e temporada juntos, como `2010 fall`.

As demais colunas visíveis são tipo, episódios, status, datas, classificação etária e informações de origem. IDs, URLs, dados de personagem, tags completas e motivos internos permanecem no JSON, não na planilha.

Todas as células são alinhadas ao centro horizontal e verticalmente pelo LibreOffice. A largura de cada coluna é calculada automaticamente pelo maior conteúdo (incluindo o cabeçalho), sem quebra automática de linha.

## Saídas

- `catalogo_animes.ods`: obras aprovadas para Principal.
- `catalogo_completo.ods`: todas as obras coletadas.
- `excluidos.ods`: obras barradas pelas exclusões globais.
- `fora_do_escopo.ods`: obras não barradas, mas sem categoria de interesse.
- `revisar_genero.ods`, `revisar_idioma.ods`: pendências.
- `relatorio_categorias_extras.ods`: tags não contempladas na taxonomia.


## Arquivos locais de estado do aplicativo web

Estes arquivos são criados automaticamente e não são versionados pelo Git:

- `animes_nao_encontrados.json`: MAL IDs marcados como sem sinopse, separados por página.
- `animes_sinopses_vistas.json`: MAL IDs cujas sinopses já foram revisadas.
- `animes_decidir_depois.json`: obras temporariamente movidas para a fila de decisão, com a página de origem.
- `sinopses_pt.json`: sinopses obtidas no Eureka ou cadastradas manualmente, além do estado da fila automática.

Faça backup desses arquivos para preservar suas escolhas e sinopses ao trocar de computador ou reinstalar o projeto.
