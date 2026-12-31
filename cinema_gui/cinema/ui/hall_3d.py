"""The 360 degree cinema hall, drawn with the Panda3D library.

How it works:
  1. Every chair, wall and step is a real 3D object in a scene.
  2. A camera travels on a circle around the middle of the hall. Dragging the mouse changes
     its angle (turn and tilt) and the wheel changes its distance. The mouse only sets a goal
     and the camera glides to it, so every movement is soft. "Seat view" moves the middle of
     the circle to one chair and makes the circle so small that you look from that chair.
  3. A click sends an invisible ray from the camera into the scene. The first chair it hits
     is the chair that was clicked.
Walls have only an inner side, so a wall between the camera and the chairs is not drawn.
In Panda3D x goes right, y goes forward (to the screen) and z goes up.
"""
import ctypes
import logging
import math
import sys
import time
import tkinter as tk
from collections.abc import Callable, Iterable
from dataclasses import astuple, dataclass, replace
from typing import Any

from direct.showbase.ShowBase import ShowBase
from panda3d.core import (AmbientLight, AntialiasAttrib, Camera, CardMaker, CollisionBox, CollisionHandlerQueue, CollisionNode, CollisionRay,
                          CollisionTraverser, DirectionalLight, Geom, Point3, GeomNode, GeomTriangles, GeomVertexData,
                          GeomVertexFormat, GeomVertexWriter, NodePath, PerspectiveLens, PointLight, Texture, TextNode, TextureStage,
                          WindowProperties, loadPrcFileData)

from ..models import Show
from ..seat_view import AISLE, EYE_HEIGHT, ROW_DEPTH, SCREEN_BOTTOM, SCREEN_SHAPE, SEAT_WIDTH, STEP, HallSize
from . import artwork, motion, theme

if sys.platform != "win32":             # the picture is placed inside the Tkinter window the Windows way
    raise ImportError("The 3D hall works on Windows only.")

loadPrcFileData("", "print-pipe-types 0\naudio-library-name null\nframebuffer-multisample 1\nmultisamples 4\n"
                    "sync-video 0\nauto-flip 1\nnotify-level-display error\nnotify-level-windisplay error")

Color = tuple[float, float, float, float]
Point = tuple[float, float, float]

# name of the button -> (turn, tilt, distance compared with the size of the hall)
VIEWS = {"Back row": (0, 31, 1.17), "Side": (58, 34, 1.25), "Screen": (180, 31, 1.3), "Top": (0, 82, 1.25)}
CLOSEST, FARTHEST = .3, 1.9                         # zoom limits, compared with the size of the hall
PAN_SECONDS = 22                                    # the poster travels over the screen and back in this time
SCREEN_LIGHTS = 24                                  # how many colours are measured along the poster
WIDE_LENS, SEAT_LENS = 42, 46                       # how much the camera sees, in degrees
TILT_LIMITS = (6, 85)
SEAT_TILT_LIMITS = (-45, 35)
DRAG_START = 5                                      # a mouse move of 5 pixels is a drag, not a click
GLIDE, FOLLOW = .075, .3                            # speed towards the goal: ready-made view, mouse
POP_SECONDS = .45                                   # how long a chair jumps when it is clicked



@dataclass(frozen=True)
class Look:
    """Where the camera is: its angles, its distance, the point it turns around and its lens."""
    turn: float
    tilt: float
    distance: float
    x: float
    y: float
    z: float
    lens: float

    def towards(self, goal: "Look", part: float) -> "Look":
        return Look(*(now + (end - now) * part for now, end in zip(astuple(self), astuple(goal))))

    def is_near(self, goal: "Look") -> bool:
        return all(abs(now - end) < .004 for now, end in zip(astuple(self), astuple(goal)))


_engine: ShowBase | None = None


def engine() -> ShowBase:
    """Panda3D can be started only once, so every hall shares it."""
    global _engine
    if _engine is None:
        _engine = ShowBase(windowType="none")
    return _engine


