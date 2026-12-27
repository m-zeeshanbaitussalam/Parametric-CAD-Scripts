"""
Parametric hex-textured enclosure: hex-textured BASE + matching hex-textured LID
================================================================
Input : STL_CASING.stl  (the untextured base)
Output: casing_textured.stl   - base with hex grooves cut into its outer walls
        enclosure_lid.stl / .step - lid that closes the open face of the base

  pip install cadquery trimesh manifold3d numpy
  python hex_textured_enclosure.py STL_CASING.stl

How the base texture is made (inner geometry is never touched):
  groove = (thin outer skin, DEPTH thick) minus (raised hex tiles)
  casing_textured = casing - groove
The grooves only remove material within DEPTH (0.6 mm) of the outer wall.
Minimum wall thickness of the casing away from its port openings is > 2 mm,
so nothing breaks through into the cavity.

Base and lid use the SAME hex grid (same columns around the perimeter, same
row heights), so the pattern continues across the joint.
"""
import math
import sys

import cadquery as cq
import numpy as np
import trimesh

# ---------------- measured from STL_CASING.stl ------------------------------
CX, CY = 24.7944, 21.0674          # outline centre
W, H = 56.1708, 52.7730            # outer outline (X, Y)
R_CORNER = 13.73                   # outer corner radius
Z_FACE = 5.0                       # open face of casing (lid seats here)
Z_TOP = 29.6                       # top (display window) face of casing

# ---------------- texture ---------------------------------------------------
HEX_AF = 5.0         # raised hex tile, across flats
GROOVE = 0.8         # groove width between tiles
DEPTH = 0.6          # groove depth
SMOOTH_BAND = 3.0    # plain band left at the top edge of the base (as in photo)
TEXTURE_LID_FACE = True

# ---------------- lid -------------------------------------------------------
LID_T = 4.0          # lid plate thickness
TAB_H = 3.0          # tabs reach this far into the casing
TAB_W = 1.2          # tab thickness
CLEAR = 0.15         # gap tab <-> casing wall
BUMP = 0.25          # friction ridge on tab (0 = none); presses 0.1 mm into wall

# straight, clear stretches of the inner wall (x0, y0, x1, y1, outward normal)
TABS = [
    (12.0, 2.0 + CLEAR, 36.0, 2.0 + CLEAR + TAB_W, (0, -1)),    # front wall
    (14.0, 42.0 - CLEAR - TAB_W, 30.0, 42.0 - CLEAR, (0, 1)),   # back wall
    (45.0 - CLEAR - TAB_W, 20.0, 45.0 - CLEAR, 38.0, (1, 0)),   # right wall
]

Z0 = Z_FACE - LID_T                  # bottom (outer face) of lid
Z_TEX_TOP = Z_TOP - SMOOTH_BAND      # texture stops here on the base

PITCH = HEX_AF + GROOVE              # tile centre spacing, across flats
RC_CELL = PITCH / math.sqrt(3)
COL = 1.5 * RC_CELL                  # column spacing (flat-top hexes)


# ============================================================================
def outline(offset=0.0):
    w, h, r = W + 2 * offset, H + 2 * offset, R_CORNER + offset
    return (cq.Workplane("XY").center(CX, CY)
            .sketch().rect(w, h).vertices().fillet(r).finalize())


def slab(z0, z1, offset=0.0):
    return outline(offset).extrude(z1 - z0).translate((0, 0, z0)).val()


def perim_point(s):
    """Point + outward normal on the outer outline at arc length s."""
    a, b, r = W / 2 - R_CORNER, H / 2 - R_CORNER, R_CORNER
    q = math.pi / 2 * r

    def arc(cx, cy, a0):
        return lambda u: ((cx + r * math.cos(a0 + u / r), cy + r * math.sin(a0 + u / r)),
                          (math.cos(a0 + u / r), math.sin(a0 + u / r)))
    segs = [(2 * b, lambda u: ((a + r, -b + u), (1, 0))),
            (q, arc(a, b, 0)),
            (2 * a, lambda u: ((a - u, b + r), (0, 1))),
            (q, arc(-a, b, math.pi / 2)),
            (2 * b, lambda u: ((-a - r, b - u), (-1, 0))),
            (q, arc(-a, -b, math.pi)),
            (2 * a, lambda u: ((-a + u, -b - r), (0, -1))),
            (q, arc(a, -b, 1.5 * math.pi))]
    s %= sum(L for L, _ in segs)
    for L, f in segs:
        if s <= L:
            (x, y), n = f(s)
            return (x + CX, y + CY), n
        s -= L


PERIM = 4 * (W / 2 - R_CORNER) + 4 * (H / 2 - R_CORNER) + 2 * math.pi * R_CORNER


