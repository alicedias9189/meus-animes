# Proposta: exclusão automática por franquia

## Objetivo

Permitir que uma obra seja marcada uma única vez como indesejada (por exemplo, Black Clover) e que outras obras animadas da mesma franquia também sejam excluídas quando forem adicionadas ao catálogo: temporadas, continuações, prequelas, histórias paralelas, spin-offs, OVAs, ONAs, especiais e filmes.

## Modelo recomendado

Manter um arquivo persistente e separado, por exemplo `config/franquias_excluidas.json`, contendo:
- o MAL ID da obra escolhida como título-raiz;
- os MAL IDs já confirmados como integrantes da franquia;
- a data de descoberta/atualização;
- a origem do vínculo (AniList, MAL ou confirmação manual);
- o tipo de relação que justificou a inclusão.

Na interface web, a ação seria diferente da lixeira atual: **Bloquear franquia**. A lixeira continuaria removendo só o item da página; bloquear franquia seria uma decisão global e persistente.

## Como descobrir os membros

1. O usuário escolhe um anime e o sistema usa seu MAL ID para localizar o registro correspondente no AniList.
2. O sistema consulta as relações de mídia e os IDs MAL associados.
3. Percorre recursivamente apenas relações que indicam que o item pertence à mesma continuidade/franquia: `PREQUEL`, `SEQUEL`, `PARENT`, `SIDE_STORY`, `SPIN_OFF`, `SUMMARY`, `ALTERNATIVE` e, quando aplicável, `COMPILATION`/`CONTAINS`.
4. Converte os IDs AniList para MAL IDs e salva os membros confirmados no arquivo persistente.
5. Na classificação, verifica apenas se o MAL ID de cada obra está nesse conjunto. Não precisa consultar API durante a classificação.

A API AniList fornece relações tipadas e nós relacionados; a documentação distingue, entre outras, prequelas, continuações, histórias paralelas e spin-offs. O Jikan também oferece um endpoint de relações por MAL ID. Fontes: [AniList MediaRelation](https://docs.anilist.co/reference/enum/mediarelation), [AniList Connections](https://docs.anilist.co/guide/graphql/connections), [Jikan anime relations](https://docs.api.jikan.moe/).

## Relações que eu não incluiria automaticamente

- `SAME_UNIVERSE`: pode apontar para obras que compartilham cenário, mas não são necessariamente parte da franquia que o usuário quer evitar.
- `CHARACTER`: personagens podem aparecer em crossover ou em obra compartilhada sem que toda a série deva ser excluída.
- `ADAPTATION` e `SOURCE`: podem atravessar anime, mangá, novel e outros meios, e poderiam ampliar o bloqueio para material que nem entra no catálogo.
- `OTHER`: relação ambígua, melhor deixar para confirmação manual.

Se uma relação ampla for necessária para incluir um filme ou especial específico, o usuário poderá confirmar aquele membro. Isso reduz falsos positivos.

## Custo de processamento estimado

### Na classificação normal

Com a lista de MAL IDs da franquia já gravada no arquivo, a operação é uma consulta a um conjunto em memória. Para um catálogo de cerca de 13 mil obras, o custo tende a ser muito pequeno: uma passagem O(N) já é feita para classificar o catálogo, e a verificação de pertencimento é O(1) médio por obra. Estimativa prática: de frações de segundo a poucos segundos adicionais, dependendo do tamanho do arquivo JSON e da leitura/escrita das planilhas. A classificação não faria requisições de rede por causa dessa função.

### Na primeira inclusão de uma franquia

A descoberta dos relacionamentos seria uma tarefa separada, feita uma vez e armazenada. Uma franquia simples costuma ter poucos registros; o tempo depende do número de nós que precisarem ser consultados, não do tamanho total do catálogo. A aplicação já respeita um intervalo conservador entre consultas AniList de 2,1 segundos. Assim, 5 a 10 consultas novas representariam aproximadamente 10,5 a 21 segundos de espera, além da latência de rede. Se os vínculos necessários já estiverem no cache, pode ser mais rápido.

A documentação do AniList informa limite temporariamente reduzido para 30 requisições por minuto, com cabeçalhos de rate limit e bloqueio temporário quando o limite é excedido. Por isso a descoberta precisa ser incremental, armazenada em cache e com respeito ao intervalo entre consultas. Fonte: [AniList Rate Limiting](https://docs.anilist.co/guide/rate-limiting).

### O que evitar

Não buscar as relações de todos os 12.989 títulos em toda execução de classificação. Com 2,1 segundos entre consultas, 12.989 chamadas acrescentariam cerca de 27.277 segundos — aproximadamente 7 horas e 35 minutos — antes de contar latências e eventuais limites. Isso seria desnecessário.

## Limites e salvaguardas

- Nem todo catálogo registra todas as relações, então nenhuma fonte garante cobertura perfeita.
- As relações serão tratadas como um grafo, evitando depender só da direção prequel/sequel.
- A expansão automática ficará restrita a relações de continuidade; relações ambíguas serão apresentadas para confirmação.
- A lista de IDs resolvidos ficará salva, para que títulos futuros sejam bloqueados assim que forem coletados.
- Uma correção manual poderá remover um MAL ID da franquia bloqueada, caso tenha sido associado incorretamente.

## Decisão recomendada

Implementar o recurso como uma ação separada **Bloquear franquia**, com revisão da lista descoberta na primeira vez. Para o exemplo Black Clover, você selecionaria o título principal uma vez, conferiria os filmes/OVAs/especiais localizados e confirmaria. A partir daí, a classificação futura verificaria a lista local e não repetiria consultas externas.
