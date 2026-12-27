"""
Formed sheet-metal banana leaf — Muhammad Zeeshan
Autodesk Fusion 360 Python API script

HOW TO RUN
  Utilities tab > Add-Ins > Scripts and Add-Ins > Create (Python) > Edit,
  paste this file over the template, save, then Run.
  Each run opens a NEW design, so re-running never duplicates geometry.

WHAT IT BUILDS (Steps A-G of the workflow)
  A  Plan-view leaf outline (height H, max width W) on XY
  B  Sheet thickness t is a parameter that drives the whole cross-section
  C  Trapezoidal (hat) rib section on XZ with real inside/outside bend radii,
     plus slit cutouts with fully rounded roots
  D  Side-profile path on YZ: straight / S-curve (two tangent arcs) / straight;
     the section is swept along it, so rib + sheet follow the curve together
  E  Remaining sharp plan-view corners (base, tip, slit mouths) get a corner radius
  F  STEP export
  G  3MF export (falls back to STL on older Fusion builds)

COORDINATES
  Y = leaf height (0 at base), X = leaf width, Z = out of plane (rib + curve).
  Rib dimensions are measured on the FRONT (rib-side) surface.

All values in PARAMS are mm / degrees. Fusion's API works in cm internally;
the helpers below handle the conversion.
"""

import adsk.core
import adsk.fusion
import traceback
import math
import os

# --------------------------------------------------------------------------
# PARAMETERS - edit these and re-run
# --------------------------------------------------------------------------
PARAMS = {
    # Overall envelope
    'H': 279.4,              # overall height
    'W': 100.0,              # max width (plan view)
    't': 0.8,                # sheet thickness

    # Central rib (trapezoidal hat), front-surface dimensions
    'rib_top': 12.0,         # top (crown) width
    'rib_bot': 18.0,         # bottom (foot) width
    'rib_depth': 5.0,        # depth
    'bend_r': 0.8,           # inside bend radius at the 4 rib bends (1 x t)

    # Longitudinal side profile (must sum to H)
    'z_bot': 38.1,           # bottom straight
    'z_mid': 203.2,          # curved zone
    'z_top': 38.1,           # top straight
    'curve_offset': 12.0,    # Z offset between the top and bottom straights
                             # (S-curve). 0 = flat leaf. Negative = other way.

    # Plan-view outline
    'base_hw': 14.0,         # half-width at the base (keep > rib_bot/2 + ~3)
    'tip_hw': 12.0,          # half-width at the tip  (keep > rib_bot/2 + ~3)

    # Slit cutouts
    'slits_per_side': 6,
    'slit_w': 3.0,           # slit width (root is a full radius of slit_w/2)
    'slit_angle': 35.0,      # degrees above horizontal, rising toward the edge
    'slit_y0': 0.16,         # first slit position (fraction of H)
    'slit_y1': 0.84,         # last slit position (fraction of H)
    'slit_rib_gap': 5.0,     # clear gap between rib foot and slit root
    'slit_edge_margin': -3.0,  # <0: slit runs out through the edge (open notch)
                               # >0: closed slot stopping this far from the edge

    # Finishing
    'corner_r': 0.5,         # plan-view corner radius on sharp cut corners

    # Construction
    'sheet_margin': 10.0,    # extra sheet width beyond W before trimming
    'file_stem': 'BananaLeaf_Formed',
}

# Plan-view half-width profile: (height fraction, fraction of W/2).
# First and last rows are overridden by base_hw / tip_hw.
OUTLINE = [
    (0.00, 0.00),
    (0.04, 0.30),
    (0.12, 0.58),
    (0.25, 0.87),
    (0.40, 1.00),
    (0.55, 0.96),
    (0.70, 0.80),
    (0.83, 0.56),
    (0.93, 0.30),
    (1.00, 0.00),
]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def cm(v_mm):
    return v_mm / 10.0


def P(x, y, z=0.0):
    """Model-space point from mm."""
    return adsk.core.Point3D.create(cm(x), cm(y), cm(z))


def S(sketch, x, y, z=0.0):
    """Model-space mm coordinates -> that sketch's own coordinate system."""
    return sketch.modelToSketchSpace(P(x, y, z))


def nearest(curve, pt):
    """Whichever end SketchPoint of a sketch curve is closest to pt."""
    a, b = curve.startSketchPoint, curve.endSketchPoint
    return a if a.geometry.distanceTo(pt) <= b.geometry.distanceTo(pt) else b


