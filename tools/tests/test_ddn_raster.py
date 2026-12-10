"""The PIL rasteriser of a DDN scene (ddn_render/raster.py): hand-checkable pixels. One scene unit is one pixel (width_px equals the scene width)."""
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from PIL import Image  # noqa: E402

from pgadmin.cdeadmin.ddn_render import painter, raster  # noqa: E402

WHITE, RED, BLUE = (255, 255, 255), (255, 0, 0), (0, 0, 255)


def scene(*primitives, size=20, transform=None, clip=None, items=None):
    item = {'transform': transform or [1, 0, 0, 1, 0, 0], 'primitives': list(primitives)}
    if clip:
        item['clip'] = clip
    return {'bounds': {'x': 0, 'y': 0, 'width': size, 'height': size}, 'items': items or [item]}


def pixels(sc, **kw):
    data = raster.render_png(sc, width_px=kw.pop('width_px', sc['bounds']['width']), **kw)
    image = Image.open(io.BytesIO(data))
    image.load()
    assert image.format == 'PNG'
    return image.convert('RGBA')


def rect(x, y, w, h, **paint):
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': {'rx': 0, 'ry': 0, **paint}}


def test_a_filled_rect_covers_exactly_its_pixels_on_the_paper():
    image = pixels(scene(rect(5, 5, 10, 10, fill='#ff0000')))
    assert image.size == (20, 20)
    assert image.getpixel((5, 5))[:3] == RED and image.getpixel((14, 14))[:3] == RED and image.getpixel((9, 9))[:3] == RED
    assert image.getpixel((4, 5))[:3] == WHITE and image.getpixel((15, 14))[:3] == WHITE and image.getpixel((0, 0))[:3] == WHITE


def test_a_half_covered_pixel_is_half_the_colour():
    image = pixels(scene(rect(5.5, 5, 10, 10, fill='#000000')))
    assert abs(image.getpixel((5, 7))[0] - 128) <= 3 and image.getpixel((6, 7))[0] == 0


def test_a_stroked_path_is_drawn_along_the_line_and_not_filled():
    image = pixels(scene({'kind': 'path', 'd': 'M2,10H18', 'paint': {'fill': 'none', 'stroke': '#0000ff', 'stroke-width': 2}}))
    assert image.getpixel((10, 9))[:3] == BLUE and image.getpixel((10, 10))[:3] == BLUE
    assert image.getpixel((10, 7))[:3] == WHITE and image.getpixel((10, 12))[:3] == WHITE and image.getpixel((0, 10))[:3] == WHITE
    dashed = pixels(scene({'kind': 'path', 'd': 'M0,10H20', 'paint': {'fill': 'none', 'stroke': '#0000ff', 'stroke-width': 2, 'stroke-dasharray': '4 4'}}))
    assert dashed.getpixel((2, 10))[:3] == BLUE and dashed.getpixel((6, 10))[:3] == WHITE and dashed.getpixel((10, 10))[:3] == BLUE


def test_fill_rules_decide_whether_an_inner_square_is_a_hole():
    ring = 'M2,2H18V18H2Z M6,6H14V14H6Z'                              # both squares wind the same way
    even = pixels(scene({'kind': 'path', 'd': ring, 'paint': {'fill': '#ff0000', 'fill-rule': 'evenodd'}}))
    non = pixels(scene({'kind': 'path', 'd': ring, 'paint': {'fill': '#ff0000', 'fill-rule': 'nonzero'}}))
    assert even.getpixel((10, 10))[:3] == WHITE and even.getpixel((3, 10))[:3] == RED
    assert non.getpixel((10, 10))[:3] == RED and non.getpixel((3, 10))[:3] == RED
    reversed_inner = pixels(scene({'kind': 'path', 'd': 'M2,2H18V18H2Z M6,6V14H14V6Z', 'paint': {'fill': '#ff0000'}}))   # opposite winding: a hole even for nonzero
    assert reversed_inner.getpixel((10, 10))[:3] == WHITE and reversed_inner.getpixel((3, 10))[:3] == RED


def test_curves_and_arcs_are_flattened_to_the_right_shape():
    circle = pixels(scene({'kind': 'path', 'd': 'M10,2A8,8,0,1,1,10,18A8,8,0,1,1,10,2Z', 'paint': {'fill': '#ff0000'}}))
    assert circle.getpixel((10, 10))[:3] == RED and circle.getpixel((3, 10))[:3] == RED and circle.getpixel((1, 1))[:3] == WHITE and circle.getpixel((3, 3))[:3] == WHITE
    curve = pixels(scene({'kind': 'path', 'd': 'M0,20C0,0,20,0,20,20Z', 'paint': {'fill': '#0000ff'}}))
    assert curve.getpixel((10, 17))[:3] == BLUE and curve.getpixel((10, 2))[:3] == WHITE and curve.getpixel((1, 6))[:3] == WHITE
    relative = pixels(scene({'kind': 'path', 'd': 'm2,2h16v16h-16z', 'paint': {'fill': '#ff0000'}}))
    assert relative.getpixel((10, 10))[:3] == RED and relative.getpixel((1, 10))[:3] == WHITE


def test_an_ellipse_and_a_rounded_rect():
    image = pixels(scene({'kind': 'ellipse', 'bounds': {'x': 2, 'y': 2, 'width': 16, 'height': 16}, 'paint': {'fill': '#ff0000'}}))
    assert image.getpixel((10, 10))[:3] == RED and image.getpixel((2, 2))[:3] == WHITE
    rounded = pixels(scene({'kind': 'rect', 'bounds': {'x': 0, 'y': 0, 'width': 20, 'height': 20}, 'paint': {'fill': '#ff0000'}}))   # the default corner radius is 4
    assert rounded.getpixel((0, 0))[:3] == WHITE and rounded.getpixel((10, 10))[:3] == RED


