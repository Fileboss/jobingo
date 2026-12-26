"""Where a place is, and how far from another: the place filter works on distance.

The towns of France ship with the app (`towns.tsv`, built by `scripts/build_places.py`), so
this is a lookup and a formula, with no network and no model. A name is read generously: a
town that shares its name with others stands for all of them, so that a filter never
eliminates an offer on a doubt."""

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources

from pydantic import BaseModel

from jobingo.domain.text import fold

# A town this large is recognized by the start of its name (« Boulogne », « Issy »), and at
# the start of a longer one (« Paris La Défense »). Smaller ones only by their full name:
# « Grand Est » is not the village of Grand.
_LARGE = 10_000
_AREA_ALIASES = {
    "idf": "ile de france",
    "region parisienne": "ile de france",
    "banlieue parisienne": "ile de france",
    "paca": "provence alpes cote d azur",
}
# Job areas that are no town: each read as the towns at its heart: several when it spans
# departments, so that « (77) » picks its own. Without them, the first reads as the
# Saint-Quentin 130 km north of Paris, and the others as nothing.
_TOWN_ALIASES = {
    "saint quentin en yvelines": ("montigny le bretonneux",),
    "la defense": ("puteaux",),
    "marne la vallee": ("noisy le grand", "champs sur marne", "bussy saint georges", "serris"),
    "roissy": ("roissy en france",),
    "roissy cdg": ("roissy en france",),
    "roissy charles de gaulle": ("roissy en france",),
    "sophia antipolis": ("valbonne",),
}
_EARTH_KM = 6371.0


@dataclass(frozen=True)
class Town:
    name: str
    department: str
    latitude: float
    longitude: float
    population: int

    def label(self) -> str:
        return f"{self.name} ({self.department})"


@dataclass(frozen=True)
class Place:
    """What a name can stand for: towns, and whole departments or regions."""

    towns: tuple[Town, ...]
    departments: frozenset[str]


@dataclass(frozen=True)
class _Gazetteer:
    towns: tuple[Town, ...]
    by_name: dict[str, list[Town]]
    # A region or a department, by name: its department codes.
    areas: dict[str, frozenset[str]]


def _norm(text: str) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", fold(text).replace("œ", "oe")).split()
    return " ".join({"st": "saint", "ste": "sainte"}.get(word, word) for word in words)


@lru_cache(maxsize=1)
def _gazetteer() -> _Gazetteer:
    text = (resources.files("jobingo.domain") / "towns.tsv").read_text(encoding="utf-8")
    towns: list[Town] = []
    by_name: dict[str, list[Town]] = {}
    areas: dict[str, set[str]] = {}
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        name, code, department, region, latitude, longitude, population = line.split("\t")
        town = Town(name, code, float(latitude), float(longitude), int(population))
        towns.append(town)
        words = _norm(name).split()
        by_name.setdefault(" ".join(words), []).append(town)
        if town.population >= _LARGE:
            for end in range(1, len(words)):
                by_name.setdefault(" ".join(words[:end]), []).append(town)
        for area in (department, region):
            areas.setdefault(_norm(area), set()).add(code)
    return _Gazetteer(
        towns=tuple(towns),
        by_name=by_name,
        areas={name: frozenset(codes) for name, codes in areas.items()},
    )


_ARRONDISSEMENT = re.compile(r"\b\d{1,2} ?(?:er|e|eme|nd|nde)\b|\barrondissements?\b|\bcedex\b.*")
_NUMBER = re.compile(r"\b(?:\d{5}|\d{2,3}|2[ab])\b")


