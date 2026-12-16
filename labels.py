"""Chooses which zone names to show when there is no room for all."""

from collections.abc import Sequence
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class LabelBox:
    """The space a name needs on screen, and how much it matters."""

    name: str
    left: float
    right: float
    bottom: float
    top: float
    priority: int

    def moved(self, right: float) -> "LabelBox":
        """Return the same box further to the right."""
        return replace(self, left=self.left + right,
                       right=self.right + right)

    def overlaps(self, other: "LabelBox") -> bool:
        """Tell whether two names would cover each other."""
        return (self.left < other.right and other.left < self.right
                and self.bottom < other.top and other.bottom < self.top)


def pick_labels(boxes: Sequence[LabelBox],
                taken: Sequence[LabelBox] = ()) -> set[str]:
    """Return the names to show: the most important ones that fit.

    Taken boxes are already on screen and always win.
    """
    chosen: list[LabelBox] = []
    for box in sorted(boxes, key=lambda box: -box.priority):
        if not any(box.overlaps(other) for other in (*taken, *chosen)):
            chosen.append(box)
    return {box.name for box in chosen}