def line_mid(line):
    g = line.geometry
    s, e = g.startPoint, g.endPoint
    return adsk.core.Point3D.create((s.x + e.x) / 2, (s.y + e.y) / 2, (s.z + e.z) / 2)


def validate(p):
    if abs(p['z_bot'] + p['z_mid'] + p['z_top'] - p['H']) > 0.01:
        raise ValueError('z_bot + z_mid + z_top must equal H')
    if p['rib_bot'] <= p['rib_top']:
        raise ValueError('rib_bot must be wider than rib_top')
    for k in ('base_hw', 'tip_hw'):
        if p[k] < p['rib_bot'] / 2 + p['bend_r'] + p['t'] + 1.0:
            raise ValueError(k + ' is too narrow - it would clip the rib bends')
    if p['curve_offset'] != 0 and abs(p['curve_offset']) >= p['z_mid']:
        raise ValueError('curve_offset is too large for the curved zone')


def outline_table(p):
    half = p['W'] / 2.0
    rows = []
    for i, (f, w) in enumerate(OUTLINE):
        if i == 0:
            rows.append((f, p['base_hw']))
        elif i == len(OUTLINE) - 1:
            rows.append((f, p['tip_hw']))
        else:
            rows.append((f, w * half))
    return rows


def half_width(f, p):
    """Linear estimate of the outline half-width at height fraction f."""
    tbl = outline_table(p)
    f = max(0.0, min(1.0, f))
    for (f0, w0), (f1, w1) in zip(tbl, tbl[1:]):
        if f <= f1:
            return w0 + (w1 - w0) * (f - f0) / (f1 - f0)
    return tbl[-1][1]


def offset_polyline(pts, d):
    """Offset an open 2D polyline by d to its right-hand side (sharp corners)."""
    segs = []
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, z1 - z0)
        ux, uz = (x1 - x0) / L, (z1 - z0) / L
        nx, nz = uz, -ux
        segs.append((x0 + nx * d, z0 + nz * d, ux, uz))
    out = [(segs[0][0], segs[0][1])]
    for a, b in zip(segs, segs[1:]):
        ax, az, adx, adz = a
        bx, bz, bdx, bdz = b
        den = adx * bdz - adz * bdx
        s = ((bx - ax) * bdz - (bz - az) * bdx) / den
        out.append((ax + adx * s, az + adz * s))
    _, _, ldx, ldz = segs[-1]
    x1, z1 = pts[-1]
    out.append((x1 + ldz * d, z1 - ldx * d))
    return out


# --------------------------------------------------------------------------
# Step C (section) - rib cross-section with bend radii, sketched on XZ at y=0
# --------------------------------------------------------------------------
def build_section(comp, p):
    t, rt, rb, d = p['t'], p['rib_top'], p['rib_bot'], p['rib_depth']
    ws = p['W'] + 2 * p['sheet_margin']

    front = [(-ws / 2, 0), (-rb / 2, 0), (-rt / 2, d), (rt / 2, d), (rb / 2, 0), (ws / 2, 0)]
    back = offset_polyline(front, t)          # back face sits t behind the front
    loop = front + back[::-1]                 # 12 vertices, closed

    sk = comp.sketches.add(comp.xZConstructionPlane)
    sk.name = 'C - Rib cross-section'
    lines_api = sk.sketchCurves.sketchLines
    pts = [S(sk, x, 0, z) for (x, z) in loop]

    lines = [lines_api.addByTwoPoints(pts[0], pts[1])]
    for k in range(1, len(pts) - 1):
        lines.append(lines_api.addByTwoPoints(lines[-1].endSketchPoint, pts[k + 1]))
    lines.append(lines_api.addByTwoPoints(lines[-1].endSketchPoint, lines[0].startSketchPoint))

    # Concentric bend radii: inside = bend_r, outside = bend_r + t
    ri = p['bend_r']
    bends_ok = 0
    for i in range(1, 5):
        (x0, z0), (x1, z1), (x2, z2) = front[i - 1], front[i], front[i + 1]
        turn = (x1 - x0) * (z2 - z1) - (z1 - z0) * (x2 - x1)
        r_front, r_back = (ri, ri + t) if turn > 0 else (ri + t, ri)
        for m, r in ((i, r_front), (11 - i, r_back)):
            la, lb = lines[m - 1], lines[m]
            try:
                sk.sketchCurves.sketchArcs.addFillet(la, line_mid(la), lb, line_mid(lb), cm(r))
                bends_ok += 1
            except Exception:
                pass  # leaves that corner sharp; reported at the end

    if sk.profiles.count < 1:
        raise RuntimeError('Cross-section sketch did not form a closed profile')
    return sk.profiles.item(0), bends_ok


