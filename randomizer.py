from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
CDN = "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react"


def _exclusive_map(groups: list[list[str]]) -> dict[str, frozenset[str]]:
    mapping: dict[str, frozenset[str]] = {}
    for group in groups:
        members = frozenset(group)
        for key in group:
            mapping[key] = members - {key}
    return mapping


@dataclass(frozen=True)
class Hero:
    id: int
    key: str
    name: str
    attr: str

    @property
    def image_url(self) -> str:
        return f"{CDN}/heroes/{self.key}.png"


@dataclass(frozen=True)
class Item:
    key: str
    name: str

    @property
    def image_url(self) -> str:
        return f"{CDN}/items/{self.key}.png"


@dataclass(frozen=True)
class Build:
    hero: Hero
    boot: Item
    items: tuple[Item, ...]

    @property
    def slots(self) -> list[Item]:
        return [self.boot, *self.items]


class Pool:
    def __init__(self, data_dir: Path | None = None) -> None:
        directory = data_dir or DATA_DIR
        heroes_raw = json.loads((directory / "heroes.json").read_text(encoding="utf-8"))
        items_raw = json.loads((directory / "items.json").read_text(encoding="utf-8"))

        self.heroes = [Hero(**hero) for hero in heroes_raw]
        self.boots = [Item(**boot) for boot in items_raw["boots"]]
        self.items = [Item(**item) for item in items_raw["items"]]
        self._exclusive_of = _exclusive_map(items_raw.get("exclusive_groups", []))

        if not self.heroes:
            raise ValueError("Список героев пуст")
        if not self.boots:
            raise ValueError("Список сапог пуст")
        if len(self.items) < 5:
            raise ValueError("Нужно минимум 5 предметов для сборки")

    def roll(self, hero: Hero | None = None) -> Build:
        boot = random.choice(self.boots)
        return Build(
            hero=hero or random.choice(self.heroes),
            boot=boot,
            items=self._pick_items(5, blocked=set(self._exclusive_of.get(boot.key, ()))),
        )

    def roll_party(self, names: list[str]) -> list[tuple[str, Build]]:
        if not names:
            raise ValueError("Список игроков пуст")
        return self._roll_named(names)

    def roll_match(self, team_size: int = 5) -> tuple[list[Build], list[Build]]:
        total = team_size * 2
        if total > len(self.heroes):
            raise ValueError("Игроков больше, чем героев в пуле")
        heroes = random.sample(self.heroes, total)
        builds = [self.roll(hero=hero) for hero in heroes]
        return builds[:team_size], builds[team_size:]

    def _roll_named(self, names: list[str]) -> list[tuple[str, Build]]:
        if len(names) > len(self.heroes):
            raise ValueError("Игроков больше, чем героев в пуле")
        heroes = random.sample(self.heroes, len(names))
        return [(name, self.roll(hero=hero)) for name, hero in zip(names, heroes)]

    def _pick_items(self, count: int, blocked: set[str] | None = None) -> tuple[Item, ...]:
        shuffled = list(self.items)
        random.shuffle(shuffled)
        picked: list[Item] = []
        blocked = set(blocked or ())

        for item in shuffled:
            if item.key in blocked:
                continue
            picked.append(item)
            blocked.update(self._exclusive_of.get(item.key, ()))
            if len(picked) == count:
                return tuple(picked)

        raise RuntimeError(f"Не удалось набрать {count} предметов без конфликтующих аналогов")
