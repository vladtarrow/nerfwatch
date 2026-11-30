"""Long-context retrieval: facts hidden in generated logs of 2k to 16k tokens.

The logs are generated with a fixed seed, so every run sends the same text.
The filler never mentions the words the needles use.
"""

from __future__ import annotations

from ...types import Reply, Task
from ...util import SplitMix64, stable_seed
from .common import ANSWER_SUFFIX, SYSTEM

CITIES = ["Tallinn", "Porto", "Gdansk", "Lyon", "Aarhus", "Bilbao", "Turku", "Graz", "Brno", "Ghent",
          "Malmo", "Split", "Cork", "Leipzig", "Utrecht", "Bergen", "Kaunas", "Trieste", "Seville", "Basel",
          "Plovdiv", "Tartu", "Nantes", "Bremen", "Varna", "Riga", "Bologna", "Antwerp", "Krakow", "Zagreb"]
ITEMS = ["crates of copper fittings", "pallets of ceramic tiles", "boxes of glass jars", "drums of olive oil",
         "rolls of linen", "cases of bicycle chains", "bags of rye flour", "spools of steel wire",
         "cartons of notebooks", "barrels of apple cider", "crates of brass hinges", "bundles of birch planks",
         "boxes of wool socks", "cases of lamp shades", "sacks of coffee beans", "trays of seedlings",
         "boxes of chess sets", "pallets of roof slates", "cartons of tea cups", "crates of garden hoses"]
PEOPLE = ["M. Okafor", "J. Silva", "A. Novak", "K. Tanaka", "L. Moreau", "P. Kowalski", "S. Haddad",
          "T. Berg", "N. Rossi", "D. Petrov", "H. Jansen", "C. Murphy", "F. Weber", "G. Costa", "I. Horvat",
          "B. Nielsen", "O. Duarte", "V. Ilic", "Y. Sato", "Z. Kaya", "E. Fischer", "U. Lindahl", "W. Brandt",
          "Q. Laine", "X. Ortega", "R. Almeida", "A. Kovacs", "M. Dubois", "J. Popescu", "K. Virtanen"]
STATUSES = ["dispatched by", "checked by", "loaded by", "signed off by"]


def _haystack(seed_name: str, target_tokens: int) -> list[str]:
    rng = SplitMix64(stable_seed("nerfwatch-v1-longctx", seed_name))
    lines: list[str] = []
    chars = 0
    target_chars = target_tokens * 4
    day = 1
    while chars < target_chars:
        if rng.below(5) == 0:
            day += 1
        hour, minute = rng.randint(6, 21), rng.randint(0, 59)
        line = (
            f"[2024-03-{(day - 1) % 28 + 1:02d} {hour:02d}:{minute:02d}] {rng.choice(CITIES)} depot: "
            f"shipment #{rng.randint(10000, 99999)} of {rng.randint(2, 96)} {rng.choice(ITEMS)} "
            f"{rng.choice(STATUSES)} {rng.choice(PEOPLE)}."
        )
        lines.append(line)
        chars += len(line) + 1
    return lines


def _insert(lines: list[str], needles: list[tuple[float, str]]) -> list[str]:
    out = list(lines)
    # Insert from the deepest needle up so earlier positions stay valid.
    for depth, text in sorted(needles, key=lambda n: -n[0]):
        out.insert(round(depth * len(lines)), text)
    return out


def _prompt(lines: list[str], question: str) -> str:
    return (
        f"Below is a log with {len(lines)} records.\n\n<records>\n" + "\n".join(lines) + "\n</records>\n\n"
        f"Using only the records above, answer this question: {question}" + ANSWER_SUFFIX
    )


def _grader(answer: str, kind: str, wrong_answers: list[str]) -> dict:
    grader = {"type": "answer", "kind": kind, "answer": answer}
    if kind == "text":
        # "ANSWER: the east vault code is 2947-5518" passes; naming a distractor as well fails.
        grader["contains_ok"] = True
        grader["reject"] = list(wrong_answers)
    return grader


