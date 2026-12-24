from app.cito import FighterNotFound, slugify


def _fighter(name, record, methods, weight, stance, height, reach, stats):
    wins, losses, draws = record
    ko, sub, dec = methods
    profile = {
        "name": name,
        "record": {"wins": wins, "losses": losses, "draws": draws},
        "ufcRecord": {
            "wins": ko + sub + dec,
            "winsByMethod": {"ko_tko": ko, "submission": sub, "decision": dec, "dq": 0},
        },
        "weightClass": weight,
        "stance": stance,
        "height": height,
        "reach": reach,
    }
    names = ("SLpM", "SApM", "strAcc", "strDef", "tdAvg", "tdAcc", "tdDef", "subAvg")
    return profile, dict(zip(names, stats))


FIGHTERS = {
    slugify(fighter[0]["name"]): fighter
    for fighter in (
        _fighter("Danny Voltage", (19, 4, 0), (8, 1, 2), "Lightweight", "Southpaw", 71, 73.5,
                 (5.84, 4.21, 52, 55, 0.62, 33, 71, 0.2)),
        _fighter("Marcus Granite", (22, 2, 0), (2, 6, 5), "Lightweight", "Orthodox", 70, 70.5,
                 (3.12, 2.05, 48, 63, 4.35, 47, 88, 1.4)),
        _fighter("Theo Lockjaw", (14, 6, 1), (1, 5, 1), "Welterweight", "Orthodox", 73, 75,
                 (2.76, 3.33, 44, 51, 2.18, 39, 60, 2.1)),
        _fighter("Rico Sandoval Jr", (17, 3, 0), (7, 0, 3), "Welterweight", "Switch", 72, 76,
                 (4.95, 3.02, 56, 60, 0.31, 25, 79, 0.0)),
    )
}


class DemoClient:
    def fighter(self, name: str):
        try:
            return FIGHTERS[slugify(name)]
        except KeyError:
            raise FighterNotFound(name) from None
