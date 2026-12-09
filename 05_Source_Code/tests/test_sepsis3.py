"""Unit tests for the pure Sepsis-3 scoring functions."""

from __future__ import annotations

import pandas as pd

from acdss.cohort.sepsis3 import (CE_GCS, gcs_totals, pair_pf_ratios,
                                  score_cardio, score_cns, score_coag,
                                  score_liver, score_renal, score_resp,
                                  suspicion_time)

T = pd.Timestamp


def test_suspicion_abx_then_culture_within_24h():
    assert suspicion_time([T("2020-01-01 06:00")],
                          [T("2020-01-01 20:00")]) == T("2020-01-01 06:00")


def test_suspicion_culture_then_abx_within_72h():
    assert suspicion_time([T("2020-01-03 00:00")],
                          [T("2020-01-01 00:00")]) == T("2020-01-01 00:00")


def test_suspicion_outside_windows_is_none():
    assert suspicion_time([T("2020-01-05 00:01")], [T("2020-01-01 00:00")]) is None
    assert suspicion_time([T("2020-01-01 00:00")], [T("2020-01-02 00:01")]) is None
    assert suspicion_time([], [T("2020-01-01")]) is None


def test_suspicion_takes_earliest_pair():
    assert suspicion_time(
        [T("2020-01-02 00:00"), T("2020-01-04 00:00")],
        [T("2020-01-01 12:00"), T("2020-01-03 12:00")]) == T("2020-01-01 12:00")


def test_component_thresholds():
    assert [score_resp(x) for x in (450, 350, 250, 150, 50)] == [0, 1, 2, 3, 4]
    assert [score_coag(x) for x in (200, 120, 60, 30, 10)] == [0, 1, 2, 3, 4]
    assert [score_liver(x) for x in (1.0, 1.5, 3.0, 7.0, 13.0)] == [0, 1, 2, 3, 4]
    assert [score_cns(x) for x in (15, 13, 11, 7, 4)] == [0, 1, 2, 3, 4]
    assert [score_renal(x) for x in (1.0, 1.5, 2.5, 4.0, 6.0)] == [0, 1, 2, 3, 4]


def test_cardio_map_and_pressors():
    assert score_cardio(75, []) == 0
    assert score_cardio(65, []) == 1
    assert score_cardio(80, [("dobutamine", None)]) == 2
    assert score_cardio(80, [("dopamine", 10.0)]) == 3
    assert score_cardio(80, [("norepinephrine", 0.05)]) == 3
    assert score_cardio(80, [("norepinephrine", 0.2)]) == 4
    assert score_cardio(80, [("epinephrine", None)]) == 3
    assert score_cardio(None, []) == 0


def test_pf_pairing_uses_recent_fio2_else_room_air():
    po2 = pd.DataFrame({"charttime": [T("2020-01-01 12:00")], "valuenum": [84.0]})
    fio2 = pd.DataFrame({"charttime": [T("2020-01-01 10:00")], "valuenum": [50.0]})
    assert pair_pf_ratios(po2, fio2) == 84.0 / 0.5          # charted FiO2 %
    stale = pd.DataFrame({"charttime": [T("2020-01-01 02:00")], "valuenum": [50.0]})
    assert pair_pf_ratios(po2, stale) == 84.0 / 0.21        # >4h old -> room air
    assert pair_pf_ratios(po2.iloc[0:0], fio2) is None


def test_gcs_requires_all_three_components():
    full = pd.DataFrame({
        "charttime": [T("2020-01-01")] * 3,
        "itemid": list(CE_GCS),
        "valuenum": [3.0, 4.0, 5.0],
    })
    assert gcs_totals(full) == 12.0
    partial = full.iloc[:2]
    assert gcs_totals(partial) is None
