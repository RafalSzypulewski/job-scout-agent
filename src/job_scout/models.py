from dataclasses import dataclass


@dataclass(frozen=True)
class Offer:
    source: str
    url: str
    title: str
    company: str
    location: str | None = None
    salary: str | None = None
