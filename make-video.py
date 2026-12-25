"""Render an 8-second, 1080x1080, 30fps H.264 animation for 1 Prompt Art.

Beats:
  1. (0.0s - 2.0s) Tiny boat on calm sunlit water
  2. (2.0s - 4.0s) A giant stylized wave rises over the boat
  3. (4.0s - 5.8s) The wave grows jagged teeth and fierce eyes
  4. (5.8s - 8.0s) Bold flat-color end card with CTA
"""

from __future__ import annotations

import math
import os
import subprocess
from typing import Iterable, List, Sequence, Tuple

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

WIDTH = 1080
HEIGHT = 1080
FPS = 30
DURATION_SEC = 8.0
TOTAL_FRAMES = int(FPS * DURATION_SEC)
SS = 2  # 2x supersampling for crisp anti-aliased flat-vector shapes
SW = WIDTH * SS
SH = HEIGHT * SS
OUTPUT_FILE = "prompt-art-video.mp4"
END_CARD_SAFE_MARGIN = 120.0  # >=11% title-safe margin on left/right edges
END_CARD_PILL_SHADOW_X = 8.0
END_CARD_PILL_SHADOW_Y = 10.0
END_CARD_PILL_STROKE = 5.0

# Bold flat-color poster palette
INK = (20, 27, 45)
SKY_CALM = (251, 243, 228)
SKY_STORM = (224, 236, 244)
SUN_HALO = (249, 223, 194)
SUN_CORE = (244, 162, 97)
CLOUD_WHITE = (255, 253, 247)
WATER_BACK = (42, 157, 143)
WATER_FRONT = (29, 78, 137)
WATER_RIPPLE = (94, 198, 186)
BOAT_RED = (230, 57, 70)
BOAT_YELLOW = (244, 211, 94)
WAVE_BODY = (27, 108, 168)
WAVE_SHADOW = (18, 69, 112)
WAVE_STRIPE = (56, 163, 165)
FOAM_WHITE = (255, 253, 247)
MAW_CRIMSON = (193, 18, 31)
MAW_DARK = (128, 12, 24)
END_BG = (20, 27, 45)
GOLD_ACCENT = (244, 211, 94)
CORAL_ACCENT = (230, 57, 70)

Point = Tuple[float, float]
Color = Tuple[int, int, int]


def clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_color(c1: Color, c2: Color, t: float) -> Color:
    t = clamp01(t)
    return (
        int(round(lerp(c1[0], c2[0], t))),
        int(round(lerp(c1[1], c2[1], t))),
        int(round(lerp(c1[2], c2[2], t))),
    )


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = clamp01(t)
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_back(t: float, overshoot: float = 1.70158) -> float:
    t = clamp01(t)
    c3 = overshoot + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + overshoot * ((t - 1.0) ** 2)


def s(val: float) -> float:
    return val * SS


def sp(pts: Sequence[Point]) -> List[Point]:
    return [(x * SS, y * SS) for x, y in pts]


def cubic_bezier(p0: Point, p1: Point, p2: Point, p3: Point, steps: int = 24) -> List[Point]:
    pts: List[Point] = []
    for i in range(steps + 1):
        u = i / steps
        inv = 1.0 - u
        x = (
            (inv ** 3) * p0[0]
            + 3.0 * (inv ** 2) * u * p1[0]
            + 3.0 * inv * (u ** 2) * p2[0]
            + (u ** 3) * p3[0]
        )
        y = (
            (inv ** 3) * p0[1]
            + 3.0 * (inv ** 2) * u * p1[1]
            + 3.0 * inv * (u ** 2) * p2[1]
            + (u ** 3) * p3[1]
        )
        pts.append((x, y))
    return pts


def rot_pts(pts: Sequence[Point], cx: float, cy: float, angle_deg: float, scale: float = 1.0) -> List[Point]:
    rad = math.radians(angle_deg)
    ca = math.cos(rad)
    sa = math.sin(rad)
    out: List[Point] = []
    for x, y in pts:
        rx = x * scale
        ry = y * scale
        out.append((cx + rx * ca - ry * sa, cy + rx * sa + ry * ca))
    return out


def find_bold_font_path() -> str | None:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\verdanab.ttf",
        r"C:\Windows\Fonts\tahomabd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