# --------------------------------------------------------------------------
# Step D - side-profile path on YZ: straight / two tangent arcs / straight
# --------------------------------------------------------------------------
def build_path(comp, p):
    sk = comp.sketches.add(comp.yZConstructionPlane)
    sk.name = 'D - Side profile (bend path)'
    L_api = sk.sketchCurves.sketchLines
    A_api = sk.sketchCurves.sketchArcs

    H, a, Lm, A = p['H'], p['z_bot'], p['z_mid'], p['curve_offset']

    if abs(A) < 1e-6:
        first = L_api.addByTwoPoints(S(sk, 0, 0, 0), S(sk, 0, H, 0))
        return first, None

    sgn = 1.0 if A > 0 else -1.0
    Aa = abs(A)
    R = (Lm ** 2 + Aa ** 2) / (4.0 * Aa)      # radius of each of the two arcs
    th = math.asin((Lm / 2.0) / R)            # sweep angle of each arc
    sag = R - R * math.cos(th / 2.0)

    first = L_api.addByTwoPoints(S(sk, 0, 0, 0), S(sk, 0, a, 0))

    p1 = S(sk, 0, a + Lm / 2.0, sgn * Aa / 2.0)
    arc1 = A_api.addByThreePoints(first.endSketchPoint,
                                  S(sk, 0, a + R * math.sin(th / 2.0), sgn * sag),
                                  p1)

    p2 = S(sk, 0, a + Lm, A)
    arc2 = A_api.addByThreePoints(nearest(arc1, p1),
                                  S(sk, 0, a + Lm - R * math.sin(th / 2.0), sgn * (Aa - sag)),
                                  p2)

    L_api.addByTwoPoints(nearest(arc2, p2), S(sk, 0, H, A))
    return first, R


# --------------------------------------------------------------------------
# Step A - plan-view outline on XY
# --------------------------------------------------------------------------
def build_outline(comp, p):
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = 'A - Leaf outline (plan)'
    H = p['H']
    tbl = outline_table(p)

    left = adsk.core.ObjectCollection.create()
    right = adsk.core.ObjectCollection.create()
    for f, w in tbl:
        left.add(S(sk, -w, f * H))
        right.add(S(sk, w, f * H))
    spl_l = sk.sketchCurves.sketchFittedSplines.add(left)
    spl_r = sk.sketchCurves.sketchFittedSplines.add(right)

    L_api = sk.sketchCurves.sketchLines
    L_api.addByTwoPoints(nearest(spl_l, S(sk, -tbl[0][1], 0)), nearest(spl_r, S(sk, tbl[0][1], 0)))
    L_api.addByTwoPoints(nearest(spl_l, S(sk, -tbl[-1][1], H)), nearest(spl_r, S(sk, tbl[-1][1], H)))

    if sk.profiles.count < 1:
        raise RuntimeError('Outline sketch did not close')
    # Largest profile = the leaf
    best = max((sk.profiles.item(i) for i in range(sk.profiles.count)),
               key=lambda pr: pr.areaProperties().area)
    return best


# --------------------------------------------------------------------------
# Step C (cutouts) - slits as stadium slots on XY
# --------------------------------------------------------------------------
def draw_slot(sk, c1, c2, u, n, r):
    A_api = sk.sketchCurves.sketchArcs
    L_api = sk.sketchCurves.sketchLines

    def pt(c, a, b):
        return S(sk, c[0] + a[0] * b, c[1] + a[1] * b)

    neg_n = (-n[0], -n[1])
    neg_u = (-u[0], -u[1])
    a2 = A_api.addByThreePoints(pt(c2, n, r), pt(c2, u, r), pt(c2, neg_n, r))
    a1 = A_api.addByThreePoints(pt(c1, neg_n, r), pt(c1, neg_u, r), pt(c1, n, r))
    L_api.addByTwoPoints(nearest(a1, pt(c1, n, r)), nearest(a2, pt(c2, n, r)))
    L_api.addByTwoPoints(nearest(a2, pt(c2, neg_n, r)), nearest(a1, pt(c1, neg_n, r)))


