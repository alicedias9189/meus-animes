# Avaliação de modelos locais para tradução de sinopses

Registro dos testes de modelos locais para traduzir sinopses de anime do inglês para português brasileiro (pt-BR), usando Ollama no Ubuntu.

> Este documento registra resultados observados nos testes. Notas são avaliações qualitativas dos textos produzidos, não métricas automatizadas. Um teste interrompido sem tradução final não recebe nota de qualidade.

## Ambiente de teste

- Computador: Acer Aspire A315-56.
- Processador: Intel Core i3-1005G1.
- Memória RAM: 11 GB.
- Gráficos: integrados Intel Iris Plus G1; sem GPU dedicada.
- Sistema: Ubuntu.
- Execução local pelo Ollama.
- Uso pretendido: traduzir sinopses em inglês para pt-BR quando as fontes em português não fornecerem uma descrição adequada.

## Modelos testados

| Modelo | Resultado | Avaliação |
|---|---|---|
| Qwen2.5 3B (`qwen2.5:3b`) | Produziu traduções das três sinopses. | Qualidade variável, aproximadamente 4–6,5/10. |
| TranslateGemma 4B | Produziu as três traduções. | Melhor resultado até agora, aproximadamente 7/10 no conjunto. |
| Qwen3 4B (`qwen3:4b`) | Não entregou uma tradução final completa; teste interrompido após cerca de 30 minutos. | Sem nota de qualidade. |
| HY-MT3 1.8B (GGUF Q4_K_M) | Traduziu as três sinopses pelo servidor do llama.cpp. | Aproximadamente 6,7/10 no teste comparável. |

### Qwen2.5 3B

**Pontos positivos**
- Conseguiu concluir as traduções.
- Serviu como primeira referência de qualidade e velocidade.

**Problemas observados**
- Erros de interpretação semântica e traduções excessivamente literais.
- Alguns nomes e termos próprios foram alterados ou traduzidos incorretamente.
- Exemplos observados:
  - “watching the dorm” virou “assistindo ao quarto”.
  - “receiver” virou “receptador”.
  - “from the mirror” foi interpretado como “na escada”.
  - “Pleiades” foi traduzido como “Sete Irmãs”.
  - “grand sorcerers” recebeu uma tradução sem sentido (“grandes súbiros”).
  - “Iceblade Sorcerer” foi alterado para “Iceblade Sombra”.

**Avaliação registrada:** aproximadamente 4–6,5/10.

### TranslateGemma 4B

Foi testado com as mesmas três sinopses e um prompt de tradução inglês → português brasileiro.

**Notas por sinopse**
- Ah! My Goddess: 7,5/10.
- Re:Zero: 7/10.
- The Iceblade Sorcerer Shall Rule the World: 6,5/10.
- Média aproximada: 7/10.

**Pontos positivos**
- Português mais natural que o Qwen2.5 3B.
- Melhor interpretação contextual de expressões como “watching the dorm” e “a mountain of chores”.
- Menos traduções sem sentido.

**Problemas observados**
- Algumas expressões idiomáticas ainda foram traduzidas literalmente, como “estrela desfavorável acima dele”.
- Algumas expressões ficaram pouco naturais, como “Linha de Ajuda Divina”.
- Houve alterações em nomes ou termos, como “Pléias” e “Arnold” em “Academia de Magia de Arnold”.
- “Iceblade Sorcerer” foi traduzido como “mago da lâmina de gelo”.

Foram acrescentadas instruções mais rígidas para preservar nomes próprios, traduzir expressões idiomáticas pelo contexto, manter a gramática natural e evitar omissões ou invenções. Essas instruções não melhoraram significativamente os resultados do TranslateGemma. Decisão: manter o prompt estável durante a comparação dos próximos modelos, para não mudar várias variáveis ao mesmo tempo.

### Qwen3 4B

Foi testado com as mesmas três sinopses e as instruções adicionais de tradução. O modo Thinking foi desativado com o comando `/set nothink` no terminal interativo do Ollama.

**Resultado observado**
- O modelo não entregou a tradução final.
- Após aproximadamente 30 minutos, o teste foi interrompido.
- Mesmo com `/set nothink`, a saída ficou presa em análises repetitivas e não avançou para uma tradução completa.
- Repetiu longamente dúvidas sobre escolhas como “Pleiades Watchtower”, “looking forward to”, “sempai” e “Goddess Help Line”.
- Em alguns trechos, propôs interpretações inadequadas, como “preso observando o dormitório” para “stuck watching the dorm”.

