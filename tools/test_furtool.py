#!/usr/bin/env python3
# Copyright (c) 2026 Damien Ciabrini
# This file is part of ngdevkit
#
# ngdevkit is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# ngdevkit is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with ngdevkit.  If not, see <http://www.gnu.org/licenses/>.

"""Tests for furtool macro parsing.

Run with: python3 -m unittest test_furtool (from this directory)
"""

import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import furtool


def macro(code, data, loop=255, word_size=0, macro_type=0):
    """Build one Furnace macro: 8-byte header followed by its data.

    word_size is the Furnace word size field: 0/1 are 8-bit, 2 is
    16-bit signed and 3 is 32-bit signed. macro_type is 0 for a
    sequence, 1 for ADSR and 2 for LFO.
    """
    fmt = {0: "B", 1: "b", 2: "<h", 3: "<i"}[word_size]
    header = bytes([
        code,
        len(data),
        loop,
        255,  # release
        0,  # mode
        (word_size << 6) | (macro_type << 1),
        0,  # delay
        1,  # speed
    ])
    return header + b"".join(struct.pack(fmt, value) for value in data)


def macro_block(*macros):
    """Build a whole MA feature payload from individual macros."""
    return struct.pack("<H", 8) + b"".join(macros) + bytes([255])


def read_ssg(*macros):
    block = macro_block(*macros)
    return furtool.read_ssg_macro(len(block), furtool.binstream(block))


class SsgMacroTest(unittest.TestCase):
    def test_unsupported_macros_are_skipped(self):
        # Pitch (4) has no load bit in nullsound, and the extended
        # macros (phase reset, PWM boundary, ...) have codes past the
        # end of furtool's name table. Both used to crash the build.
        expected = read_ssg(macro(0, [15]))
        actual = read_ssg(
            macro(0, [15]),
            macro(4, [0]),    # pitch
            macro(14, [1]),   # phase reset
            macro(15, [1]),   # extended macro (e.g. PWM boundary)
        )
        self.assertEqual(actual, expected)

    def test_skipped_macro_data_is_sized_by_word_size(self):
        # A 16-bit pitch macro (values that don't fit in 8 bits) and a
        # 32-bit extended macro must be skipped over their full data,
        # so that the macros after them still parse.
        expected = read_ssg(macro(0, [15, 12]))
        actual = read_ssg(
            macro(4, [300, -300], word_size=2),   # 16-bit pitch
            macro(15, [70000], word_size=3),      # 32-bit extended
            macro(0, [15, 12]),
        )
        self.assertEqual(actual, expected)

    def test_skipped_macro_type_and_loop_do_not_leak(self):
        # An ADSR/LFO macro that nullsound doesn't play must not trip
        # the sequence check, and its loop point must not become the
        # loop point of the macros that are played.
        expected = read_ssg(macro(0, [15, 12]))
        actual = read_ssg(
            macro(0, [15, 12]),
            macro(4, [0] * 9, loop=0, macro_type=1),  # ADSR pitch
        )
        self.assertEqual(actual, expected)

    def test_supported_macro_is_still_checked(self):
        # Macros nullsound does play keep the strict checks: a 16-bit
        # volume macro cannot be represented and must not pass silently.
        with self.assertRaises(AssertionError):
            read_ssg(macro(0, [300], word_size=2))
        with self.assertRaises(AssertionError):
            read_ssg(macro(0, [15] * 9, macro_type=1))


class AdpcmMacroTest(unittest.TestCase):
    def read_adpcm_a(self, *macros):
        block = macro_block(*macros)
        features = (
            b"NA" + struct.pack("<H", 5) + b"test\x00"
            + b"SM" + struct.pack("<HHH", 4, 0, 0)
            + b"MA" + struct.pack("<H", len(block)) + block
        )
        instrument = (
            b"INS2" + struct.pack("<I", 4 + len(features))
            + struct.pack("<HH", 127, 37)  # version, ADPCM-A
            + features
        )
        return furtool.read_instrument(
            None, 0, furtool.binstream(instrument), [None])

    def test_hidden_macros_are_skipped(self):
        # Only the one-step volume macro is played for ADPCM-A. A
        # 16-bit pitch macro or a hidden extended macro next to it
        # used to stop the build in read_macro_data.
        ins = self.read_adpcm_a(
            macro(0, [10]),
            macro(4, [300], word_size=2),
            macro(20, [1] * 9, macro_type=2),
        )
        self.assertEqual(ins.volume, 10)


if __name__ == "__main__":
    unittest.main()
