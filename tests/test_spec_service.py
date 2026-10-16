from app.services.spec_service import parse_specs, score_specs, normalize_requested_specs, required_spec_satisfied, spec_reason


def test_parser_recognizes_requested_patterns():
    specs, _ = parse_specs('16GB RAM, 16 GB, 512GB SSD, 15 inch, 15.6", i5, 5G, 4K, 6000mAh, 50MP, dedicated graphics, 4 star')
    assert specs["ram_gb"] == 16
    assert specs["storage_gb"] == 512
    assert parse_specs("1TB storage")[0]["storage_gb"] == 1024
    assert specs["storage_type"] == "ssd"
    assert specs["screen_inches"] == 15.6
    assert specs["processor"] == "i5"
    assert specs["five_g"] is True
    assert specs["video"] == "4k"
    assert specs["battery_mah"] == 6000
    assert specs["camera_mp"] == 50
    assert specs["gpu"] == "dedicated graphics"
    assert specs["energy_rating_stars"] == 4
    assert parse_specs("ryzen 7")[0]["processor"] == "ryzen7"
    assert parse_specs("m2 laptop")[0]["processor"] == "m2"


def test_parser_no_specs_and_required_language():
    assert parse_specs("something useful with no numeric specs") == ({}, [])
    specs, required = parse_specs("laptop with at least 16GB RAM and minimum 512GB SSD")
    assert specs["ram_gb"] == 16
    assert set(required) >= {"ram_gb", "storage_gb"}


def test_spec_scoring_numeric_size_and_exact_rules():
    assert score_specs({"ram_gb": 16}, {"ram_gb": 16})[0] == 1
    assert score_specs({"ram_gb": 8}, {"ram_gb": 16})[0] == .5
    assert score_specs({"screen_inches": 15.4}, {"screen_inches": 15})[0] == 1
    assert score_specs({"processor": "Intel Core i5"}, {"processor": "i5"})[0] == 1
    assert score_specs({"five_g": False}, {"five_g": True})[0] == 0
    assert score_specs({"ram_gb": 64}, {"ram_gb": 16})[0] == .8
    assert score_specs({"screen_inches": 16.4}, {"screen_inches": 15})[0] == .5
    assert score_specs({"screen_inches": 17}, {"screen_inches": 15})[0] == 0
    assert score_specs({"material": "steel"}, {"material": "wood"})[0] == 0
    assert score_specs({}, {"ram_gb": 16})[0] == 0
    assert required_spec_satisfied("ram_gb", 16, 64)


def test_unknown_specs_ignored_and_invalid_values_rejected():
    assert normalize_requested_specs({"made_up": 1, "ram_gb": 16}, [], "")[0] == {"ram_gb": 16}
    try:
        normalize_requested_specs({"ram_gb": "lots"}, [], "")
        assert False
    except ValueError:
        pass


def test_spec_reason_shows_requested_units():
    assert spec_reason({"spec":"ram_gb", "wanted":16, "actual":8}) == "8 GB RAM (you asked for 16 GB)"
    try:
        normalize_requested_specs({"ram_gb": 16.5}, [], "")
        assert False
    except ValueError:
        pass
