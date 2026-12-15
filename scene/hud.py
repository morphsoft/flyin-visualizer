"""The on-screen display: list, timeline bar, buttons and banner."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from panda3d.core import (
    CardMaker, NodePath, TextNode, TransparencyAttrib, Vec4,
)

from ..labels import LabelBox
from ..palette import FAILURE, SUCCESS, WARNING, Color
from ..roster import Roster, banner
from .camera import Area
from .mesh import paint

if TYPE_CHECKING:
    from .window import ShowWindow

PALE: Color = (0.85, 0.9, 1.0)
DIM: Color = (0.6, 0.65, 0.8)
HELP = ("V 2D/3D", "C ride a drone", "WASD move", "drag turn", "wheel zoom",
        "UP/DOWN speed", "LEFT/RIGHT scrub", "SPACE pause", "R replay",
        "M mute", "ESC close")


LIST_ROWS = 14
ROW_TEXT, ROW_HEIGHT = 0.038, 0.052
EDGE = 0.06             # space between the list and the window's edge
ROOMY = 1.3             # from here on the banner fits beside the list


def window_size(aspect: float) -> tuple[float, float]:
    """Return half the window's width and height; the smaller one is 1."""
    return max(aspect, 1.0), max(1 / aspect, 1.0)


def list_width(wide: float) -> float:
    """Return how wide the drone list may be."""
    return min(wide - 0.75, 1.1) if wide >= ROOMY else 1.2


def free_areas(aspect: float, drones: int) -> list[Area]:
    """Return where the map can be: beside the list, or below it."""
    wide, high = window_size(aspect)
    rows = min(drones, LIST_ROWS) + (drones > LIST_ROWS)
    floor = -high + (0.42 if wide >= ROOMY else 0.47)
    ceiling = high - (0.26 if wide >= ROOMY else 0.12)
    beside = -wide + EDGE + list_width(wide) + 0.06
    below = high - 0.17 - rows * ROW_HEIGHT
    return [Area(left / wide, 1 - 0.04 / wide, floor / high, top / high)
            for left, top in ((beside, ceiling),
                              (-wide + 0.04, min(below, ceiling)))]


class Words:
    """One piece of text. Sizes are shares of half the window's height."""

    def __init__(self, parent: NodePath, size: float, color: Color = PALE,
                 centered: bool = False) -> None:
        """Start empty."""
        self.text = ""
        self.x, self.y = 0.0, 0.0
        self._size = size
        self._color = color
        self._node = TextNode("words")
        self._node.setTextColor(paint(color))
        self._node.setShadow(0.05, 0.05)
        self._node.setShadowColor(0, 0, 0, 0.8)
        if centered:
            self._node.setAlign(TextNode.ACenter)
        self._path: NodePath = parent.attachNewNode(self._node)
        self._path.setScale(size)
        self._path.setBin("fixed", 3)

    def write(self, text: str, color: Color | None = None) -> None:
        """Change the text, only working when something is new."""
        if text != self.text:
            self.text = text
            self._node.setText(text)
        if color and color != self._color:
            self._color = color
            self._node.setTextColor(paint(color))

    def place(self, x: float, y: float) -> None:
        """Put the start of the first line somewhere."""
        self.x, self.y = x, y
        self._path.setPos(x, 0, y)

    def wrap(self, width: float) -> None:
        """Break lines that are wider than this."""
        self._node.setWordwrap(width / self._size)

    def fitted(self, text: str, width: float) -> str:
        """Shorten a text until it fits a width."""
        if self.width_of(text) <= width:
            return text
        while text and self.width_of(text + "...") > width:
            text = text[:-1]
        return text + "..."

    def width_of(self, text: str) -> float:
        """Measure a line of text."""
        return float(self._node.calcWidth(text)) * self._size

    def edges(self) -> tuple[float, float, float, float]:
        """Return left, right, bottom and top."""
        if not self.text:       # Panda3D gives nonsense for empty texts
            return self.x, self.x, self.y, self.y
        node, size = self._node, self._size
        return (self.x + float(node.getLeft()) * size,
                self.x + float(node.getRight()) * size,
                self.y + float(node.getBottom()) * size,
                self.y + float(node.getTop()) * size)