def build_slits(comp, p):
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = 'C - Slit cutouts'
    H = p['H']
    r = p['slit_w'] / 2.0
    ang = math.radians(p['slit_angle'])
    n_s = int(p['slits_per_side'])
    x_in = p['rib_bot'] / 2.0 + p['slit_rib_gap'] + r

    drawn = 0
    for side in (-1, 1):
        for i in range(n_s):
            frac = 0.5 if n_s == 1 else i / float(n_s - 1)
            f = p['slit_y0'] + (p['slit_y1'] - p['slit_y0']) * frac
            cx, cy = side * x_in, f * H
            ux, uy = side * math.cos(ang), math.sin(ang)
            s = 0.0
            while s < 150.0:
                x, y = cx + ux * s, cy + uy * s
                if abs(x) >= half_width(y / H, p) - p['slit_edge_margin']:
                    break
                s += 0.25
            if s < p['slit_w']:
                continue
            draw_slot(sk, (cx, cy), (cx + ux * s, cy + uy * s), (ux, uy), (-uy, ux), r)
            drawn += 1

    profs = adsk.core.ObjectCollection.create()
    for i in range(sk.profiles.count):
        profs.add(sk.profiles.item(i))
    return profs, drawn


# --------------------------------------------------------------------------
# Through-all extrude (intersect / cut) along Z, limited to the leaf body
# --------------------------------------------------------------------------
def through_extrude(comp, profiles, op, body, dist_mm=400.0):
    ex = comp.features.extrudeFeatures
    inp = ex.createInput(profiles, op)
    inp.setSymmetricExtent(adsk.core.ValueInput.createByReal(cm(dist_mm)), True)
    inp.participantBodies = [body]
    return ex.add(inp)


# --------------------------------------------------------------------------
# Step E - plan-view corner radius on sharp thickness-direction edges
# --------------------------------------------------------------------------
def edge_info(edge, t_cm):
    g = edge.geometry
    if g.curveType != adsk.core.Curve3DTypes.Line3DCurveType:
        return None
    v0, v1 = edge.startVertex.geometry, edge.endVertex.geometry
    L = v0.distanceTo(v1)
    if L <= 0 or L > 3.0 * t_cm:
        return None
    if abs(v1.z - v0.z) / L < 0.9:            # must run through the thickness (Z)
        return None
    if edge.faces.count != 2:
        return None
    mid = adsk.core.Point3D.create((v0.x + v1.x) / 2, (v0.y + v1.y) / 2, (v0.z + v1.z) / 2)
    ok1, n1 = edge.faces.item(0).evaluator.getNormalAtPoint(mid)
    ok2, n2 = edge.faces.item(1).evaluator.getNormalAtPoint(mid)
    if not (ok1 and ok2) or math.degrees(n1.angleTo(n2)) < 10.0:
        return None                           # tangent / smooth edge - skip
    return (round(mid.x * 10, 2), round(mid.y * 10, 2), round(mid.z * 10, 2))


def add_fillet(comp, edges, r_cm):
    fi = comp.features.filletFeatures.createInput()
    rv = adsk.core.ValueInput.createByReal(r_cm)
    try:
        fi.edgeSetInputs.addConstantRadiusEdgeSetInput(edges, rv, False)
    except Exception:
        fi.addConstantRadiusEdgeSet(edges, rv, False)
    comp.features.filletFeatures.add(fi)


def round_corners(comp, p):
    t_cm, r_cm = cm(p['t']), cm(p['corner_r'])
    if r_cm <= 0:
        return 0, 0
    body = comp.bRepBodies.item(0)
    allc = adsk.core.ObjectCollection.create()
    for e in body.edges:
        if edge_info(e, t_cm):
            allc.add(e)
    total = allc.count
    if total == 0:
        return 0, 0

    # Fast path: one feature for every corner
    try:
        add_fillet(comp, allc, r_cm)
        return total, total
    except Exception:
        pass

    # Fallback: one corner at a time, skipping any that refuse
    tried, ok = set(), 0
    for _ in range(400):
        body = comp.bRepBodies.item(0)
        target = None
        for e in body.edges:
            key = edge_info(e, t_cm)
            if key and key not in tried:
                target = (e, key)
                break
        if not target:
            break
        tried.add(target[1])
        one = adsk.core.ObjectCollection.create()
        one.add(target[0])
        try:
            add_fillet(comp, one, r_cm)
            ok += 1
        except Exception:
            pass
    return ok, total


