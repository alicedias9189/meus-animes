# Análise inicial dos animes de referência

Esta análise usa a lista limpa de 34 títulos em `lista_animes_referencia.txt`. Ela é uma primeira leitura de padrões; não substitui a conferência individual do catálogo MAL/AniList nem deve ser convertida automaticamente em regras sem testar falsos positivos.

## Padrões recorrentes

### 1. Fantasia, aventura, ação e drama

A maior parte da lista pertence ao eixo de fantasia/aventura, frequentemente com ação. Drama aparece em obras que combinam conflito pessoal, política, disputas de poder ou romance:

- **Kamitachi ni Hirowareta Otoko**: Adventure, Fantasy e Slice of Life; tags como Isekai, Magic, Found Family, Reincarnation, Work e Creature Taming.
- **Level 1 dakedo Unique Skill de Saikyou desu**: Adventure e Fantasy; Dungeon, Isekai, Magic e Found Family.
- **Seirei Gensouki**: diferentes catálogos exibem Action, Adventure, Drama e Fantasy; a Crunchyroll também inclui Drama entre os gêneros.
- **Mushoku no Eiyuu**: Action, Adventure, Comedy e Fantasy; tags Shounen, Swordplay, Magic e Dungeon.
- **Hunter x Hunter (2011)**: Action, Adventure e Fantasy; Shounen, Super Power, Martial Arts e Travel.

Isso sustenta manter Action, Adventure e Fantasy e acrescentar Drama à lista de gêneros principais desejados.

### 2. Isekai, reencarnação e magia

Isekai e Reincarnation aparecem repetidamente como tags, mesmo quando os gêneros formais se limitam a Adventure/Fantasy. Magic também é recorrente.

Exemplos documentados: Kamitachi ni Hirowareta Otoko, Level 1 dakedo Unique Skill, Hachi-nan tte, Tensei Kizoku Kantei Skill, Kumo desu ga, Tsuki ga Michibiku, Tensei Shitara Slime e Chichi wa Eiyuu.

A taxonomia já considera Isekai e Magic. Reincarnation é uma candidata forte para entrar em `temas_desejados`, mas deve ser testada antes porque pode alcançar histórias fora do perfil pretendido.

### 3. Administração de território e disputas políticas

Há um subgrupo que não é definido apenas por batalhas: personagens assumem territórios, recrutam talentos, governam, participam de assuntos da corte ou disputam sucessão.

Tags encontradas em exemplos da lista:

- **Kingdom Management** e **Royal Affairs**: Tensei Kizoku, Kantei Skill; Hachi-nan; Tensei Shitara Slime; Saikyou Degarashi Ouji.
- **Politics**: Hachi-nan e Saikyou Degarashi Ouji; também aparece em exemplos de fantasia histórica/política.
- **War**, **Medieval** e **Travel** podem complementar esse grupo, mas são termos mais amplos.

Kingdom Management, Royal Affairs e Politics são boas candidatas para uma regra temática própria. Para evitar aprovar qualquer obra que tenha apenas política incidental, eu testaria a combinação dessas tags com Fantasy, Adventure, Drama, Action, Isekai ou Magic antes de torná-las critérios independentes.

### 4. Exploração, evolução e habilidades

A lista também compartilha temas de progressão e aventura:

- **Dungeon**: Level 1 dakedo Unique Skill, Kumo desu ga e Wistoria.
- **Swordplay**: Mushoku no Eiyuu, Wistoria e Ore wa Subete wo Parry suru.
- **Martial Arts**: Dragon Ball e Hunter x Hunter.
- **Creature Taming**: Kamitachi ni Hirowareta Otoko, Tensei Kenja no Isekai Life e Beast Tamer.
- **Survival**, **Medicine/Healing** e **Alchemy** aparecem em histórias de sobrevivência, cura ou produção.

Dungeon, Swordplay e Creature Taming são candidatas úteis para testes. Martial Arts e Alchemy já estão contempladas na configuração atual.

### 5. Protagonistas femininas e romances

Os exemplos femininos não formam um único gênero: Kumo desu ga mistura ação, aventura e fantasia; Chichi wa Eiyuu e Mujikaku Seijo combinam fantasia com magia e reencarnação ou assuntos da corte; Akatsuki no Yona aproxima aventura, fantasia, política e amadurecimento.

