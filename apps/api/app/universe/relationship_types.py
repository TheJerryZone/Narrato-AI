"""Relationship type catalog for the Universe Architect."""

from dataclasses import dataclass

from app.models.enums import EntityType
from app.universe.entity_types import PLACE_TYPES


@dataclass(frozen=True, slots=True)
class RelationshipTypeSpec:
    key: str
    label: str
    inverse_label: str | None
    directional: bool
    requires_label: bool
    source_types: frozenset[EntityType] | None = None
    target_types: frozenset[EntityType] | None = None


E = EntityType
CIV = frozenset({E.CIVILIZATION, E.CULTURE})
CHAR = frozenset({E.CHARACTER})
CIV_OR_CHAR = CIV | CHAR
ALL_PLACES_PLUS_CIV = PLACE_TYPES | frozenset({E.CIVILIZATION})
EVENT = frozenset({E.HISTORICAL_EVENT})

RELATIONSHIP_TYPES: dict[str, RelationshipTypeSpec] = {
    spec.key: spec
    for spec in (
        RelationshipTypeSpec(
            "alliance", "Alliance", None, False, False, target_types=CIV_OR_CHAR
        ),
        RelationshipTypeSpec(
            "rivalry", "Rivalry", None, False, False, target_types=CIV_OR_CHAR
        ),
        RelationshipTypeSpec("war", "War", None, False, False, target_types=CIV),
        RelationshipTypeSpec(
            "trade_agreement", "Trade agreement", None, False, False, target_types=CIV
        ),
        RelationshipTypeSpec(
            "disputed_border", "Disputed border", None, False, False, target_types=CIV
        ),
        RelationshipTypeSpec(
            "secret_agreement", "Secret agreement", None, False, False, target_types=CIV
        ),
        RelationshipTypeSpec(
            "vassal_of", "Vassal of", "Suzerain of", True, False, CIV, CIV
        ),
        RelationshipTypeSpec(
            "governs", "Governs", "Governed by", True, False, CIV, ALL_PLACES_PLUS_CIV
        ),
        RelationshipTypeSpec(
            "located_in",
            "Located in",
            "Location of",
            True,
            False,
            None,
            ALL_PLACES_PLUS_CIV,
        ),
        RelationshipTypeSpec(
            "borders",
            "Borders",
            None,
            False,
            False,
            ALL_PLACES_PLUS_CIV,
            ALL_PLACES_PLUS_CIV,
        ),
        RelationshipTypeSpec(
            "route",
            "Route",
            None,
            False,
            False,
            frozenset({E.LOCATION, E.REGION}),
            frozenset({E.LOCATION, E.REGION}),
        ),
        RelationshipTypeSpec(
            "participated_in",
            "Participated in",
            "Participant",
            True,
            False,
            None,
            EVENT,
        ),
        RelationshipTypeSpec(
            "occurred_at",
            "Occurred at",
            "Occurrence site",
            True,
            False,
            EVENT,
            PLACE_TYPES,
        ),
        RelationshipTypeSpec(
            "caused", "Caused", "Caused by", True, False, EVENT, EVENT
        ),
        RelationshipTypeSpec(
            "led_to", "Led to", "Followed from", True, False, EVENT, EVENT
        ),
        RelationshipTypeSpec("founded", "Founded", "Founded by", True, False),
        RelationshipTypeSpec(
            "inhabits", "Inhabits", "Inhabited by", True, False, None, PLACE_TYPES
        ),
        RelationshipTypeSpec(
            "speaks", "Speaks", "Spoken by", True, False, None, frozenset({E.LANGUAGE})
        ),
        RelationshipTypeSpec(
            "practices",
            "Practices",
            "Practiced by",
            True,
            False,
            None,
            frozenset({E.CULTURE, E.MAGIC_SYSTEM, E.TECHNOLOGY_SYSTEM}),
        ),
        RelationshipTypeSpec(
            "controls_resource",
            "Controls",
            "Controlled by",
            True,
            False,
            None,
            frozenset({E.RESOURCE}),
        ),
        RelationshipTypeSpec(
            "bound_by", "Bound by", "Binds", True, False, None, frozenset({E.RULE})
        ),
        RelationshipTypeSpec("member_of", "Member of", "Member", True, False),
        *(
            RelationshipTypeSpec(key, label, None, False, False, CHAR, CHAR)
            for key, label in (
                ("family", "Family"),
                ("friendship", "Friendship"),
                ("romance", "Romance"),
                ("professional", "Professional"),
                ("complicated", "Complicated"),
            )
        ),
        *(
            RelationshipTypeSpec(key, label, inverse, True, False, CHAR, CHAR)
            for key, label, inverse in (
                ("hatred", "Hates", "Hated by"),
                ("mentorship", "Mentors", "Mentored by"),
                ("loyalty", "Loyal to", "Has the loyalty of"),
                ("betrayal", "Betrayed", "Betrayed by"),
            )
        ),
        RelationshipTypeSpec(
            "born_in", "Born in", "Birthplace of", True, False, CHAR, PLACE_TYPES
        ),
        RelationshipTypeSpec(
            "is_species",
            "Species",
            "Member of species",
            True,
            False,
            CHAR,
            frozenset({E.SPECIES}),
        ),
        RelationshipTypeSpec("custom", "Custom", None, True, True),
    )
}