**Conclusão:** teste inválido para avaliar qualidade de tradução, pois não houve texto final completo. Por custo de tempo e comportamento observado, não é prioridade continuar testando essa configuração.

## Prompt de referência

O prompt-base utilizado nos testes comparativos foi:

```text
You are a professional English (en) to Brazilian Portuguese (pt-BR) translator.
Your goal is to accurately convey the meaning and nuances of the original English text while adhering to Brazilian Portuguese grammar, vocabulary, and cultural sensitivities.

Additional translation requirements:

- Preserve the original spelling of character names,
  place names, organizations and fictional terms
  unless an official Brazilian Portuguese translation
  is well established.
- Do not invent translations for proper nouns.
- Translate idiomatic expressions according to their
  meaning and context, never word by word.
- Ensure natural Brazilian Portuguese grammar,
  including gender, number, articles and prepositions.
- Verify that no objects, locations, actions or events
  have been changed, omitted or invented.
- Review the translation before returning it.

Produce only the Brazilian Portuguese translation, without any additional explanations or commentary. Please translate the following English text into Brazilian Portuguese:

[sinopses em inglês]
```

O TranslateGemma também recebeu seu formato de instrução recomendado, com as exigências adicionais acima. Para comparações futuras, registrar se o modelo exige um formato próprio de prompt.

## HY-MT3 1.8B (Tencent)

- Desenvolvedor: Tencent.
- Página do modelo GGUF: https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF
- Variante testada: GGUF Q4_K_M.
- Tamanho baixado observado no Ollama: aproximadamente 1,3 GB.
- Velocidade de geração observada pelo llama.cpp: aproximadamente 5,0–5,4 tokens/s.

### Problema com a integração do Ollama

O modelo foi inicialmente baixado e executado pelo Ollama:

```bash
ollama run hf.co/tencent/Hy-MT3-1.8B-GGUF:Q4_K_M
```

As respostas foram desconexas do texto enviado. Em um teste de tradução de uma frase, o modelo respondeu com uma explicação sobre a expressão matemática “3 + 5 * 2” e a palavra “onse”, que não existiam no texto original.

A inspeção do Modelfile com:

```bash
ollama show hf.co/tencent/Hy-MT3-1.8B-GGUF:Q4_K_M --modelfile
```

mostrou um template aparentemente malformado, com fragmentos como `onse }}` e marcadores `<｜hy_place▁holder...｜>` em posições suspeitas. O Ollama usado era a versão 0.40.19. O comportamento foi considerado um problema de integração/template nessa instalação; não foi possível concluir que os pesos do modelo estavam defeituosos.

### Diferença entre a interface interativa e a execução pelo servidor do llama.cpp

Foram observados comportamentos diferentes conforme a forma de envio do prompt:

1. **Interface interativa (`llama cli`) com o prompt em várias linhas:** ao colar o prompt personalizado, a interface passou a tratar as linhas ou blocos como entradas separadas. O modelo traduziu também os cabeçalhos `[Source Text]` e `[Translation Tasks]`, além de traduzir as instruções numeradas, em vez de aplicá-las à sinopse. Assim, o prompt não foi processado como uma única tarefa de personalização.
2. **Tentativa com `--multiline-input`:** foi executado `llama cli -hf tencent/Hy-MT3-1.8B-GGUF:Q4_K_M --multiline-input` e colado o prompt completo. Não houve resposta após aproximadamente 18 minutos; o teste foi interrompido. Essa tentativa não resolveu o problema na interface interativa.
3. **Execução pelo servidor do llama.cpp:** foi iniciado o servidor com `llama serve -hf tencent/Hy-MT3-1.8B-GGUF:Q4_K_M` e o prompt foi enviado pela interface web local em `http://localhost:8080`. Nesse modo, o prompt completo foi processado como uma única solicitação e o modelo retornou somente a tradução, em aproximadamente 23 segundos.

**Conclusão operacional:** para o HY-MT3, usar o servidor/interface web do llama.cpp para enviar prompts de várias linhas como uma única solicitação. Não usar a interface interativa `llama cli` para esse fluxo sem antes resolver o comportamento de entrada multilinha. A tentativa com `--multiline-input` também não funcionou neste teste. O servidor do llama.cpp foi o caminho que produziu o resultado esperado.

### Teste de tradução simples

Com uma frase curta e sem instruções personalizadas, o llama.cpp produziu:

