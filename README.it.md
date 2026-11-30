[English](README.md) | [简体中文](README.zh-CN.md) | [Español](README.es.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | **Italiano** | [Português](README.pt-BR.md)

# nerfwatch

**Il tuo modello è peggiorato?** nerfwatch esegue a intervalli regolari una suite di test fissa, valutata in automatico, su qualsiasi API di LLM, conserva ogni risultato in git come storico pubblico e ti avvisa quando un calo è statisticamente significativo.

[![CI](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

![Tasso di successo giornaliero di due modelli mock; il modello B cala il giorno 21 e viene segnalato. Dati demo sintetici.](docs/demo-chart.svg)

*Dati demo sintetici, non la misurazione di alcun modello reale. `nerfwatch demo` ha eseguito la suite, i grader e le statistiche veri su due modelli mock per 30 giorni simulati e ha peggiorato il modello B a partire dal giorno 21. Il modello A resta stabile; il modello B viene segnalato il giorno 21 e confermato dal giorno 22.*

## Avvio rapido

Python 3.10 o più recente, non c'è nulla da installare. La demo funziona offline.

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

`run` stampa il numero di chiamate, i token e il costo stimato, e chiede conferma prima di spendere qualsiasi cifra. `report` scrive `site/index.html` e stampa un riepilogo. Con [uv](https://docs.astral.sh/uv/) puoi saltare il clone: `uvx --from git+https://github.com/vladtarrow/nerfwatch nerfwatch demo`.

## Funzionalità

- **Una suite fissa, nessun LLM come giudice.** 78 task deterministici in cinque categorie, ciascuno valutato da codice:
  - coding: 20 funzioni Python verificate da unit test nascosti che girano in un processo separato con un timeout;
  - math: 20 problemi con risposte esatte (interi, frazioni);
  - instruction following: 18 task verificati su schema JSON, lunghezza, regole su righe e parole, parole vietate, copie esatte;
  - long context: 8 task di recupero in log generati da 2k a 16k token, con elementi di disturbo, conteggi e domande a due passaggi;
  - tool calls: 12 task che devono produrre la tool call nativa giusta con gli argomenti giusti, oppure nessuna chiamata quando non serve.
- **Qualsiasi modello, con la tua chiave.** OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Ollama, llama.cpp e qualsiasi altro server compatibile con OpenAI. Le chiavi arrivano dalle variabili d'ambiente e non vengono mai scritte su disco.
- **Il costo prima di spendere.** Ogni esecuzione parte con chiamate, token e un costo stimato; dopo la prima esecuzione la stima usa i conteggi di token misurati da te. `--max-cost` rifiuta di partire sopra un budget e interrompe un'esecuzione che lo supera.
- **Storico pubblico in git.** Ogni tentativo è una riga JSON in `results/`. Fai il commit della cartella e lo storico ha data e ora ed è verificabile.
- **Statistiche solide.** Intervalli al 95% su ogni punteggio giornaliero, un test esatto stratificato per i cali, la correzione di Holm tra le categorie, e un calo viene confermato solo quando si ripete in giorni consecutivi.
- **Più di un punteggio.** La dashboard traccia anche la mediana dei token di output per risposta (un modello che comincia a ragionare meno si vede qui per primo), la versione del modello riportata dall'API, il provider a monte su OpenRouter, i tassi di errore e le modifiche alle impostazioni delle tue richieste.
- **Esecuzioni giornaliere su GitHub Actions.** Un workflow pronto esegue la suite ogni giorno, fa il commit dei risultati, pubblica la dashboard su GitHub Pages e fallisce quando un calo è confermato, così GitHub ti avvisa. Resta disattivato finché non aggiungi le chiavi.
- **Nessuna dipendenza.** Solo la libreria standard di Python. Windows, macOS e Linux sono testati in CI.

![Output nel terminale di nerfwatch report sui dati demo sintetici](docs/demo-report.svg)

## Tieni d'occhio un modello ogni giorno

1. Crea un repository per il tuo storico, per esempio `my-model-watch`, e copiaci dentro [`.github/workflows/nerfwatch.yml`](.github/workflows/nerfwatch.yml). Funziona anche un fork di questo repository.
2. In **Settings > Secrets and variables > Actions**, aggiungi le tue chiavi API come secret (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`) e una variabile `NERFWATCH_MODELS` con i modelli da monitorare, separati da spazi, per esempio `openai:gpt-4.1-mini anthropic:claude-haiku-5-5`. Variabili opzionali: `NERFWATCH_REPEATS` (predefinito 3) e `NERFWATCH_MAX_COST` in USD al giorno (predefinito 5). Un budget richiede un prezzo: per un modello assente dalla tabella prezzi integrata, imposta `NERFWATCH_PRICE_IN` e `NERFWATCH_PRICE_OUT` (USD per 1M di token) oppure imposta `NERFWATCH_MAX_COST` a `none`.
3. In **Settings > Pages**, imposta la sorgente su **GitHub Actions**.
4. Avvialo una volta dalla scheda **Actions**, oppure aspetta l'esecuzione giornaliera alle 06:23 UTC.

Il workflow viene saltato finché `NERFWATCH_MODELS` è vuota. Per provare la configurazione di Pages senza chiavi, eseguilo a mano con **demo** selezionato: pubblica la dashboard demo sintetica.

### Come GitHub Action

nerfwatch è disponibile anche come Action per i tuoi workflow. Installa nerfwatch, esegue la suite, crea la dashboard in `site/` e imposta gli output `status` (`ok` o `drop`), `drops`, `results` e `site`. Le chiavi API entrano come input dai tuoi secrets e non vengono mai scritte nei risultati. Tutti gli input sono elencati in [`action.yml`](action.yml).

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

Conserva `results/` tra un'esecuzione e l'altra (fanne il commit, come sopra) così ogni esecuzione viene confrontata con lo storico. Con `fail-on-drop: "true"` il job fallisce in caso di calo confermato e GitHub ti avvisa.

## Comandi

| Comando | Cosa fa |
|---|---|
| `nerfwatch run -m PROVIDER:MODEL [-m ...] [-n 3]` | Esegue la suite e aggiunge i risultati a `results/` |
| `nerfwatch estimate -m PROVIDER:MODEL` | Chiamate, token e costo di un'esecuzione, senza eseguirla |
| `nerfwatch report [--fail-on-drop]` | Genera `site/` (HTML, `data.json`, grafici SVG e badge) e verifica la presenza di cali |
| `nerfwatch demo` | Esecuzione completa offline su dati sintetici |
| `nerfwatch suite list \| show TASK \| validate \| hash` | Ispeziona e autoverifica la suite |
| `nerfwatch providers` | I provider e le variabili d'ambiente che leggono |

Opzioni utili per `run`: `--only coding,math`, `--skip coding`, `--task "math/*"`, `--concurrency 4`, `--effort high`, `--temperature 0`, `--max-tokens N`, `--label NAME`, `--extra-body '{"top_p": 0.9}'` (specifico del provider; l'API attuale di Anthropic rifiuta `top_p`), `--save-responses failed|all|none`. Per `report`: `--baseline first|rolling`, `--baseline-days 7`, `--window-days 1`, `--alpha 0.01`, `--min-drop 3`, `--confirm-days 2`.

I modelli si indicano come `provider:model`:

| Provider | Esempio | Chiave |
|---|---|---|
| OpenAI | `openai:gpt-4.1-mini` | `OPENAI_API_KEY` |
| Anthropic | `anthropic:claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| Google Gemini | `gemini:gemini-2.5-flash` | `GEMINI_API_KEY` o `GOOGLE_API_KEY` |
| OpenRouter | `openrouter:meta-llama/llama-3.3-70b-instruct` | `OPENROUTER_API_KEY` |
| DeepSeek | `deepseek:deepseek-chat` | `DEEPSEEK_API_KEY` |
| Ollama | `ollama:qwen3:8b` | nessuna (`OLLAMA_BASE_URL` per cambiare l'indirizzo) |
| llama.cpp | `llamacpp:local` | nessuna (avvia `llama-server` con `--jinja` per le tool call) |
| Altri compatibili con OpenAI | `compat:my-model` | `NERFWATCH_BASE_URL`, `NERFWATCH_API_KEY` opzionale |

## Come funziona

1. **Una suite congelata.** La suite `v1` non cambia mai. Un test ne fissa l'hash SHA-256, e qualsiasi modifica a un prompt, a uno strumento o a una regola di valutazione deve uscire come nuova versione, così un punteggio non si sposta mai perché si è spostato il test. Ogni task ha una risposta di riferimento che deve passare e risposte note come sbagliate che devono fallire; `nerfwatch suite validate` le controlla tutte.
2. **Esecuzioni.** Ogni task viene eseguito `--repeats` volte (predefinito 3) con il campionamento predefinito del provider, perché molti modelli attuali rifiutano `temperature`. Passa `--temperature` o `--effort` per fissarli. Errori dell'API e timeout vengono registrati come errori, non come fallimenti.
3. **Valutazione.** Funzioni pure per math, istruzioni, long context e tool call. Le risposte di codice girano in un processo Python separato in modalità isolata, in una cartella temporanea, con un timeout e senza le tue chiavi API nel suo ambiente.
4. **Baseline e finestra.** Per impostazione predefinita i primi 7 giorni di dati sono la baseline e l'ultimo giorno è la finestra (`--baseline rolling` confronta invece con i 7 giorni precedenti la finestra).
5. **Il test.** Si confrontano solo i task presenti in entrambe. All'interno di ciascun task, "non è cambiato nulla" significa che ogni tentativo aveva la stessa probabilità di finire in una delle due finestre, quindi il numero di successi attuali segue una distribuzione ipergeometrica; nerfwatch convolve queste distribuzioni per task nella distribuzione esatta del totale (la forma esatta del test di Cochran-Mantel-Haenszel). Ne risulta un p-value unilaterale per il punteggio complessivo e per ogni categoria, corretto con Holm sulle sei.
6. **Il verdetto.** Un ambito è significativo quando il suo p corretto è sotto 0.01 ed è sceso di almeno 3 punti. Un giorno significativo è un *possibile calo*; una nuova significatività nella finestra successiva non sovrapposta (per impostazione predefinita il giorno di calendario seguente) fa un *calo confermato*; un'interruzione nei dati lo azzera. La variazione riceve un intervallo al 95% da un bootstrap stratificato.

Una riga di risultato dalla demo sintetica, con alcuni campi omessi:

```json
{"v": 1, "run": "20261130T0600Z-demo0", "ts": "2026-11-30T06:00:46Z", "series": "mock model A (steady)", "provider": "mock", "model": "good", "suite": "v1", "task": "coding/merge_intervals", "category": "coding", "repeat": 0, "pass": true, "detail": "3/3 tests", "error": null, "latency_ms": 1905, "in_tokens": 200, "out_tokens": 354, "served_model": "mock-good", "params": {"max_tokens": 8000}, "synthetic": true}
```

## Confronto con le alternative

| | Cos'è | In cosa nerfwatch è diverso |
|---|---|---|
| [livenerf](https://github.com/ninjahawk/livenerf) | Un benchmark giornaliero accurato e pre-registrato di Claude Opus 5.5 (e Fable 5.2) servito tramite Claude Code con abbonamento, con un pannello di domande private calibrato, costruito su Inspect. | nerfwatch è uno strumento che puoi puntare su qualsiasi modello e provider tramite la sua API, con una suite aperta che include coding, tool call e long context, e il tuo storico pubblico. Per la questione di Opus in Claude Code, leggi livenerf. |
| [Inspect](https://inspect.aisi.org.uk/), [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness), [promptfoo](https://github.com/promptfoo/promptfoo) | Framework per costruire ed eseguire valutazioni. | nerfwatch è un monitor di regressione già pronto e fisso, con pianificazione, storico e statistiche sui cali integrati. |
| [is-gpt-nerfed](https://github.com/kiyoakii/is-gpt-nerfed) | Un'app per la barra dei menu di macOS per Codex che verifica se il modello scelto è quello che sta rispondendo, a partire dai registri di Codex stesso e da un'impronta basata su numeri casuali. | nerfwatch misura quanto bene un modello se la cava su una suite di task, su qualsiasi provider e sistema operativo; non identifica quale modello ha risposto. |
| Classifiche pubbliche e arene | Graduatorie dei modelli in un dato momento. | nerfwatch segue un solo endpoint nel tempo, così come lo chiami tu. |

## FAQ

**Un calo dimostra che il provider ha nerfato il modello?** No. Mostra che gli stessi task ora passano meno spesso, con quanta certezza e dove. Le cause possibili includono quantizzazione o cambi di routing, un nuovo snapshot dietro lo stesso nome, valori predefiniti dell'API cambiati (per esempio il reasoning effort), le tue impostazioni, oppure un'interruzione del servizio. La dashboard mostra la versione del modello riportata dall'API e le impostazioni delle tue richieste, quindi alcune cause sono visibili.

**Cosa esce dalla mia macchina?** Solo le richieste al provider che indichi. Nessuna telemetria, nessun'altra chiamata di rete. Le chiavi vengono lette dalle variabili d'ambiente e non vengono mai scritte nei risultati.

**È sicuro eseguire codice scritto da un modello?** I task di coding eseguono sulla tua macchina il codice scritto dal modello: in un processo separato, in una cartella temporanea, con un timeout e senza i tuoi segreti nell'ambiente, ma non è una sandbox. Eseguili in CI o in un container, oppure usa `--skip coding`. Vedi [SECURITY.md](SECURITY.md).

**Quanto costa un'esecuzione?** Esegui `nerfwatch estimate -m ...`. Con le 3 ripetizioni predefinite pianifica 234 chiamate, circa 216k token di input e 47k di output; con la tabella prezzi integrata sono circa $0.16 per `openai:gpt-4.1-mini` e $1.79 per `anthropic:claude-opus-5-5`. Sono stime: i modelli di reasoning usano più token di output e i prezzi cambiano.

**Quanto piccolo può essere un calo rilevabile?** Sui dati demo il punteggio di un giorno ha un intervallo al 95% di circa ±4 punti con 3 ripetizioni. Cali più piccoli richiedono più ripetizioni o una finestra più lunga (`--window-days 3`).

**La suite è pubblica. Un modello può essere addestrato su di essa?** Sì. Una risposta memorizzata non deriva, quindi lo strumento vede comunque il cambiamento nel tempo, ma i punteggi assoluti non sono una classifica.

**Perché un modello in salute può mostrare un possibile calo?** Il test gira ogni giorno, quindi un tasso di falsi positivi dell'1% scatta comunque ogni tanto. Per questo un calo viene confermato solo quando si ripete in giorni consecutivi.

## Contribuire

Segnalazioni di bug, nuovi provider, grader e statistiche migliori sono benvenuti; vedi [CONTRIBUTING.md](CONTRIBUTING.md). Le modifiche alla suite escono come nuova versione della suite. Esegui i test con `python -m unittest discover -s tests -t .`.

## Licenza

[MIT](LICENSE)

## Riconoscimenti

- [livenerf](https://github.com/ninjahawk/livenerf) di ninjahawk ha mostrato quanto le persone vogliano una baseline dal giorno del lancio e una serie giornaliera onesta.
- Evan Miller, [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) (2024), per aver trattato i punteggi delle valutazioni come misurazioni con incertezza.
- L'intervallo di Wilson, il test di Cochran-Mantel-Haenszel e la procedura step-down di Holm sono statistica standard; nerfwatch li implementa in Python puro.
- Due task di coding seguono specifiche pubbliche: [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901) (JSON Pointer) e [Semantic Versioning 2.0.0](https://semver.org/).