# --------------------------------------------------------------------------
# Steps F & G - export
# --------------------------------------------------------------------------
def export_files(design, body, ui, p):
    dlg = ui.createFolderDialog()
    dlg.title = 'Choose a folder for the STEP and 3MF files (Cancel to skip export)'
    if dlg.showDialog() != adsk.core.DialogResults.DialogOK:
        return 'Export skipped.'
    folder = dlg.folder
    em = design.exportManager
    out = []

    step_path = os.path.join(folder, p['file_stem'] + '.step')
    em.execute(em.createSTEPExportOptions(step_path, design.rootComponent))
    out.append(step_path)

    try:
        tmf_path = os.path.join(folder, p['file_stem'] + '.3mf')
        em.execute(em.createC3MFExportOptions(body, tmf_path))
        out.append(tmf_path)
    except Exception:
        stl_path = os.path.join(folder, p['file_stem'] + '.stl')
        opts = em.createSTLExportOptions(body, stl_path)
        opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        em.execute(opts)
        out.append(stl_path + '  (3MF not supported by this Fusion build - STL instead)')
    return 'Exported:\n  ' + '\n  '.join(out)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        p = PARAMS
        validate(p)

        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        comp = design.rootComponent
        feats = comp.features

        # C: section, D: path, sweep -> ribbed, curved sheet (rectangular in plan)
        section, bends_ok = build_section(comp, p)
        path_curve, arc_R = build_path(comp, p)
        try:
            path = feats.createPath(path_curve, True)
        except Exception:
            path = feats.createPath(path_curve)
        sw_in = feats.sweepFeatures.createInput(
            section, path, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        sw_in.orientation = adsk.fusion.SweepOrientationTypes.PerpendicularOrientationType
        feats.sweepFeatures.add(sw_in)
        body = comp.bRepBodies.item(0)
        body.name = 'Banana_Leaf'

        # A: trim to leaf outline
        outline = build_outline(comp, p)
        through_extrude(comp, outline, adsk.fusion.FeatureOperations.IntersectFeatureOperation, body)
        body = comp.bRepBodies.item(0)

        # C: slit cutouts
        slit_profiles, slits = build_slits(comp, p)
        if slit_profiles.count:
            through_extrude(comp, slit_profiles, adsk.fusion.FeatureOperations.CutFeatureOperation, body)
        body = comp.bRepBodies.item(0)

        # E: corner radii
        corners_ok, corners_total = round_corners(comp, p)
        body = comp.bRepBodies.item(0)

        # Verification report
        bb = body.boundingBox
        dx = (bb.maxPoint.x - bb.minPoint.x) * 10
        dy = (bb.maxPoint.y - bb.minPoint.y) * 10
        dz = (bb.maxPoint.z - bb.minPoint.z) * 10
        vol = body.volume                      # cm^3
        report = [
            'Banana leaf built.',
            '',
            'Bounding box: H {:.1f} x W {:.1f} x depth {:.1f} mm'.format(dy, dx, dz),
            '  (target H {:.1f}, W <= {:.1f})'.format(p['H'], p['W']),
            'Rib bend radii applied: {}/8'.format(bends_ok),
            'S-curve arc radius: {}'.format('flat' if arc_R is None else '{:.0f} mm'.format(arc_R)),
            'Slits cut: {}'.format(slits),
            'Corner radii applied: {}/{}'.format(corners_ok, corners_total),
            'Bodies in design: {}'.format(comp.bRepBodies.count),
            'Volume {:.2f} cm3  -> steel {:.0f} g, aluminium {:.0f} g, brass {:.0f} g'.format(
                vol, vol * 7.85, vol * 2.70, vol * 8.50),
        ]
        if dx > p['W'] + 0.5:
            report.append('WARNING: width exceeds W - reduce the 0.40/0.55 rows in OUTLINE.')

        report.append('')
        report.append(export_files(design, body, ui, p))
        ui.messageBox('\n'.join(report), 'Parametric banana leaf')

    except Exception:
        if ui:
            ui.messageBox('Failed:\n{}'.format(traceback.format_exc()))
