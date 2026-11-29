# This file is part of ngdevkit
#
# ngdevkit is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.

import sys
import unittest
from pathlib import Path
from struct import pack
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import furtool


def adpcm_instrument(instrument_type):
    name = b"kick\0"
    features = b"NA" + pack("<H", len(name)) + name
    features += b"SM" + pack("<HHH", 4, 0xFFFF, 0)
    body = pack("<HH", 127, instrument_type) + features
    return furtool.binstream(b"INS2" + pack("<I", len(body) + 4) + body)


class MissingADPCMSampleTest(unittest.TestCase):
    def assert_missing_sample_error(self, instrument_type):
        with self.assertRaises(SystemExit) as raised:
            instrument = furtool.read_instrument(
                SimpleNamespace(), 2, adpcm_instrument(instrument_type), []
            )
            _ = instrument.sample
        self.assertEqual(
            str(raised.exception),
            "error: ADPCM instrument 02 (kick) has no sample",
        )

    def test_adpcm_a_without_sample_names_instrument(self):
        self.assert_missing_sample_error(37)

    def test_adpcm_b_without_sample_names_instrument(self):
        self.assert_missing_sample_error(38)


if __name__ == "__main__":
    unittest.main()
