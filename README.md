# Parametric-CAD-Scripts

<p align="center"><img src="assets/social_preview.png" alt="Parametric-CAD-Scripts banner" width="100%" /></p>

[![CI](https://github.com/m-zeeshanbaitussalam/Parametric-CAD-Scripts/actions/workflows/ci.yml/badge.svg)](https://github.com/m-zeeshanbaitussalam/Parametric-CAD-Scripts/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Practical CAD-as-Code scripts for mechanical & embedded hardware design** across **CadQuery**, **Autodesk Fusion 360 Python API**, and **OpenSCAD**.

## Included Scripts
| Tool | File | What It Generates |
|---|---|---|
| CadQuery + `trimesh` + `manifold3d` | [cadquery/hex_textured_enclosure.py](cadquery/hex_textured_enclosure.py) | Wraps an aligned flat-top hex-groove texture around an existing STL enclosure using manifold boolean subtraction + generates a matching snap-tab lid (`STEP`/`STL`). |
| CadQuery | [cadquery/usb_keychain_case.py](cadquery/usb_keychain_case.py) | Hinged USB adapter keychain case using a `1.75 mm` filament hinge pin, keyring loop, and snap ridge; checks base/lid interference and exports `STEP`. |
| Fusion 360 Python API | [fusion360/sheet_metal_banana_leaf.py](fusion360/sheet_metal_banana_leaf.py) | Parametric formed sheet-metal leaf with trapezoidal hat rib, concentric bend radii, S-curve sweep, angled slit cutouts, mass report (steel/aluminium/brass), and `STEP`/`3MF` export. |
| OpenSCAD | [openscad/cat_ear_esp32c3_case.scad](openscad/cat_ear_esp32c3_case.scad) | Snap-lap cat-ear keychain gadget case sized for **Seeed XIAO ESP32-C3 + 0.96" SSD1306 OLED + GY-521 MPU6050 + LP503035 LiPo**. |

## Quick Start per CAD Tool
```bash
# 1. CadQuery scripts
pip install cadquery trimesh manifold3d
python cadquery/usb_keychain_case.py
python cadquery/hex_textured_enclosure.py

# 2. OpenSCAD CLI export
openscad -o cat_ear_case.stl openscad/cat_ear_esp32c3_case.scad

# 3. Fusion 360 script
# Load fusion360/sheet_metal_banana_leaf.py via Utilities -> ADD-INS -> Scripts and Add-Ins -> Run
```

## Running Syntax & Hygiene Tests
```bash
python -m unittest discover -s tests -v
```
*(CI verifies Python syntax and hygiene; CAD geometry kernels run locally when exporting `STEP`/`STL`/`3MF` files.)*

## Author & License
Authored by **Muhammad Zeeshan** ([GitHub](https://github.com/m-zeeshanbaitussalam)) · [MIT License](LICENSE)