def _task(name, title, tokens, needles, question, answer, kind, wrong_answers, transform=None):
    lines = _haystack(name, tokens)
    if transform:
        lines = transform(lines)
    lines = _insert(lines, needles)
    return Task(
        id=f"long_context/{name}",
        category="long_context",
        title=title,
        prompt=_prompt(lines, question),
        grader=_grader(answer, kind, wrong_answers),
        system=SYSTEM,
        reference=Reply(text=f"ANSWER: {answer}"),
        wrong=[Reply(text=f"ANSWER: {w}") for w in wrong_answers],
        expected_output_tokens=60,
    )


def _with_people(counts: dict[str, int], name: str):
    """Replace the person on a fixed set of lines, so the right count is known by construction."""

    def transform(lines: list[str]) -> list[str]:
        rng = SplitMix64(stable_seed("nerfwatch-v1-longctx-people", name))
        indices = list(range(len(lines)))
        rng.shuffle(indices)
        out = list(lines)
        pos = 0
        for person, count in counts.items():
            for idx in indices[pos:pos + count]:
                head, _, _ = out[idx].rpartition(" by ")
                out[idx] = f"{head} by {person}."
            pos += count
        return out

    return transform


def tasks():
    return [
        _task("first_line_2k", "Fact in the first line (2k tokens)", 2000,
              [(0.0, "Reminder: the meeting password is quartz-lantern.")],
              "What is the meeting password?", "quartz-lantern", "text", ["quartz lantern", "lantern-quartz"]),
        _task("vault_code_2k", "Single fact at 30% depth (2k tokens)", 2000,
              [(0.3, "Security note: the access code for the north vault is 7194-2263.")],
              "What is the access code for the north vault?", "7194-2263", "text", ["7194-2236"]),
        _task("vault_distractors_4k", "Pick the right one of four similar facts (4k tokens)", 4000,
              [(0.15, "Security note: the access code for the north vault is 3381-0457."),
               (0.40, "Security note: the access code for the south vault is 6620-9134."),
               (0.62, "Security note: the access code for the east vault is 2947-5518."),
               (0.85, "Security note: the access code for the west vault is 8075-1269.")],
              "What is the access code for the east vault?", "2947-5518", "text", ["8075-1269", "3381-0457"]),
        _task("count_person_4k", "Count matching records among near-duplicates (4k tokens)", 4000, [],
              "How many records were dispatched, checked, loaded or signed off by R. Lindqvist?", "7", "int",
              ["10", "6"],
              transform=_with_people({"R. Lindqvist": 7, "R. Lindgren": 4, "E. Lindqvist": 3}, "count_person_4k")),
        _task("two_hop_8k", "Combine two facts far apart (8k tokens)", 8000,
              [(0.20, "HR note: badge 4471 is assigned to Ilse Varga."),
               (0.45, "HR note: badge 4417 is assigned to Tomas Reyes."),
               (0.55, "HR note: Tomas Reyes works in office 5-02."),
               (0.70, "HR note: Ilse Varga works in office 3-17.")],
              "In which office does the person with badge 4471 work?", "3-17", "text", ["5-02", "2-40"]),
        _task("last_value_8k", "Latest of several readings (8k tokens)", 8000,
              [(0.10, "Sensor K-7 reading: 38.4 kPa."), (0.30, "Sensor K-7 reading: 40.1 kPa."),
               (0.50, "Sensor K-7 reading: 39.7 kPa."), (0.70, "Sensor K-7 reading: 41.2 kPa."),
               (0.90, "Sensor K-7 reading: 37.9 kPa."), (0.95, "Sensor K-1 reading: 44.0 kPa.")],
              "What is the last reading recorded for sensor K-7, in kPa?", "37.9", "number", ["41.2", "44.0", "38.4"]),
        _task("passphrase_16k", "Single fact at 85% depth (16k tokens)", 16000,
              [(0.85, "Project note: the launch passphrase for Project Heron is amber falcon 62.")],
              "What is the launch passphrase for Project Heron?", "amber falcon 62", "text", ["amber falcon 26"]),
        _task("sum_values_16k", "Add up scattered values (16k tokens)", 16000,
              [(0.20, "Bonus awarded to team Alpha: 120 points."), (0.35, "Bonus awarded to team Beta: 75 points."),
               (0.50, "Bonus awarded to team Alpha: 85 points."), (0.65, "Bonus awarded to team Gamma: 60 points."),
               (0.80, "Bonus awarded to team Alpha: 40 points.")],
              "What is the total bonus awarded to team Alpha across all records, in points?", "245", "int",
              ["205", "380"]),
    ]
