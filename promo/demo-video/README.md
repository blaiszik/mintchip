# mintchip README hero GIF (Remotion)

An 18.5-second (276 frames @ 15 fps), 1280×720 looping GIF for `mintchip` ("One command.
Every surface."), written to `gallery/output/opener.gif`. It is sized for a README that shows
it about 850 px wide: body text is at least 20 px in the frame, key lines 26 px or more.

`make_assets.py` writes `report.txt` and `bench.json` (synthetic data) to a temporary
directory, runs every command the video types there, and stores the command, stdout, stderr and
exit code verbatim in `src/assets.json`. The chips in the close-up and on the end card come from
the same Python API; the chip count is `len(mintchip.CATALOG)`.

## Beats

1. **Wall of numbers (0–2.8 s)**: an agent's CI and benchmark reply with its 37 numbers
   highlighted, then `mintchip render report.txt --compact --format ansi` typed beneath it.
2. **Terminal (2.8–7.6 s)**: opens on that command and its ANSI output; then the `mintchip table`
   command and its shared-scale table (the zero line and the nested.json regression are marked),
   then the same table with `--format md`.
3. **HTML (7.6–12.3 s)**: the same data from `--format html --fragment`; a click opens the dist
   chip's popover (n, IQR, the clipped outlier), then a light-to-dark wipe.
4. **Distortions are announced (12.3–16.3 s)**: the `→240` mark in the text chip, the chevron in
   the SVG chip, and `mintchip render report.txt --compact --strict` printing the warning on
   stderr and exiting 1.
5. **End card (16.3–18.5 s)**: chip count, formats, four live chips and `uvx mintchip guide`.

## Rebuilding

Put the code you want to show first on the path, then:

```bash
# 1. Run the on-screen commands and store their real output
PYTHONPATH=../../src ../../.venv/bin/python make_assets.py

# 2. Render lossless PNG frames (reuses the sibling mintfig checkout's Remotion node_modules)
node render_frames.mjs "$TMPDIR/mintchip_opener_frames" 2

# 3. Quantize (FASTOCTREE, no dither), merge repeated frames, write gallery/output/opener.gif
../../../mintfig/.venv/bin/python make_gif.py --frames-dir "$TMPDIR/mintchip_opener_frames"
```

`make_gif.py --render` runs steps 2 and 3 together. It needs Pillow and NumPy (the mintfig
virtualenv has both); mintchip itself stays dependency-free.
