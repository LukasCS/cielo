from cielo import forecast as fc


def test_clear_moonless_night_scores_100():
    assert fc.score(0, 8, 8, 0.0) == 100


def test_full_moon_caps_the_score():
    assert fc.score(0, 8, 0, 1.0) == 40


def test_overcast_scores_zero():
    assert fc.score(100, 8, 8, 0.0) == 0


def test_no_darkness_scores_zero():
    assert fc.score(0, 0, 0, 0.0) == 0


def test_labels():
    assert [fc.label(v) for v in (90, 75, 60, 30, 5)] == ["excellent", "excellent", "good", "fair", "poor"]


def test_nights_combines_cloud_and_darkness():
    out = fc.nights("san-pedro", [{"night_of": "2027-01-08", "lead": 1, "cloud": 5.0}])
    assert out[0]["moon_illumination"] < 0.05  # new moon is 2027-01-07
    assert out[0]["label"] == "excellent"
