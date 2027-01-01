# Miller Lab 2.9
# Interactive Crystallography Learning App
# Pydroid 3 + Kivy

import math
from fractions import Fraction

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Line, Mesh, Ellipse, Rectangle
from kivy.metrics import dp
from kivy.utils import platform
from kivy.properties import NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner

Window.clearcolor = (0.035, 0.052, 0.082, 1)

AXIS_COLORS = {
    "X": (1.0, 0.30, 0.34, 1.0),
    "Y": (0.30, 0.92, 0.40, 1.0),
    "Z": (0.32, 0.64, 1.0, 1.0),
}


def lcm(a, b):
    return abs(a * b) // math.gcd(a, b) if a and b else 0


def parse_number(value):
    """Parse an integer or decimal; 'in' is the infinity/zero model value."""
    text = str(value).strip().lower().replace(",", ".")
    if not text:
        raise ValueError("Please enter a number in every field.")
    if text in ("in", "inf", "infinity", "∞"):
        return 0.0
    number = float(text)
    if not math.isfinite(number):
        raise ValueError("Values must be finite numbers.")
    return number


def fmt_number(value):
    value = float(value)
    if abs(value) < 1e-10:
        return "0"
    if abs(value - round(value)) < 1e-10:
        return str(int(round(value)))
    return f"{value:.6g}"


