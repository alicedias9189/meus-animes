# Sinopses em português no aplicativo — fluxo independente

## Regra fundamental

Buscar e traduzir sinopses **não faz parte da coleta nem da classificação**. O comando `classificar` não deve fazer chamadas de sinopse, tradução ou escrita no cache. A busca só acontece após o clique no botão **Sinopse** de um card.

## Fluxo recomendado

1. O card mostra um botão compacto **Sinopse** e mantém o texto recolhido por padrão.
2. No primeiro clique, o frontend chama um endpoint específico, por exemplo `GET /api/animes/<mal_id>/sinopse`.
3. O backend consulta primeiro `dados/sinopses_pt.json`. Se a tradução estiver guardada, devolve-a.
4. Se não houver cache, busca o texto original por MAL ID em uma fonte de metadados (primeira opção: Jikan/MAL; alternativa/fallback: descrição do AniList).
5. Traduz sob demanda para pt-BR por um serviço configurável. A opção mais controlável é um LibreTranslate próprio ou uma API de tradução com chave em variável de ambiente; nenhuma chave deve aparecer no JavaScript ou no Git.
6. Guarda o texto original, idioma, tradução pt-BR, fonte, tradutor e data de consulta no cache.
7. Exibe a sinopse dentro do card. Um segundo clique recolhe o texto sem nova consulta.

## Cache independente

Arquivo sugerido: `dados/sinopses_pt.json`, indexado pelo MAL ID. Cada registro deve ter:
- texto original e idioma;
- texto traduzido para pt-BR;
- fonte da sinopse (por exemplo, Jikan/MAL ou AniList);
- serviço de tradução;
- data de obtenção e status.

## Falhas e limites

- Sem sinopse: exibir “Sinopse não encontrada”.
- Tradutor indisponível: oferecer o texto original, identificando o idioma, e permitir tentar novamente.
- Limite de API: avisar sem bloquear a página ou outros cards.
- Cache: depois da primeira busca, reabrir a sinopse não deve consultar novamente.
- Atualização manual pode ser adicionada futuramente, sem apagar o cache automaticamente.

## Resultado

Abrir uma página com 40 cards não dispara 40 pedidos. Apenas os cards em que o usuário clicar farão uma solicitação; cada tradução será armazenada localmente. Nenhum campo de sinopse será exigido para classificar, aprovar, excluir ou colocar um anime em revisão.
