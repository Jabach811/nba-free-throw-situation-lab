from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class Team:
    id: str
    slug: str
    abbreviation: str
    name: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Game:
    id: str
    date: str
    phase_id: int
    phase: str
    completed: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
