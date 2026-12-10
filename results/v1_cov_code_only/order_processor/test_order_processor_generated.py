import pytest

from sut.order_processor import process_order, PRODUCT_DATABASE, COUPON_DATABASE


def _order(items, coupon_code=None, is_member=False, is_weekday=True, city="Beijing"):
    return {
        "customer_id": "CUST-001",
        "is_member": is_member,
        "items": items,
        "coupon_code": coupon_code,
        "shipping_address": {"city": city},
        "is_weekday": is_weekday,
    }


# ---------------------------------------------------------------------------
# Input-validation tests (Module 0 / module 1)
# ---------------------------------------------------------------------------


def test_non_dict_order_returns_invalid_format():
    result = process_order(None)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_missing_required_field_returns_invalid_format():
    order = _order([("P002", 1)])
    del order["customer_id"]

    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_non_boolean_is_weekday_returns_error():
    order = _order([("P002", 1)], is_weekday="yes")

    result = process_order(order)
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_items_not_a_list_returns_error():
    order = _order([("P002", 1)])
    order["items"] = (("P002", 1),)

    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


def test_empty_items_returns_error():
    order = _order([])

    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


def test_invalid_product_id_type_returns_error():
    order = _order([(123, 1)])

    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product '123'."}


def test_zero_quantity_returns_error():
    order = _order([("P001", 0)])

    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P001'."}


def test_negative_quantity_returns_error():
    order = _order([("P001", -1)])

    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P001'."}


def test_non_integer_quantity_returns_error():
    order = _order([("P001", 1.5)])

    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P001'."}


def test_missing_product_is_reported():
    order = _order([("P999", 1)])

    result = process_order(order)
    assert result["status"] == "Error"
    assert "Product 'P999' not found." in result["message"]


def test_insufficient_stock_is_reported():
    order = _order([("P003", 1)])

    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Insufficient stock for Keyboard. Available: 0, Requested: 1.",
    }


def test_quantity_exceeding_stock_reported():
    order = _order([("P001", 11)])

    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Insufficient stock for Laptop. Available: 10, Requested: 11.",
    }


def test_multiple_product_errors_are_aggregated():
    order = _order([("P999", 1), ("P003", 1), ("P002", 1)])

    result = process_order(order)
    assert result["status"] == "Error"
    assert "Product 'P999' not found." in result["message"]
    assert "Insufficient stock for Keyboard. Available: 0, Requested: 1." in result["message"]


def test_invalid_item_returns_error_immediately_and_skips_later_items():
    order = _order([("P001", 0), ("P999", 1)])

    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P001'."}


def test_malformed_item_structure_raises_value_error():
    order = _order([("P001",)])

    with pytest.raises(ValueError):
        process_order(order)


# ---------------------------------------------------------------------------
# Happy-path subtotal / stock tests
# ---------------------------------------------------------------------------


def test_valid_single_item_order_with_standard_shipping():
    order = _order([("P002", 1)])

    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)
    assert len(result["items"]) == 1
    assert result["items"][0]["name"] == "Mouse"
    assert result["items"][0]["quantity"] == 1
    assert result["items"][0]["total"] == pytest.approx(25.0)


def test_valid_multiple_item_order_sums_subtotal_and_lists_items():
    order = _order([("P001", 1), ("P002", 2)])

    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(1250.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1250.0)
    assert len(result["items"]) == 2
    assert result["items"][0]["name"] == "Laptop"
    assert result["items"][0]["quantity"] == 1
    assert result["items"][0]["total"] == pytest.approx(1200.0)
    assert result["items"][1]["name"] == "Mouse"
    assert result["items"][1]["quantity"] == 2
    assert result["items"][1]["total"] == pytest.approx(50.0)


def test_stock_equal_to_requested_quantity_is_allowed():
    order = _order([("P001", 10)])

    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(12000.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(12000.0)
    assert result["items"][0]["quantity"] == 10


# ---------------------------------------------------------------------------
# Coupon tests
# ---------------------------------------------------------------------------


def test_fixed_coupon_applies():
    order = _order([("P002", 2)], coupon_code="SAVE10")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(50.0)


def test_fixed_coupon_and_guangzhou_shipping_free():
    order = _order([("P002", 1)], coupon_code="SAVE10", city="Guangzhou")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(15.0)


def test_percent_coupon_not_applied_to_single_item_even_over_threshold():
    order = _order([("P001", 1)], coupon_code="HALFPRICE")

    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1200.0)


def test_percent_coupon_applies_to_multiple_items_over_threshold():
    order = _order([("P001", 1), ("P002", 1)], coupon_code="HALFPRICE")

    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(1225.0)
    assert result["discount"] == pytest.approx(612.5)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(612.5)


def test_percent_coupon_not_applied_below_threshold():
    order = _order([("P002", 1)], coupon_code="HALFPRICE")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


def test_percent_coupon_boundary_subtotal_exactly_50_not_applied():
    # Two line items but subtotal exactly 50.0 -> condition uses strict > 50.0.
    order = _order([("P002", 1), ("P002", 1)], coupon_code="HALFPRICE")

    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_percent_coupon_boundary_just_over_50_applied():
    # Two line items, subtotal 75.0 (> 50.0) -> discount 50% = 37.5.
    order = _order([("P002", 2), ("P002", 1)], coupon_code="HALFPRICE")

    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(37.5)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(47.5)


