import re
import unicodedata
from urllib.parse import quote

import httpx

from app.store import Store

BASE_URL = "https://api.citoapi.com/api/v1"


class FighterNotFound(Exception):
    pass


class CitoError(Exception):
    pass


def slugify(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    plain = re.sub(r"['.]", "", plain.lower())
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


class CitoClient:
    def __init__(self, api_key: str, store: Store, monthly_limit: int = 450,
                 cache_days: float = 7, transport=None):
        self.store = store
        self.monthly_limit = monthly_limit
        self.max_age = cache_days * 24 * 60 * 60
        self.http = httpx.Client(
            headers={"x-api-key": api_key, "accept": "application/json"},
            timeout=10,
            transport=transport,
        )

    def get(self, path: str):
        saved = self.store.get(path)
        if saved and saved[1] < self.max_age:
            return saved[0]

        try:
            body = self._fetch(path)
        except CitoError:
            if saved and saved[0] is not None:
                return saved[0]
            raise
        self.store.save(path, body)
        return body

    def _fetch(self, path: str):
        if not self.store.use_call(self.monthly_limit):
            raise CitoError("This month's API calls are used up. Try a fighter who's already been looked up.")
        try:
            response = self.http.get(BASE_URL + path)
        except httpx.HTTPError as error:
            raise CitoError("Couldn't reach the stats provider. Try again in a minute.") from error

        if response.status_code == 404:
            return None
        if response.status_code in (401, 403):
            raise CitoError("The stats provider rejected the API key. Check CITO_API_KEY.")
        if response.status_code == 429:
            raise CitoError("Too many lookups at once. Wait a minute and try again.")
        if response.status_code != 200:
            raise CitoError(f"The stats provider had a problem (HTTP {response.status_code}).")
        try:
            return response.json()
        except ValueError as error:
            raise CitoError("The stats provider sent back something unreadable.") from error

    def fighter(self, name: str) -> tuple[dict, dict]:
        slug = slugify(name)
        if not slug:
            raise FighterNotFound(name)

        profile = self.get(f"/ufc/fighters/{slug}")
        if profile is None:
            slug = self._search(name)
            profile = self.get(f"/ufc/fighters/{quote(slug, safe='')}")
            if profile is None:
                raise FighterNotFound(name)

        stats = self.get(f"/ufc/fighters/{quote(slug, safe='')}/stats")
        return unwrap(profile), unwrap(stats)

    def _search(self, name: str) -> str:
        words = slugify(name).replace("-", " ")
        results = unwrap(self.get(f"/ufc/search?q={quote(words)}"))
        fighters = results.get("fighters")
        for fighter in fighters if isinstance(fighters, list) else []:
            if isinstance(fighter, dict) and fighter.get("slug"):
                return str(fighter["slug"])
        raise FighterNotFound(name)


def unwrap(body) -> dict:
    if isinstance(body, dict) and isinstance(body.get("data"), dict):
        return body["data"]
    return body if isinstance(body, dict) else {}
