// Cat-ear keychain case: XIAO ESP32-C3 + 0.96" SSD1306 + GY-521 + LiPo 503035
// All dimensions in mm. Set PART to "front", "back" or "assembly".
PART = "assembly";

// ---- component sizes (from datasheets / vendor pages) ----
oled_pcb = [27.3, 27.8];     // 0.96" I2C OLED module PCB (27.0-27.3 x 27.0-27.8 depending on vendor)
oled_glass = [26.7, 19.26];  // black glass panel (active area 21.74 x 10.86)
xiao = [21, 17.8];           // Seeed XIAO ESP32-C3
gy521 = [20.5, 15.5];        // MPU6050 GY-521 board
batt = [35, 30, 5.3];        // LP503035 pouch cell (35 x 30 x 5 mm, up to 5.3)

// ---- design parameters ----
t = 1.6;  R = 4;  clr = 0.3;
IW = 35.8; IH = 34.3;                 // inner cavity
OW = IW + 2*t; OH = IH + 2*t;
pk = [oled_pcb[0]+0.6, oled_pcb[1]+0.5]; pk_dy = -3;   // OLED pocket, shifted down so glass is centred
win = [27.0, 19.6];                    // window = whole black glass
tf = 2.0; pcb_d = 2.6; b_d = 4.6;      // front plate / OLED PCB depth / electronics depth
zB0 = tf + pcb_d; zB1 = zB0 + b_d;
lap = 2.0; zL0 = zB1 + 0.2; zJ = zL0 + lap;
batt_d = batt[2] + 0.5; back = 1.4;
zF = zB1 + batt_d; zEnd = zF + back;
half = 0.75;
usb_y = IH/2 - 0.3 - 9;  usb_w = 9.6;  usb_z0 = zB0 + 0.2;  usb_h = 4.0;   // USB-C slot, left wall
$fn = 48;

module rr(w, h, r, z0, z1) translate([0,0,z0]) linear_extrude(z1-z0)
    offset(r=r) square([w-2*r, h-2*r], center=true);

module ear(x0, x1) {
    yb = OH/2 - 0.6; yt = OH/2 + 5.0; xt = (x0+x1)/2;
    translate([0,0,3.2]) linear_extrude(3.6) difference() {
        polygon([[x0,yb],[x1,yb],[xt,yt]]);
        offset(delta=-1.5) polygon([[x0,yb],[x1,yb],[xt,yt]]);
    }
}

module front() {
    difference() {
        union() {
            rr(OW, OH, R, 0, zJ);
            ear(-12.9, -4.9); ear(4.9, 12.9);
            translate([0, OH/2+1.9, 3.2]) cylinder(r=3.3, h=3.6);
        }
        // glass window
        translate([-win[0]/2, -win[1]/2, -1]) cube([win[0], win[1], tf+1.01]);
        // OLED PCB pocket
        translate([-pk[0]/2, pk_dy-pk[1]/2, tf]) cube([pk[0], pk[1], pcb_d+0.01]);
        // electronics cavity
        rr(IW, IH, R-t, zB0, zJ+1);
        // lap: remove outer half of wall so the back lid overlaps
        difference() { rr(OW+1, OH+1, R, zL0, zJ+1);
                       rr(IW+2*half, IH+2*half, R-t+half, zL0-1, zJ+2); }
        // USB-C slot (XIAO sits in the top half of the cavity, USB toward left wall)
        translate([-OW/2-1, usb_y-usb_w/2, usb_z0]) cube([t+2, usb_w, usb_h]);
        // keyring hole
        translate([0, OH/2+1.9, 0]) cylinder(r=1.6, h=zEnd);
    }
}

module back() {
    difference() {
        union() {
            // full wall + floor
            rr(OW, OH, R, zJ, zEnd);
            // lap (outer half of wall only)
            difference() { rr(OW, OH, R, zL0, zJ+0.01);
                           rr(OW-2*half, OH-2*half, R-half, zL0-1, zJ+1); }
        }
        rr(IW, IH, R-t, zJ-0.01, zF);        // battery cavity
    }
}

if (PART == "front") front();
else if (PART == "back") translate([0,0,zEnd]) mirror([0,0,1]) back();   // floor on the bed
else { front(); color("tan") back(); }
