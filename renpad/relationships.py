"""Pure-Python relationship snapshots for the editor.

The editor shows relationship values along the route currently displayed in
the feed, including continuation messages after a branch join. Branches that
are closed in the editor remain "outside the open path": their effects are
listed separately and do not change the visible value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .storage import Character, Message, Branch


@dataclass(frozen=True)
class TrustSource:
    message: Message
    branch: Branch
    amount: int


@dataclass(frozen=True)
class RelationshipState:
    character: Character
    value: int
    counted_sources: tuple[TrustSource, ...]
    other_sources: tuple[TrustSource, ...]


def relationship_states(
    store,
    branch_id: str,
    selected_message_id: Optional[str] = None,
    open_branch_ids: Optional[set[str]] = None,
) -> list[RelationshipState]:
    """Return trust values for all story characters.

    ``selected_message_id`` limits the calculation to the route messages up
    to and including that message. If it is absent or not on the route, the
    whole current route is used.
    """
    visible = store.visible_route_messages(branch_id, open_branch_ids)
    counted = visible
    if selected_message_id:
        for index, message in enumerate(visible):
            if message.id == selected_message_id:
                counted = visible[: index + 1]
                break
    counted_ids = {message.id for message in counted}
    stories = store.story_characters()
    result: list[RelationshipState] = []
    for character in stories:
        value = 0
        counted_sources: list[TrustSource] = []
        other_sources: list[TrustSource] = []
        for message in counted:
            for effect in message.effects:
                if effect["character_id"] != character.id:
                    continue
                amount = effect["amount"]
                value = min(character.max_trust, value + amount)
                counted_sources.append(
                    TrustSource(message, store.get_branch(message.branch_id), amount)
                )
        for message in store.messages:
            if message.id in counted_ids:
                continue
            for effect in message.effects:
                if effect["character_id"] != character.id:
                    continue
                other_sources.append(
                    TrustSource(
                        message,
                        store.get_branch(message.branch_id),
                        effect["amount"],
                    )
                )
        result.append(
            RelationshipState(
                character=character,
                value=value,
                counted_sources=tuple(counted_sources),
                other_sources=tuple(other_sources),
            )
        )
    return result
