"""Builds the table of French towns the place filter measures distances with.

    uv run python scripts/build_places.py

It asks geo.api.gouv.fr, the State's public API, for every town: its department, its
region, the position of its town hall and its population. The data is under the Licence
Ouverte 2.0. The table is committed and ships with the app, which never calls that API:
run this again only to refresh it."""

import json
import urllib.request
from pathlib import Path
from typing import Any

URL = (
    "https://geo.api.gouv.fr/communes"
    "?fields=nom,departement,region,mairie,centre,population&format=json"
)
TABLE = Path(__file__).parent.parent / "packages/core/src/jobingo/domain/towns.tsv"
HEADER = "# Towns of France, from geo.api.gouv.fr, Licence Ouverte 2.0 (scripts/build_places.py)"


def _row(town: dict[str, Any]) -> str | None:
    """None for the few places with no department or no position."""
    place = town.get("mairie") or town.get("centre")
    if not place or "departement" not in town or "region" not in town:
        return None
    longitude, latitude = place["coordinates"]
    fields = (
        town["nom"],
        town["departement"]["code"],
        town["departement"]["nom"],
        town["region"]["nom"],
        f"{latitude:.3f}",
        f"{longitude:.3f}",
        str(town.get("population") or 0),
    )
    return "\t".join(fields)


def main() -> None:
    with urllib.request.urlopen(URL, timeout=120) as response:  # noqa: S310  # nosec B310
        towns: list[dict[str, Any]] = json.load(response)
    rows = sorted(row for town in towns if (row := _row(town)) is not None)
    TABLE.write_text("\n".join([HEADER, *rows]) + "\n", encoding="utf-8")
    print(f"{len(rows)} towns in {TABLE.name}, {len(towns) - len(rows)} left out")


if __name__ == "__main__":
    main()
