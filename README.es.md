[English](README.md) | [简体中文](README.zh-CN.md) | **Español** | [Deutsch](README.de.md) | [Français](README.fr.md) | [Italiano](README.it.md) | [Português](README.pt-BR.md)

# nerfwatch

**¿Tu modelo ha empeorado?** nerfwatch ejecuta de forma programada un conjunto de pruebas fijo y de corrección automática contra cualquier API de LLM, guarda cada resultado en git como historial público y te avisa cuando una caída es estadísticamente significativa.

[![CI](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml/badge.svg)](https://github.com/vladtarrow/nerfwatch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

![Tasa diaria de aciertos de dos modelos simulados; el modelo B cae el día 21 y queda marcado. Datos de demostración sintéticos.](docs/demo-chart.svg)

*Datos de demostración sintéticos, no una medición de ningún modelo real. `nerfwatch demo` ejecutó el conjunto de pruebas, los evaluadores y las estadísticas reales contra dos modelos simulados durante 30 días simulados y empeoró al modelo B desde el día 21. El modelo A se mantiene estable; el modelo B se marca el día 21 y se confirma desde el día 22.*

## Inicio rápido

Python 3.10 o superior, sin instalar nada. La demo funciona sin conexión.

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

`run` muestra el número de llamadas, los tokens y el coste estimado, y pregunta antes de gastar nada. `report` escribe `site/index.html` y muestra un resumen. Con [uv](https://docs.astral.sh/uv/) puedes omitir la clonación: `uvx --from git+https://github.com/vladtarrow/nerfwatch nerfwatch demo`.

## Características

- **Un conjunto fijo, sin LLM como juez.** 78 tareas deterministas en cinco categorías, cada una evaluada por código:
  - programación: 20 funciones de Python comprobadas con pruebas unitarias ocultas que se ejecutan en un proceso aparte con tiempo límite;
  - matemáticas: 20 problemas con respuestas exactas (enteros, fracciones);
  - seguimiento de instrucciones: 18 tareas que comprueban esquema JSON, longitud, reglas de líneas y palabras, palabras prohibidas y copias exactas;
  - contexto largo: 8 tareas de recuperación en registros generados de 2k a 16k tokens, con distractores, conteos y preguntas de dos saltos;
  - llamadas a herramientas: 12 tareas que deben producir la llamada nativa correcta a la herramienta con los argumentos correctos, o ninguna llamada cuando no hace falta.
- **Cualquier modelo, con tu propia clave.** OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Ollama, llama.cpp y cualquier otro servidor compatible con OpenAI. Las claves se leen de variables de entorno y nunca se escriben en disco.
- **El coste, antes de gastar.** Cada ejecución empieza mostrando llamadas, tokens y un coste estimado; tras la primera ejecución, la estimación usa tus recuentos de tokens medidos. `--max-cost` se niega a empezar si se supera un presupuesto y detiene una ejecución que lo rebase.
- **Historial público en git.** Cada intento es una línea JSON en `results/`. Haz commit de la carpeta y el historial queda con marca de tiempo y auditable.
- **Estadísticas que se sostienen.** Intervalos del 95% en cada puntuación diaria, una prueba estratificada exacta para las caídas, corrección de Holm entre categorías, y una caída solo se confirma cuando se repite en días consecutivos.
- **Más que una puntuación.** El panel también sigue la mediana de tokens de salida por respuesta (un modelo que empieza a pensar menos suele aparecer aquí primero), la versión del modelo que informa la API, el proveedor de origen en OpenRouter, las tasas de error y los cambios en los ajustes de tus peticiones.
- **Ejecuciones diarias en GitHub Actions.** Un flujo de trabajo listo para usar ejecuta el conjunto de pruebas cada día, hace commit de los resultados, publica el panel en GitHub Pages y falla cuando se confirma una caída, de modo que GitHub te avisa. Permanece desactivado hasta que añadas claves.
- **Sin dependencias.** Solo la biblioteca estándar de Python. Windows, macOS y Linux se prueban en CI.

![Salida en terminal de nerfwatch report con los datos de demostración sintéticos](docs/demo-report.svg)

## Vigila un modelo cada día

1. Crea un repositorio para tu historial, por ejemplo `my-model-watch`, y copia en él [`.github/workflows/nerfwatch.yml`](.github/workflows/nerfwatch.yml). Un fork de este repositorio también sirve.
2. En **Settings > Secrets and variables > Actions**, añade tus claves de API como secretos (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`) y una variable `NERFWATCH_MODELS` con los modelos a vigilar, separados por espacios, por ejemplo `openai:gpt-4.1-mini anthropic:claude-haiku-5-5`. Variables opcionales: `NERFWATCH_REPEATS` (3 por defecto) y `NERFWATCH_MAX_COST` en USD por día (5 por defecto). Un presupuesto necesita un precio: para un modelo que no esté en la tabla de precios incorporada, define `NERFWATCH_PRICE_IN` y `NERFWATCH_PRICE_OUT` (USD por 1M de tokens) o pon `NERFWATCH_MAX_COST` en `none`.
3. En **Settings > Pages**, establece como origen **GitHub Actions**.
4. Inícialo una vez desde la pestaña **Actions**, o espera a la ejecución diaria de las 06:23 UTC.

El flujo de trabajo se omite mientras `NERFWATCH_MODELS` esté vacía. Para probar la configuración de Pages sin claves, ejecútalo a mano con **demo** marcado: publica el panel de demostración sintético.

### Como GitHub Action

nerfwatch también es una Action para tus propios workflows. Instala nerfwatch, ejecuta la suite, genera el panel en `site/` y define las salidas `status` (`ok` o `drop`), `drops`, `results` y `site`. Las claves de API entran como inputs desde tus secrets y nunca se escriben en los resultados. Todos los inputs están en [`action.yml`](action.yml).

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

Conserva `results/` entre ejecuciones (haz commit, como arriba) para que cada ejecución se compare con el historial. Con `fail-on-drop: "true"` el job falla ante una caída confirmada y GitHub te avisa.

## Comandos

| Comando | Qué hace |
|---|---|
| `nerfwatch run -m PROVIDER:MODEL [-m ...] [-n 3]` | Ejecuta el conjunto de pruebas y añade los resultados a `results/` |
| `nerfwatch estimate -m PROVIDER:MODEL` | Llamadas, tokens y coste de una ejecución, sin ejecutarla |
| `nerfwatch report [--fail-on-drop]` | Genera `site/` (HTML, `data.json`, gráficos SVG e insignias) y busca caídas |
| `nerfwatch demo` | Ejecución completa sin conexión con datos sintéticos |
| `nerfwatch suite list \| show TASK \| validate \| hash` | Inspecciona y autocomprueba el conjunto de pruebas |
| `nerfwatch providers` | Proveedores y las variables de entorno que leen |

Opciones útiles de `run`: `--only coding,math`, `--skip coding`, `--task "math/*"`, `--concurrency 4`, `--effort high`, `--temperature 0`, `--max-tokens N`, `--label NAME`, `--extra-body '{"top_p": 0.9}'` (específico de cada proveedor; la API actual de Anthropic rechaza `top_p`), `--save-responses failed|all|none`. Para `report`: `--baseline first|rolling`, `--baseline-days 7`, `--window-days 1`, `--alpha 0.01`, `--min-drop 3`, `--confirm-days 2`.

Los modelos se nombran `proveedor:modelo`:

| Proveedor | Ejemplo | Clave |
|---|---|---|
| OpenAI | `openai:gpt-4.1-mini` | `OPENAI_API_KEY` |
| Anthropic | `anthropic:claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| Google Gemini | `gemini:gemini-2.5-flash` | `GEMINI_API_KEY` o `GOOGLE_API_KEY` |
| OpenRouter | `openrouter:meta-llama/llama-3.3-70b-instruct` | `OPENROUTER_API_KEY` |
| DeepSeek | `deepseek:deepseek-chat` | `DEEPSEEK_API_KEY` |
| Ollama | `ollama:qwen3:8b` | ninguna (`OLLAMA_BASE_URL` para cambiar la dirección) |
| llama.cpp | `llamacpp:local` | ninguna (inicia `llama-server` con `--jinja` para las llamadas a herramientas) |
| Otro compatible con OpenAI | `compat:my-model` | `NERFWATCH_BASE_URL`, `NERFWATCH_API_KEY` opcional |

## Cómo funciona

1. **Un conjunto congelado.** El conjunto `v1` nunca cambia. Una prueba fija su hash SHA-256, y cualquier edición de un prompt, una herramienta o una regla de evaluación tiene que publicarse como una versión nueva, de modo que una puntuación nunca cambia porque se haya movido la prueba. Cada tarea lleva una respuesta de referencia que debe pasar y respuestas incorrectas conocidas que deben fallar; `nerfwatch suite validate` comprueba todas ellas.
2. **Ejecuciones.** Cada tarea se ejecuta `--repeats` veces (3 por defecto) con el muestreo por defecto del proveedor, porque muchos modelos actuales rechazan `temperature`. Pasa `--temperature` o `--effort` para fijarlos. Los errores de API y los tiempos de espera agotados se registran como errores, no como fallos.
3. **Evaluación.** Funciones puras para matemáticas, instrucciones, contexto largo y llamadas a herramientas. Las respuestas de código se ejecutan en un proceso de Python aparte en modo aislado, en una carpeta temporal, con tiempo límite y sin tus claves de API en su entorno.
4. **Línea base y ventana.** Por defecto, los primeros 7 días de datos son la línea base y el último día es la ventana (`--baseline rolling` compara en cambio con los 7 días anteriores a la ventana).
5. **La prueba.** Solo se comparan las tareas presentes en ambas. Dentro de cada tarea, "nada cambió" significa que cada intento tenía la misma probabilidad de caer en cualquiera de las dos ventanas, así que el número de aciertos actuales sigue una distribución hipergeométrica; nerfwatch convoluciona estas distribuciones por tarea para obtener la distribución exacta del total (la forma exacta de la prueba de Cochran-Mantel-Haenszel). Esto da un valor p unilateral para la puntuación global y para cada categoría, ajustado con Holm entre las seis.
6. **El veredicto.** Un ámbito es significativo cuando su p ajustado es menor que 0.01 y cayó al menos 3 puntos. Un día significativo es una *posible caída*; una nueva significancia en la siguiente ventana, sin solapamiento (por defecto, el día natural siguiente), forma una *caída confirmada*; un hueco en los datos la reinicia. El cambio recibe un intervalo del 95% mediante un bootstrap estratificado.

Una línea de resultado de la demo sintética, con algunos campos omitidos:

```json
{"v": 1, "run": "20261130T0600Z-demo0", "ts": "2026-11-30T06:00:46Z", "series": "mock model A (steady)", "provider": "mock", "model": "good", "suite": "v1", "task": "coding/merge_intervals", "category": "coding", "repeat": 0, "pass": true, "detail": "3/3 tests", "error": null, "latency_ms": 1905, "in_tokens": 200, "out_tokens": 354, "served_model": "mock-good", "params": {"max_tokens": 8000}, "synthetic": true}
```

## Comparación con las alternativas

| | Qué es | En qué se diferencia nerfwatch |
|---|---|---|
| [livenerf](https://github.com/ninjahawk/livenerf) | Un benchmark diario cuidadoso y preregistrado de Claude Opus 5.5 (y Fable 5.2) servido a través de Claude Code con suscripción, con un panel de preguntas privado y calibrado, construido sobre Inspect. | nerfwatch es una herramienta que apuntas a cualquier modelo y proveedor mediante su API, con un conjunto abierto que incluye programación, llamadas a herramientas y contexto largo, y tu propio historial público. Para la cuestión de Opus en Claude Code, lee livenerf. |
| [Inspect](https://inspect.aisi.org.uk/), [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness), [promptfoo](https://github.com/promptfoo/promptfoo) | Frameworks para construir y ejecutar evaluaciones. | nerfwatch es un monitor de regresiones fijo y listo para usar, con ejecución programada, historial y estadísticas de caídas incluidos. |
| [is-gpt-nerfed](https://github.com/kiyoakii/is-gpt-nerfed) | Una app de la barra de menús de macOS para Codex que comprueba si el modelo que elegiste es el que responde, a partir de los registros del propio Codex y una huella de números aleatorios. | nerfwatch mide qué tan bien le va a un modelo en un conjunto de tareas, con cualquier proveedor y sistema operativo; no identifica qué modelo respondió. |
| Clasificaciones y arenas públicas | Rankings de modelos en un momento dado. | nerfwatch sigue un único endpoint a lo largo del tiempo, tal como lo llamas tú. |

## Preguntas frecuentes

**¿Una caída demuestra que el proveedor degradó el modelo?** No. Muestra que las mismas tareas ahora se superan con menos frecuencia, con cuánta seguridad se puede afirmar y dónde. Entre las causas están cambios de cuantización o de enrutamiento, una nueva versión instantánea (snapshot) bajo el mismo nombre, valores por defecto de la API modificados (por ejemplo, el esfuerzo de razonamiento), tus propios ajustes o una interrupción del servicio. El panel muestra la versión del modelo que informó la API y los ajustes de tus peticiones, de modo que algunas causas son visibles.

**¿Qué sale de mi máquina?** Solo las peticiones al proveedor que indiques. Sin telemetría ni otras llamadas de red. Las claves se leen de variables de entorno y nunca se escriben en los resultados.

**¿Es seguro ejecutar código escrito por un modelo?** Las tareas de programación ejecutan en tu máquina código que escribió el modelo: en un proceso aparte, en una carpeta temporal, con tiempo límite y sin tus secretos en el entorno, pero no es un sandbox. Ejecútalas en CI o en un contenedor, o usa `--skip coding`. Consulta [SECURITY.md](SECURITY.md).

**¿Cuánto cuesta una ejecución?** Ejecuta `nerfwatch estimate -m ...`. Con las 3 repeticiones por defecto planifica 234 llamadas, unos 216k tokens de entrada y 47k de salida; con la tabla de precios incorporada eso son unos $0.16 para `openai:gpt-4.1-mini` y $1.79 para `anthropic:claude-opus-5-5`. Son estimaciones: los modelos de razonamiento usan más tokens de salida y los precios cambian.

**¿Qué tan pequeña puede ser una caída que detecte?** Con los datos de la demo, la puntuación de un día tiene un intervalo del 95% de unos ±4 puntos con 3 repeticiones. Las caídas más pequeñas necesitan más repeticiones o una ventana más larga (`--window-days 3`).

**El conjunto de pruebas es público. ¿Se puede entrenar un modelo con él?** Sí. Una respuesta memorizada no varía, así que la herramienta sigue viendo el cambio a lo largo del tiempo, pero las puntuaciones absolutas no son una clasificación.

**¿Por qué un modelo sano podría mostrar una posible caída?** La prueba se ejecuta todos los días, así que una tasa de falsos positivos del 1% aun así salta de vez en cuando. Por eso una caída solo se confirma cuando se repite en días consecutivos.

## Contribuir

Se agradecen informes de errores, nuevos proveedores, evaluadores y mejores estadísticas; consulta [CONTRIBUTING.md](CONTRIBUTING.md). Los cambios en el conjunto de pruebas se publican como una versión nueva del conjunto. Ejecuta las pruebas con `python -m unittest discover -s tests -t .`.

## Licencia

[MIT](LICENSE)

## Créditos

- [livenerf](https://github.com/ninjahawk/livenerf), de ninjahawk, mostró cuánto quiere la gente una línea base del día del lanzamiento y una serie diaria honesta.
- Evan Miller, [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) (2024), por tratar las puntuaciones de evaluación como mediciones con incertidumbre.
- El intervalo de puntuación de Wilson, la prueba de Cochran-Mantel-Haenszel y el procedimiento escalonado descendente de Holm son estadística estándar; nerfwatch los implementa en Python puro.
- Dos tareas de programación siguen especificaciones públicas: [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901) (JSON Pointer) y [Semantic Versioning 2.0.0](https://semver.org/).
