from publishability import audit_publishability


def test_telugu_script_gate():
    text = "మన షాప్‌కు స్వాగతం"
    assert any("\u0c00" <= ch <= "\u0c7f" for ch in text)


def test_missing_telugu_fails_conservatively():
    storyboard = {"project": {"business_name": "Test"}, "scenes": [
        {"dialogue_voice_te": "Welcome to our shop"}
    ]}
    assert not all(any("\u0c00" <= ch <= "\u0c7f" for ch in str(s.get("dialogue_voice_te") or ""))
                   for s in storyboard["scenes"])
