# Planilhas ODS de entrada e saída

Edite os arquivos de entrada no LibreOffice Calc:

- `titulos_portugues.ods`: colunas `mal_id`, `titulo_portugues`, `fonte`, `url`, `observacoes`.
- `categorias_externas.ods`: colunas `mal_id`, `titulo`, `fonte`, `categorias`, `tipo`, `url`, `observacoes`. Separe várias etiquetas com ponto e vírgula.
- `genero_personagem.ods`: correção manual do gênero do protagonista por MAL ID ou título romanizado.

Os modelos CSV antigos são aceitos apenas para migração: na primeira execução, se o ODS não existir, o script importa o CSV antigo e cria o ODS correspondente. Depois, o ODS passa a ser a fonte de entrada.

O cache SQLite e o JSON interno preservam os dados originais para que a classificação possa ser refeita sem baixar tudo outra vez.

## Saídas

- `catalogo_completo.ods`: todas as obras coletadas e metadados.
- `excluidos.ods`: obras barradas pelas exclusões globais e respectivos motivos.
- `fora_do_escopo.ods`: não barradas, mas sem categoria de interesse.
- `revisar_genero.ods`, `revisar_idioma.ods`: pendências.
- `relatorio_categorias_extras.ods`: tags não contempladas na taxonomia.