FONT_PATH = find_bold_font_path()
_FONT_CACHE: dict[int, ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


def get_font(size_1x: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    px = max(12, int(round(size_1x * SS)))
    if px not in _FONT_CACHE:
        if FONT_PATH:
            _FONT_CACHE[px] = ImageFont.truetype(FONT_PATH, px)
        else:
            _FONT_CACHE[px] = ImageFont.load_default()
    return _FONT_CACHE[px]


def fit_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_size_1x: int,
    max_width_1x: float,
    min_size_1x: int = 12,
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    size = max(min_size_1x, max_size_1x)
    while size > min_size_1x:
        font = get_font(size)
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width_1x * SS:
            return font
        size -= 2
    return get_font(min_size_1x)


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx_1x: float,
    cy_1x: float,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: Color,
) -> Tuple[float, float, float, float]:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = cx_1x * SS - tw / 2.0 - bbox[0]
    y = cy_1x * SS - th / 2.0 - bbox[1]
    draw.text((x, y), text, font=font, fill=fill)
    return (x + bbox[0], y + bbox[1], x + bbox[2], y + bbox[3])


def draw_poly_outlined(
    draw: ImageDraw.ImageDraw,
    pts_1x: Sequence[Point],
    fill: Color,
    outline: Color = INK,
    width_1x: float = 7.0,
) -> None:
    scaled = sp(pts_1x)
    draw.polygon(scaled, fill=fill)
    if width_1x > 0:
        closed = scaled + [scaled[0]]
        draw.line(closed, fill=outline, width=max(1, int(round(width_1x * SS))), joint="curve")


def draw_cloud(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float) -> None:
    circles = [
        (-46, 8, 30),
        (-12, -10, 42),
        (30, -4, 34),
        (58, 12, 24),
    ]
    for dx, dy, r in circles:
        x0 = s(cx + (dx - r) * scale)
        y0 = s(cy + (dy - r) * scale)
        x1 = s(cx + (dx + r) * scale)
        y1 = s(cy + (dy + r) * scale)
        draw.ellipse((x0, y0, x1, y1), fill=CLOUD_WHITE)
    draw.rectangle(
        (
            s(cx - 46 * scale),
            s(cy + 4 * scale),
            s(cx + 58 * scale),
            s(cy + 36 * scale),
        ),
        fill=CLOUD_WHITE,
    )


def draw_water_band(
    draw: ImageDraw.ImageDraw,
    base_y: float,
    amp: float,
    freq: float,
    phase: float,
    fill: Color,
    outline_top: bool = True,
) -> None:
    pts: List[Point] = []
    steps = 44
    for i in range(steps + 1):
        x = -20.0 + (WIDTH + 40.0) * (i / steps)
        y = base_y + math.sin(x * freq + phase) * amp
        pts.append((x, y))
    poly = pts + [(WIDTH + 20.0, HEIGHT + 40.0), (-20.0, HEIGHT + 40.0)]
    draw.polygon(sp(poly), fill=fill)
    if outline_top:
        draw.line(sp(pts), fill=INK, width=int(round(6 * SS)), joint="curve")


def draw_boat(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    angle_deg: float,
    scale: float,
    shock_progress: float = 0.0,
) -> None:
    if scale <= 0.01:
        return

    # Hull (centered horizontally around 0, waterline near y = 8)
    hull_pts = [(-78, -14), (78, -14), (52, 32), (-52, 32)]
    hull_stripe = [(-69, 0), (69, 0), (62, 11), (-62, 11)]
    mast_pts = [(-4, -134), (5, -134), (5, -14), (-4, -14)]
    main_sail = [(7, -126), (76, -24), (7, -24)]
    jib_sail = [(-8, -108), (-60, -24), (-8, -24)]
    flag_pts = [(5, -134), (34, -124), (5, -114)]

    # Draw sails and mast first, then hull in front
    draw_poly_outlined(draw, rot_pts(mast_pts, cx, cy, angle_deg, scale), INK, INK, 2.0)
    draw_poly_outlined(draw, rot_pts(main_sail, cx, cy, angle_deg, scale), CLOUD_WHITE, INK, 6.0)
    draw_poly_outlined(draw, rot_pts(jib_sail, cx, cy, angle_deg, scale), BOAT_YELLOW, INK, 6.0)
    draw_poly_outlined(draw, rot_pts(flag_pts, cx, cy, angle_deg, scale), BOAT_RED, INK, 4.0)

    draw_poly_outlined(draw, rot_pts(hull_pts, cx, cy, angle_deg, scale), BOAT_RED, INK, 7.0)
    draw.polygon(sp(rot_pts(hull_stripe, cx, cy, angle_deg, scale)), fill=CLOUD_WHITE)

    # Comic shock rays above the boat when teeth snap out
    if shock_progress > 0.01:
        sp_scale = ease_out_back(clamp01(shock_progress))
        ray_specs = [
            ((-92, -138), (-124, -172)),
            ((-46, -158), (-56, -202)),
            ((-116, -92), (-158, -106)),
        ]
        for p_start, p_end in ray_specs:
            mid_end = (
                lerp(p_start[0], p_end[0], sp_scale),
                lerp(p_start[1], p_end[1], sp_scale),
            )
            pts = rot_pts([p_start, mid_end], cx, cy, angle_deg * 0.5, scale)
            draw.line(sp(pts), fill=BOAT_RED, width=int(round(9 * SS)))


def draw_giant_wave(
    draw: ImageDraw.ImageDraw,
    t: float,
    rise_progress: float,
    teeth_progress: float,
) -> None:
    if rise_progress <= 0.001:
        return

    # Subtle living surge once the wave is up
    wobble_x = math.sin(t * 4.4) * 7.0 * rise_progress
    wobble_y = math.cos(t * 3.7) * 8.0 * rise_progress

    # Wave slides in from lower-right into a massive curling crest
    ox = (1.0 - rise_progress) * 420.0 + wobble_x
    oy = (1.0 - rise_progress) * 720.0 + wobble_y

    def sh(p: Point) -> Point:
        return (p[0] + ox, p[1] + oy)

    # Outer curling silhouette of the wave
    back_up = cubic_bezier(
        sh((1120, 960)),
        sh((1110, 480)),
        sh((980, 170)),
        sh((680, 165)),
        steps=24,
    )
    crest_over = cubic_bezier(
        sh((680, 165)),
        sh((505, 162)),
        sh((385, 250)),
        sh((365, 368)),
        steps=20,
    )
    # Inner curling cavity ("mouth" of the wave)
    inner_top = cubic_bezier(
        sh((365, 368)),
        sh((465, 325)),
        sh((620, 355)),
        sh((695, 485)),
        steps=20,
    )
    inner_bottom = cubic_bezier(
        sh((695, 485)),
        sh((725, 585)),
        sh((610, 695)),
        sh((425, 735)),
        steps=20,
    )
    base_sweep = [
        sh((385, 790)),
        sh((420, 1120)),
        sh((1140, 1120)),
    ]

    wave_poly = back_up + crest_over[1:] + inner_top[1:] + inner_bottom[1:] + base_sweep

    # If teeth beat is active, paint the dark crimson mouth cavity behind the wave hollow
    chomp = 0.0
    if teeth_progress > 0.001:
        jaw_t = clamp01(teeth_progress)
        jaw_pop = ease_out_back(jaw_t)
        if t > 4.35:
            chomp = math.sin((t - 4.35) * 10.5) * 8.0 * clamp01((t - 4.35) / 0.25)

        maw_pts = [
            sh((392, 364)),
            sh((545, 342)),
            sh((688, 418)),
            sh((724, 520)),
            sh((676, 638)),
            sh((468, 706)),
            sh((496, 522)),
        ]
        # Scale maw open from throat center
        throat_cx, throat_cy = sh((605, 525))
        scaled_maw = [
            (
                lerp(throat_cx, x, clamp01(jaw_pop)),
                lerp(throat_cy, y, clamp01(jaw_pop)),
            )
            for x, y in maw_pts
        ]
        draw_poly_outlined(draw, scaled_maw, MAW_CRIMSON, INK, 7.0)

        # Inner darker throat shadow
        throat_pts = [
            sh((530, 415)),
            sh((685, 462)),
            sh((680, 600)),
            sh((520, 635)),
            sh((575, 520)),
        ]
        scaled_throat = [
            (
                lerp(throat_cx, x, clamp01(jaw_pop)),
                lerp(throat_cy, y, clamp01(jaw_pop)),
            )
            for x, y in throat_pts
        ]
        draw.polygon(sp(scaled_throat), fill=MAW_DARK)

    # Main wave body
    draw_poly_outlined(draw, wave_poly, WAVE_BODY, INK, 8.0)

    # Secondary flat inner shadow ribbon for bold poster depth
    shadow_ribbon = (
        cubic_bezier(sh((1095, 920)), sh((1045, 550)), sh((925, 320)), sh((735, 290)), 18)
        + cubic_bezier(sh((735, 290)), sh((830, 420)), sh((855, 620)), sh((710, 825)), 18)[1:]
        + [sh((1120, 1080))]
    )
    draw.polygon(sp(shadow_ribbon), fill=WAVE_SHADOW)

    # Bold turquoise flow stripes curving along the wave
    stripe1 = cubic_bezier(sh((975, 760)), sh((955, 445)), sh((825, 255)), sh((560, 232)), 20)
    stripe2 = cubic_bezier(sh((1035, 865)), sh((1025, 515)), sh((885, 285)), sh((655, 265)), 20)
    draw.line(sp(stripe1), fill=WAVE_STRIPE, width=int(round(18 * SS)), joint="curve")
    draw.line(sp(stripe2), fill=WAVE_STRIPE, width=int(round(12 * SS)), joint="curve")

    # Crisp cream foam crest hugging the upper curling lip (tapered tip at both ends)
    foam_outer = cubic_bezier(sh((785, 204)), sh((575, 146)), sh((412, 224)), sh((356, 368)), 22)
    foam_inner = cubic_bezier(sh((356, 368)), sh((442, 276)), sh((585, 214)), sh((785, 204)), 22)
    draw_poly_outlined(draw, foam_outer + foam_inner[1:], FOAM_WHITE, INK, 6.0)

    # Dynamic flat foam droplets popping off the crest
    droplets = [
        (338, 292, 16),
        (376, 224, 12),
        (438, 172, 14),
        (312, 344, 10),
        (518, 138, 11),
    ]
    for idx, (dx, dy, rad) in enumerate(droplets):
        bounce = math.sin(t * 6.0 + idx * 1.3) * 6.0
        cx_d, cy_d = sh((dx + bounce * 0.5, dy - bounce))
        rr = rad * rise_progress
        draw.ellipse(
            (s(cx_d - rr), s(cy_d - rr), s(cx_d + rr), s(cy_d + rr)),
            fill=FOAM_WHITE,
            outline=INK,
            width=max(1, int(round(5 * SS))),
        )

    # Beat 3: Jagged fangs and fierce wave eye!
    if teeth_progress > 0.001:
        fang_pop = ease_out_back(clamp01(teeth_progress), overshoot=1.9)

        # Upper row of fangs hanging down from the curling lip
        upper_teeth = [
            ((384, 362), (434, 346), (402, 434)),
            ((436, 346), (492, 344), (464, 444)),
            ((494, 345), (552, 358), (520, 452)),
            ((554, 359), (608, 384), (572, 466)),
            ((608, 386), (656, 424), (610, 488)),
        ]
        for b1, b2, tip in upper_teeth:
            sb1 = sh((b1[0], b1[1] + chomp * 0.5))
            sb2 = sh((b2[0], b2[1] + chomp * 0.5))
            mid_x = (sb1[0] + sb2[0]) / 2.0
            mid_y = (sb1[1] + sb2[1]) / 2.0
            stip_raw = sh((tip[0], tip[1] + chomp))
            stip = (
                lerp(mid_x, stip_raw[0], fang_pop),
                lerp(mid_y, stip_raw[1], fang_pop),
            )
            draw_poly_outlined(draw, [sb1, sb2, stip], FOAM_WHITE, INK, 6.0)

        # Lower row of fangs rising from the lower jaw
        lower_teeth = [
            ((448, 706), (500, 686), (468, 608)),
            ((502, 685), (556, 662), (528, 582)),
            ((558, 660), (610, 632), (582, 558)),
            ((610, 630), (656, 594), (620, 536)),
        ]
        for b1, b2, tip in lower_teeth:
            sb1 = sh((b1[0], b1[1] - chomp * 0.5))
            sb2 = sh((b2[0], b2[1] - chomp * 0.5))
            mid_x = (sb1[0] + sb2[0]) / 2.0
            mid_y = (sb1[1] + sb2[1]) / 2.0
            stip_raw = sh((tip[0], tip[1] - chomp))
            stip = (
                lerp(mid_x, stip_raw[0], fang_pop),
                lerp(mid_y, stip_raw[1], fang_pop),
            )
            draw_poly_outlined(draw, [sb1, sb2, stip], FOAM_WHITE, INK, 6.0)

        # Fierce slanted eye on the wave brow staring at the tiny boat
        eye_scale = ease_out_back(clamp01((teeth_progress - 0.1) / 0.85))
        if eye_scale > 0.01:
            ex, ey = sh((716, 304))
            er = 42.0 * eye_scale
            draw.ellipse(
                (s(ex - er), s(ey - er), s(ex + er), s(ey + er)),
                fill=FOAM_WHITE,
                outline=INK,
                width=int(round(7 * SS)),
            )
            # Pupil locked onto the boat on the left
            pr = 18.0 * eye_scale
            px, py = ex - 12.0 * eye_scale, ey + 9.0 * eye_scale
            draw.ellipse(
                (s(px - pr), s(py - pr), s(px + pr), s(py + pr)),
                fill=INK,
            )
            # Glint highlight
            gr = 5.5 * eye_scale
            draw.ellipse(
                (s(px - 5 - gr), s(py - 5 - gr), s(px - 5 + gr), s(py - 5 + gr)),
                fill=FOAM_WHITE,
            )
            # Bold angry brow slicing across the top of the eye
            brow = [
                (ex - 54 * eye_scale, ey - 10 * eye_scale),
                (ex + 50 * eye_scale, ey - 52 * eye_scale),
                (ex + 58 * eye_scale, ey - 28 * eye_scale),
                (ex - 44 * eye_scale, ey + 10 * eye_scale),
            ]
            draw_poly_outlined(draw, brow, WAVE_SHADOW, INK, 6.0)


def draw_prompt_badge(
    draw: ImageDraw.ImageDraw,
    label: str,
    dot_color: Color,
    pop_progress: float,
    shake_x: float = 0.0,
) -> None:
    scale = lerp(0.84, 1.0, ease_out_back(clamp01(pop_progress)))
    cx = WIDTH / 2.0 + shake_x
    cy = 88.0
    pill_w = 340.0 * scale
    pill_h = 74.0 * scale
    x0 = cx - pill_w / 2.0
    y0 = cy - pill_h / 2.0
    x1 = cx + pill_w / 2.0
    y1 = cy + pill_h / 2.0

    # Offset flat drop shadow
    draw.rounded_rectangle(
        (s(x0 + 6), s(y0 + 7), s(x1 + 6), s(y1 + 7)),
        radius=s(pill_h / 2.0),
        fill=(180, 175, 165),
    )
    draw.rounded_rectangle(
        (s(x0), s(y0), s(x1), s(y1)),
        radius=s(pill_h / 2.0),
        fill=INK,
        outline=FOAM_WHITE,
        width=int(round(4 * SS)),
    )

    dot_r = 12.0 * scale
    dot_x = x0 + 38.0 * scale
    draw.ellipse(
        (s(dot_x - dot_r), s(cy - dot_r), s(dot_x + dot_r), s(cy + dot_r)),
        fill=dot_color,
    )

    font = fit_font(draw, label, int(round(38 * scale)), pill_w - 84.0)
    draw_centered_text(draw, cx + 14.0 * scale, cy, label, font, FOAM_WHITE)


def draw_end_card(draw: ImageDraw.ImageDraw, local_t: float) -> None:
    """Bold high-contrast end card with guaranteed safe margins."""
    draw.rectangle((0, 0, SW, SH), fill=END_BG)

    # Subtle decorative geometric ocean/canvas motif at the bottom corners
    draw.ellipse(
        (s(-120), s(880), s(260), s(1240)),
        fill=(28, 39, 64),
    )
    draw.ellipse(
        (s(840), s(-120), s(1220), s(240)),
        fill=(28, 39, 64),
    )

    # Stacked version-canvas cards (visual metaphor for "every version is saved")
    card_specs = [
        (-86, -12, -10, BOAT_RED, 0.05),
        (0, -24, 0, WATER_BACK, 0.16),
        (86, -12, 10, GOLD_ACCENT, 0.27),
    ]
    base_cx, base_cy = WIDTH / 2.0, 232.0
    for dx, dy, angle, color, delay in card_specs:
        p = ease_out_back(clamp01((local_t - delay) / 0.42))
        if p <= 0.01:
            continue
        card_pts = [(-58, -58), (58, -58), (58, 58), (-58, 58)]
        pts = rot_pts(card_pts, base_cx + dx, base_cy + dy + (1.0 - p) * 30.0, angle, p)
        draw_poly_outlined(draw, pts, color, FOAM_WHITE, 6.0)

    # Main headline: "One painting." / "Everyone paints it."
    line1 = "One painting."
    line2 = "Everyone paints it."
    h_prog1 = ease_out_cubic(clamp01((local_t - 0.18) / 0.35))
    h_prog2 = ease_out_cubic(clamp01((local_t - 0.34) / 0.35))

    max_text_w = WIDTH - 2.0 * END_CARD_SAFE_MARGIN
    font_h1 = fit_font(draw, line1, 96, max_text_w)
    font_h2 = fit_font(draw, line2, 92, max_text_w)

    if h_prog1 > 0.01:
        y1 = lerp(472.0, 444.0, h_prog1)
        draw_centered_text(draw, WIDTH / 2.0, y1, line1, font_h1, FOAM_WHITE)

    if h_prog2 > 0.01:
        y2 = lerp(590.0, 562.0, h_prog2)
        draw_centered_text(draw, WIDTH / 2.0, y2, line2, font_h2, GOLD_ACCENT)

    # Accent divider bar
    bar_prog = ease_out_cubic(clamp01((local_t - 0.48) / 0.32))
    if bar_prog > 0.01:
        half_w = 135.0 * bar_prog
        draw.rounded_rectangle(
            (s(WIDTH / 2.0 - half_w), s(656), s(WIDTH / 2.0 + half_w), s(668)),
            radius=s(6),
            fill=WATER_BACK,
        )

    # CTA pill: "Add your prompt: 1prompt.art"
    cta_text = "Add your prompt: 1prompt.art"
    cta_prog = ease_out_back(clamp01((local_t - 0.56) / 0.42))
    if cta_prog > 0.01:
        # Clamp pill width (including drop shadow & stroke) inside the title-safe margin
        max_pill_w = WIDTH - 2.0 * (
            END_CARD_SAFE_MARGIN + END_CARD_PILL_SHADOW_X + END_CARD_PILL_STROKE
        )
        pill_w = min(796.0 * cta_prog, max_pill_w)
        pill_h = min(118.0 * cta_prog, 130.0)
        cx = WIDTH / 2.0
        cy = 790.0
        x0, y0 = cx - pill_w / 2.0, cy - pill_h / 2.0
        x1, y1 = cx + pill_w / 2.0, cy + pill_h / 2.0

        # Offset flat poster shadow
        draw.rounded_rectangle(
            (
                s(x0 + END_CARD_PILL_SHADOW_X),
                s(y0 + END_CARD_PILL_SHADOW_Y),
                s(x1 + END_CARD_PILL_SHADOW_X),
                s(y1 + END_CARD_PILL_SHADOW_Y),
            ),
            radius=s(pill_h / 2.0),
            fill=GOLD_ACCENT,
        )
        draw.rounded_rectangle(
            (s(x0), s(y0), s(x1), s(y1)),
            radius=s(pill_h / 2.0),
            fill=CORAL_ACCENT,
            outline=FOAM_WHITE,
            width=int(round(END_CARD_PILL_STROKE * SS)),
        )
        cta_inner_pad = max(44.0, 88.0 * min(cta_prog, 1.0))
        cta_max_text_w = max(40.0, pill_w - cta_inner_pad)
        cta_font = fit_font(draw, cta_text, int(round(48 * min(cta_prog, 1.03))), cta_max_text_w)
        draw_centered_text(draw, cx, cy, cta_text, cta_font, FOAM_WHITE)


def render_frame(frame_idx: int) -> Image.Image:
    t = frame_idx / FPS
    img = Image.new("RGB", (SW, SH), SKY_CALM)
    draw = ImageDraw.Draw(img)

    # Beat 4 end card starts sweeping in at t = 5.8s
    wipe_start = 5.8
    wipe_dur = 0.42

    if t < wipe_start + wipe_dur:
        # Sky subtly cools as the giant wave rises
        storm_t = ease_in_out_cubic(clamp01((t - 2.0) / 0.85))
        sky_color = lerp_color(SKY_CALM, SKY_STORM, storm_t)
        draw.rectangle((0, 0, SW, SH), fill=sky_color)

        # Warm sun disc with flat halo
        sun_x, sun_y = 205.0, 255.0 + storm_t * 20.0
        halo_r = 132.0 + math.sin(t * 2.2) * 5.0
        core_r = 96.0
        draw.ellipse(
            (s(sun_x - halo_r), s(sun_y - halo_r), s(sun_x + halo_r), s(sun_y + halo_r)),
            fill=lerp_color(SUN_HALO, (238, 226, 214), storm_t * 0.5),
        )
        draw.ellipse(
            (s(sun_x - core_r), s(sun_y - core_r), s(sun_x + core_r), s(sun_y + core_r)),
            fill=SUN_CORE,
        )

        # Drifting flat clouds
        draw_cloud(draw, 510.0 + t * 14.0, 238.0, 0.95)
        draw_cloud(draw, 845.0 - t * 11.0, 315.0, 0.78)

        # Beat progress values
        # Boat is already visible on frame 0 (thumbnail-safe) and pops to a bolder
        # hero opening scale before shrinking into tiny scale as the giant wave rises.
        opening_bounce = ease_out_back(clamp01(t / 0.42))
        wave_rise = ease_out_cubic(clamp01((t - 2.0) / 1.15))
        teeth_prog = clamp01((t - 4.0) / 0.45)
        boat_scale = lerp(1.06, 1.28, opening_bounce) * lerp(1.0, 1.0 / 1.28, wave_rise)

        # Back water band
        water_energy = 1.0 + wave_rise * 1.1
        draw_water_band(
            draw,
            base_y=696.0,
            amp=11.0 * water_energy,
            freq=0.011,
            phase=t * 2.6,
            fill=WATER_BACK,
            outline_top=True,
        )

        # Giant wave (behind foreground water & behind/beside boat)
        draw_giant_wave(draw, t, wave_rise, teeth_prog)

        # Boat starts hero-centered in Beat 1 for phone-feed legibility, then gets
        # pushed left as the towering wave takes over the frame.
        drift_x = lerp(470.0, 505.0, clamp01(t / 2.0))
        wave_push_x = lerp(0.0, -268.0, wave_rise)
        shock_jolt_x = lerp(0.0, -42.0, ease_out_back(clamp01((t - 4.0) / 0.35)))
        boat_x = drift_x + wave_push_x + shock_jolt_x

        bob_y = math.sin(t * 3.8) * (9.0 + wave_rise * 6.0)
        swell_y = lerp(0.0, -34.0, wave_rise) + lerp(0.0, -16.0, ease_out_cubic(teeth_prog))
        boat_y = lerp(716.0, 720.0, wave_rise) + bob_y + swell_y

        gentle_tilt = math.sin(t * 3.2 - 0.5) * 4.5
        wave_tilt = lerp(0.0, -19.0, wave_rise)
        shock_tilt = lerp(0.0, -13.0, ease_out_back(clamp01((t - 4.0) / 0.35)))
        boat_angle = gentle_tilt + wave_tilt + shock_tilt

        draw_boat(
            draw,
            cx=boat_x,
            cy=boat_y,
            angle_deg=boat_angle,
            scale=boat_scale,
            shock_progress=clamp01((t - 4.05) / 0.35),
        )

        # Foreground ocean band covering the lower hull waterline
        draw_water_band(
            draw,
            base_y=758.0,
            amp=13.0 * water_energy,
            freq=0.014,
            phase=t * 3.4 + 1.4,
            fill=WATER_FRONT,
            outline_top=True,
        )

        # Crisp white waterline wake beneath the boat in Beat 1 for stronger first-second pop
        wake_vis = 1.0 - clamp01((t - 1.9) / 0.45)
        if wake_vis > 0.01:
            wake_w = (128.0 + math.sin(t * 6.0) * 10.0) * wake_vis
            wake_y = 754.0 + math.sin(boat_x * 0.014 + t * 3.4 + 1.4) * 10.0
            draw.rounded_rectangle(
                (s(boat_x - wake_w), s(wake_y - 7.0), s(boat_x + wake_w), s(wake_y + 7.0)),
                radius=s(7.0),
                fill=FOAM_WHITE,
            )

        # Stylized flat water ripples in the foreground
        ripple_rows = [
            (165, 835, 145),
            (540, 868, 175),
            (860, 830, 140),
            (290, 945, 190),
            (725, 965, 165),
            (110, 1020, 130),
            (520, 1032, 160),
        ]
        for idx, (rx, ry, rlen) in enumerate(ripple_rows):
            shift = math.sin(t * 2.5 + idx * 1.1) * 18.0
            draw.rounded_rectangle(
                (s(rx + shift), s(ry), s(rx + shift + rlen), s(ry + 12)),
                radius=s(6),
                fill=WATER_RIPPLE,
            )

        # Beat indicator pill badge at top-center
        if t < 2.0:
            draw_prompt_badge(draw, "PROMPT #1", BOAT_RED, clamp01(t / 0.35))
        elif t < 4.0:
            draw_prompt_badge(draw, "PROMPT #2", WATER_BACK, clamp01((t - 2.0) / 0.35))
        else:
            shake = math.sin((t - 4.0) * 42.0) * 10.0 * clamp01(1.0 - (t - 4.0) / 0.35)
            draw_prompt_badge(draw, "PROMPT #3", MAW_CRIMSON, clamp01((t - 4.0) / 0.35), shake_x=shake)

    # Sweeping wave-curtain transition into Beat 4 end card
    if t >= wipe_start:
        wipe_p = ease_in_out_cubic(clamp01((t - wipe_start) / wipe_dur))
        if wipe_p >= 0.999:
            draw_end_card(draw, t - (wipe_start + wipe_dur * 0.45))
        else:
            # Render end card onto a layer and wipe it in from right to left with a curved edge
            end_img = Image.new("RGB", (SW, SH), END_BG)
            end_draw = ImageDraw.Draw(end_img)
            draw_end_card(end_draw, max(0.0, t - (wipe_start + wipe_dur * 0.45)))

            mask = Image.new("L", (SW, SH), 0)
            mask_draw = ImageDraw.Draw(mask)
            edge_x = lerp(WIDTH + 180.0, -180.0, wipe_p)
            curve = cubic_bezier(
                (edge_x + 90.0, -40.0),
                (edge_x - 110.0, 320.0),
                (edge_x + 110.0, 760.0),
                (edge_x - 70.0, HEIGHT + 40.0),
                steps=24,
            )
            mask_poly = curve + [(WIDTH + 220.0, HEIGHT + 40.0), (WIDTH + 220.0, -40.0)]
            mask_draw.polygon(sp(mask_poly), fill=255)
            img.paste(end_img, (0, 0), mask)

            # Bold teal & cream foam edge riding the curtain wipe
            draw.line(sp(curve), fill=WATER_BACK, width=int(round(26 * SS)), joint="curve")
            foam_curve = [(x + 12.0, y) for x, y in curve]
            draw.line(sp(foam_curve), fill=FOAM_WHITE, width=int(round(10 * SS)), joint="curve")

    return img.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)


def main() -> None:
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "20",
        "-preset",
        "medium",
        "-movflags",
        "+faststart",
        OUTPUT_FILE,
    ]

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None

    try:
        for frame_idx in range(TOTAL_FRAMES):
            frame = render_frame(frame_idx)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg exited with code {ret}:\n{stderr_out}")
    finally:
        if proc.poll() is None:
            proc.kill()

    size_bytes = os.path.getsize(OUTPUT_FILE)
    print(f"Rendered {OUTPUT_FILE} ({WIDTH}x{HEIGHT}, {FPS}fps, {DURATION_SEC:.1f}s, {size_bytes:,} bytes)")


if __name__ == "__main__":
    main()
