#!/usr/bin/env python3
"""A camera card's milepost is cut to the tenth, never rounded up past the mile it is in: WSDOT's 'Stampede Pass Exit 62'
(I-90 at MP 62.97) read 'Milepost 63.0' on /states/washington/cameras/ (Q39 P3). Mileposts as the agencies give them in
config/passes.json and config/camera-pages.json; no network. Run after touching mp_tenth() or statecam_fig()."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

CASES = [(62.97, "62.9"),   # WSDOT I-90 'At MP 62.97 Stampede Pass Exit 62' (was 63.0)
         (61.7, "61.7"),    # WSDOT I-90 'at MP 61.7 Stampede Pass'
         (197.94, "197.9"),  # Caltrans I-80 absolute milepost, Floriston
         (14.25, "14.2"),   # was 14.3 (half-up)
         (55.95, "55.9"),   # ODOT overlay milepost
         (302.0, "302.0"),  # MDT mrm, Bozeman
         (52, "52.0"),
         (0.86, "0.8"),     # ODOT OR 58 near I-5 (Goshen)
         (None, None)]
bad = 0
for mp, want in CASES:
    got = b.mp_tenth(mp)
    if (None if got is None else str(got)) != want:
        bad += 1
        print(f"WRONG {mp!r} -> {got!r}, not {want!r}")
print(f"{len(CASES) - bad} of {len(CASES)} right")
sys.exit(bool(bad))