def miller_from_intercepts(values):
    reciprocals = []

    for value in values:
        s = str(value).strip().lower()

        if s in ("inf", "infinity", "∞", "infinite"):
            reciprocals.append(Fraction(0, 1))
        else:
            v = float(s)

            if abs(v) < 1e-12:
                raise ValueError("An intercept cannot be zero.")

            reciprocals.append(
                Fraction(1 / v).limit_denominator(1000)
            )

    common_den = 1

    for f in reciprocals:
        common_den = lcm(common_den, f.denominator)

    ints = [int(f * common_den) for f in reciprocals]

    g = 0

    for n in ints:
        g = math.gcd(g, abs(n))

    if g:
        ints = [n // g for n in ints]

    return tuple(ints)


def fmt_indices(values, left="(", right=")"):
    parts = []

    for n in values:
        shown = fmt_number(abs(n)) if n < 0 else fmt_number(n)
        # Combining overline places one bar directly above a negative index.
        parts.append((shown + "\u0305") if n < 0 else shown)

    return left + " ".join(parts) + right


class MillerIndexDisplay(Widget):
    """Draw Miller indices and true overlines with Kivy Canvas."""

    def __init__(self, values, **kwargs):
        super().__init__(**kwargs)
        self.values = tuple(int(v) for v in values)
        self.bind(pos=self.redraw, size=self.redraw)
        Clock.schedule_once(self.redraw, 0)

    def redraw(self, *_):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return

        font_size = dp(25)
        color = (0.35, 1.0, 0.65, 1.0)
        pieces = []

        def make_piece(text):
            label = CoreLabel(text=text, font_size=font_size, color=color)
            label.refresh()
            return label.texture

        pieces.append((make_piece("("), False))
        for i, value in enumerate(self.values):
            if i:
                pieces.append((make_piece("  "), False))
            pieces.append((make_piece(str(abs(value)) if value < 0 else str(value)), value < 0))
        pieces.append((make_piece(")"), False))

        gap = dp(1)
        total_width = sum(tex.width for tex, _ in pieces) + gap * (len(pieces) - 1)
        x = self.x + (self.width - total_width) / 2
        y = self.y + (self.height - max(tex.height for tex, _ in pieces)) / 2

        with self.canvas:
            for texture, overline in pieces:
                Color(1, 1, 1, 1)
                Rectangle(texture=texture, pos=(x, y), size=texture.size)
                if overline:
                    Color(*color)
                    bar_y = y + texture.height + dp(2)
                    Line(points=[x - dp(1), bar_y, x + texture.width + dp(1), bar_y], width=dp(1.4))
                x += texture.width + gap


class CrystalView(Widget):

    yaw = NumericProperty(-2.70)
    pitch = NumericProperty(-0.50)
    mode = StringProperty("Plane")

    h = NumericProperty(1)
    k = NumericProperty(1)
    l = NumericProperty(1)

    plane_view_mode = StringProperty("Outside")
    zoom = NumericProperty(1.0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self._last_touch = None

        self.bind(
            pos=self.redraw,
            size=self.redraw,
            yaw=self.redraw,
            pitch=self.redraw,
            mode=self.redraw,
            h=self.redraw,
            k=self.redraw,
            l=self.redraw,
            plane_view_mode=self.redraw,
            zoom=self.redraw
        )

        Clock.schedule_once(self.redraw, 0)

    def rotate_view(self, dx, dy):
        self.yaw += dx * 0.13
        self.pitch = max(
            -1.35,
            min(1.35, self.pitch + dy * 0.13)
        )

    def reset_view(self):
        self.yaw = -2.70
        self.pitch = -0.50
        self.zoom = 1.0

    def zoom_in(self):
        self.zoom = min(3.0, self.zoom * 1.20)

    def zoom_out(self):
        self.zoom = max(0.45, self.zoom / 1.20)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._last_touch = touch.pos
            touch.grab(self)
            return True

        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self and self._last_touch:

            dx = touch.x - self._last_touch[0]
            dy = touch.y - self._last_touch[1]

            self.yaw += dx * 0.009

            self.pitch = max(
                -1.35,
                min(1.35, self.pitch + dy * 0.009)
            )

            self._last_touch = touch.pos

            return True

        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self._last_touch = None
            return True

        return super().on_touch_up(touch)

    # -------------------------------------------------
    # 3D PROJECTION
    # -------------------------------------------------

    def project(self, p, cx, cy, scale):

        x, y, z = (
            p[0] - 0.5,
            p[1] - 0.5,
            p[2] - 0.5
        )

        cyaw = math.cos(self.yaw)
        syaw = math.sin(self.yaw)

        cp = math.cos(self.pitch)
        sp = math.sin(self.pitch)

        xr = x * cyaw - y * syaw
        yr = x * syaw + y * cyaw

        yp = yr * cp - z * sp

        return (
            cx + xr * scale,
            cy + yp * scale
        )

    # -------------------------------------------------
    # POLYGON SORTING
    # -------------------------------------------------

    def sort_polygon(self, points, normal):

        if len(points) < 3:
            return points

        center = tuple(
            sum(p[i] for p in points) / len(points)
            for i in range(3)
        )

        norm = math.sqrt(
            sum(value * value for value in normal)
        )

        if norm < 1e-12:
            return points

        normal = tuple(
            value / norm for value in normal
        )

        ref = (
            (1, 0, 0)
            if abs(normal[0]) < 0.8
            else (0, 1, 0)
        )

        u = (
            normal[1] * ref[2] - normal[2] * ref[1],
            normal[2] * ref[0] - normal[0] * ref[2],
            normal[0] * ref[1] - normal[1] * ref[0]
        )

        un = math.sqrt(sum(value * value for value in u))

        if un < 1e-12:
            return points

        u = tuple(value / un for value in u)

        v = (
            normal[1] * u[2] - normal[2] * u[1],
            normal[2] * u[0] - normal[0] * u[2],
            normal[0] * u[1] - normal[1] * u[0]
        )

        points.sort(
            key=lambda p: math.atan2(
                sum(
                    (p[i] - center[i]) * v[i]
                    for i in range(3)
                ),
                sum(
                    (p[i] - center[i]) * u[i]
                    for i in range(3)
                )
            )
        )

        return points

    # -------------------------------------------------
    # OUTSIDE MODE
    # Direct axis intercepts:
    # h=2 means X intercept is 2, not 1/2.
    # -------------------------------------------------

    def plane_polygon_outside(self, h, k, l):

        values = (h, k, l)

        if h == 0 and k == 0 and l == 0:
            return []

        intercepts = []

        for axis, value in enumerate(values):
            if value != 0:
                point = [0.0, 0.0, 0.0]
                point[axis] = float(value)
                intercepts.append(tuple(point))

        # Keep the plane's parallel directions the same size as the
        # unit cube (0..1), instead of drawing a huge square around it.
        if len(intercepts) == 3:
            points = intercepts

        elif len(intercepts) == 2:
            missing_axis = values.index(0)
            a, b = intercepts
            offset = [0.0, 0.0, 0.0]
            offset[missing_axis] = 1.0

            points = [
                a,
                b,
                tuple(b[i] + offset[i] for i in range(3)),
                tuple(a[i] + offset[i] for i in range(3))
            ]

        else:
            active_axis = next(
                i for i, value in enumerate(values)
                if value != 0
            )
            other_axes = [i for i in range(3) if i != active_axis]
            intercept = float(values[active_axis])
            points = []

            for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = [0.0, 0.0, 0.0]
                point[active_axis] = intercept
                point[other_axes[0]] = float(a)
                point[other_axes[1]] = float(b)
                points.append(tuple(point))

        normal = (
            0.0 if h == 0 else 1.0 / h,
            0.0 if k == 0 else 1.0 / k,
            0.0 if l == 0 else 1.0 / l
        )

        return self.sort_polygon(points, normal)

    # -------------------------------------------------
    # INSIDE MODE
    # Plane clipped to unit cube using direct intercepts.
    # Equation: x/h + y/k + z/l = 1
    # A zero index means parallel to that axis.
    # -------------------------------------------------

    def plane_polygon_inside(self, h, k, l):

        if h == 0 and k == 0 and l == 0:
            return []

        # Direct intercept convention: x/h + y/k + z/l = 1.
        # A zero value means the plane is parallel to that axis.
        coefficients = (
            0.0 if h == 0 else 1.0 / float(h),
            0.0 if k == 0 else 1.0 / float(k),
            0.0 if l == 0 else 1.0 / float(l)
        )

        vertices = [
            (0.0, 0.0, 0.0), (1.0, 0.0, 0.0),
            (0.0, 1.0, 0.0), (1.0, 1.0, 0.0),
            (0.0, 0.0, 1.0), (1.0, 0.0, 1.0),
            (0.0, 1.0, 1.0), (1.0, 1.0, 1.0)
        ]

        edges = (
            (0, 1), (0, 2), (0, 4), (1, 3),
            (1, 5), (2, 3), (2, 6), (3, 7),
            (4, 5), (4, 6), (5, 7), (6, 7)
        )

        def value(point):
            return (
                coefficients[0] * point[0]
                + coefficients[1] * point[1]
                + coefficients[2] * point[2]
                - 1.0
            )

        points = []

        def add_unique(point):
            for old in points:
                if sum((point[i] - old[i]) ** 2 for i in range(3)) < 1e-12:
                    return
            points.append(tuple(float(v) for v in point))

        for ia, ib in edges:
            a, b = vertices[ia], vertices[ib]
            fa, fb = value(a), value(b)

            # Include vertices lying exactly on the plane. This also
            # handles planes coincident with a cube edge or face.
            if abs(fa) < 1e-9:
                add_unique(a)
            if abs(fb) < 1e-9:
                add_unique(b)

            if fa * fb < -1e-12:
                t = fa / (fa - fb)
                point = tuple(
                    a[i] + t * (b[i] - a[i]) for i in range(3)
                )
                add_unique(point)

        if len(points) < 3:
            return []

        return self.sort_polygon(points, coefficients)

    # -------------------------------------------------
    # SELECT PLANE DISPLAY MODE
    # -------------------------------------------------

    def plane_polygon(self, h, k, l):

        if self.plane_view_mode == "Inside":

            return self.plane_polygon_inside(h, k, l)

        return self.plane_polygon_outside(h, k, l)

    # -------------------------------------------------
    # DRAWING HELPERS
    # -------------------------------------------------

    def _draw_polygon(self, points, cx, cy, scale, rgba):

        projected = [
            self.project(p, cx, cy, scale)
            for p in points
        ]

        if len(projected) < 3:
            return

        vertices = []

        for px, py in projected:
            vertices.extend([px, py, 0, 0])

        Color(*rgba)

        Mesh(
            vertices=vertices,
            indices=list(range(len(projected))),
            mode="triangle_fan"
        )

    def _draw_text(self, text, x, y, rgba, font_size=13):

        label = CoreLabel(
            text=text,
            font_size=dp(font_size),
            color=rgba
        )

        label.refresh()

        texture = label.texture

        Color(1, 1, 1, 1)

        Rectangle(
            texture=texture,
            pos=(
                x - texture.size[0] / 2,
                y - texture.size[1] / 2
            ),
            size=texture.size
        )

    def draw_axis(self, origin, end, name, color,
                  cx, cy, scale, font_size=15):

        pe = self.project(end, cx, cy, scale)

        Color(*color)

        Line(
            points=[
                origin[0], origin[1],
                pe[0], pe[1]
            ],
            width=dp(2.8)
        )

        Ellipse(
            pos=(
                pe[0] - dp(3.5),
                pe[1] - dp(3.5)
            ),
            size=(dp(7), dp(7))
        )

        self._draw_text(
            name,
            pe[0] + dp(13),
            pe[1] + dp(11),
            color,
            font_size
        )

    # -------------------------------------------------
    # MAIN REDRAW
    # -------------------------------------------------

    def redraw(self, *args):

        self.canvas.clear()

        if self.width <= 1 or self.height <= 1:
            return

        with self.canvas:

            Color(0.035, 0.052, 0.082, 1)

            Rectangle(
                pos=self.pos,
                size=self.size
            )

            Color(0.10, 0.17, 0.25, 0.65)

            Line(
                rectangle=(
                    self.x + dp(5),
                    self.y + dp(5),
                    max(0, self.width - dp(10)),
                    max(0, self.height - dp(10))
                ),
                width=0.8
            )

            cx = self.center_x
            cy = self.center_y

            if (
                self.mode == "Plane"
                and self.plane_view_mode == "Outside"
            ):
                # Keep extended intercepts visible when an axis
                # intercept is farther than one unit from origin.
                max_intercept = max(
                    abs(self.h),
                    abs(self.k),
                    abs(self.l),
                    1
                )
                scale_factor = 0.37 / max_intercept
            else:
                scale_factor = 0.37

            scale = min(
                self.width,
                self.height
            ) * scale_factor * self.zoom

            verts = [
                (x, y, z)
                for x in (0, 1)
                for y in (0, 1)
                for z in (0, 1)
            ]

            edges = []

            for i, a in enumerate(verts):

                for b in verts[i+1:]:

                    if sum(
                        a[j] != b[j]
                        for j in range(3)
                    ) == 1:

                        edges.append((a, b))

            faces = [
                [(0,0,0),(1,0,0),(1,1,0),(0,1,0)],
                [(0,0,1),(1,0,1),(1,1,1),(0,1,1)],
                [(0,0,0),(1,0,0),(1,0,1),(0,0,1)],
                [(0,1,0),(1,1,0),(1,1,1),(0,1,1)],
                [(0,0,0),(0,1,0),(0,1,1),(0,0,1)],
                [(1,0,0),(1,1,0),(1,1,1),(1,0,1)]
            ]

            for face in faces:

                self._draw_polygon(
                    face,
                    cx,
                    cy,
                    scale,
                    (0.12, 0.23, 0.34, 0.10)
                )

            if self.mode == "Plane":

                poly = self.plane_polygon(
                    self.h,
                    self.k,
                    self.l
                )

                if len(poly) >= 3:

                    self._draw_polygon(
                        poly,
                        cx,
                        cy,
                        scale,
                        (0.08, 0.72, 0.95, 0.34)
                    )

                    projected = [
                        self.project(p, cx, cy, scale)
                        for p in poly
                    ]

                    Color(0.20, 0.88, 1.0, 1)

                    Line(
                        points=[
                            v
                            for p in projected
                            for v in p
                        ] + list(projected[0]),
                        width=dp(2.0),
                        close=True
                    )

                elif self.plane_view_mode == "Inside":
                    self._draw_text(
                        "Plane does not intersect the unit cube",
                        cx,
                        self.y + dp(22),
                        (1.0, 0.72, 0.35, 1.0),
                        11
                    )

            else:

                u = self.h
                v = self.k
                w = self.l

                m = max(
                    abs(u),
                    abs(v),
                    abs(w),
                    1
                )

                start = (0.5, 0.5, 0.5)

                end = (
                    0.5 + 0.48*u/m,
                    0.5 + 0.48*v/m,
                    0.5 + 0.48*w/m
                )

                p1 = self.project(start, cx, cy, scale)
                p2 = self.project(end, cx, cy, scale)

                Color(1.0, 0.58, 0.18, 1)

                Line(
                    points=[
                        p1[0], p1[1],
                        p2[0], p2[1]
                    ],
                    width=dp(3)
                )

                ang = math.atan2(
                    p2[1]-p1[1],
                    p2[0]-p1[0]
                )

                for da in (-0.45, 0.45):

                    qx = p2[0] - dp(13)*math.cos(ang+da)
                    qy = p2[1] - dp(13)*math.sin(ang+da)

                    Line(
                        points=[
                            p2[0], p2[1],
                            qx, qy
                        ],
                        width=dp(2)
                    )

            for a, b in edges:

                pa = self.project(a, cx, cy, scale)
                pb = self.project(b, cx, cy, scale)

                Color(0.66, 0.78, 0.93, 0.88)

                Line(
                    points=[
                        pa[0], pa[1],
                        pb[0], pb[1]
                    ],
                    width=dp(1.25)
                )

            origin = self.project(
                (0, 0, 0),
                cx,
                cy,
                scale
            )

            # AXES: keep positive directions visible at all times.
            # If an intercept is negative, draw an additional negative
            # axis segment instead of replacing/hiding the positive one.
            axis_indices = (
                self.h,
                self.k,
                self.l
            )

            axis_names = ("X", "Y", "Z")
            axis_colors = (
                AXIS_COLORS["X"],
                AXIS_COLORS["Y"],
                AXIS_COLORS["Z"]
            )

            max_index = max(abs(value) for value in axis_indices)
            parallel_axis_length = max(1.24, max_index * 1.2)

            for axis_number, value in enumerate(axis_indices):

                if (
                    self.mode == "Plane"
                    and self.plane_view_mode == "Outside"
                    and value == 0
                ):
                    positive_distance = parallel_axis_length
                elif (
                    self.mode == "Plane"
                    and self.plane_view_mode == "Outside"
                    and value > 0
                ):
                    positive_distance = max(1.24, value)
                else:
                    positive_distance = 1.24

                positive_end = [0.0, 0.0, 0.0]
                positive_end[axis_number] = positive_distance

                self.draw_axis(
                    origin,
                    tuple(positive_end),
                    axis_names[axis_number],
                    axis_colors[axis_number],
                    cx, cy, scale, 15
                )

                # Draw the negative branch as a second axis when needed.
                if (
                    self.mode == "Plane"
                    and self.plane_view_mode == "Outside"
                    and value < 0
                ):
                    negative_end = [0.0, 0.0, 0.0]
                    negative_end[axis_number] = value

                    self.draw_axis(
                        origin,
                        tuple(negative_end),
                        "-" + axis_names[axis_number],
                        axis_colors[axis_number],
                        cx, cy, scale, 14
                    )

            for vertex in verts:

                px, py = self.project(
                    vertex,
                    cx,
                    cy,
                    scale
                )

                Color(0.82, 0.90, 1.0, 0.95)

                Ellipse(
                    pos=(
                        px-dp(2),
                        py-dp(2)
                    ),
                    size=(dp(4), dp(4))
                )


class MillerLabApp(App):

    def build(self):

        self.title = "Miller Lab"

        # Give desktop builds a comfortable starting window.
        # Android/iOS keep their native screen-sized behavior.
        if platform in ("win", "linux", "macosx"):
            Window.size = (1200, 800)

        self.root_box = BoxLayout(
            orientation="vertical",
            padding=dp(8),
            spacing=dp(7)
        )

        self.make_header()

        self.body = BoxLayout(
            orientation="vertical"
        )

        self.root_box.add_widget(self.body)

        self.show_page("Explorer")

        return self.root_box

    def make_header(self):

        header = BoxLayout(
            size_hint_y=None,
            height=dp(48),
            spacing=dp(6)
        )

        title = Label(
            text="[b]MILLER LAB[/b]",
            markup=True,
            font_size="21sp",
            halign="left"
        )

        title.bind(
            size=lambda inst, val:
            setattr(inst, "text_size", val)
        )

        header.add_widget(title)

        self.root_box.add_widget(header)

        nav = BoxLayout(
            size_hint_y=None,
            height=dp(42),
            spacing=dp(6)
        )

        self.miller_nav_button = Button(
            text="Calculate Miller Indices",
            font_size="12sp",
            background_normal="",
            background_color=(0.12, 0.42, 0.32, 1)
        )
        self.miller_nav_button.bind(
            on_release=lambda *_: self.open_miller_calculator()
        )
        nav.add_widget(self.miller_nav_button)

        self.calc_nav_button = Button(
            text="Cross Product Calculator",
            font_size="12sp",
            background_normal="",
            background_color=(0.12, 0.35, 0.52, 1)
        )
        self.calc_nav_button.bind(
            on_release=lambda *_: self.show_page("CrossProduct")
        )
        nav.add_widget(self.calc_nav_button)

        self.root_box.add_widget(nav)

    def clear_body(self):
        self.body.clear_widgets()

    def make_label(
        self,
        text,
        size=14,
        color=(0.9, 0.94, 1, 1),
        height=None
    ):

        lab = Label(
            text=text,
            font_size=str(size) + "sp",
            color=color,
            halign="left",
            valign="middle",
            size_hint_y=None,
            height=dp(height or 36),
            markup=True
        )

        lab.bind(
            size=lambda inst, val:
            setattr(inst, "text_size", (val[0], None))
        )

        return lab

    def make_button(self, text, callback, height=42):

        b = Button(
            text=text,
            size_hint_y=None,
            height=dp(height),
            font_size="12sp" if text in (
                "Left", "Right", "Down", "Reset", "Up"
            ) else "14sp",
            background_normal="",
            background_color=(0.12, 0.35, 0.52, 1)
        )

        b.bind(on_release=callback)

        return b

    def show_page(self, page):

        self.clear_body()

        self.current_page = page

        if page == "Explorer":
            self.page_explorer()
        elif page == "MillerCalculator":
            self.page_miller_calculator()
        else:
            self.page_cross_product()

    def open_miller_calculator(self, *args):
        # Read the intercepts currently displayed by the 3D viewer.
        if hasattr(self, "viewer"):
            self.viewer_state = {
                "h": self.viewer.h,
                "k": self.viewer.k,
                "l": self.viewer.l,
                "yaw": self.viewer.yaw,
                "pitch": self.viewer.pitch,
                "zoom": self.viewer.zoom,
                "mode": self.viewer.mode,
                "plane_view_mode": self.viewer.plane_view_mode,
            }
            self.miller_source_values = (
                self.viewer.h, self.viewer.k, self.viewer.l
            )
        else:
            self.viewer_state = {}
            self.miller_source_values = (1, 1, 1)
        self.show_page("MillerCalculator")

    def page_miller_calculator(self):
        outer = BoxLayout(
            orientation="vertical",
            padding=dp(8),
            spacing=dp(7)
        )
        scroll = ScrollView(do_scroll_x=False)
        content = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(8),
            padding=(dp(4), dp(4))
        )
        content.bind(minimum_height=content.setter("height"))

        values = getattr(self, "miller_source_values", (1, 1, 1))
        try:
            reciprocals = []
            for value in values:
                v = float(value)
                if abs(v) < 1e-12:
                    # In the main viewer, both 0 and "in" represent infinity.
                    # The reciprocal of infinity is zero.
                    reciprocals.append(Fraction(0, 1))
                else:
                    reciprocals.append(Fraction(1, 1) / Fraction(str(v)).limit_denominator(100000))

            common_den = 1
            for item in reciprocals:
                common_den = lcm(common_den, item.denominator)

            multiplied = [int(item * common_den) for item in reciprocals]
            divisor = 0
            for item in multiplied:
                divisor = math.gcd(divisor, abs(item))
            if not any(multiplied):
                raise ValueError(
                    "All three intercepts are infinite; this does not define a Miller plane."
                )
            result = tuple(item // divisor for item in multiplied) if divisor else tuple(multiplied)

            content.add_widget(self.make_label(
                "MILLER INDICES CALCULATOR", 19, height=42
            ))
            content.add_widget(self.make_label(
                "Intercepts taken automatically from the 3D viewer:", 13, height=32
            ))
            content.add_widget(self.make_label(
                "A = " + ("Infinity" if abs(float(values[0])) < 1e-12 else fmt_number(values[0])) +
                "     B = " + ("Infinity" if abs(float(values[1])) < 1e-12 else fmt_number(values[1])) +
                "     C = " + ("Infinity" if abs(float(values[2])) < 1e-12 else fmt_number(values[2])),
                17, color=(0.55, 0.85, 1, 1), height=42
            ))
            content.add_widget(self.make_label(
                "Step 1 | Take the reciprocal of each intercept:", 14, height=36
            ))
            content.add_widget(self.make_label(
                "1/A = " + str(reciprocals[0]) +
                "     1/B = " + str(reciprocals[1]) +
                "     1/C = " + str(reciprocals[2]),
                16, height=42
            ))
            content.add_widget(self.make_label(
                "Step 2 | Find the least common denominator (LCD):", 14, height=36
            ))
            content.add_widget(self.make_label(
                "LCD = " + str(common_den), 17,
                color=(1, 0.78, 0.35, 1), height=40
            ))
            content.add_widget(self.make_label(
                "Step 3 | Multiply all three reciprocals by " + str(common_den) + ":", 14, height=36
            ))
            content.add_widget(self.make_label(
                "(" + " , ".join(str(x) for x in multiplied) + ")",
                18, height=42
            ))
            content.add_widget(self.make_label(
                "Step 4 | Reduce by the greatest common divisor if needed:", 14, height=44
            ))
            content.add_widget(self.make_label(
                "GCD = " + str(divisor), 15, height=34
            ))
            content.add_widget(self.make_label(
                "MILLER INDICES =", 17,
                color=(0.35, 1, 0.65, 1), height=32
            ))
            content.add_widget(MillerIndexDisplay(
                result, size_hint_y=None, height=dp(58)
            ))
        except Exception as exc:
            content.add_widget(self.make_label(
                "Cannot calculate Miller indices: " + str(exc),
                15, color=(1, 0.45, 0.45, 1), height=65
            ))

        content.add_widget(self.make_button(
            "Back to 3D Crystal Viewer",
            lambda *_: self.show_page("Explorer"),
            46
        ))
        scroll.add_widget(content)
        outer.add_widget(scroll)
        self.body.add_widget(outer)

    def page_explorer(self):

        # Use a side-by-side workspace on laptop/desktop screens,
        # while retaining the original stacked layout on narrow screens.
        desktop = Window.width >= dp(900)

        layout = BoxLayout(
            orientation="horizontal" if desktop else "vertical",
            spacing=dp(10 if desktop else 5),
            padding=dp(4)
        )

        saved = getattr(self, "viewer_state", {})
        self.viewer = CrystalView(
            mode=saved.get("mode", "Plane"),
            h=saved.get("h", 1),
            k=saved.get("k", 1),
            l=saved.get("l", 1),
            yaw=saved.get("yaw", -2.70),
            pitch=saved.get("pitch", -0.50),
            zoom=saved.get("zoom", 1.0),
            plane_view_mode=saved.get("plane_view_mode", "Outside"),
            size_hint_y=1
        )

        if desktop:
            viewer_panel = BoxLayout(
                orientation="vertical",
                size_hint_x=0.66,
                spacing=dp(5),
                padding=dp(7)
            )
            viewer_panel.add_widget(
                self.make_label(
                    "[b]3D CRYSTAL VIEWER[/b]  |  Drag to rotate",
                    16,
                    height=dp(36)
                )
            )
            viewer_panel.add_widget(self.viewer)

            legend = BoxLayout(
                size_hint_y=None,
                height=dp(30),
                spacing=dp(12)
            )
            for caption, color in (
                ("[color=ff5968]X = RED[/color]", (1, 1, 1, 1)),
                ("[color=55df79]Y = GREEN[/color]", (1, 1, 1, 1)),
                ("[color=55aaff]Z = BLUE[/color]", (1, 1, 1, 1))
            ):
                legend.add_widget(self.make_label(caption, 13, color, 30))
            viewer_panel.add_widget(legend)
            layout.add_widget(viewer_panel)

            controls_panel = BoxLayout(
                orientation="vertical",
                size_hint_x=0.34,
                spacing=dp(8),
                padding=dp(10)
            )
            controls_panel.add_widget(
                self.make_label("[b]CRYSTAL CONTROLS[/b]", 17, height=dp(38))
            )

            self.mode_spinner = Spinner(
                text=saved.get("mode", "Plane"),
                values=("Plane", "Direction"),
                size_hint_y=None,
                height=dp(48)
            )
            controls_panel.add_widget(self.mode_spinner)

            controls_panel.add_widget(
                self.make_label("Miller indices / direction components", 13, height=dp(32))
            )
            self.index_inputs = []
            index_row = BoxLayout(
                size_hint_y=None,
                height=dp(48),
                spacing=dp(6)
            )
            for hint, value in zip(
                ("h / u", "k / v", "l / w"),
                (
                    fmt_number(saved.get("h", 1)),
                    fmt_number(saved.get("k", 1)),
                    fmt_number(saved.get("l", 1))
                )
            ):
                field = TextInput(
                    text=value,
                    hint_text=hint,
                    multiline=False,
                    input_filter=None,
                    font_size="17sp",
                    size_hint_x=1
                )
                self.index_inputs.append(field)
                index_row.add_widget(field)
            controls_panel.add_widget(index_row)
            controls_panel.add_widget(
                self.make_button("Apply values", self.apply_indices, 46)
            )

            controls_panel.add_widget(
                self.make_label("VIEW ROTATION", 13, height=dp(30))
            )
            directions = BoxLayout(
                size_hint_y=None,
                height=dp(44),
                spacing=dp(5)
            )
            for caption, dx, dy in (
                ("←", -1, 0), ("↑", 0, 1),
                ("↓", 0, -1), ("→", 1, 0)
            ):
                directions.add_widget(
                    self.make_button(
                        caption,
                        lambda inst, x=dx, y=dy: self.viewer.rotate_view(x, y),
                        44
                    )
                )
            directions.add_widget(self.make_button("Reset", self.reset_all, 44))
            controls_panel.add_widget(directions)

            zoom_row = BoxLayout(
                size_hint_y=None,
                height=dp(42),
                spacing=dp(6)
            )
            zoom_row.add_widget(self.make_button(
                "Zoom −", lambda inst: self.viewer.zoom_out(), 40
            ))
            zoom_row.add_widget(self.make_button(
                "Zoom +", lambda inst: self.viewer.zoom_in(), 40
            ))
            controls_panel.add_widget(zoom_row)

            self.plane_toggle_button = Button(
                text="Plane Display: OUTSIDE  |  Tap to switch",
                size_hint_y=None,
                height=dp(48),
                font_size="13sp",
                background_normal="",
                background_color=(0.10, 0.42, 0.58, 1)
            )
            self.plane_toggle_button.bind(on_release=self.toggle_plane_view)
            controls_panel.add_widget(self.plane_toggle_button)

            self.status = self.make_label(
                "Plane (1 1 1) | x + y + z = 1",
                13,
                height=dp(64)
            )
            controls_panel.add_widget(self.status)
            controls_panel.add_widget(Widget())
            layout.add_widget(controls_panel)

        else:
            layout.add_widget(
                self.make_label(
                    "3D CRYSTAL VIEWER | Drag or use arrows to rotate",
                    13,
                    height=dp(29)
                )
            )
            layout.add_widget(self.viewer)

            legend = BoxLayout(size_hint_y=None, height=dp(25), spacing=dp(8))
            legend.add_widget(self.make_label("[color=ff5968]X = RED[/color]", 12, height=25))
            legend.add_widget(self.make_label("[color=55df79]Y = GREEN[/color]", 12, height=25))
            legend.add_widget(self.make_label("[color=55aaff]Z = BLUE[/color]", 12, height=25))
            layout.add_widget(legend)

            directions = BoxLayout(size_hint_y=None, height=dp(43), spacing=dp(5))
            for caption, dx, dy in (
                ("Left", -1, 0), ("Up", 0, 1),
                ("Down", 0, -1), ("Right", 1, 0)
            ):
                directions.add_widget(
                    self.make_button(
                        caption,
                        lambda inst, x=dx, y=dy: self.viewer.rotate_view(x, y),
                        43
                    )
                )
            directions.add_widget(self.make_button("Reset", self.reset_all, 43))
            layout.add_widget(directions)

            zoom_controls = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(6))
            zoom_controls.add_widget(self.make_button(
                "Zoom −", lambda inst: self.viewer.zoom_out(), 34
            ))
            zoom_controls.add_widget(self.make_label(
                "Zoom: use + / −", 12, height=34
            ))
            zoom_controls.add_widget(self.make_button(
                "Zoom +", lambda inst: self.viewer.zoom_in(), 34
            ))
            layout.add_widget(zoom_controls)

            controls = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(5))
            self.mode_spinner = Spinner(
                text=saved.get("mode", "Plane"),
                values=("Plane", "Direction"),
                size_hint_x=0.34
            )
            controls.add_widget(self.mode_spinner)

            self.index_inputs = []
            for hint, value in zip(
                ("h / u", "k / v", "l / w"),
                (
                    fmt_number(saved.get("h", 1)),
                    fmt_number(saved.get("k", 1)),
                    fmt_number(saved.get("l", 1))
                )
            ):
                field = TextInput(
                    text=value, hint_text=hint, multiline=False,
                    input_filter=None, size_hint_x=0.21, font_size="16sp"
                )
                self.index_inputs.append(field)
                controls.add_widget(field)

            controls.add_widget(self.make_button("Apply", self.apply_indices, 46))
            layout.add_widget(controls)

            self.plane_toggle_button = Button(
                text="Plane Display: OUTSIDE  |  Tap to switch",
                size_hint_y=None, height=dp(42), font_size="13sp",
                background_normal="", background_color=(0.10, 0.42, 0.58, 1)
            )
            self.plane_toggle_button.bind(on_release=self.toggle_plane_view)
            layout.add_widget(self.plane_toggle_button)

            self.status = self.make_label(
                "Plane (1 1 1) | x + y + z = 1", 13, height=dp(34)
            )
            layout.add_widget(self.status)

        self.mode_spinner.bind(text=self.change_mode)
        self.body.add_widget(layout)
        self.update_plane_toggle_button()
        self.apply_indices()

    def toggle_plane_view(self, *args):

        if not hasattr(self, "viewer"):
            return

        if self.viewer.plane_view_mode == "Outside":
            self.viewer.plane_view_mode = "Inside"
        else:
            self.viewer.plane_view_mode = "Outside"

        self.update_plane_toggle_button()
        self.update_status_display()

    def update_plane_toggle_button(self):

        if not hasattr(self, "plane_toggle_button"):
            return

        if self.viewer.plane_view_mode == "Outside":

            self.plane_toggle_button.text = (
                "Plane Display: OUTSIDE  |  Tap to switch"
            )

            self.plane_toggle_button.background_color = (
                0.10, 0.42, 0.58, 1
            )

        else:

            self.plane_toggle_button.text = (
                "Plane Display: INSIDE  |  Tap to switch"
            )

            self.plane_toggle_button.background_color = (
                0.18, 0.48, 0.32, 1
            )

        self.plane_toggle_button.disabled = (
            self.viewer.mode != "Plane"
        )

    def update_status_display(self):

        if not hasattr(self, "status"):
            return

        nums = (
            self.viewer.h,
            self.viewer.k,
            self.viewer.l
        )

        if self.viewer.mode == "Plane":

            intercept_text = []

            for axis, value in zip(("X", "Y", "Z"), nums):

                if value == 0:
                    intercept_text.append(axis + "=Infinity")
                else:
                    intercept_text.append(
                        axis + "=" + str(value)
                    )

            self.status.text = (
                "Plane " + fmt_indices(nums)
                + " | Intercepts: "
                + ", ".join(intercept_text)
                + " | " + self.viewer.plane_view_mode
            )

        else:

            self.status.text = (
                "Direction "
                + fmt_indices(nums, "[", "]")
                + " | Vector from cell center"
            )

    def change_mode(self, spinner, value):

        if hasattr(self, "viewer") and hasattr(self, "status"):

            self.viewer.mode = value

            self.update_plane_toggle_button()
            self.update_status_display()

    def reset_all(self, *args):

        # Restore the complete Explorer to its initial state.
        if not hasattr(self, "viewer"):
            return

        self.viewer.reset_view()
        self.viewer.mode = "Plane"
        self.viewer.h = 1
        self.viewer.k = 1
        self.viewer.l = 1
        self.viewer.plane_view_mode = "Outside"

        if hasattr(self, "mode_spinner"):
            self.mode_spinner.text = "Plane"

        if hasattr(self, "index_inputs"):
            for field, value in zip(
                self.index_inputs,
                ("1", "1", "1")
            ):
                field.text = value

        self.update_plane_toggle_button()
        self.update_status_display()

    def apply_indices(self, *args):

        try:

            nums = [
                parse_number(t.text)
                for t in self.index_inputs
            ]

            if nums == [0, 0, 0]:
                raise ValueError(
                    "All three indices cannot be zero."
                )

            self.viewer.h = nums[0]
            self.viewer.k = nums[1]
            self.viewer.l = nums[2]

            self.viewer.mode = self.mode_spinner.text

            self.update_plane_toggle_button()
            self.update_status_display()

        except Exception as exc:

            self.status.text = "Input error: " + str(exc)

    @staticmethod
    def simplify_triplet(values):
        values = [v if isinstance(v, Fraction) else Fraction(str(v)) for v in values]
        common_den = 1
        for value in values:
            common_den = lcm(common_den, value.denominator)
        integers = [int(value * common_den) for value in values]

        divisor = 0
        for value in integers:
            divisor = math.gcd(divisor, abs(value))

        if divisor:
            integers = [value // divisor for value in integers]
        return tuple(integers)

    @staticmethod
    def pretty_triplet(values, left="[", right="]"):
        # Preserve exact Fraction results instead of rounding them for display.
        def exact_text(value):
            if isinstance(value, Fraction):
                return str(value)
            return fmt_number(value)

        return left + ", ".join(
            exact_text(value)
            for value in values
        ) + right

    # -------------------------------------------------
    # CROSS PRODUCT PAGE
    # -------------------------------------------------

    def page_cross_product(self):

        outer = BoxLayout(
            orientation="vertical",
            padding=dp(7),
            spacing=dp(6)
        )

        scroll = ScrollView(
            do_scroll_x=False
        )

        content = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(8),
            padding=(dp(3), dp(3))
        )

        content.bind(
            minimum_height=content.setter("height")
        )

        content.add_widget(
            self.make_button(
                "Back to 3D Viewer",
                lambda *_: self.show_page("Explorer"),
                42
            )
        )

        content.add_widget(
            self.make_label(
                "[b]CROSS PRODUCT CALCULATOR[/b]",
                18,
                height=38
            )
        )

        content.add_widget(
            self.make_label(
                "Use two planes to find their intersection direction, "
                "or two directions to find the plane containing them.",
                13,
                height=54
            )
        )

        self.cross_mode = Spinner(
            text="Two planes to Direction",
            values=(
                "Two planes to Direction",
                "Two directions to Plane"
            ),
            size_hint_y=None,
            height=dp(46)
        )

        content.add_widget(self.cross_mode)

        self.cross_mode.bind(
            text=self.update_cross_mode_labels
        )

        self.cross_inputs = []

        for row_number in range(2):

            card = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                height=dp(94),
                padding=dp(7),
                spacing=dp(4)
            )

            card.add_widget(
                self.make_label(
                    "First input"
                    if row_number == 0
                    else "Second input",
                    13,
                    (0.35, 0.83, 1, 1),
                    25
                )
            )

            row = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(48),
                spacing=dp(6)
            )

            fields = []

            for axis, default in zip(
                ("h / u", "k / v", "l / w"),
                ("0", "0", "0")
            ):

                ti = TextInput(
                    text=default,
                    hint_text=axis,
                    multiline=False,
                    input_filter=None,
                    font_size="17sp"
                )

                fields.append(ti)
                row.add_widget(ti)

            self.cross_inputs.append(fields)
            card.add_widget(row)
            content.add_widget(card)

        content.add_widget(
            self.make_button(
                "Calculate Cross Product",
                self.calculate_cross_product,
                48
            )
        )

        self.cross_result = self.make_label(
            "The calculation steps and simplified result will appear here.",
            14,
            height=125
        )

        content.add_widget(self.cross_result)

        self.show_result_button = self.make_button(
            "Show Result in 3D Viewer",
            self.show_cross_result_in_viewer,
            46
        )

        self.show_result_button.disabled = True
        content.add_widget(self.show_result_button)

        content.add_widget(
            self.make_label(
                "[b]Formula — two planes to Direction[/b]\n"
                "u = k1*l2 - l1*k2\n"
                "v = l1*h2 - h1*l2\n"
                "w = h1*k2 - k1*h2",
                13,
                height=105
            )
        )

        content.add_widget(
            self.make_label(
                "[b]Formula — two directions to Plane[/b]\n"
                "h = v1*w2 - w1*v2\n"
                "k = w1*u2 - u1*w2\n"
                "l = u1*v2 - v1*u2",
                13,
                height=105
            )
        )

        content.add_widget(
            self.make_label(
                "Note: The result is reduced by the greatest common divisor. "
                "A zero vector means the inputs are parallel or identical.",
                12,
                height=70
            )
        )

        scroll.add_widget(content)
        outer.add_widget(scroll)
        self.body.add_widget(outer)

        self.cross_result_values = None
        self.cross_result_mode = None

    def update_cross_mode_labels(self, spinner, value):

        if hasattr(self, "cross_result"):

            self.cross_result.text = (
                "Enter the two sets of indices, then calculate."
            )

            self.cross_result_values = None
            self.show_result_button.disabled = True

    def calculate_cross_product(self, *args):

        try:

            first = [
                Fraction(field.text.strip().replace(",", "."))
                for field in self.cross_inputs[0]
            ]

            second = [
                Fraction(field.text.strip().replace(",", "."))
                for field in self.cross_inputs[1]
            ]

            if first == [0, 0, 0] or second == [0, 0, 0]:
                raise ValueError(
                    "An input triplet cannot be (0,0,0)."
                )

            a, b, c = first
            d, e, f = second

            raw = (
                b*f - c*e,
                c*d - a*f,
                a*e - b*d
            )

            if raw == (0, 0, 0):
                raise ValueError(
                    "Cross product is zero. Inputs are parallel."
                )

            if self.cross_mode.text == "Two planes to Direction":

                result_kind = "Direction"

                formulas = (
                    f"u = ({b} x {f}) - ({c} x {e}) = {fmt_number(raw[0])}",
                    f"v = ({c} x {d}) - ({a} x {f}) = {fmt_number(raw[1])}",
                    f"w = ({a} x {e}) - ({b} x {d}) = {fmt_number(raw[2])}"
                )

            else:

                result_kind = "Plane"

                formulas = (
                    f"h = ({b} x {f}) - ({c} x {e}) = {fmt_number(raw[0])}",
                    f"k = ({c} x {d}) - ({a} x {f}) = {fmt_number(raw[1])}",
                    f"l = ({a} x {e}) - ({b} x {d}) = {fmt_number(raw[2])}"
                )

            # Display the actual cross-product components without GCD reduction.
            # These are the exact values already calculated in the three formulas.
            final_label = (
                "uvw=" + self.pretty_triplet(raw)
                if result_kind == "Direction"
                else "hkl=" + self.pretty_triplet(raw, "(", ")")
            )

            self.cross_result.text = (
                "[b]Step-by-step calculation[/b]\n"
                + "\n".join(formulas)
                + "\n\n[b]"
                + final_label
                + "[/b]"
            )

            self.cross_result.height = dp(150)

            # Send the same un-reduced values to the 3D viewer.
            self.cross_result_values = raw
            self.cross_result_mode = result_kind

            self.show_result_button.disabled = False

        except Exception as exc:

            self.cross_result.text = (
                "[color=ff7777]Input error: "
                + str(exc)
                + "[/color]"
            )

            self.cross_result.height = dp(110)
            self.cross_result_values = None
            self.show_result_button.disabled = True

    def show_cross_result_in_viewer(self, *args):

        if not self.cross_result_values:
            return

        values = self.cross_result_values
        kind = self.cross_result_mode

        self.show_page("Explorer")

        self.mode_spinner.text = kind

        for field, value in zip(
            self.index_inputs,
            values
        ):
            field.text = str(value)

        self.apply_indices()


if __name__ == "__main__":
    MillerLabApp().run()