O título indicado como melhor romance, **"Kimi wo Aisuru Ki wa nai" to Itta Jiki Koushaku-sama ga Naze ka Dekiai Shitekimasu**, aparece com Fantasy e Romance, além de tags sobre casamento arranjado e assuntos da nobreza. Ele deve continuar encontrável pela página Romance, sem transformar Romance secundário em regra positiva para todas as obras.

## O que a regra de comédia estava fazendo de errado

Comédia aparece junto de gêneros que combinam com o catálogo. Isso acontece em Tsuki ga Michibiku, Kumo desu ga, Mushoku no Eiyuu, Seija Musou, Wistoria, Fuguushoku Kanteishi e em Tensei Shitara Slime. Tensura Nikki é um exemplo especialmente claro de spin-off com Comedy, Fantasy e Slice of Life.

Portanto, Comedy é uma característica descritiva, não um sinal confiável de que a obra esteja fora do perfil. A exclusão automática foi removida; a presença de Comedy não aprova nem reprova uma obra por si só. As demais regras de exclusão continuam valendo.

## Conflitos entre seus favoritos e as exclusões que continuam ativas

A retirada de Comedy corrige um bloqueio, mas alguns títulos da lista podem continuar fora por motivos independentes:

- **Kumo desu ga, Nani ka?**: uma ficha consultada lista a tag Gore. Como a classificação atual considera também tags do AniList e mantém Gore na lista de exclusão, esse título pode continuar excluído.
- **Tsue to Tsurugi no Wistoria**: a ficha do AniList lista School como tag; a regra atual exclui School quando aparece em qualquer categoria.
- **Sasaki to Pii-chan**: o AniList também lista School entre as tags; a mesma regra pode excluí-lo.

Esses três casos merecem uma decisão separada: manter as exclusões como estão, tratar tags como School/Gore de forma contextual ou permitir exceções manuais por MAL ID. Não alterei essas regras porque você pediu explicitamente apenas retirar o veto por Comedy.

## Candidatas para uma próxima revisão da taxonomia## Candidatas para uma próxima revisão da taxonomia

| Termo | Evidência na lista | Proposta |
|---|---|---|
| Reincarnation | Muito recorrente | Testar como tema desejado |
| Kingdom Management | Recorrente no grupo político/administrativo | Testar como tema desejado |
| Royal Affairs | Aparece em aristocracia e sucessão | Testar em conjunto com gêneros/temas centrais |
| Politics | Aparece em disputas políticas | Usar preferencialmente com Fantasy, Drama, Adventure, Action, Isekai ou Magic |
| Dungeon | Aparece em exploração e progressão | Testar como tema desejado |
| Swordplay | Aparece em fantasia de combate | Testar como tema desejado |
| Creature Taming | Aparece em várias obras com monstros/companheiros | Testar como tema desejado |
| Survival | Aparece em histórias de sobrevivência | Testar com Action, Adventure ou Fantasy |
| Medicine / Healing | Aparece em histórias de cura | Testar como subtema, não como critério independente |
| Found Family | Aparece em obras de convivência e grupo | Manter como contexto; sozinho é amplo demais |

Não recomendo adicionar automaticamente termos como Male Protagonist, Female Protagonist, Harem, Work, Medieval ou Travel à lista positiva: eles descrevem elenco, estrutura ou cenário e, isoladamente, não identificam o tipo de história que você quer.

## Fontes adicionais além de MAL e AniList

1. **Kitsu** — possui API pública em formato JSON:API e vocabulário de categorias que abrange gêneros e temas. É uma boa candidata para enriquecer o catálogo. Antes de integrar, precisamos testar a cobertura dos seus 34 títulos, correspondência de IDs, limites de uso e condições atuais da API.
2. **AniDB** — trabalha com um sistema de tags detalhado e pesos. É interessante para encontrar atributos que os gêneros amplos não capturam; a integração precisa respeitar as condições da API e a forma como os pesos são interpretados.
3. **Anime News Network Encyclopedia (ANN)** — disponibiliza uma API XML com dados de enciclopédia e relatórios; pode fornecer gêneros/temas como uma segunda fonte editorial.
4. **Crunchyroll** — útil como classificação editorial de gêneros de catálogo (inclui Action, Adventure, Comedy, Drama, Fantasy, Romance, Sci-Fi, Slice of Life, Supernatural e outros). É uma fonte complementar, mas seu vocabulário é mais amplo e não substitui tags temáticas detalhadas.
5. **Anime-Planet** — vale como referência de tags e descoberta, especialmente para revisão manual. Não encontrei documentação pública de uma API oficial para coleta em lote nesta pesquisa; não recomendo automatizar scraping sem confirmar permissão.
6. **Anime Offline Database** — não é uma fonte de gêneros. Seu valor é cruzar os IDs de MAL, AniList, AniDB, Kitsu, Anime-Planet e outros provedores para descobrir a mesma obra em catálogos diferentes.

