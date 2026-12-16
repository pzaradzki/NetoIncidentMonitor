"""Scalable artwork for the equipment dashboard."""
from PIL import Image, ImageChops, ImageDraw

from neto_incident_monitor.equipment_data import ALL_EQUIPMENT, DUE_LONG_TERM, LONG_TERM_EXTENSION, MISSING_LEASE_END


TILE_ART = {
    'Installed': ('monitor', '#6cdbaf'),
    LONG_TERM_EXTENSION: ('calendar-clock', '#ba9df9'),
    'To order': ('cart', '#8abbff'),
    'Ordered': ('box', '#8abbff'),
    'Exchange & return': ('exchange', '#6fd0d5'),
    'Return': ('return', '#6fd0d5'),
    'No device on site': ('monitor-off', '#b5bfce'),
    ALL_EQUIPMENT: ('layers', '#8abbff'),
    'due': ('calendar', '#ffb54d'),
    DUE_LONG_TERM: ('calendar-clock', '#ffb54d'),
    'late': ('warning', '#ff858a'),
    MISSING_LEASE_END: ('calendar-x', '#c1adfa'),
}


_GLOW = Image.radial_gradient('L').crop((0, 0, 128, 128)).point(lambda n: max(0, round((190 - n) * .11)))
_SELECTION = Image.linear_gradient('L').rotate(-65, resample=Image.Resampling.BILINEAR,
                                              expand=True).crop((90, 90, 250, 250))


def tint_surface(picture, tone, selected):
    """Keep the original antialiased border and corners outside the tint."""
    width, height = picture.size
    mask = Image.new('L', picture.size)
    ImageDraw.Draw(mask).rounded_rectangle((2, 2, width-3, height-3), radius=6, fill=255)
    gradient = (_SELECTION if selected else _GLOW).resize(picture.size)
    picture.paste('#3b3024' if selected else tone, (0, 0, width, height), ImageChops.multiply(gradient, mask))


def tile_icon(symbol, tone, size):
    """Draw on a 24-unit grid with a translucent, rounded backdrop."""
    image = Image.new('RGBA', (152, 152))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, 151, 151), radius=38, fill=tone + '1f')

    def point(x, y):
        return 28 + x * 4, 28 + y * 4

    def line(*points):
        coords = [point(*p) for p in points]
        draw.line(coords, fill=tone, width=7, joint='curve')
        for x, y in (coords[0], coords[-1]):
            draw.ellipse((x-3, y-3, x+3, y+3), fill=tone)

    def frame(x, y, right, bottom):
        draw.rounded_rectangle((point(x, y), point(right, bottom)), radius=9, outline=tone, width=7)

    if symbol in ('monitor', 'monitor-off'):
        line((12, 17), (12, 21))
        line((8, 21), (16, 21))
        if symbol == 'monitor':
            frame(1, 2, 23, 18)
            line((8, 10), (11, 13), (16, 7))
        else:
            line((7, 3), (20, 3), (22, 5), (22, 15))
            line((2, 7), (2, 15), (4, 17), (17, 17))
            line((2, 2), (22, 22))
    elif symbol.startswith('calendar'):
        frame(2, 4, 22, 22)
        line((7, 2), (7, 6))
        line((17, 2), (17, 6))
        line((3, 10), (21, 10))
        if symbol == 'calendar-clock':
            draw.ellipse((point(10, 10), point(24, 24)), fill=tone + '1f', outline=tone, width=7)
            line((17, 14), (17, 17), (19, 18))
        elif symbol == 'calendar-x':
            line((10, 14), (14, 18))
            line((14, 14), (10, 18))
        else:
            for x in (7, 12, 17):
                for y in (14, 18):
                    draw.ellipse((point(x-1, y-1), point(x+1, y+1)), fill=tone)
    elif symbol == 'cart':
        line((1, 3), (4, 3), (7, 16), (19, 16), (22, 7), (5, 7))
        for x in (9, 18):
            draw.ellipse((point(x-1.6, 19), point(x+1.6, 22.2)), fill=tone)
    elif symbol == 'box':
        line((12, 2), (21, 7), (21, 17), (12, 22), (3, 17), (3, 7), (12, 2))
        line((3, 7), (12, 12), (21, 7))
        line((12, 12), (12, 22))
        line((7, 5), (16, 10))
    elif symbol == 'exchange':
        line((3, 7), (21, 7), (17, 3))
        line((21, 7), (17, 11))
        line((21, 17), (3, 17), (7, 13))
        line((3, 17), (7, 21))
    elif symbol == 'return':
        line((8, 4), (3, 9), (8, 14))
        line((3, 9), (15, 9))
        draw.arc((point(9, 8), point(22, 22)), -90, 90, fill=tone, width=7)
        line((15, 21), (10, 21))
    elif symbol == 'layers':
        line((2, 7), (12, 2), (22, 7), (12, 12), (2, 7))
        for y in (12, 17):
            line((2, y), (12, y+5), (22, y))
    elif symbol == 'warning':
        line((12, 3), (22, 20), (2, 20), (12, 3))
        line((12, 10), (12, 14))
        draw.ellipse((point(11, 16), point(13, 18)), fill=tone)
    return image.resize((size, size), Image.Resampling.LANCZOS)
