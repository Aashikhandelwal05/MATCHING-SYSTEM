from app.services.no_result_service import zero_result_message


def test_blocker_messages_name_the_main_blocker():
    cases = {
        "city": "nearby city",
        "budget": "higher budget",
        "duration": "different duration",
        "stock": "delivery from another city",
        "availability": "another city or time",
        "similarity": "different wording",
    }
    for blocker, expected in cases.items():
        message = zero_result_message("Electrical Repair", "service", "Mumbai", 4000, 2, blocker)
        assert expected in message
        assert "Electrical Repair" in message


def test_product_stock_message_uses_product_wording():
    message = zero_result_message("Laptops", "product", "Jaipur", 60000, None, "stock")
    assert "No Laptops products" in message
