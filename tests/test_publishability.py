from publishability import has_telugu_script


def test_telugu_script_gate():
    assert has_telugu_script("మన షాప్‌కు స్వాగతం")


def test_missing_telugu_fails_conservatively():
    assert not has_telugu_script("Welcome to our shop")
    assert not has_telugu_script("")