> Na batalha mortal em Priestella, Subaru e seus aliados saíram vitoriosos, mas ao grande custo.

- Velocidade de geração observada: próxima de 5,4 tokens/s.
- Problema: “ao grande custo” é pouco natural; “a um preço alto” ou “a um custo elevado” seria melhor.

### Teste com formato de personalização da Tencent

Foi testado o formato com os marcadores `[Source Text]` e `[Translation Tasks]`, incluindo regras para preservar nomes próprios, evitar traduções inventadas, traduzir expressões idiomáticas pelo contexto e usar português natural.

Na interface interativa, os marcadores e as instruções foram traduzidos como conteúdo. Pelo servidor do llama.cpp, o prompt completo foi enviado em uma única solicitação e a resposta foi somente a sinopse traduzida. Uma sinopse de Re:Zero foi concluída em aproximadamente 23 segundos.

**Avaliação dessa amostra isolada:** aproximadamente 7,5/10, provisória. A tradução ainda apresentou problemas como “a um grande custo”, “Torre de Vigia das Plêiades”, “tripulação” e “dunas incógnitas”. Não usar essa nota isolada como resultado comparativo definitivo, pois foi uma amostra de uma única sinopse.

### Teste comparável com as três sinopses

Depois, foram enviadas as mesmas três sinopses usadas nos demais modelos, com o prompt-base em inglês, sem os marcadores de personalização da Tencent.

**Notas por sinopse**
- Ah! My Goddess: 6,5/10.
- Re:Zero: 7/10.
- The Iceblade Sorcerer Shall Rule the World: 6,5/10.
- Média aproximada: 6,7/10.

**Pontos positivos**
- Concluiu as três traduções.
- Manteve os acontecimentos principais e a sequência das sinopses.
- Português geralmente compreensível.
- Velocidade de geração próxima de 5,1–5,4 tokens/s.

**Problemas observados**
- “Fica preso assistindo ao dormitório” continuou sendo uma interpretação errada de “stuck watching the dorm”; o sentido é ficar responsável por cuidar do dormitório.
- “Estrela de azar sobre sua cabeça” é literal e pouco natural.
- “Linha de Ajuda da Deusa” soa artificial.
- “Torre de Vigia das Plêiades” traduziu um nome próprio sem confirmação de tradução oficial.
- “Sua tripulação” não combina com o grupo de Subaru.
- “Dunas incógnitas” é pouco natural.
- Na terceira sinopse, houve problemas como “Já rejeitado”, “elite Academia Arnold de Feitiçaria” e “uma nova desafio”.
- “Feiticeiro da Lâmina de Gelo” traduziu o título fictício sem verificar se há uma tradução oficial estabelecida.

**Conclusão:** o HY-MT3 1.8B é uma alternativa leve e funcional pelo servidor do llama.cpp, mas, no teste comparável das três sinopses, ficou ligeiramente abaixo do TranslateGemma 4B (6,7/10 contra aproximadamente 7/10). Manter o TranslateGemma como melhor resultado em qualidade até agora e o HY-MT3 como alternativa menor. A nota de 7,5/10 da amostra personalizada de Re:Zero é provisória e não substitui a média do teste de três sinopses.

## Procedimento para os próximos testes

1. Usar as mesmas três sinopses em inglês.
2. Manter o prompt estável, respeitando apenas adaptações de formato exigidas oficialmente pelo modelo.
3. Registrar o nome exato/tag do modelo, quantização, prompt, tempo até concluir e se houve interrupção.
4. Avaliar separadamente:
   - fidelidade ao texto original (sem omissões ou invenções);
   - naturalidade do português brasileiro;
   - tratamento de nomes próprios e termos fictícios;
   - interpretação de expressões idiomáticas;
   - gramática e fluidez;
   - velocidade e estabilidade no computador disponível.
5. Não atribuir nota de tradução quando o modelo não entregar uma tradução final utilizável.
6. Se um modelo falhar ao processar as três sinopses juntas, repetir o teste em blocos menores apenas se necessário e registrar que o formato do teste mudou.

## Histórico de atualização

- 2026-12-03: consolidados os resultados de Qwen2.5 3B, TranslateGemma 4B e Qwen3 4B.
- 2026-12-03: registrado o HY-MT3 1.8B, incluindo falhas observadas no Ollama, diferença entre a interface interativa do llama.cpp e o servidor web, velocidade e avaliação comparável das três sinopses.
