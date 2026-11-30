[English](README.md) | [简体中文](README.zh-CN.md) | [Español](README.es.md) | **Deutsch** | [Français](README.fr.md) | [Italiano](README.it.md) | [Português](README.pt-BR.md)

# nerfwatch

**Ist dein Modell schlechter geworden?** nerfwatch führt nach Zeitplan eine feste, automatisch bewertete Testsuite gegen jede LLM-API aus, hält jedes Ergebnis als öffentliche Historie in git fest und meldet dir, wenn ein Rückgang statistisch signifikant ist.

[![CI](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

![Tägliche Erfolgsquote zweier Mock-Modelle; Modell B fällt an Tag 21 ab und wird markiert. Synthetische Demodaten.](docs/demo-chart.svg)

*Synthetische Demodaten, keine Messung eines realen Modells. `nerfwatch demo` hat die echte Suite, die echten Bewertungsfunktionen und die echte Statistik für 30 simulierte Tage gegen zwei Mock-Modelle laufen lassen und Modell B ab Tag 21 verschlechtert. Modell A bleibt konstant; Modell B wird an Tag 21 markiert und ab Tag 22 bestätigt.*

## Schnellstart

Python 3.10 oder neuer, es muss nichts installiert werden. Die Demo läuft offline.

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

`run` gibt die Anzahl der Aufrufe, die Tokens und die geschätzten Kosten aus und fragt nach, bevor es etwas ausgibt. `report` schreibt `site/index.html` und gibt eine Zusammenfassung aus. Mit [uv](https://docs.astral.sh/uv/) kannst du das Klonen überspringen: `uvx --from git+https://github.com/vladtarrow/nerfwatch nerfwatch demo`.

## Funktionen

- **Eine feste Suite, kein LLM als Richter.** 78 deterministische Aufgaben in fünf Kategorien, jede per Code bewertet:
  - Coding: 20 Python-Funktionen, geprüft durch versteckte Unit-Tests, die in einem separaten Prozess mit Timeout laufen;
  - Mathe: 20 Aufgaben mit exakten Antworten (ganze Zahlen, Brüche);
  - Anweisungen befolgen: 18 Aufgaben, geprüft auf JSON-Schema, Längen-, Zeilen- und Wortregeln, verbotene Wörter, exakte Kopien;
  - langer Kontext: 8 Retrieval-Aufgaben in generierten Logs von 2k bis 16k Tokens, mit Ablenkern, Zählaufgaben und Zwei-Schritt-Fragen;
  - Tool-Aufrufe: 12 Aufgaben, die den richtigen nativen Tool-Aufruf mit den richtigen Argumenten erzeugen müssen, oder keinen Aufruf, wenn keiner nötig ist.
- **Jedes Modell, dein eigener Schlüssel.** OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Ollama, llama.cpp und jeder andere OpenAI-kompatible Server. Schlüssel kommen aus Umgebungsvariablen und werden nie auf die Festplatte geschrieben.
- **Kosten vor der Ausgabe.** Jeder Lauf beginnt mit Aufrufen, Tokens und geschätzten Kosten; nach dem ersten Lauf nutzt die Schätzung deine gemessenen Token-Zahlen. `--max-cost` verweigert den Start über einem Budget und stoppt einen Lauf, der es überschreitet.
- **Öffentliche Historie in git.** Jeder Versuch ist eine JSON-Zeile in `results/`. Committe den Ordner, und die Historie ist mit Zeitstempel versehen und überprüfbar.
- **Belastbare Statistik.** 95-%-Intervalle für jeden Tageswert, ein exakter stratifizierter Test für Rückgänge, Holm-Korrektur über die Kategorien und ein Rückgang gilt erst als bestätigt, wenn er sich an aufeinanderfolgenden Tagen wiederholt.
- **Mehr als ein Wert.** Das Dashboard erfasst außerdem die mediane Zahl der Ausgabe-Tokens pro Antwort (ein Modell, das anfängt, weniger zu denken, fällt hier zuerst auf), die von der API gemeldete Modellversion, den Upstream-Anbieter bei OpenRouter, Fehlerraten und Änderungen an deinen Anfrage-Einstellungen.
- **Tägliche Läufe auf GitHub Actions.** Ein fertiger Workflow führt die Suite jeden Tag aus, committet die Ergebnisse, veröffentlicht das Dashboard auf GitHub Pages und schlägt fehl, wenn ein Rückgang bestätigt ist, sodass GitHub dich benachrichtigt. Er bleibt aus, bis du Schlüssel hinzufügst.
- **Keine Abhängigkeiten.** Nur Python-Standardbibliothek. Windows, macOS und Linux werden in der CI getestet.

![Terminal-Ausgabe von nerfwatch report mit den synthetischen Demodaten](docs/demo-report.svg)

## Ein Modell jeden Tag beobachten

1. Lege ein Repository für deine Historie an, zum Beispiel `my-model-watch`, und kopiere [`.github/workflows/nerfwatch.yml`](.github/workflows/nerfwatch.yml) hinein. Ein Fork dieses Repositorys funktioniert auch.
2. Füge unter **Settings > Secrets and variables > Actions** deine API-Schlüssel als Secrets hinzu (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`) sowie eine Variable `NERFWATCH_MODELS` mit den zu beobachtenden Modellen, durch Leerzeichen getrennt, zum Beispiel `openai:gpt-4.1-mini anthropic:claude-haiku-5-5`. Optionale Variablen: `NERFWATCH_REPEATS` (Standard 3) und `NERFWATCH_MAX_COST` in USD pro Tag (Standard 5). Ein Budget braucht einen Preis: Setze für ein Modell, das in der eingebauten Preistabelle fehlt, `NERFWATCH_PRICE_IN` und `NERFWATCH_PRICE_OUT` (USD pro 1M Tokens) oder setze `NERFWATCH_MAX_COST` auf `none`.
3. Setze unter **Settings > Pages** die Quelle auf **GitHub Actions**.
4. Starte ihn einmal über den Tab **Actions** oder warte auf den täglichen Lauf um 06:23 UTC.

Der Workflow wird übersprungen, solange `NERFWATCH_MODELS` leer ist. Um die Pages-Einrichtung ohne Schlüssel auszuprobieren, starte ihn von Hand mit angehaktem **demo**: Er veröffentlicht das synthetische Demo-Dashboard.

### Als GitHub Action

nerfwatch gibt es auch als Action für eigene Workflows. Sie installiert nerfwatch, führt die Suite aus, baut das Dashboard in `site/` und setzt die Ausgaben `status` (`ok` oder `drop`), `drops`, `results` und `site`. API-Schlüssel kommen über Inputs aus deinen Secrets und werden nie in die Ergebnisse geschrieben. Alle Inputs stehen in [`action.yml`](action.yml).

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

Bewahre `results/` zwischen den Läufen auf (committe es wie oben), damit jeder Lauf mit der Historie verglichen wird. Mit `fail-on-drop: "true"` schlägt der Job bei einem bestätigten Abfall fehl und GitHub benachrichtigt dich.

## Befehle

| Befehl | Was er tut |
|---|---|
| `nerfwatch run -m PROVIDER:MODEL [-m ...] [-n 3]` | Führt die Suite aus und hängt die Ergebnisse an `results/` an |
| `nerfwatch estimate -m PROVIDER:MODEL` | Aufrufe, Tokens und Kosten eines Laufs, ohne ihn auszuführen |
| `nerfwatch report [--fail-on-drop]` | Erzeugt `site/` (HTML, `data.json`, SVG-Diagramme und Badges) und testet auf Rückgänge |
| `nerfwatch demo` | Offline-Durchlauf von Anfang bis Ende mit synthetischen Daten |
| `nerfwatch suite list \| show TASK \| validate \| hash` | Die Suite untersuchen und selbst prüfen |
| `nerfwatch providers` | Anbieter und die Umgebungsvariablen, die sie lesen |

Nützliche Optionen für `run`: `--only coding,math`, `--skip coding`, `--task "math/*"`, `--concurrency 4`, `--effort high`, `--temperature 0`, `--max-tokens N`, `--label NAME`, `--extra-body '{"top_p": 0.9}'` (anbieterspezifisch; die aktuelle API von Anthropic lehnt `top_p` ab), `--save-responses failed|all|none`. Für `report`: `--baseline first|rolling`, `--baseline-days 7`, `--window-days 1`, `--alpha 0.01`, `--min-drop 3`, `--confirm-days 2`.

Modelle werden als `provider:model` benannt:

| Anbieter | Beispiel | Schlüssel |
|---|---|---|
| OpenAI | `openai:gpt-4.1-mini` | `OPENAI_API_KEY` |
| Anthropic | `anthropic:claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| Google Gemini | `gemini:gemini-2.5-flash` | `GEMINI_API_KEY` oder `GOOGLE_API_KEY` |
| OpenRouter | `openrouter:meta-llama/llama-3.3-70b-instruct` | `OPENROUTER_API_KEY` |
| DeepSeek | `deepseek:deepseek-chat` | `DEEPSEEK_API_KEY` |
| Ollama | `ollama:qwen3:8b` | keiner (`OLLAMA_BASE_URL`, um die Adresse zu ändern) |
| llama.cpp | `llamacpp:local` | keiner (`llama-server` für Tool-Aufrufe mit `--jinja` starten) |
| Andere OpenAI-kompatible | `compat:my-model` | `NERFWATCH_BASE_URL`, optional `NERFWATCH_API_KEY` |

## So funktioniert es

1. **Eine eingefrorene Suite.** Die Suite `v1` ändert sich nie. Ein Test fixiert ihren SHA-256-Hash, und jede Änderung an einem Prompt, einem Tool oder einer Bewertungsregel muss als neue Version erscheinen, damit sich ein Wert nie deshalb verschiebt, weil sich der Test verschoben hat. Jede Aufgabe hat eine Referenzantwort, die bestehen muss, und bekannte falsche Antworten, die durchfallen müssen; `nerfwatch suite validate` prüft alle.
2. **Läufe.** Jede Aufgabe läuft `--repeats`-mal (Standard 3) mit dem Standard-Sampling des Anbieters, weil viele aktuelle Modelle `temperature` ablehnen. Mit `--temperature` oder `--effort` legst du sie fest. API-Fehler und Timeouts werden als Fehler erfasst, nicht als Fehlschläge.
3. **Bewertung.** Reine Funktionen für Mathe, Anweisungen, langen Kontext und Tool-Aufrufe. Code-Antworten laufen in einem separaten Python-Prozess im isolierten Modus, in einem temporären Ordner, mit Timeout und ohne deine API-Schlüssel in seiner Umgebung.
4. **Baseline und Fenster.** Standardmäßig sind die ersten 7 Tage an Daten die Baseline und der letzte Tag das Fenster (`--baseline rolling` vergleicht stattdessen mit den 7 Tagen vor dem Fenster).
5. **Der Test.** Verglichen werden nur Aufgaben, die in beiden vorkommen. Innerhalb jeder Aufgabe bedeutet „nichts hat sich geändert“, dass jeder Versuch gleich wahrscheinlich in einem der beiden Fenster gelandet ist, sodass die Zahl der aktuellen Erfolge einer hypergeometrischen Verteilung folgt; nerfwatch faltet diese Verteilungen pro Aufgabe zur exakten Verteilung der Summe (die exakte Form des Cochran-Mantel-Haenszel-Tests). Daraus ergibt sich ein einseitiger p-Wert für den Gesamtwert und für jede Kategorie, Holm-korrigiert über die sechs.
6. **Das Urteil.** Ein Bereich ist signifikant, wenn sein korrigiertes p unter 0.01 liegt und er um mindestens 3 Punkte gefallen ist. Ein signifikanter Tag ist ein *möglicher Rückgang*; erneute Signifikanz im nächsten, nicht überlappenden Fenster (standardmäßig der nächste Kalendertag) ergibt einen *bestätigten Rückgang*; eine Lücke in den Daten setzt das zurück. Die Veränderung erhält ein 95-%-Intervall aus einem stratifizierten Bootstrap.

Eine Ergebniszeile aus der synthetischen Demo, mit einigen ausgelassenen Feldern:

```json
{"v": 1, "run": "20261130T0600Z-demo0", "ts": "2026-11-30T06:00:46Z", "series": "mock model A (steady)", "provider": "mock", "model": "good", "suite": "v1", "task": "coding/merge_intervals", "category": "coding", "repeat": 0, "pass": true, "detail": "3/3 tests", "error": null, "latency_ms": 1905, "in_tokens": 200, "out_tokens": 354, "served_model": "mock-good", "params": {"max_tokens": 8000}, "synthetic": true}
```

## Vergleich mit Alternativen

| | Was es ist | Wie sich nerfwatch unterscheidet |
|---|---|---|
| [livenerf](https://github.com/ninjahawk/livenerf) | Ein sorgfältiger, vorab registrierter täglicher Benchmark von Claude Opus 5.5 (und Fable 5.2), wie er über Claude Code mit einem Abonnement ausgeliefert wird, mit einem kalibrierten privaten Fragenpanel, aufgebaut auf Inspect. | nerfwatch ist ein Werkzeug, das du über die API auf jedes Modell und jeden Anbieter richtest, mit einer offenen Suite, die Coding, Tool-Aufrufe und langen Kontext umfasst, und mit deiner eigenen öffentlichen Historie. Für die Frage nach Opus in Claude Code lies livenerf. |
| [Inspect](https://inspect.aisi.org.uk/), [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness), [promptfoo](https://github.com/promptfoo/promptfoo) | Frameworks zum Erstellen und Ausführen von Evaluierungen. | nerfwatch ist ein fertiger, fester Regressionsmonitor mit eingebauter Zeitplanung, Historie und Rückgangsstatistik. |
| [is-gpt-nerfed](https://github.com/kiyoakii/is-gpt-nerfed) | Eine macOS-Menüleisten-App für Codex, die anhand der eigenen Aufzeichnungen von Codex und eines Zufallszahlen-Fingerabdrucks prüft, ob das gewählte Modell auch das antwortende ist. | nerfwatch misst, wie gut ein Modell bei einer Aufgabensuite abschneidet, bei jedem Anbieter und auf jedem Betriebssystem; es erkennt nicht, welches Modell geantwortet hat. |
| Öffentliche Leaderboards und Arenen | Ranglisten von Modellen zu einem bestimmten Zeitpunkt. | nerfwatch verfolgt einen einzelnen Endpunkt über die Zeit, so wie du ihn aufrufst. |

## FAQ

**Beweist ein Rückgang, dass der Anbieter das Modell genervt hat (nerfed)?** Nein. Er zeigt, dass dieselben Aufgaben jetzt seltener bestanden werden, wie sicher das ist und wo. Mögliche Ursachen sind Quantisierung oder Routing-Änderungen, ein neuer Snapshot hinter demselben Namen, geänderte API-Standardwerte (zum Beispiel der Reasoning-Aufwand), deine eigenen Einstellungen oder ein Ausfall. Das Dashboard zeigt die von der API gemeldete Modellversion und deine Anfrage-Einstellungen, sodass manche Ursachen sichtbar sind.

**Was verlässt meinen Rechner?** Nur die Anfragen an den Anbieter, den du angibst. Keine Telemetrie, keine anderen Netzwerkaufrufe. Schlüssel werden aus Umgebungsvariablen gelesen und nie in die Ergebnisse geschrieben.

**Ist es sicher, von einem Modell geschriebenen Code auszuführen?** Die Coding-Aufgaben führen Code aus, den das Modell geschrieben hat, auf deinem Rechner: in einem separaten Prozess, in einem temporären Ordner, mit Timeout und ohne deine Geheimnisse in der Umgebung, aber es ist keine Sandbox. Führe sie in der CI oder in einem Container aus oder nutze `--skip coding`. Siehe [SECURITY.md](SECURITY.md).

**Was kostet ein Lauf?** Führe `nerfwatch estimate -m ...` aus. Mit den standardmäßigen 3 Wiederholungen plant es 234 Aufrufe, etwa 216k Eingabe- und 47k Ausgabe-Tokens; mit der eingebauten Preistabelle sind das etwa $0.16 für `openai:gpt-4.1-mini` und $1.79 für `anthropic:claude-opus-5-5`. Das sind Schätzungen: Reasoning-Modelle verbrauchen mehr Ausgabe-Tokens, und Preise ändern sich.

**Wie kleine Rückgänge kann es erkennen?** Bei den Demodaten hat der Tageswert mit 3 Wiederholungen ein 95-%-Intervall von etwa ±4 Punkten. Kleinere Rückgänge brauchen mehr Wiederholungen oder ein längeres Fenster (`--window-days 3`).

**Die Suite ist öffentlich. Kann ein Modell darauf trainiert werden?** Ja. Eine auswendig gelernte Antwort driftet nicht, das Werkzeug sieht also weiterhin Veränderungen über die Zeit, aber die absoluten Werte sind kein Leaderboard.

**Warum könnte ein gesundes Modell einen möglichen Rückgang zeigen?** Der Test läuft jeden Tag, daher schlägt auch eine Falsch-Positiv-Rate von 1 % hin und wieder an. Deshalb gilt ein Rückgang erst als bestätigt, wenn er sich an aufeinanderfolgenden Tagen wiederholt.

## Mitwirken

Fehlerberichte, neue Anbieter, Bewertungsfunktionen und bessere Statistik sind willkommen; siehe [CONTRIBUTING.md](CONTRIBUTING.md). Änderungen an der Suite erscheinen als neue Suite-Version. Führe die Tests mit `python -m unittest discover -s tests -t .` aus.

## Lizenz

[MIT](LICENSE)

## Danksagung

- [livenerf](https://github.com/ninjahawk/livenerf) von ninjahawk hat gezeigt, wie sehr sich Menschen eine Baseline am Veröffentlichungstag und eine ehrliche tägliche Zeitreihe wünschen.
- Evan Miller, [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) (2024), dafür, Evaluierungswerte als Messungen mit Unsicherheit zu behandeln.
- Das Wilson-Score-Intervall, der Cochran-Mantel-Haenszel-Test und Holms Step-down-Verfahren sind Standardstatistik; nerfwatch implementiert sie in reinem Python.
- Zwei Coding-Aufgaben folgen öffentlichen Spezifikationen: [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901) (JSON Pointer) und [Semantic Versioning 2.0.0](https://semver.org/).