def rgb(color: str, brightness: float = 1.0) -> Color:
    """Change '#7B2CBF' to the four numbers Panda3D uses."""
    red, green, blue = (int(color[i:i + 2], 16) / 255 * brightness for i in (1, 3, 5))
    return min(red, 1), min(green, 1), min(blue, 1), 1


# ---------- building shapes from triangles ----------
def make_shape(points: list[tuple[Point, Point, Color]], triangles: list[tuple[int, int, int]]) -> NodePath:
    """points holds (position, direction the surface faces, colour)."""
    data = GeomVertexData("shape", GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
    writers = [GeomVertexWriter(data, name) for name in ("vertex", "normal", "color")]
    for position, normal, color in points:
        writers[0].addData3(*position)
        writers[1].addData3(*normal)
        writers[2].addData4(*color)
    lines = GeomTriangles(Geom.UHStatic)
    for corners in triangles:
        lines.addVertices(*corners)
    geom = Geom(data)
    geom.addPrimitive(lines)
    node = GeomNode("shape")
    node.addGeom(geom)
    return NodePath(node)


def make_wall(corners: tuple[Point, Point, Point, Point], colors: tuple[Color, Color]) -> NodePath:
    """A flat wall with a colour change from its first two corners to its last two.

    It can be seen only from the side where the corners go anticlockwise.
    """
    points = [(corner, (0, 0, 1), colors[i > 1]) for i, corner in enumerate(corners)]
    wall = make_shape(points, [(0, 1, 2), (0, 2, 3)])
    wall.setLightOff()
    return wall


def make_cushion(width: float, depth: float, height: float, radius: float, color: Color = (1, 1, 1, 1)) -> NodePath:
    """A box with round edges: a ball that is cut in 8 parts, with the parts moved to the corners."""
    turns = [math.radians(a) for a in (8, 45, 82, 98, 135, 172, 188, 225, 262, 278, 315, 352)]
    tilts = [math.radians(a) for a in (-82, -45, -8, 8, 45, 82)]
    points: list[tuple[Point, Point, Color]] = []
    for tilt in tilts:
        for turn in turns:
            normal = (math.cos(tilt) * math.cos(turn), math.cos(tilt) * math.sin(turn), math.sin(tilt))
            position = tuple(math.copysign(size / 2 - radius, n) + radius * n
                             for n, size in zip(normal, (width, depth, height)))
            points.append((position, normal, color))
    count, triangles = len(turns), []
    for ring in range(len(tilts) - 1):
        for i in range(count):
            a, b = ring * count + i, ring * count + (i + 1) % count
            triangles += [(a, b, b + count), (a, b + count, a + count)]
    for z, first, flip in ((-1, 0, True), (1, len(points) - count, False)):     # close the bottom and top
        points.append(((0, 0, z * height / 2), (0, 0, z), color))
        for i in range(count):
            a, b = first + i, first + (i + 1) % count
            triangles.append((b, a, len(points) - 1) if flip else (a, b, len(points) - 1))
    return make_shape(points, triangles)


class Hall3D(tk.Frame):
    """Drag to turn, use the wheel to zoom, click a chair. Arrow keys and + and - also work.

    It has the same update_seats() method as SeatMap, so the seat screen can use either one.
    """

    COLORS = {"available": theme.SEAT_AVAILABLE, "booked": theme.SEAT_BOOKED,
              "selected": theme.SEAT_SELECTED, "closed": theme.SEAT_CLOSED}

    def __init__(self, parent: Any, show: Show, on_seat: Callable[[str], object],
                 on_hover: Callable[[str | None], object], on_fail: Callable[[], object]) -> None:
        super().__init__(parent, bg=theme.BACKGROUND, width=200, height=200, takefocus=True)
        self._show, self._on_seat, self._on_hover, self._on_fail = show, on_seat, on_hover, on_fail
        hall = show.hall
        size = HallSize(hall)
        self._half_width, self._screen_half = size.half_width, size.screen_half
        self._top, self._screen_top = size.height, size.screen_top
        self._back, self._front = -hall.rows * ROW_DEPTH - .5, 5.5
        self._size = max(self._half_width * 2, self._front - self._back)
        self._chairs: dict[str, NodePath] = {}
        self._status: dict[str, str] = {}
        self._pressed: tuple[int, int] | None = None
        self._dragging = False
        self._hovered: str | None = None
        self._window: Any = None
        self._needs_drawing = True
        self._pops: dict[str, float] = {}               # chair -> the time it started to jump
        self._start = time.perf_counter()
        self._last_frame = self._start
        self.seat_view: str | None = None               # the chair we look from, if any

        engine()
        self._scene = NodePath("hall")
        self._chair_root = self._scene.attachNewNode("chairs")
        self._build_room()
        self._build_screen()
        self._build_steps()
        self._build_chairs()
        self._build_lights()
        self._build_camera()
        self._bind_controls()
        self._timer: str | None = self.after(motion.FRAME_MS, self._tick)

    # ---------- building the hall ----------
    def _build_room(self) -> None:
        half, back, front, top = self._half_width, self._back, self._front, self._top
        low, high, floor = rgb(theme.RAISED, .7), rgb(theme.BACKGROUND, .8), rgb(theme.SIDEBAR, .8)
        for corners, colors in (
                (((-half, back, 0), (-half, front, 0), (-half, front, top), (-half, back, top)), (low, high)),
                (((half, front, 0), (half, back, 0), (half, back, top), (half, front, top)), (low, high)),
                (((half, back, 0), (-half, back, 0), (-half, back, top), (half, back, top)), (low, high)),
                (((-half, front, 0), (half, front, 0), (half, front, top), (-half, front, top)), (low, high)),
                (((-half, front, top), (half, front, top), (half, back, top), (-half, back, top)), (high, floor)),
                (((-half, back, 0), (half, back, 0), (half, front, 0), (-half, front, 0)), (floor, low))):
            make_wall(corners, colors).reparentTo(self._scene)
        for number in range(5):                             # neon lights on the side walls
            y, x, low_z, high_z = back + (front - back) * (number + .5) / 5, half - .03, top * .28, top * .82
            lime, pink = rgb(theme.PRIMARY), rgb(theme.PINK)
            make_wall(((-x, y - .05, low_z), (-x, y + .05, low_z), (-x, y + .05, high_z), (-x, y - .05, high_z)),
                      (lime, lime)).reparentTo(self._scene)
            make_wall(((x, y + .05, low_z), (x, y - .05, low_z), (x, y - .05, high_z), (x, y + .05, high_z)),
                      (pink, pink)).reparentTo(self._scene)

    def _add_box(self, size: Point, position: Point, color: Color, glows: bool = False) -> None:
        box = make_cushion(*size, min(size) * .3, color)
        box.setPos(*position)
        if glows:
            box.setLightOff()
        box.reparentTo(self._scene)

    def _build_screen(self) -> None:
        """The big screen. The poster fills it from edge to edge.

        A poster is tall and the screen is wide, so the picture slowly travels up and down, like the
        camera in a trailer. Nothing is stretched and you see the whole poster.
        """
        half, low, high, y = self._screen_half, SCREEN_BOTTOM, self._screen_top, self._front - .2
        image = artwork.screen_picture(self._show.movie)
        self._visible = min(image.width / image.height / SCREEN_SHAPE, 1)       # the part that fits on the screen
        self._screen_colors = artwork.row_colors(image, SCREEN_LIGHTS)
        texture = Texture("screen")
        texture.setup2dTexture(image.width, image.height, Texture.TUnsignedByte, Texture.FRgb)
        texture.setMinfilter(Texture.FTLinearMipmapLinear)
        texture.setAnisotropicDegree(8)
        texture.setRamImageAs(image.transpose(artwork.Image.Transpose.FLIP_TOP_BOTTOM).tobytes(), "RGB")
        for border, distance in ((.08, .02), (0, 0)):       # a white card behind the picture is the frame
            card = CardMaker("screen")
            card.setFrame(-half - border, half + border, low - border, high + border)
            screen = self._scene.attachNewNode(card.generate())
            screen.setPos(0, y + distance, 0)
            screen.setLightOff()
        screen.setTexture(texture)
        self._screen = screen
        self._screen_light = PointLight("light of the movie")
        self._screen_light.setAttenuation((.55, 0, .006))
        lamp = self._scene.attachNewNode(self._screen_light)
        lamp.setPos(0, y - 1.5, (low + high) / 2)
        self._scene.setLight(lamp)
        self._play_movie(0)

    def _play_movie(self, seconds: float) -> None:
        """Move the picture on the screen and let its colours shine on the chairs."""
        place = motion.wave(seconds + PAN_SECONDS * .1, PAN_SECONDS) if motion.enabled else .35
        bottom = (1 - self._visible) * (1 - place)
        self._screen.setTexScale(TextureStage.getDefault(), 1, self._visible)
        self._screen.setTexOffset(TextureStage.getDefault(), 0, bottom)
        row = (1 - bottom - self._visible / 2) * (len(self._screen_colors) - 1)
        first = int(row)
        second = min(first + 1, len(self._screen_colors) - 1)
        strength = 1.1 + .16 * motion.wave(seconds, 2.3) + .1 * motion.wave(seconds, .9)
        self._screen_light.setColor((*(strength * (a + (b - a) * (row - first)) for a, b in zip(
            self._screen_colors[first], self._screen_colors[second])), 1))

    def _build_steps(self) -> None:
        """Every row stands one step higher than the row in front of it."""
        hall = self._show.hall
        width = self._half_width * 2 - .1
        for row in range(hall.rows):
            height, y = row * STEP + .06, -(row + .5) * ROW_DEPTH
            self._add_box((width, ROW_DEPTH, height), (0, y, height / 2 - .05),
                          rgb(theme.RAISED, .5 if row % 2 else .7))
            is_vip = hall.is_vip(hall.seats[row * hall.cols])
            self._add_box((width, .05, .04), (0, y + ROW_DEPTH / 2, height - .04),
                          rgb(theme.PINK if is_vip else theme.ACCENT), glows=True)

    def _build_chairs(self) -> None:
        """The padding of each chair can change colour. The frames and numbers never change."""
        hall = self._show.hall
        padding, frame = self._make_padding(), self._make_frame()
        fixed = self._scene.attachNewNode("frames")
        for index, seat in enumerate(hall.seats):
            row, col = divmod(index, hall.cols)
            x = (col - (hall.cols - 1) / 2) * SEAT_WIDTH + (AISLE / 2 if col >= hall.cols // 2 else -AISLE / 2)
            position = (x, -(row + .5) * ROW_DEPTH, row * STEP)
            chair = padding.copyTo(self._chair_root)
            chair.setPos(*position)
            chair.setTag("seat", seat)
            target = CollisionNode("click area")                # two invisible boxes: the back and the seat
            target.addSolid(CollisionBox(Point3(-.38, -.45, .4), Point3(.38, -.22, 1.22)))
            target.addSolid(CollisionBox(Point3(-.38, -.3, .3), Point3(.38, .42, .57)))
            chair.attachNewNode(target)
            self._chairs[seat] = chair
            frame.copyTo(fixed).setPos(*position)
            for turn, y in ((0, -.455), (180, -.225)):          # the number, on both sides of the head rest
                label = TextNode(seat)
                label.setText(seat)
                label.setAlign(TextNode.ACenter)
                label.setTextColor(1, 1, 1, 1)
                number = fixed.attachNewNode(label.generate())
                number.setScale(.2)
                number.setH(turn)
                number.setPos(x, position[1] + y, position[2] + 1.02)
                number.setLightOff()
        fixed.flattenStrong()                                   # one object is much faster than hundreds

    @staticmethod
    def _make_padding() -> NodePath:
        parts = NodePath("padding")
        for size, position, radius in (((.72, .7, .2), (0, .05, .45), .09), ((.72, .18, .62), (0, -.33, .74), .08),
                                       ((.62, .2, .24), (0, -.34, 1.08), .09)):
            part = make_cushion(*size, radius)
            part.setPos(*position)
            part.reparentTo(parts)
        parts.flattenStrong()
        return parts

    @staticmethod
    def _make_frame() -> NodePath:
        parts, dark = NodePath("frame"), rgb("#2A2338")
        for size, position, radius in (((.13, .66, .1), (-.44, .03, .72), .045), ((.13, .66, .1), (.44, .03, .72), .045),
                                       ((.08, .5, .66), (-.44, 0, .36), .035), ((.08, .5, .66), (.44, 0, .36), .035),
                                       ((.5, .4, .3), (0, 0, .2), .05)):
            part = make_cushion(*size, radius, dark)
            part.setPos(*position)
            part.reparentTo(parts)
        parts.flattenStrong()
        return parts

    def _build_lights(self) -> None:
        soft = AmbientLight("soft")
        soft.setColor((.44, .4, .52, 1))
        self._scene.setLight(self._scene.attachNewNode(soft))
        for turn, strength in ((25, .55), (205, .34)):          # lamps on the ceiling, from both sides
            lamp = DirectionalLight("lamp")
            lamp.setColor((strength, strength * .95, strength, 1))
            node = self._scene.attachNewNode(lamp)
            node.setHpr(turn, -55, 0)
            self._scene.setLight(node)
        self._scene.setAntialias(AntialiasAttrib.MMultisample)

    def _build_camera(self) -> None:
        """The camera is fixed to a point in the middle of the hall, like a ball on a stick."""
        self._middle = self._scene.attachNewNode("middle")
        self._lens = PerspectiveLens()
        self._lens.setNearFar(.2, 200)
        self._camera = self._middle.attachNewNode(Camera("camera", self._lens))
        self._goal = self._room_look("Back row")
        # The visit starts high at the side of the hall and glides to the back row.
        self._now = replace(self._goal, turn=-75, tilt=58, distance=1.7) if motion.enabled else self._goal
        self._speed = GLIDE
        self._place_camera()

    def _room_look(self, view: str) -> Look:
        return Look(*VIEWS[view], 0, (self._back + self._front) / 2 - .6, self._top * .24, WIDE_LENS)

    @property
    def turn(self) -> float:
        return self._now.turn

    @property
    def tilt(self) -> float:
        return self._now.tilt

    @property
    def distance(self) -> float:
        return self._now.distance

    # ---------- the window that shows the picture ----------
    def _open_window(self, width: int, height: int) -> None:
        place = WindowProperties()
        place.setParentWindow(self.winfo_id())
        place.setOrigin(0, 0)
        place.setSize(width, height)
        self._window = engine().openWindow(props=place, type="onscreen", makeCamera=False)
        self._window.setClearColor(rgb(theme.BACKGROUND, .5))
        self._window.makeDisplayRegion().setCamera(self._camera)
        engine().graphicsEngine.openWindows()
        # Windows sends the mouse to Tkinter when the inner window is switched off for input.
        ctypes.windll.user32.EnableWindow(self._window.getWindowHandle().getIntHandle(), False)

    def _on_resize(self, event: tk.Event) -> None:
        if event.width < 40 or event.height < 40:
            return
        self._lens.setAspectRatio(event.width / event.height)
        self._place_camera()
        try:
            if self._window is None:
                self._open_window(event.width, event.height)
            else:
                size = WindowProperties()
                size.setOrigin(0, 0)
                size.setSize(event.width, event.height)
                self._window.requestProperties(size)
        except Exception:                   # Panda3D raises a plain Exception when 3D is not available
            logging.exception("The 3D hall could not be opened")
            self.after_idle(self._on_fail)
            return
        self._needs_drawing = True

    def _tick(self) -> None:
        """Runs about 60 times a second. It draws only when something has changed."""
        now = time.perf_counter()
        frames = min((now - self._last_frame) * 60, 4)          # after a slow moment, move further at once
        self._last_frame = now
        if self._window is not None and self.winfo_viewable():
            if self._now != self._goal:
                part = 1 - (1 - self._speed) ** frames
                self._now = self._now.towards(self._goal, part if motion.enabled else 1)
                if self._now.is_near(self._goal):
                    self._now = self._goal
                self._place_camera()
            self._move_chairs(now)
            if motion.enabled:
                self._play_movie(now - self._start)
                self.redraw()
            if self._needs_drawing:
                engine().graphicsEngine.renderFrame()
                self._needs_drawing = False
        self._timer = self.after(motion.next_frame(now), self._tick)

    def _move_chairs(self, now: float) -> None:
        """A chair that was just clicked grows and swings back to its size."""
        for seat, started in tuple(self._pops.items()):
            part = (now - started) / POP_SECONDS
            size = 1.0
            if part < 1 and motion.enabled:
                size += .3 * math.sin(part * math.pi * 2.5) * (1 - part)
            else:
                self._pops = {other: start for other, start in self._pops.items() if other != seat}
            self._chairs[seat].setScale(size)
            self.redraw()

    def redraw(self) -> None:
        self._needs_drawing = True

    def destroy(self) -> None:
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = None
        if self._window is not None:
            engine().closeWindow(self._window)
            self._window = None
        self._scene.removeNode()
        super().destroy()

    # ---------- moving the camera ----------
    def _place_camera(self) -> None:
        look = self._now
        self._lens.setMinFov(look.lens)
        self._middle.setPos(look.x, look.y, look.z)
        self._middle.setHpr(look.turn, -look.tilt, 0)
        narrow = max(1.0, 1.55 / self._lens.getAspectRatio())       # step back when the window is narrow
        self._camera.setPos(0, -look.distance * self._size * narrow, 0)
        self.redraw()

    def _glide_to(self, look: Look) -> None:
        """Take the shorter way round."""
        turn = self._now.turn + (look.turn - self._now.turn + 180) % 360 - 180
        self._goal, self._speed = replace(look, turn=turn), GLIDE

    def look(self, view: str) -> None:
        """Glide to one of the ready-made views."""
        self.seat_view = None
        self._glide_to(self._room_look(view))

    def sit_in(self, seat: str) -> None:
        """Glide into a chair and look at the screen from there."""
        self.seat_view = seat
        x, y, z = self._chairs[seat].getPos()
        ahead, side, up = self._front - y, -x, self._top / 2 - z - EYE_HEIGHT
        turn = -math.degrees(math.atan2(side, ahead)) * .9      # nearly the middle of the screen
        self._glide_to(Look(turn, -math.degrees(math.atan2(up, ahead)) * .8, 0, x, y + .15, z + EYE_HEIGHT, SEAT_LENS))

    def rotate(self, turn: float, tilt: float) -> None:
        low, high = SEAT_TILT_LIMITS if self.seat_view else TILT_LIMITS
        self._goal = replace(self._goal, turn=self._goal.turn + turn,
                             tilt=min(max(self._goal.tilt + tilt, low), high))
        self._speed = FOLLOW

    def zoom(self, factor: float) -> None:
        if self.seat_view:                      # from a chair, zooming changes the lens
            self._goal = replace(self._goal, lens=min(max(self._goal.lens * factor, 25), 80))
        else:
            self._goal = replace(self._goal, distance=min(max(self._goal.distance * factor, CLOSEST), FARTHEST))
        self._speed = FOLLOW * .6

    # ---------- mouse and keyboard ----------
    def _bind_controls(self) -> None:
        self.bind("<Configure>", self._on_resize)
        self.bind("<Expose>", lambda _event: self.redraw())
        self.bind("<Map>", lambda _event: self.redraw())
        for button in (1, 2, 3):                # every mouse button can turn the hall, the left one also selects
            self.bind(f"<ButtonPress-{button}>", self._on_press)
            self.bind(f"<B{button}-Motion>", self._on_drag)
            self.bind(f"<ButtonRelease-{button}>", self._on_release)
        self.bind("<Motion>", lambda event: self._hover(self.seat_at(event.x, event.y)))
        self.bind("<Leave>", lambda _event: self._hover(None))
        self.bind("<MouseWheel>", lambda event: self.zoom(.9 if event.delta > 0 else 1.1))
        for key, turn, tilt in (("Left", 6, 0), ("Right", -6, 0), ("Up", 0, 4), ("Down", 0, -4)):
            self.bind(f"<{key}>", lambda _event, by=(turn, tilt): self.rotate(*by))
        for key, factor in (("plus", .9), ("equal", .9), ("KP_Add", .9), ("minus", 1.1), ("KP_Subtract", 1.1)):
            self.bind(f"<{key}>", lambda _event, by=factor: self.zoom(by))

    def _on_press(self, event: tk.Event) -> None:
        self.focus_set()
        self._pressed = (event.x, event.y)
        self._dragging = False
        self._throw = (0.0, 0.0, 0.0)

    def _on_drag(self, event: tk.Event) -> None:
        if self._pressed is None:
            return
        right, down = event.x - self._pressed[0], event.y - self._pressed[1]
        if not self._dragging:
            if math.hypot(right, down) < DRAG_START:
                return
            self._hover(None)
            self.configure(cursor="fleur")
        self._dragging = True
        self._pressed = (event.x, event.y)
        # A drag over the whole width of the picture turns the hall by 220 degrees, on every screen size.
        degrees = (75 if self.seat_view else 220) / max(self.winfo_width(), 1)
        turn, tilt = -right * degrees, down * degrees * .7
        if self.seat_view:                      # turning your head goes the other way
            turn, tilt = -turn, -tilt
        self._throw = (turn, tilt, time.perf_counter())
        self.rotate(turn, tilt)

    def _on_release(self, event: tk.Event) -> None:
        was_click = self._pressed is not None and not self._dragging
        self._pressed = None
        self.configure(cursor="")
        if self._dragging and motion.enabled and time.perf_counter() - self._throw[2] < .06:
            self.rotate(self._throw[0] * 7, self._throw[1] * 4)     # let go while moving: the hall turns on
            self._speed = GLIDE
        self._dragging = False
        seat = self.seat_at(event.x, event.y) if was_click and event.num == 1 else None
        if seat:
            self._on_seat(seat)

    def seat_at(self, x: int, y: int) -> str | None:
        """Send a ray from the camera through this pixel and return the first chair it hits."""
        ray = CollisionRay()
        ray.setFromLens(self._camera.node(), 2 * x / max(self.winfo_width(), 1) - 1,
                        1 - 2 * y / max(self.winfo_height(), 1))
        ray_node = CollisionNode("mouse")
        ray_node.addSolid(ray)
        path = self._camera.attachNewNode(ray_node)
        hits, finder = CollisionHandlerQueue(), CollisionTraverser()
        finder.addCollider(path, hits)
        finder.traverse(self._chair_root)
        hits.sortEntries()                  # nearest first, measured from the camera, so before removing the ray
        path.removeNode()
        return hits.getEntry(0).getIntoNodePath().getNetTag("seat") if hits.getNumEntries() else None

    # ---------- seat colours ----------
    def update_seats(self, booked: Iterable[str], closed: Iterable[str], selected: Iterable[str] = ()) -> None:
        before = self._status
        self._status = {seat: "available" for seat in self._show.hall.seats}
        for seats, status in ((booked, "booked"), (closed, "closed"), (selected, "selected")):
            self._status.update({seat: status for seat in seats})
        for seat in self._chairs:
            if before.get(seat) != self._status[seat]:
                self._paint(seat)
                if before:
                    self._pops = {**self._pops, seat: time.perf_counter()}

    def _paint(self, seat: str) -> None:
        color = self.COLORS[self._status.get(seat, "available")]
        self._chairs[seat].setColorScale(*rgb(color, 1.35 if seat == self._hovered else 1.0))
        self.redraw()

    def _hover(self, seat: str | None) -> None:
        if seat == self._hovered:
            return
        old, self._hovered = self._hovered, seat
        for changed in (old, seat):
            if changed:
                self._paint(changed)
        self.configure(cursor="hand2" if seat else "")
        self._on_hover(seat)
