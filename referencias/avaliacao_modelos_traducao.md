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
| HY-MT3 1.8B | Em download/preparação para teste. | Ainda não testado; sem nota. |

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

## Próximo modelo: HY-MT3 1.8B

- Desenvolvedor: Tencent.
- Página do modelo: https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF
- Variante planejada para o teste: GGUF Q4_K_M.
- Comando usado para iniciar pelo Ollama:

```bash
ollama run hf.co/tencent/Hy-MT3-1.8B-GGUF:Q4_K_M
```

**Status:** download/preparação em andamento na data deste registro. Ainda não há resultado de tradução, medição de tempo ou nota. Não considerar o modelo aprovado antes de testar.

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

- 2026-12-03: consolidados os resultados disponíveis de Qwen2.5 3B, TranslateGemma 4B e Qwen3 4B; HY-MT3 1.8B registrado como próximo candidato, ainda sem resultado.
