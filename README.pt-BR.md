[English](README.md) | [简体中文](README.zh-CN.md) | [Español](README.es.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Italiano](README.it.md) | **Português**

# nerfwatch

**Seu modelo ficou pior?** O nerfwatch executa, em intervalos agendados, uma suíte de testes fixa e corrigida automaticamente contra qualquer API de LLM, guarda cada resultado no git como histórico público e avisa quando uma queda é estatisticamente significativa.

[![CI](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

![Taxa diária de acerto de dois modelos simulados; o modelo B cai no dia 21 e é sinalizado. Dados de demonstração sintéticos.](docs/demo-chart.svg)

*Dados de demonstração sintéticos, não são uma medição de nenhum modelo real. `nerfwatch demo` executou a suíte, os corretores e a estatística reais contra dois modelos simulados durante 30 dias simulados e piorou o modelo B a partir do dia 21. O modelo A se mantém estável; o modelo B é sinalizado no dia 21 e confirmado a partir do dia 22.*

## Início rápido

Python 3.10 ou superior, nada para instalar. A demonstração roda offline.

**Windows (PowerShell)**

```powershell
git clone https://github.com/vladtarrow/nerfwatch; cd nerfwatch
python -m nerfwatch demo
$env:OPENAI_API_KEY = "sk-..."; python -m nerfwatch run -m openai:gpt-4.1-mini; python -m nerfwatch report
```

**macOS / Linux**

```bash
git clone https://github.com/vladtarrow/nerfwatch && cd nerfwatch
python3 -m nerfwatch demo
OPENAI_API_KEY=sk-... python3 -m nerfwatch run -m openai:gpt-4.1-mini && python3 -m nerfwatch report
```

`run` mostra o número de chamadas, de tokens e o custo estimado, e pergunta antes de gastar qualquer coisa. `report` grava `site/index.html` e imprime um resumo. Com o [uv](https://docs.astral.sh/uv/) você pode dispensar o clone: `uvx --from git+https://github.com/vladtarrow/nerfwatch nerfwatch demo`.

## Recursos

- **Uma suíte fixa, sem LLM como juiz.** 78 tarefas determinísticas em cinco categorias, cada uma corrigida por código:
  - código: 20 funções Python verificadas por testes unitários ocultos, executados em um processo separado com timeout;
  - matemática: 20 problemas com respostas exatas (inteiros, frações);
  - seguir instruções: 18 tarefas verificadas quanto a esquema JSON, tamanho, regras de linhas e palavras, palavras proibidas e cópias exatas;
  - contexto longo: 8 tarefas de busca em logs gerados de 2k a 16k tokens, com distratores, contagem e perguntas de dois saltos;
  - chamadas de ferramenta: 12 tarefas que devem produzir a chamada de ferramenta nativa correta com os argumentos corretos, ou nenhuma chamada quando não é necessária.
- **Qualquer modelo, com a sua própria chave.** OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Ollama, llama.cpp e qualquer outro servidor compatível com OpenAI. As chaves vêm de variáveis de ambiente e nunca são gravadas em disco.
- **Custo antes de gastar.** Toda execução começa mostrando chamadas, tokens e um custo estimado; depois da primeira execução, a estimativa usa as contagens de tokens que você mediu. `--max-cost` se recusa a iniciar acima de um orçamento e interrompe uma execução que o ultrapasse.
- **Histórico público no git.** Cada tentativa é uma linha JSON em `results/`. Faça commit da pasta e o histórico fica com data e hora e pode ser auditado.
- **Estatística que se sustenta.** Intervalos de 95% em cada nota diária, um teste exato estratificado para quedas, correção de Holm entre as categorias, e uma queda só é confirmada quando se repete em dias consecutivos.
- **Mais do que uma nota.** O painel também acompanha a mediana de tokens de saída por resposta (um modelo que passa a pensar menos aparece primeiro aqui), a versão do modelo informada pela API, o provedor upstream no OpenRouter, as taxas de erro e as mudanças nas configurações das suas requisições.
- **Execuções diárias no GitHub Actions.** Um workflow pronto executa a suíte todos os dias, faz commit dos resultados, publica o painel no GitHub Pages e falha quando uma queda é confirmada, para que o GitHub avise você. Ele fica desligado até você adicionar as chaves.
- **Sem dependências.** Apenas a biblioteca padrão do Python. Windows, macOS e Linux são testados no CI.

![Saída no terminal de nerfwatch report sobre os dados de demonstração sintéticos](docs/demo-report.svg)

## Acompanhe um modelo todos os dias

1. Crie um repositório para o seu histórico, por exemplo `my-model-watch`, e copie para ele [`.github/workflows/nerfwatch.yml`](.github/workflows/nerfwatch.yml). Um fork deste repositório também funciona.
2. Em **Settings > Secrets and variables > Actions**, adicione suas chaves de API como secrets (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`) e uma variável `NERFWATCH_MODELS` com os modelos a acompanhar, separados por espaços, por exemplo `openai:gpt-4.1-mini anthropic:claude-haiku-5-5`. Variáveis opcionais: `NERFWATCH_REPEATS` (padrão 3) e `NERFWATCH_MAX_COST` em USD por dia (padrão 5). Um orçamento precisa de um preço: para um modelo ausente da tabela de preços embutida, defina `NERFWATCH_PRICE_IN` e `NERFWATCH_PRICE_OUT` (USD por 1M de tokens) ou defina `NERFWATCH_MAX_COST` como `none`.
3. Em **Settings > Pages**, defina a origem como **GitHub Actions**.
4. Inicie uma vez pela aba **Actions**, ou espere a execução diária às 06:23 UTC.

O workflow é ignorado enquanto `NERFWATCH_MODELS` estiver vazia. Para testar a configuração do Pages sem chaves, execute-o manualmente com **demo** marcado: ele publica o painel de demonstração sintético.

### Como GitHub Action

O nerfwatch também é uma Action para os seus próprios workflows. Ela instala o nerfwatch, roda a suíte, gera o painel em `site/` e define as saídas `status` (`ok` ou `drop`), `drops`, `results` e `site`. As chaves de API entram como inputs a partir dos seus secrets e nunca são gravadas nos resultados. Todos os inputs estão em [`action.yml`](action.yml).

```yaml
name: model check
on:
  schedule:
    - cron: "23 6 * * *"
  workflow_dispatch:
permissions:
  contents: write
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: vladtarrow/nerfwatch@v0.1.2
        with:
          models: openai:gpt-4.1-mini anthropic:claude-haiku-5-5
          openai-api-key: ${{ secrets.OPENAI_API_KEY }}
          anthropic-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
          max-cost: "2"
          fail-on-drop: "true"
      - name: Commit results
        if: always()
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add results
          git commit -m "results: $(date -u +%F)" && git push || true
```

Mantenha `results/` entre as execuções (faça commit, como acima) para que cada execução seja comparada com o histórico. Com `fail-on-drop: "true"` o job falha quando uma queda é confirmada e o GitHub avisa você.

## Comandos

| Comando | O que faz |
|---|---|
| `nerfwatch run -m PROVIDER:MODEL [-m ...] [-n 3]` | Executa a suíte e acrescenta os resultados a `results/` |
| `nerfwatch estimate -m PROVIDER:MODEL` | Chamadas, tokens e custo de uma execução, sem executá-la |
| `nerfwatch report [--fail-on-drop]` | Gera `site/` (HTML, `data.json`, gráficos SVG e selos) e testa se houve quedas |
| `nerfwatch demo` | Execução completa offline com dados sintéticos |
| `nerfwatch suite list \| show TASK \| validate \| hash` | Inspeciona e autoverifica a suíte |
| `nerfwatch providers` | Provedores e as variáveis de ambiente que eles leem |

Opções úteis de `run`: `--only coding,math`, `--skip coding`, `--task "math/*"`, `--concurrency 4`, `--effort high`, `--temperature 0`, `--max-tokens N`, `--label NAME`, `--extra-body '{"top_p": 0.9}'` (específico de cada provedor; a API atual da Anthropic rejeita `top_p`), `--save-responses failed|all|none`. Para `report`: `--baseline first|rolling`, `--baseline-days 7`, `--window-days 1`, `--alpha 0.01`, `--min-drop 3`, `--confirm-days 2`.

Os modelos são nomeados como `provider:model`:

| Provedor | Exemplo | Chave |
|---|---|---|
| OpenAI | `openai:gpt-4.1-mini` | `OPENAI_API_KEY` |
| Anthropic | `anthropic:claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| Google Gemini | `gemini:gemini-2.5-flash` | `GEMINI_API_KEY` ou `GOOGLE_API_KEY` |
| OpenRouter | `openrouter:meta-llama/llama-3.3-70b-instruct` | `OPENROUTER_API_KEY` |
| DeepSeek | `deepseek:deepseek-chat` | `DEEPSEEK_API_KEY` |
| Ollama | `ollama:qwen3:8b` | nenhuma (`OLLAMA_BASE_URL` para mudar o endereço) |
| llama.cpp | `llamacpp:local` | nenhuma (inicie `llama-server` com `--jinja` para chamadas de ferramenta) |
| Outro compatível com OpenAI | `compat:my-model` | `NERFWATCH_BASE_URL`, `NERFWATCH_API_KEY` opcional |

## Como funciona

1. **Uma suíte congelada.** A suíte `v1` nunca muda. Um teste fixa o seu hash SHA-256, e qualquer edição em um prompt, ferramenta ou regra de correção precisa sair como uma nova versão, para que uma nota nunca mude porque o teste mudou. Cada tarefa traz uma resposta de referência que deve passar e respostas sabidamente erradas que devem falhar; `nerfwatch suite validate` verifica todas elas.
2. **Execuções.** Cada tarefa é executada `--repeats` vezes (padrão 3) com a amostragem padrão do provedor, porque muitos modelos atuais rejeitam `temperature`. Passe `--temperature` ou `--effort` para fixá-los. Erros de API e timeouts são registrados como erros, não como falhas.
3. **Correção.** Funções puras para matemática, instruções, contexto longo e chamadas de ferramenta. As respostas de código são executadas em um processo Python separado, em modo isolado, em uma pasta temporária, com timeout e sem as suas chaves de API no ambiente.
4. **Linha de base e janela.** Por padrão, os primeiros 7 dias de dados formam a linha de base e o dia mais recente é a janela (`--baseline rolling` compara, em vez disso, com os 7 dias anteriores à janela).
5. **O teste.** Apenas as tarefas presentes em ambas são comparadas. Dentro de cada tarefa, "nada mudou" significa que toda tentativa tinha a mesma probabilidade de cair em qualquer uma das janelas, de modo que o número de acertos atuais segue uma distribuição hipergeométrica; o nerfwatch convolui essas distribuições por tarefa na distribuição exata do total (a forma exata do teste de Cochran-Mantel-Haenszel). Isso dá um valor-p unilateral para a nota geral e para cada categoria, ajustado por Holm entre as seis.
6. **O veredito.** Um escopo é significativo quando o seu p ajustado é menor que 0.01 e ele caiu pelo menos 3 pontos. Um dia significativo é uma *possível queda*; uma nova significância na janela seguinte, sem sobreposição (por padrão, o dia do calendário seguinte), forma uma *queda confirmada*; uma lacuna nos dados a reinicia. A mudança recebe um intervalo de 95% obtido por bootstrap estratificado.

Uma linha de resultado da demonstração sintética, com alguns campos omitidos:

```json
{"v": 1, "run": "20261130T0600Z-demo0", "ts": "2026-11-30T06:00:46Z", "series": "mock model A (steady)", "provider": "mock", "model": "good", "suite": "v1", "task": "coding/merge_intervals", "category": "coding", "repeat": 0, "pass": true, "detail": "3/3 tests", "error": null, "latency_ms": 1905, "in_tokens": 200, "out_tokens": 354, "served_model": "mock-good", "params": {"max_tokens": 8000}, "synthetic": true}
```

## Comparação com alternativas

| | O que é | Como o nerfwatch se diferencia |
|---|---|---|
| [livenerf](https://github.com/ninjahawk/livenerf) | Um benchmark diário cuidadoso e pré-registrado do Claude Opus 5.5 (e do Fable 5.2) servidos pelo Claude Code em uma assinatura, com um painel privado de perguntas calibrado, construído sobre o Inspect. | O nerfwatch é uma ferramenta que você aponta para qualquer modelo e provedor por meio da API dele, com uma suíte aberta que inclui código, chamadas de ferramenta e contexto longo, e o seu próprio histórico público. Para a questão do Opus no Claude Code, leia o livenerf. |
| [Inspect](https://inspect.aisi.org.uk/), [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness), [promptfoo](https://github.com/promptfoo/promptfoo) | Frameworks para criar e executar avaliações. | O nerfwatch é um monitor de regressão pronto e fixo, com agendamento, histórico e estatística de quedas já incluídos. |
| [is-gpt-nerfed](https://github.com/kiyoakii/is-gpt-nerfed) | Um app de barra de menus do macOS para o Codex que verifica se o modelo que você escolheu é o que está respondendo, a partir dos registros do próprio Codex e de uma impressão digital de números aleatórios. | O nerfwatch mede o desempenho de um modelo em uma suíte de tarefas, em qualquer provedor e sistema operacional; ele não identifica qual modelo respondeu. |
| Rankings e arenas públicos | Classificações de modelos em um ponto no tempo. | O nerfwatch acompanha um único endpoint ao longo do tempo, do jeito que você o chama. |

## Perguntas frequentes

**Uma queda prova que o provedor fez um nerf no modelo?** Não. Ela mostra que as mesmas tarefas agora passam com menos frequência, com que grau de certeza e onde. As causas incluem quantização ou mudanças de roteamento, um novo snapshot por trás do mesmo nome, padrões da API alterados (por exemplo, o esforço de raciocínio), as suas próprias configurações ou uma indisponibilidade. O painel mostra a versão do modelo informada pela API e as configurações das suas requisições, então algumas causas ficam visíveis.

**O que sai da minha máquina?** Apenas as requisições ao provedor que você indicar. Sem telemetria, sem outras chamadas de rede. As chaves são lidas de variáveis de ambiente e nunca são gravadas nos resultados.

**É seguro executar código escrito por um modelo?** As tarefas de código executam código que o modelo escreveu, na sua máquina: em um processo separado, em uma pasta temporária, com timeout e sem os seus segredos no ambiente, mas isso não é um sandbox. Execute-as no CI ou em um contêiner, ou use `--skip coding`. Veja [SECURITY.md](SECURITY.md).

**Quanto custa uma execução?** Execute `nerfwatch estimate -m ...`. Com as 3 repetições padrão, ele planeja 234 chamadas, cerca de 216k tokens de entrada e 47k de saída; com a tabela de preços embutida, isso dá cerca de $0.16 para `openai:gpt-4.1-mini` e $1.79 para `anthropic:claude-opus-5-5`. São estimativas: modelos de raciocínio usam mais tokens de saída, e os preços mudam.

**Que tamanho de queda ele consegue detectar?** Nos dados de demonstração, a nota de um dia tem um intervalo de 95% de cerca de ±4 pontos com 3 repetições. Quedas menores exigem mais repetições ou uma janela mais longa (`--window-days 3`).

**A suíte é pública. Um modelo pode ser treinado nela?** Pode. Uma resposta memorizada não oscila, então a ferramenta ainda enxerga a mudança ao longo do tempo, mas as notas absolutas não servem como ranking.

**Por que um modelo saudável pode mostrar uma possível queda?** O teste roda todos os dias, então uma taxa de falsos positivos de 1% ainda dispara de vez em quando. Por isso uma queda só é confirmada quando se repete em dias consecutivos.

## Contribuindo

Relatos de bugs, novos provedores, corretores e estatística melhor são bem-vindos; veja [CONTRIBUTING.md](CONTRIBUTING.md). Mudanças na suíte saem como uma nova versão da suíte. Execute os testes com `python -m unittest discover -s tests -t .`.

## Licença

[MIT](LICENSE)

## Créditos

- O [livenerf](https://github.com/ninjahawk/livenerf), de ninjahawk, mostrou o quanto as pessoas querem uma linha de base do dia de lançamento e uma série diária honesta.
- Evan Miller, [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) (2024), por tratar as notas de avaliação como medições com incerteza.
- O intervalo de pontuação de Wilson, o teste de Cochran-Mantel-Haenszel e o procedimento step-down de Holm são estatística padrão; o nerfwatch os implementa em Python puro.
- Duas tarefas de código seguem especificações públicas: [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901) (JSON Pointer) e [Semantic Versioning 2.0.0](https://semver.org/).