class Panel:
    """A plain rectangle that can tell whether a point is on it."""

    def __init__(self, parent: NodePath, color: Vec4, layer: int) -> None:
        """Make a rectangle of no size."""
        maker = CardMaker("panel")
        maker.setFrame(0, 1, 0, 1)
        self._path: NodePath = parent.attachNewNode(maker.generate())
        self._path.setTransparency(TransparencyAttrib.MAlpha)
        self._path.setBin("fixed", layer)
        self._color: Vec4 | None = None
        self.left = self.right = self.bottom = self.top = 0.0
        self.paint(color)
        self.place(0, 0, 0, 0)

    def paint(self, color: Vec4) -> None:
        """Change the color."""
        if color != self._color:
            self._color = color
            self._path.setColor(color)

    def place(self, left: float, right: float, bottom: float,
              top: float) -> None:
        """Stretch the rectangle between its edges; no size hides it."""
        self.left, self.right, self.bottom, self.top = left, right, bottom, top
        if right <= left or top <= bottom:
            self._path.hide()
            return
        self._path.show()
        self._path.setPos(left, 0, bottom)
        self._path.setScale(right - left, 1, top - bottom)

    def contains(self, x: float, y: float) -> bool:
        """Tell whether a point is on the rectangle."""
        return (self.left <= x <= self.right
                and self.bottom <= y <= self.top)

    def middle(self) -> tuple[float, float]:
        """Return the center."""
        return (self.left + self.right) / 2, (self.bottom + self.top) / 2


class Button:
    """A rectangle with a caption that does something."""

    _PLAIN = Vec4(0.14, 0.17, 0.32, 0.9)
    _LIT = Vec4(0.24, 0.3, 0.56, 0.95)

    def __init__(self, parent: NodePath, caption: str,
                 action: Callable[[], None]) -> None:
        """Remember what to do when pressed."""
        self.action = action
        self.panel = Panel(parent, self._PLAIN, 2)
        self.words = Words(parent, 0.045, centered=True)
        self.words.write(caption)

    def place(self, x: float, y: float) -> None:
        """Center the button somewhere."""
        self.panel.place(x - 0.155, x + 0.155, y - 0.045, y + 0.045)
        self.words.place(x, y - 0.013)

    def light(self, lit: bool) -> None:
        """Light up under the mouse."""
        self.panel.paint(self._LIT if lit else self._PLAIN)


class TimeBar:
    """The timeline: what has played, and marks where things went wrong."""

    def __init__(self, parent: NodePath, length: float,
                 marks: tuple[tuple[float, bool], ...]) -> None:
        """Prepare the bar and one mark per troubled moment."""
        self._length = length
        self._track = Panel(parent, Vec4(0.2, 0.24, 0.42, 0.9), 1)
        self._played = Panel(parent, Vec4(0.45, 0.62, 1.0, 0.95), 2)
        self._knob = Panel(parent, Vec4(1, 1, 1, 1), 4)
        self.reach = Panel(parent, Vec4(0, 0, 0, 0), 0)
        spots: dict[float, bool] = {}
        for moment, fatal in marks:     # neighbors share one mark
            spot = round(moment / length, 2)
            spots[spot] = spots.get(spot, False) or fatal
        self._marks = [
            (spot, Panel(parent, paint(FAILURE if fatal else WARNING), 3))
            for spot, fatal in spots.items()]

    def place(self, half: float, y: float) -> None:
        """Center the bar on the window, with a given half width."""
        self._track.place(-half, half, y - 0.007, y + 0.007)
        self.reach.place(-half, half, y - 0.035, y + 0.035)
        for spot, mark in self._marks:
            x = -half + 2 * half * spot
            mark.place(x - 0.005, x + 0.005, y - 0.022, y + 0.022)

    def update(self, time: float) -> None:
        """Move the knob."""
        track = self._track
        x = track.left + (track.right - track.left) * time / self._length
        self._played.place(track.left, x, track.bottom, track.top)
        _, y = track.middle()
        self._knob.place(x - 0.008, x + 0.008, y - 0.03, y + 0.03)

    def time_at(self, x: float) -> float:
        """Return the moment at a place on the bar."""
        part = (x - self._track.left) / (self._track.right - self._track.left)
        return min(max(part, 0.0), 1.0) * self._length