### Estratégia recomendada

Não concatenar tudo em um único campo. Guardar cada fonte separadamente, por exemplo `generos_kitsu`, `tags_anidb`, `generos_ann` e `generos_crunchyroll`, com URL, ID externo e data de consulta. Depois normalizar sinônimos sem apagar o valor original.

Na classificação, separar:

- **Gêneros**: Action, Adventure, Fantasy, Drama, Romance etc.
- **Temas narrativos**: Isekai, Reincarnation, Kingdom Management, Politics, Dungeon, Creature Taming etc.
- **Atributos de elenco/personagem**: Male Protagonist, Female Protagonist, Primarily Male Cast etc.
- **Sinais de conteúdo**: Gore, Ecchi, Sexual Content, LGBTQ+ Themes etc., que continuam sujeitos às regras específicas de exclusão/revisão.

Também é melhor manter o nome e a categoria originais da fonte. Um tag de AniDB não deve ser considerado idêntico a um gênero MAL só porque ambos foram traduzidos para a mesma palavra.

## Referências consultadas

- [AniList — Kamitachi ni Hirowareta Otoko](https://anilist.co/anime/115740/kamitachi-ni-hirowareta-otoko)
- [AniList — Level 1 dakedo Unique Skill de Saikyou desu](https://anilist.co/anime/148465/Level-1-dakedo-Unique-Skill-de-Saikyou-desu/)
- [TheAnimeList — Hachi-nan tte, Sore wa Nai deshou!](https://theanimelist.net/anime/hachi-nan-tte-sore-wa-nai-deshou)
- [OZZO.TV — As a Reincarnated Aristocrat](https://ozzo.tv/anime/55265/tensei-kizoku-kantei-skill-de-nariagaru/)
- [TheAnimeList — Seirei Gensouki](https://theanimelist.net/anime/seirei-gensouki)
- [TheAnimeList — Seija Musou](https://theanimelist.net/anime/seija-musou-salaryman-isekai-de-ikinokoru-tame-ni-ayumu-michi)
- [TheAnimeList — Kumo desu ga, Nani ka?](https://theanimelist.net/anime/kumo-desu-ga-nani-ka)
- [AniList — Tsuki ga Michibiku Isekai Douchuu](https://anilist.co/anime/125206/Tsuki-ga-Michibiku-Isekai-Douchuu)
- [AniList — Tensei Shitara Slime Datta Ken](https://anilist.co/anime/101280/Tensei-Shitara-Slime-Datta-Ken)
- [AniList — Wistoria: Wand and Sword](https://anilist.co/anime/174576/Tsue-to-Tsurugi-no-Wistoria/)
- [AniList — Fuguushoku Kanteishi](https://anilist.co/anime/178548/)
- [AniList — Saikyou Degarashi Ouji](https://anilist.co/anime/169582/Saikyou-Degarashi-Ouji-no-Anyaku-Teii-Arasoi-Munou-wo-Enjiru-SS-Rank-Ouji-wa-Koui-Keishousen-wo-Kage-kara-Shihai-suru)
- [AniList — Mujikaku Seijo](https://anilist.co/anime/196219/Mujikaku-Seijo-wa-Kyou-mo-Muishiki-ni-Chikara-wo-Tare-Nagasu)
- [Crunchyroll — The Wrong Way to Use Healing Magic](https://www.crunchyroll.com/pt-br/series/G0XHWM1EK/the-wrong-way-to-use-healing-magic)
- [Crunchyroll — gêneros disponíveis no catálogo](https://help.crunchyroll.com/hc/pt/articles/26355675707412-Quais-t%C3%ADtulos-est%C3%A3o-dispon%C3%ADveis-no-cat%C3%A1logo)
- [Kitsu API](https://kitsu.io/api/edge)
- [AniDB API](https://wiki.anidb.net/API)
- [ANN Encyclopedia API](https://www.animenewsnetwork.com/encyclopedia/api.php)
- [Anime Offline Database — IDs cruzados entre provedores](https://github.com/cedya77/anime-offline-database)
