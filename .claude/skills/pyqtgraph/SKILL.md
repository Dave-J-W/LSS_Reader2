---
name: pyqtgraph
description: Use when writing or testing pyqtgraph code in LSS_Reader2 - an ImageItem, PlotWidget, PlotItem, ViewBox, ColorBarItem or GraphicsLayoutWidget; a live detector image or frame movie in Qt; porting a matplotlib imshow (origin, extent, LogNorm, colormap, set_bad, colorbar) to pyqtgraph; a fast on-screen plot; or when a pyqtgraph image comes out transposed, upside down, cropped, auto-scaled per frame, the wrong colour, or a pixel test reads the wrong place.
---

# pyqtgraph in the reader

pyqtgraph is in `requirements-dev.txt` (`>=0.14,<0.15`). Facts below are tagged **MEASURED** (pyqtgraph 0.14.0,
PyQt5 5.15.11, Qt 5.15.2, numpy 2.5, offscreen platform, the owner's PC) or **READ** (the 0.14.0 source). After an
upgrade of pyqtgraph, PyQt5 or numpy, run `probe.py` beside this file (synthetic data, about a minute; `--mkqapp`
for the high-DPI case) and compare before trusting a tag.

**Scope:** pyqtgraph is for live on-screen views. Saved and paper figures stay matplotlib (the house style, and
`figures-that-cannot-lie`). Moving a reader view to pyqtgraph is the owner's call, on its own issue.

## Setup

- **Binding:** with no binding imported, pyqtgraph tries PyQt6, PySide6, PyQt5, PySide2 in that order (READ
  `pyqtgraph/Qt/__init__.py`). This venv has neither PyQt6 nor PySide6 (MEASURED), but a user's machine might.
  Import PyQt5 first, or set `PYQTGRAPH_QT_LIB=PyQt5`.
- **No `pg.mkQApp()`** in the reader or the tests. It sets `QT_ENABLE_HIGHDPI_SCALING=1` and PassThrough rounding
  before making the app (READ). Grabs then come out at devicePixelRatio 1.0417 on a 100-dpi screen: 833 × 417 for an
  800 × 400 viewport (MEASURED). Use the reader's QApplication, or the tests' existing one.
- **`useOpenGL` stays False** (remote desktop). `antialias`, `useNumba` default False (MEASURED).

## matplotlib `imshow` → pyqtgraph

| matplotlib | pyqtgraph | Why (tag) |
|---|---|---|
| `a[row, col]` | `pg.ImageItem(axisOrder='row-major')` | Default `'col-major'` draws a (4, 8) array 4 wide, 8 tall (MEASURED). Set it per item; `pg.setConfigOptions` changes every pyqtgraph user in the process. |
| `origin='lower'` | a PlotWidget / PlotItem | y points up, row 0 at the bottom (MEASURED). `pg.ImageView` inverts y (origin upper). |
| `interpolation='nearest'` | default | One sharp colour change at a 92 × magnified pixel edge (MEASURED). |
| `extent=(x0, x1, y0, y1)` | `img.setRect(x0, y0, x1 - x0, y1 - y0)` **after** the first `setImage`, and again after any shape change | It scales by the image's size at call time. Before the first image: 1948 × 312 instead of 4 × 1.6. A same-shape `setImage` keeps it; a half-size frame halves the extent (MEASURED). |
| fixed `vmin, vmax` | `setImage(a, autoLevels=False, levels=(lo, hi))` every step, or `img.setAutoLevels(False)` once | A plain `setImage` re-autolevels **every frame**, even after levels were given once (MEASURED). A uniform frame autolevels to (0, 255). |
| `LogNorm(vmin, vmax)` | draw `np.log10(a)` with levels `(log10 vmin, log10 vmax)` | No log norm exists. In pyqtgraph −inf draws the lowest colour, +inf the top one, NaN nothing (MEASURED). matplotlib instead treats ≤ 0, NaN **and ±inf** as bad (GREEN run). |
| `cmap='viridis'` | `img.setLookupTable((cm(np.linspace(0, 1, 256))[:, :3] * 255).astype(np.uint8))` with `cm = matplotlib.colormaps['viridis']` | Identical to imshow's colours at 7 values (0 of 255). `pg.colormap.get('viridis')` is within 1 of 255, and reads `pyqtgraph/colors/maps/*.csv`, a data file a frozen build must collect (MEASURED / READ). |
| `set_bad(...)` | NaN is **transparent**: the background shows | MEASURED on white. To match imshow's bad = lowest colour: `bad = ~(np.isfinite(a) & (a > 0))`, then put `lo - 1` there in the log10 frame. That value is baked into the frame, so `set_limits` must rebuild the last frame, not only set levels. |
| `colorbar` | `glw = pg.GraphicsLayoutWidget()`, `plot = glw.addPlot(row=0, col=0)`, `bar = pg.ColorBarItem(values=(lo, hi), colorMap=pg.ColorMap(np.linspace(0, 1, 256), lut), interactive=False)`, `glw.addItem(bar, row=0, col=1)`, `bar.setImageItem(img)` | The bar then sets the image's colour map and levels (READ `_update_items`), so change levels on both. For log10 data, `bar.axis.setLogMode(True)` labels 1, 10¹ … 10⁴ (MEASURED `tickStrings`). `tickValues` returns one `(spacing, values)` pair per level: majors, then minors (log10 2 … 9); join them to test. |
| an ROI rectangle | `pg.PlotCurveItem` around the pixel edges in extent units (index × pixel size), `setZValue(10)` | In extent units the box stays put when a binned frame arrives. `pg.RectROI` is draggable; use it only when the user should drag. |
| `aspect='equal'` | `vb.setAspectLocked(True)` and `vb.setRange(xRange=…, yRange=…, padding=0)` | **Never with `setLimits`:** on a 3015 × 688 widget, limits cropped a 487-wide image to x 115–372. Without them, the whole image showed (MEASURED). |
| pixels are data | keep `autoDownsample` off, and pass `autoDownsample=False` for frames over 32767 on a side | Downsampling averages. `setImage` turns it on by itself above 32767 (READ). |

## Speed (MEASURED, 3015 × 688 widget, the movie's size)

| Step (set the frame + paint) | 195 × 487 frame | 1043 × 981 frame |
|---|---|---|
| pyqtgraph float, linear or log10 levels | 3.0–3.5 ms | 3.1–3.6 ms |
| pyqtgraph uint8 | 2.8–3.3 ms | 1.6–1.9 ms |
| matplotlib imshow LogNorm, minimal figure, full draw | 41–43 ms | 73–76 ms |
| matplotlib, minimal figure, blitted | 30–34 ms | 62–64 ms |

The reader's own blitted movie step was 97 ms (#415). **Timing trap:** `PlotWidget.repaint()` does not paint the
scene, so it timed 0.0000 s. Repaint `w.viewport()` or `grab()` it. `setImage` alone takes about 10 µs; the
conversion to colours happens at paint (READ `ImageItem.render`).

## Testing offscreen

- **Pixel positions:** `p = w.mapFromScene(vb.mapViewToScene(QPointF(x, y)))` is in the viewport's logical pixels.
  Grab with `q = w.viewport().grab().toImage()` and multiply by `q.devicePixelRatio()`. That is 1.0 in a plain
  QApplication and 1.0417 under `mkQApp`; skipping it put a probe 6 device pixels off at x = 150 (MEASURED).
- **Grab to numpy:** `q = q.convertToFormat(QImage.Format_RGB888)`, `p = q.constBits()`, `p.setsize(q.byteCount())`,
  reshape by `q.bytesPerLine()`, then **`.copy()`**. A bare view outlives the QImage and crashed with an access
  violation (GREEN run).
- **Sample inside pixels, 2 or more device pixels from the image's edges:** the axis lines lie on or next to the
  image's outer pixels. Under `mkQApp` the bottom one covers the last row, and the left edge blends over 4 device
  pixels (MEASURED).
- **No fonts offscreen:** tick labels never render, so test `axis.tickValues` / `tickStrings`, not pixels of text.
- **Don't let a test confirm itself:** check colours against matplotlib's own rendering of the same array (Agg
  canvas, `buffer_rgba()`), not against the LUT the code under test built.
- `pg.exporters.ImageExporter(plotItem).export(path)` works offscreen (MEASURED). PyInstaller isn't in this venv;
  the build (`packaging/lss_reader.spec`) is untested with pyqtgraph.

## Common mistakes

- Transposed image → no `axisOrder='row-major'`.
- Image tiny, huge or far off → `setRect` before the first `setImage`, or not repeated after a shape change.
- Colours "breathe" between movie steps → levels not fixed on every `setImage`.
- Picture cropped with an aspect lock → `setLimits`.
- Holes show the background → NaN in the frame (from log10 of negatives, or real bad pixels).
- Hot pixels top-coloured where imshow drew them as bad → +inf not masked.
- Pixel test off by a few pixels → devicePixelRatio not applied, or `mkQApp` changed it.