class Hud:
    """Lays everything out and keeps it up to date.

    Inside, half the window's height is 1, or half its width if that is
    smaller. Points given by others run from -1 to 1 on both axes.
    """

    _NOTE_TURNS = 1.5   # how long notes about skipped lines stay

    def __init__(self, show: "ShowWindow") -> None:
        """Create every element."""
        self._show = show
        self._wide, self._high = 0.0, 0.0
        self._list_width = 1.0
        self._message_floor = 0.0
        self._root: NodePath = show.render2d.attachNewNode("hud")
        timeline, root = show.data.timeline, self._root
        self._roster = Roster(timeline, LIST_ROWS)
        self._backdrop = Panel(root, Vec4(0.04, 0.04, 0.1, 0.55), 0)
        self._highlight = Panel(root, Vec4(0.25, 0.32, 0.6, 0.7), 1)
        self._title = Words(root, 0.06, (1.0, 1.0, 1.0))
        self._rows = [Words(root, ROW_TEXT) for _ in range(LIST_ROWS)]
        self._row_areas = [Panel(root, Vec4(0, 0, 0, 0), 0)
                           for _ in self._rows]
        self._row_drones: list[int] = []
        self._more = Words(root, ROW_TEXT, DIM)
        self._bar = TimeBar(root, timeline.length, timeline.marks)
        self._buttons = {
            "slower": Button(root, "- slower", show.slower),
            "play": Button(root, "pause", show.toggle_play),
            "faster": Button(root, "faster +", show.faster),
            "view": Button(root, "2D view", show.toggle_view)}
        self._messages = Words(root, 0.04, (1.0, 0.86, 0.66), centered=True)
        self._banner = Words(root, 0.1, centered=True)
        self._note = Words(root, 0.045, PALE, centered=True)
        self._help = [Words(root, 0.032, DIM, centered=True)
                      for _ in range(4)]
        self.update()

    # -------------------------------------------------------------- mouse

    def contains(self, x: float, y: float) -> bool:
        """Tell whether a point is on a control."""
        spot = x * self._wide, y * self._high
        return (self._bar.reach.contains(*spot)
                or any(button.panel.contains(*spot)
                       for button in self._buttons.values())
                or any(area.contains(*spot) for area in self._row_areas))

    def covers(self, x: float, y: float) -> bool:
        """Tell whether a point is behind the list or the controls."""
        spot = x * self._wide, y * self._high
        return (self._backdrop.contains(*spot)
                or spot[1] < self._bar.reach.top)

    def on_timeline(self, x: float, y: float) -> bool:
        """Tell whether a point is on the timeline bar."""
        return self._bar.reach.contains(x * self._wide, y * self._high)

    def press(self, x: float, y: float) -> bool:
        """Use the control at a point; return whether there was one."""
        spot = x * self._wide, y * self._high
        for button in self._buttons.values():
            if button.panel.contains(*spot):
                button.action()
                return True
        for area, drone in zip(self._row_areas, self._row_drones):
            if area.contains(*spot):
                self._show.select(drone)
                return True
        if self._bar.reach.contains(*spot):
            self.scrub(x)
            return True
        return False

    def scrub(self, x: float) -> None:
        """Jump to the moment at a place on the timeline bar."""
        self._show.player.seek(self._bar.time_at(x * self._wide))

    # ------------------------------------------------------------- reading

    def position(self, control: str) -> tuple[float, float]:
        """Return where a control is: a button, timeline or "row 0"."""
        if control == "timeline":
            panel = self._bar.reach
        elif control.startswith("row "):
            panel = self._row_areas[int(control[4:])]
        else:
            panel = self._buttons[control].panel
        x, y = panel.middle()
        return x / self._wide, y / self._high

    def read(self, name: str) -> str:
        """Return what a part of the display says."""
        parts = {"title": self._title, "messages": self._messages,
                 "banner": self._banner, "note": self._note,
                 "more": self._more,
                 **{key: b.words for key, b in self._buttons.items()}}
        return parts[name].text

    def text_boxes(self) -> list[LabelBox]:
        """Return the space of every text on screen, from -1 to 1."""
        texts = [self._title, *self._rows, self._more, self._messages,
                 self._banner, self._note, *self._help,
                 *(button.words for button in self._buttons.values())]
        boxes = []
        for words in texts:
            if words.text:
                left, right, bottom, top = words.edges()
                boxes.append(LabelBox(
                    words.text, left / self._wide, right / self._wide,
                    bottom / self._high, top / self._high, 0))
        return boxes

    # ------------------------------------------------------------ updating

    def update(self) -> None:
        """Show the current moment."""
        wide, high = window_size(self._show.rig.aspect)
        if (wide, high) != (self._wide, self._high):
            self._arrange(wide, high)
        self._update_title()
        self._update_list()
        self._update_messages()
        self._bar.update(self._show.player.time)
        self._update_buttons()
        self._update_banner()

    def _arrange(self, wide: float, high: float) -> None:
        """Lay everything out for a window shape, from the bottom up."""
        self._wide, self._high = wide, high
        self._root.setScale(1 / wide, 1, 1 / high)
        y = -high + 0.03
        lines = self._help_lines(2 * wide - 0.1)
        for words, line in zip(self._help, lines + [""] * 4):
            words.write(line)
        for index, words in enumerate(self._help[:len(lines)]):
            words.place(0, y + 0.042 * (len(lines) - 1 - index))
        y += 0.042 * len(lines) + 0.05
        for button, x in zip(self._buttons.values(),
                             (-0.51, -0.17, 0.17, 0.51)):
            button.place(x, y)
        y += 0.1
        self._bar.place(min(wide * 0.8, 1.3), y)
        self._message_floor = y + 0.07
        self._messages.wrap(min(2 * wide - 0.2, 2.6))
        left = -wide + EDGE
        self._title.place(left, high - 0.1)
        for index, (words, area) in enumerate(
                zip(self._rows, self._row_areas)):
            words.place(left, high - 0.185 - index * ROW_HEIGHT)
        self._list_width = list_width(wide)
        title = high - 0.14 if wide >= ROOMY else self._message_floor + 0.45
        self._banner.place(0, title)
        self._note.place(0, title - 0.08)

    def _help_lines(self, width: float) -> list[str]:
        """Break the help into as few lines as the window allows."""
        lines = [HELP[0]]
        for item in HELP[1:]:
            longer = f"{lines[-1]}   {item}"
            if self._help[0].width_of(longer) <= width:
                lines[-1] = longer
            else:
                lines.append(item)
        return lines

    def _update_title(self) -> None:
        """Write the turn and the speed."""
        player, turns = self._show.player, self._show.data.timeline.turns
        turn = min(int(player.time) + 1, turns)
        self._title.write(f"Turn {turn} / {turns}   x{player.speed:g}"
                          + ("   muted" if self._show.sounds.muted else ""))

    def _update_list(self) -> None:
        """Write the drone list on its backdrop."""
        show = self._show
        rows, hidden = self._roster.rows(show.player.time)
        self._row_drones = [row.drone for row in rows]
        colors = {"warning": WARNING, "lost": FAILURE}
        self._highlight.place(0, 0, 0, 0)
        left, tall = self._title.x - 0.02, ROW_HEIGHT
        right = left + self._list_width + 0.04
        for index, (words, area) in enumerate(
                zip(self._rows, self._row_areas)):
            if index >= len(rows):
                words.write("")
                area.place(0, 0, 0, 0)
                continue
            row = rows[index]
            color = colors.get(row.state) or show.palette.drone(row.drone)
            if row.drone == show.selected and row.state == "ok":
                color = (1.0, 1.0, 1.0)
            words.write(words.fitted(row.text, self._list_width), color)
            bottom = words.y - 0.015
            area.place(left, right, bottom, bottom + tall)
            if row.drone == show.selected:
                self._highlight.place(left, right, bottom, bottom + tall)
        last = self._rows[0].y - tall * len(rows)
        self._more.place(self._title.x, last)
        self._more.write(f"and {hidden} more" if hidden else "")
        self._backdrop.place(
            left, right, last + (-0.02 if hidden else tall - 0.025),
            self._title.y + 0.065)

    def _update_messages(self) -> None:
        """Explain recent problems, or lines that were skipped."""
        time = self._show.player.time
        lines = self._show.data.timeline.messages(time)
        if not lines and time < self._NOTE_TURNS:
            lines = list(self._show.data.notes)
        if len(lines) > 3:
            lines = lines[-2:] + [f"and {len(lines) - 2} more like these"]
        before = self._messages.text
        self._messages.write("\n".join(
            line if len(line) < 160 else line[:157] + "..."
            for line in lines))
        if before != self._messages.text or not before:
            self._messages.place(0, 0)
            bottom = self._messages.edges()[2]
            self._messages.place(0, self._message_floor - bottom)

    def _update_buttons(self) -> None:
        """Name the buttons after what they would do now."""
        player, pointer = self._show.player, self._show.pointer
        self._buttons["play"].words.write(
            "replay" if player.ended else
            "pause" if player.playing else "play")
        self._buttons["view"].words.write(
            "3D view" if self._show.rig.mode == "top" else "2D view")
        for button in self._buttons.values():
            button.light(pointer is not None and button.panel.contains(
                pointer[0] * self._wide, pointer[1] * self._high))

    def _update_banner(self) -> None:
        """Announce the result at the end and wait for the viewer."""
        if not self._show.player.ended:
            self._banner.write("")
            self._note.write("")
            return
        title, note, mood = banner(self._show.data.verdict)
        self._banner.write(title, {
            "good": SUCCESS, "warning": WARNING, "bad": FAILURE}[mood])
        self._note.write(f"{note}     SPACE or R to replay")
