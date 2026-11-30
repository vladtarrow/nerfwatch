[English](README.md) | [简体中文](README.zh-CN.md) | [Español](README.es.md) | [Deutsch](README.de.md) | **Français** | [Italiano](README.it.md) | [Português](README.pt-BR.md)

# nerfwatch

**Votre modèle a-t-il perdu en qualité ?** nerfwatch exécute à intervalle régulier une suite de tests fixe, notée automatiquement, sur n'importe quelle API de LLM, conserve chaque résultat dans git comme historique public, et vous prévient quand une baisse est statistiquement significative.

[![CI](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

![Taux de réussite quotidien de deux modèles factices ; le modèle B chute au jour 21 et est signalé. Données de démonstration synthétiques.](docs/demo-chart.svg)

*Données de démonstration synthétiques, et non une mesure d'un modèle réel. `nerfwatch demo` a exécuté la vraie suite, les vrais correcteurs et les vraies statistiques sur deux modèles factices pendant 30 jours simulés, et a dégradé le modèle B à partir du jour 21. Le modèle A reste stable ; le modèle B est signalé au jour 21 et confirmé à partir du jour 22.*

## Démarrage rapide

Python 3.10 ou plus récent, rien à installer. La démo fonctionne hors ligne.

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

`run` affiche le nombre d'appels, de tokens et le coût estimé, et demande confirmation avant de dépenser quoi que ce soit. `report` écrit `site/index.html` et affiche un résumé. Avec [uv](https://docs.astral.sh/uv/), vous pouvez vous passer du clonage : `uvx --from git+https://github.com/vladtarrow/nerfwatch nerfwatch demo`.

## Fonctionnalités

- **Une suite fixe, sans LLM comme juge.** 78 tâches déterministes réparties en cinq catégories, chacune notée par du code :
  - code : 20 fonctions Python vérifiées par des tests unitaires cachés, exécutés dans un processus séparé avec un délai maximal ;
  - mathématiques : 20 problèmes à réponse exacte (entiers, fractions) ;
  - suivi d'instructions : 18 tâches vérifiées sur le schéma JSON, la longueur, les règles de lignes et de mots, les mots interdits, les copies exactes ;
  - contexte long : 8 tâches de recherche dans des journaux générés de 2k à 16k tokens, avec des éléments distracteurs, du comptage et des questions à deux sauts ;
  - appels d'outils : 12 tâches qui doivent produire le bon appel d'outil natif avec les bons arguments, ou aucun appel lorsqu'il n'en faut pas.
- **N'importe quel modèle, avec votre propre clé.** OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Ollama, llama.cpp et tout autre serveur compatible OpenAI. Les clés viennent des variables d'environnement et ne sont jamais écrites sur le disque.
- **Le coût avant la dépense.** Chaque exécution commence par afficher les appels, les tokens et un coût estimé ; après la première exécution, l'estimation utilise vos nombres de tokens mesurés. `--max-cost` refuse de démarrer au-dessus d'un budget et arrête une exécution qui le dépasse.
- **Historique public dans git.** Chaque tentative tient sur une ligne JSON dans `results/`. Validez le dossier avec un commit et l'historique est horodaté et vérifiable.
- **Des statistiques solides.** Des intervalles à 95 % sur chaque score quotidien, un test exact stratifié pour les baisses, une correction de Holm entre les catégories, et une baisse n'est confirmée que si elle se répète sur des jours consécutifs.
- **Plus qu'un score.** Le tableau de bord suit aussi la médiane de tokens de sortie par réponse (un modèle qui se met à moins réfléchir apparaît ici en premier), la version du modèle indiquée par l'API, le fournisseur en amont sur OpenRouter, les taux d'erreur et les changements dans vos paramètres de requête.
- **Exécutions quotidiennes sur GitHub Actions.** Un workflow prêt à l'emploi exécute la suite chaque jour, valide les résultats par un commit, publie le tableau de bord sur GitHub Pages et échoue lorsqu'une baisse est confirmée, de sorte que GitHub vous prévient. Il reste désactivé tant que vous n'avez pas ajouté de clés.
- **Aucune dépendance.** Python de la bibliothèque standard uniquement. Windows, macOS et Linux sont testés en CI.

![Sortie terminal de nerfwatch report sur les données de démonstration synthétiques](docs/demo-report.svg)

## Surveiller un modèle chaque jour

1. Créez un dépôt pour votre historique, par exemple `my-model-watch`, et copiez-y [`.github/workflows/nerfwatch.yml`](.github/workflows/nerfwatch.yml). Un fork de ce dépôt convient aussi.
2. Dans **Settings > Secrets and variables > Actions**, ajoutez vos clés d'API comme secrets (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`) et une variable `NERFWATCH_MODELS` contenant les modèles à surveiller, séparés par des espaces, par exemple `openai:gpt-4.1-mini anthropic:claude-haiku-5-5`. Variables facultatives : `NERFWATCH_REPEATS` (3 par défaut) et `NERFWATCH_MAX_COST` en USD par jour (5 par défaut). Un budget a besoin d'un prix : pour un modèle absent de la table de prix intégrée, définissez `NERFWATCH_PRICE_IN` et `NERFWATCH_PRICE_OUT` (USD par million de tokens) ou mettez `NERFWATCH_MAX_COST` à `none`.
3. Dans **Settings > Pages**, définissez la source sur **GitHub Actions**.
4. Lancez-le une fois depuis l'onglet **Actions**, ou attendez l'exécution quotidienne à 06:23 UTC.

Le workflow est ignoré tant que `NERFWATCH_MODELS` est vide. Pour essayer la configuration de Pages sans clés, lancez-le à la main avec **demo** coché : il publie le tableau de bord de démonstration synthétique.

### En tant que GitHub Action

nerfwatch existe aussi sous forme d'Action pour vos propres workflows. Elle installe nerfwatch, lance la suite, génère le tableau de bord dans `site/` et définit les sorties `status` (`ok` ou `drop`), `drops`, `results` et `site`. Les clés d'API passent par des inputs depuis vos secrets et ne sont jamais écrites dans les résultats. Tous les inputs sont décrits dans [`action.yml`](action.yml).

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

Conservez `results/` d'une exécution à l'autre (commitez-le, comme ci-dessus) pour que chaque exécution soit comparée à l'historique. Avec `fail-on-drop: "true"`, le job échoue en cas de baisse confirmée et GitHub vous prévient.

## Commandes

| Commande | Ce qu'elle fait |
|---|---|
| `nerfwatch run -m PROVIDER:MODEL [-m ...] [-n 3]` | Exécute la suite et ajoute les résultats à `results/` |
| `nerfwatch estimate -m PROVIDER:MODEL` | Appels, tokens et coût d'une exécution, sans la lancer |
| `nerfwatch report [--fail-on-drop]` | Construit `site/` (HTML, `data.json`, graphiques SVG et badges) et teste les baisses |
| `nerfwatch demo` | Exécution complète hors ligne sur des données synthétiques |
| `nerfwatch suite list \| show TASK \| validate \| hash` | Inspecte et vérifie la suite |
| `nerfwatch providers` | Les fournisseurs et les variables d'environnement qu'ils lisent |

Options utiles pour `run` : `--only coding,math`, `--skip coding`, `--task "math/*"`, `--concurrency 4`, `--effort high`, `--temperature 0`, `--max-tokens N`, `--label NAME`, `--extra-body '{"top_p": 0.9}'` (propre au fournisseur ; l'API actuelle d'Anthropic rejette `top_p`), `--save-responses failed|all|none`. Pour `report` : `--baseline first|rolling`, `--baseline-days 7`, `--window-days 1`, `--alpha 0.01`, `--min-drop 3`, `--confirm-days 2`.

Les modèles se nomment `provider:model` :

| Fournisseur | Exemple | Clé |
|---|---|---|
| OpenAI | `openai:gpt-4.1-mini` | `OPENAI_API_KEY` |
| Anthropic | `anthropic:claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| Google Gemini | `gemini:gemini-2.5-flash` | `GEMINI_API_KEY` ou `GOOGLE_API_KEY` |
| OpenRouter | `openrouter:meta-llama/llama-3.3-70b-instruct` | `OPENROUTER_API_KEY` |
| DeepSeek | `deepseek:deepseek-chat` | `DEEPSEEK_API_KEY` |
| Ollama | `ollama:qwen3:8b` | aucune (`OLLAMA_BASE_URL` pour changer l'adresse) |
| llama.cpp | `llamacpp:local` | aucune (démarrez `llama-server` avec `--jinja` pour les appels d'outils) |
| Autre serveur compatible OpenAI | `compat:my-model` | `NERFWATCH_BASE_URL`, `NERFWATCH_API_KEY` facultative |

## Fonctionnement

1. **Une suite figée.** La suite `v1` ne change jamais. Un test en épingle le hash SHA-256, et toute modification d'un prompt, d'un outil ou d'une règle de notation doit être publiée comme une nouvelle version, de sorte qu'un score ne bouge jamais parce que le test a bougé. Chaque tâche comporte une réponse de référence qui doit réussir et des réponses connues comme fausses qui doivent échouer ; `nerfwatch suite validate` les vérifie toutes.
2. **Exécutions.** Chaque tâche est exécutée `--repeats` fois (3 par défaut) avec l'échantillonnage par défaut du fournisseur, car de nombreux modèles actuels rejettent `temperature`. Passez `--temperature` ou `--effort` pour les fixer. Les erreurs d'API et les délais dépassés sont enregistrés comme des erreurs, pas comme des échecs.
3. **Notation.** Des fonctions pures pour les mathématiques, les instructions, le contexte long et les appels d'outils. Les réponses de code s'exécutent dans un processus Python séparé en mode isolé, dans un dossier temporaire, avec un délai maximal et sans vos clés d'API dans son environnement.
4. **Référence et fenêtre.** Par défaut, les 7 premiers jours de données servent de référence et le dernier jour est la fenêtre (`--baseline rolling` compare plutôt avec les 7 jours précédant la fenêtre).
5. **Le test.** Seules les tâches présentes dans les deux sont comparées. Pour chaque tâche, « rien n'a changé » signifie que chaque tentative avait la même probabilité de tomber dans l'une ou l'autre fenêtre, de sorte que le nombre de réussites actuelles suit une loi hypergéométrique ; nerfwatch convolue ces distributions par tâche pour obtenir la distribution exacte du total (la forme exacte du test de Cochran-Mantel-Haenszel). On obtient ainsi une p-valeur unilatérale pour le score global et pour chaque catégorie, ajustée par la méthode de Holm sur les six.
6. **Le verdict.** Un périmètre est significatif lorsque son p ajusté est inférieur à 0.01 et qu'il a baissé d'au moins 3 points. Un jour significatif est une *baisse possible* ; une nouvelle significativité dans la fenêtre suivante, sans chevauchement (le jour calendaire suivant par défaut), donne une *baisse confirmée* ; une lacune dans les données la réinitialise. La variation reçoit un intervalle à 95 % obtenu par bootstrap stratifié.

Une ligne de résultat de la démo synthétique, avec certains champs omis :

```json
{"v": 1, "run": "20261130T0600Z-demo0", "ts": "2026-11-30T06:00:46Z", "series": "mock model A (steady)", "provider": "mock", "model": "good", "suite": "v1", "task": "coding/merge_intervals", "category": "coding", "repeat": 0, "pass": true, "detail": "3/3 tests", "error": null, "latency_ms": 1905, "in_tokens": 200, "out_tokens": 354, "served_model": "mock-good", "params": {"max_tokens": 8000}, "synthetic": true}
```

## Comparaison avec les alternatives

| | Ce que c'est | En quoi nerfwatch diffère |
|---|---|---|
| [livenerf](https://github.com/ninjahawk/livenerf) | Un benchmark quotidien rigoureux et préenregistré de Claude Opus 5.5 (et Fable 5.2) tel que servi par Claude Code avec un abonnement, avec un panel de questions privé calibré, construit sur Inspect. | nerfwatch est un outil que vous dirigez vers n'importe quel modèle et fournisseur via son API, avec une suite ouverte qui inclut le code, les appels d'outils et le contexte long, et votre propre historique public. Pour la question d'Opus dans Claude Code, lisez livenerf. |
| [Inspect](https://inspect.aisi.org.uk/), [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness), [promptfoo](https://github.com/promptfoo/promptfoo) | Des frameworks pour construire et exécuter des évaluations. | nerfwatch est un moniteur de régression unique, prêt à l'emploi et figé, avec planification, historique et statistiques de baisse intégrés. |
| [is-gpt-nerfed](https://github.com/kiyoakii/is-gpt-nerfed) | Une application de barre de menus macOS pour Codex qui vérifie si le modèle que vous avez choisi est bien celui qui répond, à partir des propres enregistrements de Codex et d'une empreinte de nombres aléatoires. | nerfwatch mesure la performance d'un modèle sur une suite de tâches, avec n'importe quel fournisseur et n'importe quel système ; il n'identifie pas quel modèle a répondu. |
| Classements publics et arènes | Des classements de modèles à un instant donné. | nerfwatch suit un seul point d'accès dans le temps, tel que vous l'appelez. |

## FAQ

**Une baisse prouve-t-elle que le fournisseur a dégradé le modèle ?** Non. Elle montre que les mêmes tâches réussissent désormais moins souvent, avec quel degré de certitude, et où. Les causes possibles incluent la quantification ou des changements de routage, un nouveau snapshot derrière le même nom, des valeurs par défaut d'API modifiées (par exemple l'effort de raisonnement), vos propres paramètres, ou une panne. Le tableau de bord affiche la version du modèle indiquée par l'API et vos paramètres de requête, de sorte que certaines causes sont visibles.

**Qu'est-ce qui quitte ma machine ?** Uniquement les requêtes vers le fournisseur que vous nommez. Aucune télémétrie, aucun autre appel réseau. Les clés sont lues depuis les variables d'environnement et ne sont jamais écrites dans les résultats.

**Est-il sûr d'exécuter du code écrit par un modèle ?** Les tâches de code exécutent sur votre machine du code écrit par le modèle : dans un processus séparé, dans un dossier temporaire, avec un délai maximal et sans vos secrets dans l'environnement, mais ce n'est pas un bac à sable. Exécutez-les en CI ou dans un conteneur, ou utilisez `--skip coding`. Voir [SECURITY.md](SECURITY.md).

**Combien coûte une exécution ?** Lancez `nerfwatch estimate -m ...`. Avec les 3 répétitions par défaut, il prévoit 234 appels, environ 216k tokens d'entrée et 47k tokens de sortie ; avec la table de prix intégrée, cela donne environ $0.16 pour `openai:gpt-4.1-mini` et $1.79 pour `anthropic:claude-opus-5-5`. Ce sont des estimations : les modèles de raisonnement utilisent davantage de tokens de sortie, et les prix changent.

**Quelle est la plus petite baisse détectable ?** Sur les données de démonstration, le score d'une journée a un intervalle à 95 % d'environ ±4 points avec 3 répétitions. Pour des baisses plus petites, il faut davantage de répétitions ou une fenêtre plus longue (`--window-days 3`).

**La suite est publique. Un modèle peut-il être entraîné dessus ?** Oui. Une réponse mémorisée ne dérive pas, donc l'outil voit toujours les changements dans le temps, mais les scores absolus ne constituent pas un classement.

**Pourquoi un modèle sain peut-il afficher une baisse possible ?** Le test s'exécute chaque jour, donc même un taux de faux positifs de 1 % se déclenche de temps en temps. C'est pourquoi une baisse n'est confirmée que lorsqu'elle se répète sur des jours consécutifs.

## Contribuer

Les rapports de bogues, les nouveaux fournisseurs, les correcteurs et de meilleures statistiques sont les bienvenus ; voir [CONTRIBUTING.md](CONTRIBUTING.md). Les modifications de la suite sont publiées comme une nouvelle version de la suite. Lancez les tests avec `python -m unittest discover -s tests -t .`.

## Licence

[MIT](LICENSE)

## Crédits

- [livenerf](https://github.com/ninjahawk/livenerf) par ninjahawk a montré à quel point les gens veulent une référence dès le jour du lancement et une série quotidienne honnête.
- Evan Miller, [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) (2024), pour avoir traité les scores d'évaluation comme des mesures assorties d'une incertitude.
- L'intervalle de score de Wilson, le test de Cochran-Mantel-Haenszel et la procédure descendante de Holm sont des statistiques classiques ; nerfwatch les implémente en Python pur.
- Deux tâches de code suivent des spécifications publiques : [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901) (JSON Pointer) et [Semantic Versioning 2.0.0](https://semver.org/).