def test_a_clip_cuts_the_item_in_scene_space_and_a_transform_moves_it():
    clipped = pixels(scene(rect(0, 0, 20, 20, fill='#ff0000'), clip={'x': 5, 'y': 5, 'width': 4, 'height': 4}))
    assert clipped.getpixel((6, 6))[:3] == RED and clipped.getpixel((4, 6))[:3] == WHITE and clipped.getpixel((9, 6))[:3] == WHITE and clipped.getpixel((6, 10))[:3] == WHITE
    moved = pixels(scene(rect(0, 0, 4, 4, fill='#ff0000'), transform=[1, 0, 0, 1, 10, 10]))
    assert moved.getpixel((11, 11))[:3] == RED and moved.getpixel((1, 1))[:3] == WHITE
    both = pixels(scene(rect(0, 0, 20, 20, fill='#ff0000'), transform=[1, 0, 0, 1, 10, 0], clip={'x': 0, 'y': 0, 'width': 15, 'height': 20}))
    assert both.getpixel((12, 5))[:3] == RED and both.getpixel((17, 5))[:3] == WHITE and both.getpixel((5, 5))[:3] == WHITE


def test_opacity_mixes_with_what_is_underneath_and_draw_order_is_kept():
    half = pixels(scene(rect(0, 0, 20, 20, fill='#000000', opacity=0.5)))
    assert abs(half.getpixel((10, 10))[0] - 128) <= 2
    over = pixels(scene(rect(0, 0, 20, 20, fill='#ff0000'), rect(0, 0, 20, 20, fill='#0000ff')))
    assert over.getpixel((10, 10))[:3] == BLUE
    under = pixels(scene(rect(0, 0, 20, 20, fill='#0000ff'), rect(0, 0, 20, 20, fill='#ff0000', **{'fill-opacity': 0.5})))
    r, g, b = under.getpixel((10, 10))[:3]
    assert abs(r - 128) <= 2 and g == 0 and abs(b - 127) <= 2


def test_text_is_drawn_where_the_anchor_puts_it_and_a_line_break_starts_a_lower_line():
    def words(text, anchor, x):
        return {'kind': 'text', 'runs': [{'text': text, 'x': x, 'y': 30, 'fontKey': 'sans', 'style': {'font-size': 20, 'fill': '#000000', 'text-anchor': anchor}}]}

    def dark_columns(image):
        return [x for x in range(image.width) if any(image.getpixel((x, y))[0] < 128 for y in range(image.height))]
    wide = {'bounds': {'x': 0, 'y': 0, 'width': 200, 'height': 80}}
    start, middle, end = (pixels({**wide, 'items': [{'transform': [1, 0, 0, 1, 0, 0], 'primitives': [words('Hello', a, x)]}]}) for a, x in (('start', 10), ('middle', 100), ('end', 190)))
    a, b, c = dark_columns(start), dark_columns(middle), dark_columns(end)
    assert a and b and c and 9 <= a[0] <= 14 and a[-1] < 80
    assert abs((b[0] + b[-1]) / 2 - 100) <= 4 and 186 <= c[-1] <= 191
    rows = [y for y in range(80) if any(start.getpixel((x, y))[0] < 128 for x in range(200))]
    assert 14 <= rows[0] and rows[-1] <= 36                          # the baseline is at y 30: capitals above it, a little below for descenders
    two = pixels({**wide, 'items': [{'transform': [1, 0, 0, 1, 0, 0], 'primitives': [{'kind': 'text', 'runs': [{'text': 'A A', 'x': 10, 'y': 20, 'fontKey': 'sans',
                                                                                                                  'style': {'font-size': 20, 'fill': '#000000'}}]}]}]})
    ys = [y for y in range(80) if any(two.getpixel((x, y))[0] < 128 for x in range(200))]
    assert ys[0] < 20 and ys[-1] >= 44                               # the second line's baseline is 25 lower (1.25 times 20)
    assert [y for y in ys if 22 <= y <= 27] == []                   # a gap between the two lines


def test_the_paper_and_a_scene_without_paper():
    sc = scene(rect(5, 5, 10, 10, fill='#ff0000'))
    sc['paper'] = '#f0f0f0'
    assert pixels(sc).getpixel((0, 0))[:3] == (240, 240, 240)
    clear = pixels(scene(rect(5, 5, 10, 10, fill='#ff0000')), paper=False)
    assert clear.getpixel((0, 0))[3] == 0 and clear.getpixel((10, 10)) == (255, 0, 0, 255)


def test_the_width_sets_the_size_and_keeps_the_aspect_ratio_and_the_picture_scales():
    sc = scene(rect(5, 5, 10, 10, fill='#ff0000'))
    big = pixels(sc, width_px=100)
    assert big.size == (100, 100) and big.getpixel((50, 50))[:3] == RED and big.getpixel((10, 10))[:3] == WHITE
    wide = {'bounds': {'x': 0, 'y': 0, 'width': 200, 'height': 100}, 'items': []}
    assert pixels(wide, width_px=50).size == (50, 25)


def test_the_painter_and_the_rasteriser_read_the_same_scene():
    sc = scene(rect(5, 5, 10, 10, fill='#ff0000'))
    assert '<rect' in painter.draw_scene(sc) and pixels(sc).getpixel((10, 10))[:3] == RED
