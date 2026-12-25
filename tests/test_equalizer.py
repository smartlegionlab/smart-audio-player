# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from smart_audio_player.core.equalizer import BAND_NAMES, Equalizer


def test_equalizer_defaults():
    equalizer = Equalizer()
    assert not equalizer.enabled
    assert set(equalizer.gains) == set(BAND_NAMES)
    assert equalizer.is_flat()


def test_equalizer_set_gain_clamped():
    equalizer = Equalizer()
    equalizer.set_gain("band0", 50.0)
    equalizer.set_gain("band1", -50.0)
    assert equalizer.gain("band0") == 12.0
    assert equalizer.gain("band1") == -12.0


def test_equalizer_unknown_band_ignored():
    equalizer = Equalizer()
    equalizer.set_gain("band99", 5.0)
    assert "band99" not in equalizer.gains


def test_equalizer_effective_respects_enabled():
    equalizer = Equalizer(gains={"band3": 6.0})
    assert equalizer.effective("band3") == 0.0
    equalizer.set_enabled(True)
    assert equalizer.effective("band3") == 6.0
    assert not equalizer.is_flat()


def test_equalizer_set_gains_and_payload():
    equalizer = Equalizer(gains={"band5": 3.0})
    equalizer.set_gains({"band6": -2.0})
    payload = equalizer.to_dict()
    assert payload["gains"]["band5"] == 3.0
    assert payload["gains"]["band6"] == -2.0
    assert payload["enabled"] is False