def _lookup(name: str) -> Place | None:
    known = _gazetteer()
    towns = [
        town for alias in _TOWN_ALIASES.get(name, (name,)) for town in known.by_name.get(alias, [])
    ]
    areas = known.areas.get(_AREA_ALIASES.get(name, name), frozenset[str]())
    if towns or areas:
        # Paris is a department too: the town says it all.
        return Place(tuple(towns), areas - {town.department for town in towns})
    words = name.split()
    for end in range(len(words) - 1, 0, -1):
        start = " ".join(words[:end])
        large = [
            t
            for t in known.by_name.get(start, [])
            if t.population >= _LARGE and _norm(t.name) == start
        ]
        if large:
            return Place(tuple(large), frozenset())
    return None


def _department_of(number: str) -> str:
    """The department a postal code or a department number names."""
    if len(number) == 5:
        number = number[:3] if number.startswith(("97", "98")) else number[:2]
    return number.upper()


@lru_cache(maxsize=4096)
def find_place(text: str) -> Place | None:
    """What `text` names, or None when nothing is recognized. A department number, a postal
    code or a region beside the town (« Bagneux (92) », « Bagneux, Île-de-France ») picks
    between towns of the same name."""
    read: list[Place] = []
    numbers: set[str] = set()
    for part in re.split(r"[,;/|()]|\s[-–—]\s", text):
        name = _ARRONDISSEMENT.sub(" ", _norm(part))
        numbers.update(_department_of(number) for number in _NUMBER.findall(name))
        found = _lookup(" ".join(_NUMBER.sub(" ", name).split()))
        if found is not None:
            read.append(found)
    if not read:
        return None
    place = next((p for p in read if p.towns), read[0])
    hints = numbers.union(*(p.departments for p in read if p is not place))
    hinted = tuple(town for town in place.towns if town.department in hints)
    # A hint that fits none of them is something else, such as « Paris 11 ».
    return Place(hinted, frozenset()) if hinted else place


def _km(a: Town, b: Town) -> float:
    lat_a, lat_b = math.radians(a.latitude), math.radians(b.latitude)
    half_lat = math.sin((lat_b - lat_a) / 2)
    half_lon = math.sin(math.radians(b.longitude - a.longitude) / 2)
    root = half_lat**2 + math.cos(lat_a) * math.cos(lat_b) * half_lon**2
    return 2 * _EARTH_KM * math.asin(math.sqrt(root))


def _towns_of(place: Place) -> list[Town]:
    if not place.departments:
        return list(place.towns)
    inside = [t for t in _gazetteer().towns if t.department in place.departments]
    return [*place.towns, *inside]


@lru_cache(maxsize=4096)
def distance_km(accepted: str, city: str) -> float | None:
    """From an accepted place to an offer's: 0 inside an accepted region or department, the
    nearest pair of towns otherwise. None when one of the two is not recognized, infinite
    when an accepted area does not hold the city."""
    wanted, offered = find_place(accepted), find_place(city)
    if wanted is None or offered is None:
        return None
    if wanted.departments & offered.departments:
        return 0
    if any(town.department in wanted.departments for town in offered.towns):
        return 0
    there = _towns_of(offered)
    return min((_km(a, b) for a in wanted.towns for b in there), default=math.inf)


class PlaceReading(BaseModel):
    """How an accepted place was understood, for the user to check."""

    name: str
    # Empty: not recognized, so compared as text.
    towns: list[str]
    # A region or a department, taken as a whole.
    whole_area: bool
    # The largest other towns it covers, and how many there are.
    covers: list[str]
    covered: int


def read_place(name: str, radius_km: int) -> PlaceReading:
    place = find_place(name)
    if place is None:
        return PlaceReading(name=name, towns=[], whole_area=False, covers=[], covered=0)
    covered = [
        town
        for town in _gazetteer().towns
        if town not in place.towns
        and (
            town.department in place.departments
            or any(_km(origin, town) <= radius_km for origin in place.towns)
        )
    ]
    covered.sort(key=lambda town: -town.population)
    return PlaceReading(
        name=name,
        towns=[t.label() for t in sorted(place.towns, key=lambda town: -town.population)][:5],
        whole_area=bool(place.departments),
        covers=[town.name for town in covered[:4]],
        covered=len(covered),
    )
