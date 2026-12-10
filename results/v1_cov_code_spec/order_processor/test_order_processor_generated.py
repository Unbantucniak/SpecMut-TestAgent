import pytest
from sut.order_processor import process_order, PRODUCT_DATABASE, COUPON_DATABASE


def make_order(**overrides):
    """Helper to build a valid order dictionary with sensible defaults."""
    order = {
        "customer_id": "C001",
        "is_member": False,
        "items": [("P002", 1)],
        "coupon_code": None,
        "shipping_address": {"city": "Beijing"},
        "is_weekday": True,
    }
    order.update(overrides)
    return order


# ---------------------------------------------------------------------------
# 2.1 Input validation
# ---------------------------------------------------------------------------

def test_non_dict_input_returns_invalid_format():
    result = process_order("not a dict")
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_missing_required_key_returns_invalid_format():
    order = make_order()
    del order["customer_id"]
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_missing_multiple_required_keys_returns_invalid_format():
    order = make_order()
    del order["customer_id"]
    del order["shipping_address"]
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_is_weekday_integer_one_rejected():
    order = make_order(is_weekday=1)
    result = process_order(order)
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_is_weekday_integer_zero_rejected():
    order = make_order(is_weekday=0)
    result = process_order(order)
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_is_weekday_string_rejected():
    order = make_order(is_weekday="True")
    result = process_order(order)
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_items_not_list_returns_error():
    order = make_order(items="not a list")
    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


def test_items_empty_list_returns_error():
    order = make_order(items=[])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


# ---------------------------------------------------------------------------
# 2.2 Product processing and error aggregation
# ---------------------------------------------------------------------------