def hex_pts(af, sx=1.0):
    rc = af / math.sqrt(3)
    return [(sx * rc * math.cos(math.radians(60 * k)), rc * math.sin(math.radians(60 * k)))
            for k in range(6)]


def side_tiles(z_lo, z_hi):
    """Raised hex tiles around the walls, one shared grid for base and lid."""
    ncol = 2 * round(PERIM / COL / 2)      # even -> pattern closes seamlessly
    scol = PERIM / ncol
    k = scol / COL                         # tiny stretch so the wrap is exact
    tiles = []
    for i in range(ncol):
        (x, y), (nx, ny) = perim_point(i * scol)
        for j in range(-2, 12):
            z = Z0 + j * PITCH + (PITCH / 2 if i % 2 else 0)
            if z < z_lo - PITCH or z > z_hi + PITCH:
                continue
            plane = cq.Plane(origin=(x - nx * (DEPTH + 0.5), y - ny * (DEPTH + 0.5), z),
                             xDir=(-ny, nx, 0), normal=(nx, ny, 0))
            tiles.append(cq.Workplane(plane).polyline(hex_pts(HEX_AF, k)).close()
                         .extrude(DEPTH + 1.5).val())
    return tiles


def face_tiles():
    tiles = []
    for i in range(-8, 9):
        for j in range(-8, 9):
            x = CX + i * COL
            y = CY + j * PITCH + (PITCH / 2 if i % 2 else 0)
            if abs(x - CX) > W / 2 + 4 or abs(y - CY) > H / 2 + 4:
                continue
            tiles.append(cq.Workplane("XY").polyline(hex_pts(HEX_AF)).close()
                         .extrude(DEPTH + 1.0).translate((x, y, Z0 - 0.5)).val())
    return tiles


# ============================================================================
def build_lid():
    outer = slab(Z0, Z_FACE)
    core = slab(Z0 + DEPTH, Z_FACE, -DEPTH)
    skin_face = outer.intersect(
        cq.Workplane("XY").box(W + 10, H + 10, DEPTH, centered=(True, True, False))
        .translate((CX, CY, Z0)).val())
    skin_side = outer.cut(core).cut(skin_face)

    side = skin_side.intersect(cq.Compound.makeCompound(side_tiles(Z0, Z_FACE)))
    if TEXTURE_LID_FACE:
        face = skin_face.intersect(cq.Compound.makeCompound(face_tiles()))
    else:
        face = skin_face
    lid = cq.Workplane("XY").add(core.fuse(face, side).clean())

    for x0, y0, x1, y1, (nx, ny) in TABS:
        tab = (cq.Workplane("XY").box(x1 - x0, y1 - y0, TAB_H, centered=False)
               .translate((x0, y0, Z_FACE)).edges(">Z").chamfer(0.4))
        lid = lid.union(tab)
        if BUMP > 0:
            L = (x1 - x0) if nx == 0 else (y1 - y0)
            bl = L * 0.6
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            zb = Z_FACE + TAB_H - 1.0
            if nx == 0:
                b = (cq.Workplane("YZ").circle(BUMP).extrude(bl)
                     .translate((mx - bl / 2, y1 if ny > 0 else y0, zb)))
            else:
                b = (cq.Workplane("XZ").circle(BUMP).extrude(-bl)
                     .translate((x1 if nx > 0 else x0, my - bl / 2, zb)))
            lid = lid.union(b)
    return lid


def build_base_groove():
    """Solid = everything that must be removed from the casing walls."""
    skin = slab(Z_FACE, Z_TEX_TOP, 0.3).cut(slab(Z_FACE - 1, Z_TEX_TOP + 1, -DEPTH))
    return skin.cut(cq.Compound.makeCompound(side_tiles(Z_FACE, Z_TEX_TOP)))


def to_mesh(shape, tol=0.02):
    v, f = shape.tessellate(tol, 0.1)
    return trimesh.Trimesh(np.array([(p.x, p.y, p.z) for p in v]), np.array(f))


# ============================================================================
if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "STL_CASING.stl"

    print("building lid ...")
    lid = build_lid()
    cq.exporters.export(lid, "enclosure_lid.step")
    cq.exporters.export(lid, "enclosure_lid.stl", tolerance=0.02, angularTolerance=0.1)

    print("texturing base ...")
    groove = build_base_groove()
    cq.exporters.export(cq.Workplane().add(groove), "_groove.stl",
                        tolerance=0.02, angularTolerance=0.1)
    casing = trimesh.load(src)
    g = trimesh.load("_groove.stl")
    textured = trimesh.boolean.difference([casing, g], engine="manifold")
    textured.export("casing_textured.stl")

    print("base  :", src, "->", "casing_textured.stl",
          "| watertight", textured.is_watertight,
          "| removed %.1f mm3" % (casing.volume - textured.volume))
    print("lid   : enclosure_lid.stl / enclosure_lid.step")
