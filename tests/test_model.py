from datetime import date

from cielo import model as m
from cielo.weather import simulate


def test_model_beats_persistence_on_held_out_years():
    rows = simulate(date(2018, 1, 1), date(2021, 12, 31), seed=3)
    model = m.train(rows, date(2018, 1, 1), date(2020, 12, 31))
    res = m.evaluate(model, rows, (date(2018, 1, 1), date(2020, 12, 31)), (date(2021, 1, 1), date(2021, 12, 20)))
    assert res["mae_model"] < res["mae_persistence"]
    assert res["mae_model"] < res["mae_climatology"]


def test_predict_gives_seven_nights_in_range():
    rows = simulate(date(2020, 1, 1), date(2020, 12, 31), seed=1)
    model = m.train(rows, date(2020, 1, 1), date(2020, 11, 30))
    out = m.predict(model, [r for r in rows if r["date"] >= "2020-12-29"], "calama", date(2020, 12, 31))
    assert [o["night_of"] for o in out] == [f"2021-01-0{k}" for k in range(1, 8)]
    assert all(0 <= o["cloud"] <= 100 for o in out)


def test_simulator_is_repeatable():
    a = simulate(date(2024, 1, 1), date(2024, 1, 10), seed=7)
    b = simulate(date(2024, 1, 1), date(2024, 1, 10), seed=7)
    assert a == b