def test_empty_string_coupon_code_is_ignored():
    order = _order([("P002", 1)], coupon_code="")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


# ---------------------------------------------------------------------------
# Member discount tests
# ---------------------------------------------------------------------------


def test_member_discount_applies_for_weekday_order_over_100():
    order = _order([("P001", 1)], is_member=True, is_weekday=True)

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(5.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1195.0)


def test_member_discount_not_applied_on_weekend():
    order = _order([("P001", 1)], is_member=True, is_weekday=False)

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1200.0)


def test_member_discount_not_applied_when_subtotal_is_100():
    order = _order([("P002", 4)], is_member=True, is_weekday=True)

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(100.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(110.0)


def test_member_discount_boundary_just_over_100():
    # P002 * 5 = 125.0 (> 100.0) -> member weekday discount 5.0.
    order = _order([("P002", 5)], is_member=True, is_weekday=True)

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(125.0)
    assert result["discount"] == pytest.approx(5.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(130.0)


def test_member_discount_not_applied_for_non_member():
    order = _order([("P001", 1)], is_member=False, is_weekday=True)

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1200.0)


def test_member_discount_overrides_fixed_coupon():
    order = _order([("P001", 1)], coupon_code="SAVE10", is_member=True, is_weekday=True)

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(5.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1195.0)


def test_member_discount_overrides_percent_coupon():
    order = _order(
        [("P001", 1), ("P002", 1)],
        coupon_code="HALFPRICE",
        is_member=True,
        is_weekday=True,
    )

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(1225.0)
    assert result["discount"] == pytest.approx(5.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1220.0)


def test_weekend_member_falls_back_to_coupon_discount():
    order = _order(
        [("P002", 2)], coupon_code="SAVE10", is_member=True, is_weekday=False
    )

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(50.0)


# ---------------------------------------------------------------------------
# Shipping tests
# ---------------------------------------------------------------------------


def test_shipping_free_when_total_after_discount_reaches_200():
    order = _order([("P002", 8)])

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(200.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(200.0)


def test_shipping_charged_when_total_after_discount_below_200():
    order = _order([("P002", 8)], coupon_code="SAVE10")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(200.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(200.0)


def test_guangzhou_address_gets_free_shipping():
    order = _order([("P002", 1)], city="Guangzhou")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(25.0)


def test_shenzhen_address_gets_free_shipping():
    order = _order([("P002", 1)], city="Shenzhen")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(25.0)


def test_other_city_pays_standard_shipping():
    order = _order([("P002", 1)], city="Shanghai")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


# ---------------------------------------------------------------------------
# Coupon-database edge cases
# ---------------------------------------------------------------------------


def test_unknown_coupon_code_is_ignored():
    order = _order([("P002", 1)], coupon_code="UNKNOWN")

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


def test_none_coupon_code_is_ignored():
    order = _order([("P002", 1)], coupon_code=None)

    result = process_order(order)
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


def test_coupon_with_unsupported_type_is_ignored():
    """Covers branch 105->109 (coupon type is neither 'fixed' nor 'percent').

    The branch is only reachable if COUPON_DATABASE actually contains such an
    entry. Skipping is used when the shipped database only contains 'fixed'
    and 'percent' coupons, because modifying SUT module globals is prohibited.
    """
    unsupported = [
        (code, coupon)
        for code, coupon in COUPON_DATABASE.items()
        if coupon.get("type") not in ("fixed", "percent")
    ]
    if not unsupported:
        pytest.skip(
            "COUPON_DATABASE contains only 'fixed'/'percent' coupons; "
            "branch 105->109 is unreachable without modifying SUT globals."
        )

    for code, _coupon in unsupported:
        order = _order([("P002", 1)], coupon_code=code)
        result = process_order(order)
        assert result["status"] == "Success"
        assert result["subtotal"] == pytest.approx(25.0)
        assert result["discount"] == pytest.approx(0.0)
        assert result["shipping_cost"] == pytest.approx(10.0)
        assert result["final_total"] == pytest.approx(35.0)


def test_total_after_discount_is_clamped_to_zero():
    """Covers branch 115->116 (total_after_discount < 0 -> clamped to 0).

    Only reachable if some in-stock product is cheaper than a fixed coupon
    value. Skipped if no such combination exists, since modifying SUT globals
    is prohibited.
    """
    candidates = []
    for pid, product in PRODUCT_DATABASE.items():
        if product["stock"] < 1:
            continue
        for code, coupon in COUPON_DATABASE.items():
            if coupon.get("type") != "fixed":
                continue
            if coupon["value"] > product["price"]:
                candidates.append((pid, product["price"], code, coupon["value"]))

    if not candidates:
        pytest.skip(
            "No fixed coupon value exceeds any in-stock product price; "
            "branch 115->116 is unreachable without modifying SUT globals."
        )

    for pid, price, code, value in candidates:
        order = _order([(pid, 1)], coupon_code=code, city="Beijing")
        result = process_order(order)
        assert result["status"] == "Success"
        assert result["subtotal"] == pytest.approx(price)
        assert result["discount"] == pytest.approx(value)
        # Clamped discount makes total_after_discount == 0; shipping is 10.0
        # for a Beijing (non free-shipping) address on a tiny cart.
        assert result["shipping_cost"] == pytest.approx(10.0)
        assert result["final_total"] == pytest.approx(10.0)
