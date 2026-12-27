# 492 Attachment

This is a parametric slide-on bracket that mounts the
Pi/Pico enclosures on the 492 drive's aluminium box. It produces two parts,
`bracket.stl` and `C-plate.stl` which need to be screwed together. It is
designed in Python using [build123d](https://build123d.readthedocs.io/en/latest/index.html)

```
pip install build123d
cd 492_attachment
make          # builds the parts and moves the STL files to your home directory
make test     # small slices for test fits, rather than the full parts
```

The box dimensions (127 × 25.4 mm) were measured on one unit and the fit is
loose enough for low temperatures; adjust the parameters at the top of
`bracket.py` for yours (using the tests for the purpose)
