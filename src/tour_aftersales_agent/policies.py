"""Load the general policies, which apply to every booking."""

import re
from dataclasses import dataclass
from importlib.resources import files

_HEADING = re.compile(r"## (?P<id>[A-Z]+(?:-[A-Z]+)*): (?P<title>\S.*)")


@dataclass(frozen=True)
class Policy:
    id: str
    title: str
    text: str


def load_policies() -> dict[str, Policy]:
    """Return the policies shipped with the package, by ID."""
    source = files("tour_aftersales_agent").joinpath("policies.md")
    return parse_policies(source.read_text(encoding="utf-8"))


def parse_policies(markdown: str) -> dict[str, Policy]:
    """Parse sections titled `## POLICY-ID: Title`.

    Raise ValueError on a malformed heading, an empty policy or a duplicate ID.
    """
    # The first part is the introduction, before any policy.
    _, *sections = re.split(r"^(?=## )", markdown, flags=re.MULTILINE)
    if not sections:
        raise ValueError("No policies found")

    policies: dict[str, Policy] = {}
    for section in sections:
        heading, _, body = section.partition("\n")
        match = _HEADING.fullmatch(heading.rstrip())
        if match is None:
            raise ValueError(f"Malformed policy heading: {heading!r}")

        policy = Policy(id=match["id"], title=match["title"], text=body.strip())
        if not policy.text:
            raise ValueError(f"Policy without text: {policy.id}")
        if policy.id in policies:
            raise ValueError(f"Duplicate policy ID: {policy.id}")
        policies[policy.id] = policy
    return policies
