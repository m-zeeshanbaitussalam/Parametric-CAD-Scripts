import cadquery as cq

# ---------------- parameters (mm) ----------------
IN_W, IN_D, IN_H = 12.4, 8.4, 14.6   # cavity for ~12 x 8 x 14 USB adapter (+clearance)
WALL, FLOOR = 1.2, 1.2
BASE_DEPTH = 10.0
LID_DEPTH = IN_H - BASE_DEPTH
R_OUT, R_IN = 1.6, 0.6
OUT_W, OUT_D = IN_W + 2*WALL, IN_D + 2*WALL
BASE_H = FLOOR + BASE_DEPTH
LID_H = LID_DEPTH + FLOOR
KN_R, PIN_D, KN_GAP = 1.75, 1.9, 0.3   # hinge; 1.75 mm filament pin
AX_Y = OUT_D/2 + KN_R + 0.2
AX_Z = BASE_H
hx, mid = OUT_W/2, 2.4

def rbox(w, d, h, r, z0=0):
    return (cq.Workplane("XY").box(w, d, h, centered=(True, True, False))
            .edges("|Z").fillet(r).translate((0, 0, z0)))

def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1-x0, y1-y0, z1-z0, centered=False).translate((x0, y0, z0))

def cyl_x(r, x0, x1, y, z):
    return cq.Workplane("YZ").circle(r).extrude(x1-x0).translate((x0, y, z))

def cyl_y(r, y0, y1, x, z):
    return cq.Workplane("XZ").circle(r).extrude(y1-y0).translate((x, y1, z))

# ---------------- base ----------------
base = rbox(OUT_W, OUT_D, BASE_H, R_OUT).cut(rbox(IN_W, IN_D, BASE_DEPTH+1, R_IN, FLOOR))
for x0, x1 in [(-hx, -mid-KN_GAP), (mid+KN_GAP, hx)]:
    base = (base.union(cyl_x(KN_R, x0, x1, AX_Y, AX_Z))
                .union(box(x0, x1, OUT_D/2-0.5, AX_Y, AX_Z-2*KN_R, AX_Z))
                .union(cyl_x(KN_R, x0, x1, AX_Y, AX_Z-KN_R*1.2)))
base = base.union(box(-hx, hx, OUT_D/2-0.5, AX_Y, AX_Z-2*KN_R-1.5, AX_Z-KN_R-0.3))
# keyring loop (left side)
lx, lz, lr, lt = -hx-2.2, BASE_H-4.0, 2.6, 2.4
loop = cyl_y(lr, -lt/2, lt/2, lx, lz).union(box(lx, -hx+0.5, -lt/2, lt/2, lz-lr, lz+lr))
loop = loop.cut(cyl_y(1.15, -5, 5, lx, lz))
base = base.union(loop)
# snap ridge (front)
base = base.union(box(-3, 3, -OUT_D/2-0.4, -OUT_D/2+0.2, BASE_H-1.9, BASE_H-1.3))
base = base.cut(cyl_x(PIN_D/2, -hx-1, hx+1, AX_Y, AX_Z))

# ---------------- lid (closed position) ----------------
lid = rbox(OUT_W, OUT_D, LID_H, R_OUT, BASE_H).cut(rbox(IN_W, IN_D, LID_DEPTH, R_IN, BASE_H-0.01))
lid = lid.union(cyl_x(KN_R, -mid, mid, AX_Y, AX_Z)).union(box(-mid, mid, OUT_D/2-0.5, AX_Y, AX_Z, AX_Z+2*KN_R))
lid = lid.cut(cyl_x(PIN_D/2, -hx-1, hx+1, AX_Y, AX_Z))
TY = -OUT_D/2 - 0.5
tab = box(-3, 3, TY-1.0, TY+0.51, BASE_H-2.8, BASE_H+1.0).cut(box(-4, 4, TY, TY+2, BASE_H-3.0, BASE_H))
hook = box(-3, 3, TY-0.01, TY+0.45, BASE_H-2.8, BASE_H-2.05)
lid = lid.union(tab).union(hook)

# ---------------- export ----------------
cq.exporters.export(base, "usb_keycase_base.step")
lid_print = lid.rotate((0, 0, 0), (1, 0, 0), 180)
zmin = lid_print.val().BoundingBox().zmin
lid_print = lid_print.translate((0, 0, -zmin))
cq.exporters.export(lid_print, "usb_keycase_lid.step")

asm = cq.Assembly(name="USB_Keychain_Case")
asm.add(base, name="base", color=cq.Color(0.1, 0.1, 0.1))
asm.add(lid, name="lid", color=cq.Color(0.15, 0.15, 0.15))
asm.add(cyl_x(0.875, -hx, hx, AX_Y, AX_Z), name="pin_1.75mm_filament", color=cq.Color(0.8, 0.8, 0.8))
asm.save("usb_keycase_assembly.step")

for n, p in [("base", base), ("lid", lid)]:
    s = p.val()
    print(n, s.isValid(), round(s.Volume(), 1), s.BoundingBox().xlen, s.BoundingBox().ylen, s.BoundingBox().zlen)
print("interference", round(base.val().intersect(lid.val()).Volume(), 4))
