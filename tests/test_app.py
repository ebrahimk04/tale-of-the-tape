import httpx
import pytest
from fastapi.testclient import TestClient

from app.cito import CitoClient, CitoError, FighterNotFound, slugify
from app.demo import DemoClient
from app.main import create_app
from app.stats import compare, flatten, summarize, to_number
from app.store import Store

PROFILE = {
    "success": True,
    "data": {
        "slug": "test-fighter",
        "name": "Test Fighter",
        "record": {"wins": 10, "losses": 2, "draws": 0},
        "ufcRecord": {"wins": 4, "winsByMethod": {"ko_tko": 2, "submission": 1, "decision": 1}},
    },
}
STATS = {"success": True, "data": {"career": {"SLpM": 4.5, "strAcc": "58%"}}}


class FakeCito:

    def __init__(self):
        self.paths = []
        self.status = 200

    def __call__(self, request):
        path = request.url.path.removeprefix("/api/v1/ufc")
        self.paths.append(path)
        if self.status != 200:
            return httpx.Response(self.status)
        if path == "/fighters/test-fighter":
            return httpx.Response(200, json=PROFILE)
        if path == "/fighters/test-fighter/stats":
            return httpx.Response(200, json=STATS)
        if path == "/search":
            hits = [{"slug": "test-fighter"}] if request.url.params["q"] == "testy" else []
            return httpx.Response(200, json={"data": {"fighters": hits}})
        return httpx.Response(404)


@pytest.fixture
def fake():
    return FakeCito()


@pytest.fixture
def make(fake, tmp_path):
    def build(**options):
        store = Store(str(tmp_path / "test.db"))
        return CitoClient("key", store, transport=httpx.MockTransport(fake), **options)
    return build


def test_second_lookup_uses_saved_data(make, fake):
    client = make()
    first = client.fighter("Test Fighter")
    assert client.fighter("test fighter") == first
    assert len(fake.paths) == 2


def test_typos_are_saved_too(make, fake):
    client = make()
    for _ in range(2):
        with pytest.raises(FighterNotFound):
            client.fighter("Nobody Here")
    assert len(fake.paths) == 2


def test_falls_back_to_search(make):
    profile, _ = make().fighter("Testy")
    assert profile["name"] == "Test Fighter"


def test_stops_at_monthly_limit(make, fake):
    with pytest.raises(CitoError, match="used up"):
        make(monthly_limit=1).fighter("Test Fighter")
    assert len(fake.paths) == 1


def test_old_data_is_used_when_api_is_down(make, fake):
    client = make(cache_days=0)
    client.fighter("Test Fighter")
    fake.status = 500
    assert client.fighter("Test Fighter")[0]["name"] == "Test Fighter"


@pytest.mark.parametrize("status, message", [(401, "API key"), (429, "Wait"), (500, "HTTP 500")])
def test_api_errors_are_explained(make, fake, status, message):
    fake.status = status
    with pytest.raises(CitoError, match=message):
        make().fighter("Test Fighter")


@pytest.mark.parametrize("value, kind, expected", [
    (58, "percent", 58), (0.58, "percent", 58), ("58%", "percent", 58), (0, "percent", 0),
    ("70.5 in", "length", 70.5), ("5' 10\"", "length", 70), (177.8, "length", 70),
    (4.5, "rate", 4.5), ("N/A", "rate", None), (None, "rate", None),
])
def test_to_number(value, kind, expected):
    result = to_number(value, kind)
    assert result == (None if expected is None else pytest.approx(expected))


def test_never_reads_the_opponents_stats():
    assert flatten({"opponent": {"reach": 80}, "fights": [{"reach": 81}]}) == {}


def test_summary():
    fighter = summarize(PROFILE["data"], STATS["data"])
    assert fighter["record"] == "10-2-0"
    assert fighter["numbers"]["Striking accuracy"] == 58
    assert fighter["numbers"]["UFC finish rate"] == 75
    assert fighter["numbers"]["Reach"] is None


def test_absorbing_fewer_strikes_is_the_edge():
    red, blue = summarize({}, {"SApM": 2, "SLpM": 2}), summarize({}, {"SApM": 5, "SLpM": 5})
    edges = {row["label"]: row["edge"] for row in compare(red, blue)}
    assert edges["Strikes absorbed per min"] == "red"
    assert edges["Strikes landed per min"] == "blue"
    assert edges["Reach"] is None


def test_slugify():
    assert slugify("  Jiří Procházka ") == "jiri-prochazka"
    assert slugify("Sean O'Malley") == "sean-omalley"


@pytest.fixture
def site():
    return TestClient(create_app(DemoClient()))


def test_pages(site):
    assert site.get("/health").json() == {"status": "ok"}
    assert "Demo mode" in site.get("/").text
    page = site.get("/", params={"red": "Danny Voltage", "blue": "marcus granite"})
    assert page.status_code == 200
    assert "22-2-0" in page.text


def test_bad_input(site):
    assert site.get("/", params={"red": "Danny Voltage"}).status_code == 400
    page = site.get("/", params={"red": "<script>x", "blue": "Danny Voltage"})
    assert page.status_code == 404
    assert "<script>" not in page.text