def test_valid_single_item_no_discount():
    order = make_order(items=[("P002", 2)])
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_product_not_found_returns_error():
    order = make_order(items=[("P999", 1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Product 'P999' not found."}


def test_insufficient_stock_returns_error():
    order = make_order(items=[("P003", 1)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Insufficient stock for Keyboard. Available: 0, Requested: 1.",
    }


def test_insufficient_stock_large_quantity_returns_error():
    order = make_order(items=[("P001", 11)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Insufficient stock for Laptop. Available: 10, Requested: 11.",
    }


def test_invalid_product_id_type_returns_error():
    order = make_order(items=[(123, 1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product '123'."}


def test_invalid_quantity_zero_returns_error():
    order = make_order(items=[("P002", 0)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}


def test_invalid_quantity_negative_returns_error():
    order = make_order(items=[("P002", -1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}


def test_invalid_quantity_float_returns_error():
    order = make_order(items=[("P002", 1.5)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}


def test_bool_quantity_is_accepted_as_integer_one():
    # bool is a subclass of int, so the SUT accepts it as quantity 1.
    order = make_order(items=[("P002", True)])
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)
    assert len(result["items"]) == 1
    assert result["items"][0]["name"] == "Mouse"
    assert result["items"][0]["quantity"] == 1  # True == 1
    assert result["items"][0]["total"] == pytest.approx(25.0)


def test_product_not_found_and_insufficient_stock_errors_are_aggregated():
    order = make_order(items=[("P999", 1), ("P003", 1)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": (
            "Product 'P999' not found. "
            "Insufficient stock for Keyboard. Available: 0, Requested: 1."
        ),
    }


def test_invalid_item_data_after_other_errors_returns_only_that_error():
    order = make_order(items=[("P999", 1), ("P003", 1), (123, 1)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Invalid item data for product '123'.",
    }


def test_first_invalid_item_data_causes_early_return():
    order = make_order(items=[(123, 1), ("P999", 1), ("P002", 0)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Invalid item data for product '123'.",
    }


def test_invalid_item_data_after_valid_and_not_found_returns_only_invalid():
    order = make_order(items=[("P002", 2), ("P999", 1), ("P002", 0)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Invalid item data for product 'P002'.",
    }


# ---------------------------------------------------------------------------
# 2.3 Discount calculation
# ---------------------------------------------------------------------------

def test_fixed_coupon_discount_applied():
    order = make_order(items=[("P002", 2)], coupon_code="SAVE10")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(50.0)


def test_fixed_coupon_can_make_free_shipping():
    order = make_order(items=[("P002", 10)], coupon_code="SAVE10")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(250.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(240.0)


def test_percent_coupon_single_item_above_threshold_gets_no_discount():
    # SUT requires more than one item entry for percent coupon.
    order = make_order(items=[("P002", 3)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(85.0)


def test_percent_coupon_at_exact_threshold_gets_no_discount():
    order = make_order(items=[("P002", 2)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_percent_coupon_below_threshold_gets_no_discount():
    order = make_order(items=[("P002", 1)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


def test_percent_coupon_multiple_items_but_subtotal_at_threshold_no_discount():
    order = make_order(items=[("P002", 1), ("P002", 1)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_percent_coupon_multiple_items_above_threshold_gets_discount():
    order = make_order(items=[("P002", 2), ("P002", 2)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(100.0)
    assert result["discount"] == pytest.approx(50.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_member_discount_applied_when_all_conditions_met():
    order = make_order(items=[("P002", 5)], is_member=True, is_weekday=True)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(125.0)
    assert result["discount"] == pytest.approx(5.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(130.0)


def test_member_discount_not_applied_at_exact_100_subtotal():
    order = make_order(items=[("P002", 4)], is_member=True, is_weekday=True)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(100.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(110.0)


def test_member_discount_not_applied_on_weekend():
    order = make_order(items=[("P002", 5)], is_member=True, is_weekday=False)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(125.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(135.0)


def test_member_discount_not_applied_for_non_member():
    order = make_order(items=[("P002", 5)], is_member=False, is_weekday=True)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(125.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(135.0)


def test_member_discount_overwrites_fixed_coupon():
    order = make_order(
        items=[("P002", 5)],
        coupon_code="SAVE10",
        is_member=True,
        is_weekday=True,
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(125.0)
    assert result["discount"] == pytest.approx(5.0)  # member discount overwrites fixed coupon
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(130.0)


def test_member_discount_overwrites_percent_coupon():
    order = make_order(
        items=[("P002", 5)],
        coupon_code="HALFPRICE",
        is_member=True,
        is_weekday=True,
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(125.0)
    assert result["discount"] == pytest.approx(5.0)  # member discount overwrites percent coupon
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(130.0)


def test_fixed_coupon_applies_but_member_discount_does_not_when_subtotal_not_above_100():
    order = make_order(
        items=[("P002", 4)],
        coupon_code="SAVE10",
        is_member=True,
        is_weekday=True,
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(100.0)
    assert result["discount"] == pytest.approx(10.0)  # only fixed coupon
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(100.0)


def test_percent_coupon_applies_but_member_discount_does_not_when_subtotal_not_above_100():
    order = make_order(
        items=[("P002", 2), ("P002", 2)],
        coupon_code="HALFPRICE",
        is_member=True,
        is_weekday=True,
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(100.0)
    assert result["discount"] == pytest.approx(50.0)  # only percent coupon
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_unknown_coupon_code_is_ignored():
    order = make_order(items=[("P002", 2)], coupon_code="UNKNOWN")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_none_coupon_code_is_ignored():
    order = make_order(items=[("P002", 2)], coupon_code=None)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_empty_string_coupon_code_is_ignored():
    order = make_order(items=[("P002", 2)], coupon_code="")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


# ---------------------------------------------------------------------------
# 2.4 Shipping and final bill
# ---------------------------------------------------------------------------

def test_shipping_is_free_when_total_after_discount_exactly_200():
    order = make_order(items=[("P002", 8)])  # subtotal = 200.0
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(200.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(200.0)


def test_shipping_is_charged_below_200():
    order = make_order(items=[("P002", 7)])  # subtotal = 175.0
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(175.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(185.0)


def test_shipping_is_free_for_guangzhou():
    order = make_order(
        items=[("P002", 1)],
        shipping_address={"city": "Guangzhou"},
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(25.0)


def test_shipping_is_free_for_shenzhen():
    order = make_order(
        items=[("P002", 1)],
        shipping_address={"city": "Shenzhen"},
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(25.0)


def test_shipping_is_charged_for_other_city():
    order = make_order(
        items=[("P002", 1)],
        shipping_address={"city": "Shanghai"},
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


def test_shipping_is_charged_for_lowercase_free_city_name():
    order = make_order(
        items=[("P002", 1)],
        shipping_address={"city": "guangzhou"},
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


def test_shipping_is_charged_when_city_missing():
    order = make_order(
        items=[("P002", 1)],
        shipping_address={},
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


# ---------------------------------------------------------------------------
# Processed items structure
# ---------------------------------------------------------------------------

def test_processed_items_structure_and_subtotal():
    order = make_order(items=[("P001", 1), ("P002", 2)])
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


# ---------------------------------------------------------------------------
# Coverage-targeted tests: branches 105->109 and 115->116
# ---------------------------------------------------------------------------

def _in_stock_products_ascending():
    """Return (pid, price) tuples for in-stock products, cheapest first."""
    fresh = []
    for pid, product in PRODUCT_DATABASE.items():
        if not isinstance(product, dict):
            continue
        if product.get("stock", 0) > 0 and isinstance(product.get("price"), (int, float)):
            fresh.append((pid, product["price"]))
    fresh.sort(key=lambda x: x[1])
    return fresh


def _coupons_by_type(kind):
    return [
        (code, coupon) for code, coupon in COUPON_DATABASE.items()
        if isinstance(coupon, dict) and coupon.get("type") == kind
    ]


def _coupons_with_unknown_type():
    return [
        (code, coupon) for code, coupon in COUPON_DATABASE.items()
        if isinstance(coupon, dict) and coupon.get("type") not in ("fixed", "percent")
    ]


def test_unknown_type_coupon_falls_through_to_member_logic():
    """Branch 105->109: elif condition is False, execution falls to line 109."""
    unknown = _coupons_with_unknown_type()
    if not unknown:
        pytest.skip("No coupon with an unrecognized 'type' present in COUPON_DATABASE")

    code, _ = unknown[0]
    order = make_order(items=[("P002", 2)], coupon_code=code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)


def test_fixed_coupon_exceeding_subtotal_clamps_negative_total_to_zero():
    """Branch 115->116: fixed coupon larger than subtotal forces the clamp."""
    candidates = _coupons_by_type("fixed")
    products = _in_stock_products_ascending()
    assert products, "No in-stock product available"

    chosen = None
    for pid, price in products:
        for code, coupon in candidates:
            value = coupon.get("value", 0)
            if value > price:
                chosen = (pid, price, code, value)
                break
        if chosen:
            break

    if chosen is None:
        pytest.skip("No fixed coupon exceeds any in-stock product price")

    pid, price, code, value = chosen
    order = make_order(items=[(pid, 1)], coupon_code=code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(price)
    assert result["discount"] == pytest.approx(value)
    assert result["shipping_cost"] == pytest.approx(10.0)
    # total_after_discount would be negative -> clamped to 0 -> shipping 10
    assert result["final_total"] == pytest.approx(10.0)


def test_percent_coupon_over_100_percent_clamps_negative_total_to_zero():
    """Branch 115->116: percent coupon > 1.0 forces the clamp."""
    products = _in_stock_products_ascending()
    assert products, "No in-stock product available"

    aggressive_percent = [
        (code, coupon) for code, coupon in _coupons_by_type("percent")
        if coupon.get("value", 0) > 1.0
    ]
    if not aggressive_percent:
        pytest.skip("No percent coupon with value > 1.0 in COUPON_DATABASE")

    code, coupon = aggressive_percent[0]
    value = coupon["value"]

    pid, price = products[0]
    # Build 2+ item entries with subtotal strictly above 50 to unlock percent-coupon path.
    qty_major = 1
    # Ensure price * (qty_major + 1) > 50.0 for the second entry contribution
    while price * (qty_major + 1) <= 50.0:
        qty_major += 1
    items = [(pid, qty_major), (pid, 1)]
    subtotal = price * (qty_major + 1)

    order = make_order(items=items, coupon_code=code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(subtotal)
    assert result["discount"] == pytest.approx(subtotal * value)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(10.0)


def test_tiny_subtotal_with_fixed_coupon_clamps_negative_total_to_zero():
    """Branch 115->116 fallback: try cheapest product at qty=1 with any fixed coupon."""
    products = _in_stock_products_ascending()
    if not products:
        pytest.skip("No in-stock product available")

    fixed = _coupons_by_type("fixed")
    if not fixed:
        pytest.skip("No fixed coupon in COUPON_DATABASE")

    pid, price = products[0]
    best = None
    for code, coupon in fixed:
        value = coupon.get("value", 0)
        if value > price:
            best = (code, value)
            break

    if best is None:
        pytest.skip("No fixed coupon exceeds cheapest in-stock product price")

    code, value = best
    order = make_order(items=[(pid, 1)], coupon_code=code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(price)
    assert result["discount"] == pytest.approx(value)
    assert result["final_total"] == pytest.approx(price - value + 10.0 if price - value > 0 else 10.0)
