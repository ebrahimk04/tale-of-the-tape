import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Stat:
    label: str
    kind: str
    names: tuple[str, ...]
    better: str | None = "high"


STATS = [
    Stat("Height", "length", ("heightinches", "heightin", "heightcm", "height"), better=None),
    Stat("Reach", "length", ("reachinches", "reachin", "reachcm", "reach")),
    Stat("Strikes landed per min", "rate",
         ("slpm", "sigstrikeslandedpermin", "sigstrikeslandedperminute",
          "significantstrikeslandedperminute", "strikeslandedpermin", "strikeslandedperminute")),
    Stat("Strikes absorbed per min", "rate",
         ("sapm", "sigstrikesabsorbedpermin", "sigstrikesabsorbedperminute",
          "significantstrikesabsorbedperminute", "strikesabsorbedpermin",
          "strikesabsorbedperminute"), better="low"),
    Stat("Striking accuracy", "percent",
         ("stracc", "straccpct", "strikingaccuracy", "strikingaccuracypct", "strikeaccuracy",
          "sigstrikeaccuracy", "sigstrikeaccuracypct", "significantstrikeaccuracy")),
    Stat("Striking defense", "percent",
         ("strdef", "strdefpct", "strikingdefense", "strikingdefensepct", "strikedefense",
          "sigstrikedefense", "sigstrikedefensepct", "significantstrikedefense")),
    Stat("Takedowns per 15 min", "rate",
         ("takedownavgper15min", "tdavg", "takedownavg", "takedownaverage", "takedownsper15min",
          "takedownsper15minutes", "takedownsper15")),
    Stat("Takedown accuracy", "percent", ("tdacc", "tdaccpct", "takedownaccuracy", "takedownaccuracypct")),
    Stat("Takedown defense", "percent", ("tddef", "tddefpct", "takedowndefense", "takedowndefensepct")),
    Stat("Submission tries per 15 min", "rate",
         ("submissionavgper15min", "subavg", "submissionavg", "submissionaverage", "submissionattemptsper15min",
          "submissionattemptsper15minutes", "submissionsper15min")),
]

SKIP = {"opponent", "bout", "fight", "event", "divisionaverage", "averages"}


def flatten(data: dict) -> dict:
    found = {}
    level = [data]
    while level:
        deeper = []
        for item in level:
            for key, value in item.items():
                key = re.sub(r"[^a-z0-9]", "", str(key).lower())
                if isinstance(value, dict):
                    if key not in SKIP:
                        deeper.append(value)
                elif value is not None and not isinstance(value, (list, bool)):
                    found.setdefault(key, value)
        level = deeper
    return found


def to_number(value, kind: str) -> float | None:
    if isinstance(value, str):
        if kind == "length":
            feet = re.match(r"\s*(\d+)\s*(?:'|ft|’)\s*(\d+(?:\.\d+)?)?", value)
            if feet:
                return int(feet[1]) * 12 + float(feet[2] or 0)
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if not match:
            return None
        number = float(match[0])
        if "%" in value:
            return number
    elif isinstance(value, (int, float)):
        number = float(value)
    else:
        return None

    if kind == "percent" and 0 < number <= 1:
        return number * 100
    if kind == "length":
        if number <= 0:
            return None
        if number > 100:
            return number / 2.54
    return number


def show(number: float | None, stat: Stat) -> str:
    if number is None:
        return "No data"
    if stat.label == "Height":
        inches = round(number)
        return f"{inches // 12}'{inches % 12}\""
    if stat.kind == "length":
        return f"{number:.1f}".removesuffix(".0") + " in"
    if stat.kind == "percent":
        return f"{number:.0f}%"
    return f"{number:.2f}"


def as_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def finish_rate(profile: dict) -> float | None:
    record = as_dict(profile.get("ufcRecord"))
    methods = as_dict(record.get("winsByMethod"))
    wins = record.get("wins")
    if not wins or not methods:
        return None
    return 100 * ((methods.get("ko_tko") or 0) + (methods.get("submission") or 0)) / wins


def summarize(profile: dict, stats: dict) -> dict:
    fields = flatten(profile) | flatten(stats)
    numbers = {}
    for stat in STATS:
        value = next((fields[name] for name in stat.names if name in fields), None)
        numbers[stat.label] = to_number(value, stat.kind)
    numbers["UFC finish rate"] = finish_rate(profile)

    record = as_dict(profile.get("record"))
    parts = [record.get(key) for key in ("wins", "losses", "draws")]
    return {
        "name": str(profile.get("name") or "Unknown fighter"),
        "record": "-".join(str(p or 0) for p in parts) if parts[0] is not None else None,
        "details": [str(profile[k]) for k in ("weightClass", "stance") if profile.get(k)],
        "numbers": numbers,
    }


def compare(red: dict, blue: dict) -> list[dict]:
    rows = []
    for stat in [*STATS, Stat("UFC finish rate", "percent", ())]:
        a, b = red["numbers"][stat.label], blue["numbers"][stat.label]
        edge = None
        if stat.better and a is not None and b is not None:
            if show(a, stat) != show(b, stat):
                edge = "red" if (a > b) == (stat.better == "high") else "blue"
        top = 100 if stat.kind == "percent" else max(a or 0, b or 0)
        rows.append({
            "label": stat.label,
            "note": "lower is better" if stat.better == "low" else None,
            "red": show(a, stat),
            "blue": show(b, stat),
            "red_bar": round(100 * (a or 0) / top) if top else 0,
            "blue_bar": round(100 * (b or 0) / top) if top else 0,
            "edge": edge,
        })
    return rows
