# Resultado da avaliação dos temas candidatos

## Escopo e método

A avaliação usou a lista de 34 títulos em `lista_animes_referencia.txt` como conjunto de referência e consultou fichas públicas de títulos dessa lista para verificar exemplos concretos das tags. A consulta é uma validação qualitativa de uma amostra, não uma contagem estatística completa dos 34 registros: o catálogo JSON e o cache SQLite da instalação local não estão versionados neste repositório. Os testes automatizados abaixo verificam o comportamento do classificador com entradas controladas.

A taxonomia do projeto recebe gêneros e temas do MAL e tags do AniList. Por isso, os nomes em inglês foram mantidos no formato usado pelas fontes, sem traduzir os termos na configuração.

## Decisão

### Temas que podem aprovar uma obra sozinhos

| Tema | Exemplos encontrados na lista de referência | Decisão |
|---|---|---|
| Reincarnation | Kamitachi ni Hirowareta Otoko; Tensei Kizoku, Kantei Skill de Nariagaru; Sasaki to Pii-chan | Positivo |
| Kingdom Management | Tensei Kizoku, Kantei Skill de Nariagaru; Okiraku Ryoushu no Tanoshii Ryouchi Bouei | Positivo |
| Dungeon | Level 1 dakedo Unique Skill de Saikyou desu; Tsue to Tsurugi no Wistoria | Positivo |
| Swordplay | Tsue to Tsurugi no Wistoria; Ore wa Subete wo [Parry] suru; Tensei Kizoku, Kantei Skill de Nariagaru | Positivo |
| Creature Taming | Kamitachi ni Hirowareta Otoko; Yuusha Party wo Tsuihou sareta Beast Tamer; Tensei Kenja no Isekai Life | Positivo |

As fichas de AniList consultadas mostram, por exemplo, Reincarnation e Creature Taming em Kamitachi, Dungeon em Level 1, os temas políticos e administrativos em Tensei Kizoku, Swordplay em Ore wa Subete e Creature Taming em Beast Tamer e Tensei Kenja.

### Temas mantidos como contextuais

| Tema | Evidência observada | Por que não aprova sozinho |
|---|---|---|
| Royal Affairs | Tensei Kizoku; Mujikaku Seijo | Pode descrever intrigas ou romances da nobreza sem indicar, sozinho, o tipo geral de obra |
| Politics | Tensei Kizoku; Mujikaku Seijo | Tema amplo; funciona melhor como contexto de fantasia, aventura, ação ou drama |
| Survival | Kumo desu ga, Nani ka? | Pode aparecer em suspense, terror ou outras histórias fora do perfil |
| Medicine / Medical / Healing | Histórias com cura ou medicina | São subtemas específicos e não devem aprovar qualquer obra sozinhos. Healing Magic continua aprovado pelo critério geral Magic já existente. |
| Found Family | Kamitachi; Level 1; Beast Tamer | Tema relacional amplo, que aparece em estilos narrativos diferentes |

Os temas contextuais só são acrescentados ao campo de categorias encontradas quando a obra já corresponde a pelo menos um gênero ou tema principal. Eles não alteram, por si sós, a decisão de entrar em Principal.

## Regra escolar

A exclusão especial por School/School Life/Escolar foi removida, assim como esses termos da lista de bloqueio global e da lista de categorias fora do escopo. Uma obra com School pode agora ser classificada normalmente conforme os demais gêneros, temas e exclusões.

Isso não remove outras exclusões. A tag Gore do AniList passou a depender da relevância indicada pela própria fonte: valores abaixo de 50/100 não bloqueiam; valores iguais ou superiores a 50/100 bloqueiam. Sem relevância registrada, o bloqueio é mantido por precaução. Outras fontes que indiquem explicitamente Gore continuam bloqueando. Assim, Wistoria deve ser reavaliado pelo rank de Gore presente na ficha do AniList. Kumo desu ga também deve ser reavaliado com as tags efetivamente presentes no catálogo local.

## Testes automatizados adicionados

- Cada um dos cinco temas positivos aprova uma ficha de teste quando aparece como único critério principal.
- Cada tema contextual, isoladamente, deixa a obra Fora_do_escopo.
- Os temas contextuais aparecem no resultado quando existe um gênero principal, sem mudar a regra de aprovação.
- School não exclui uma obra que tenha outro critério positivo e, sozinho, não transforma uma obra em excluída.
- Gore é testado pelo rank do AniList: 49/100 permite, 50/100 e 83/100 excluem; rank ausente mantém a exclusão; Guro continua bloqueado; Gore vindo de outra fonte continua bloqueado.
- Os temas contextuais são reconhecidos pelo relatório de categorias extras, para não serem listados incorretamente como termos desconhecidos.

## Fontes de verificação

- [AniList — Kamitachi ni Hirowareta Otoko](https://anilist.co/anime/115740/kamitachi-ni-hirowareta-otoko)
- [AniList — Level 1 dakedo Unique Skill de Saikyou desu](https://anilist.co/anime/148465/Level-1-dakedo-Unique-Skill-de-Saikyou-desu/)
- [AniList — Tensei Kizoku, Kantei Skill de Nariagaru](https://anilist.co/anime/164702/Tensei-Kizoku-Kantei-Skill-de-Nariagaru)
- [OZZO.TV — Okiraku Ryoushu no Tanoshii Ryouchi Bouei](https://ozzo.tv/anime/61549/okiraku-ryoushu-no-tanoshii-ryouchi-bouei-seisan-kei-majutsu-de-na-mo-na-kimura-wo-saikyou-no-jousai-toshi-ni/)
- [AniList — Tsue to Tsurugi no Wistoria](https://anilist.co/anime/174576/Tsue-to-Tsurugi-no-Wistoria/)
- [AniList — Ore wa Subete wo [Parry] suru](https://anilist.co/anime/170695/Ore-wa-Subete-wo-Parry-Suru-Gyaku-Kanchigai-no-Sekai-Saikyou-wa-Boukensha-ni-Naritai/)
- [AniList — Yuusha Party wo Tsuihou sareta Beast Tamer](https://anilist.co/anime/150695/Yuusha-Party-wo-Tsuihou-Sareta-Beast-Tamer-Saikyoushu-no-Nekomimi-Shoujo-to-Deau)
- [AniList — Tensei Kenja no Isekai Life](https://anilist.co/anime/129192/Tensei-Kenja-no-Isekai-Life)
- [TheAnimeList — Kumo desu ga, Nani ka? (anime)](https://theanimelist.net/anime/kumo-desu-ga-nani-ka)
- [AniList — Mujikaku Seijo wa Kyou mo Muishiki ni Chikara wo Tare Nagasu](https://anilist.co/anime/196219/Mujikaku-Seijo-wa-Kyou-mo-Muishiki-ni-Chikara-wo-Tare-Nagasu)
- [AniList — Sasaki to Pii-chan](https://anilist.co/anime/152682)
- [OZZO.TV — The Wrong Way to Use Healing Magic](https://ozzo.tv/anime/49613/chiyu-mahou-no-machigatta-tsukaikata/)

---

**Limitação importante:** esta avaliação não afirma que todos os 34 títulos já foram recalculados com as regras novas. Para obter a contagem exata de aprovações e exclusões na instalação, é necessário executar novamente a classificação sobre `dados/catalogo_animes.json`, que contém as tags coletadas localmente.
