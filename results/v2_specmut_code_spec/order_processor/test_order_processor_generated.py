import pytest

from sut.order_processor import process_order, PRODUCT_DATABASE, COUPON_DATABASE


def _order(items, is_member=False, is_weekday=True, coupon_code=None, city="Beijing"):
    """Build a syntactically valid order payload for testing."""
    return {
        "customer_id": "CUST-001",
        "is_member": is_member,
        "items": items,
        "coupon_code": coupon_code,
        "shipping_address": {"city": city},
        "is_weekday": is_weekday,
    }


def _subtotal(items):
    return sum(PRODUCT_DATABASE[pid]["price"] * q for pid, q in items)


def _find_items_for_subtotal(min_exclusive, max_inclusive, min_lines=1, include_upper=True):
    """Find a list of (product_id, quantity) tuples whose subtotal lies in a range.

    The range is (min_exclusive, max_inclusive] if include_upper is True,
    otherwise (min_exclusive, max_inclusive).
    """
    products = list(PRODUCT_DATABASE.items())

    def valid(subtotal):
        if include_upper:
            return min_exclusive < subtotal <= max_inclusive
        return min_exclusive < subtotal < max_inclusive

    # One line
    if min_lines <= 1:
        for pid1, info1 in products:
            max_q1 = min(info1["stock"], 10)
            for q1 in range(1, max_q1 + 1):
                subtotal1 = info1["price"] * q1
                if subtotal1 > max_inclusive:
                    break
                if valid(subtotal1):
                    return [(pid1, q1)]

    # Two lines
    if min_lines <= 2:
        for pid1, info1 in products:
            max_q1 = min(info1["stock"], 10)
            for q1 in range(1, max_q1 + 1):
                subtotal1 = info1["price"] * q1
                if subtotal1 > max_inclusive:
                    break
                for pid2, info2 in products:
                    max_q2 = min(info2["stock"], 10)
                    for q2 in range(1, max_q2 + 1):
                        subtotal2 = subtotal1 + info2["price"] * q2
                        if subtotal2 > max_inclusive:
                            break
                        if valid(subtotal2):
                            return [(pid1, q1), (pid2, q2)]

    # Three lines
    if min_lines <= 3:
        for pid1, info1 in products:
            max_q1 = min(info1["stock"], 10)
            for q1 in range(1, max_q1 + 1):
                subtotal1 = info1["price"] * q1
                if subtotal1 > max_inclusive:
                    break
                for pid2, info2 in products:
                    max_q2 = min(info2["stock"], 10)
                    for q2 in range(1, max_q2 + 1):
                        subtotal2 = subtotal1 + info2["price"] * q2
                        if subtotal2 > max_inclusive:
                            break
                        for pid3, info3 in products:
                            max_q3 = min(info3["stock"], 10)
                            for q3 in range(1, max_q3 + 1):
                                subtotal3 = subtotal2 + info3["price"] * q3
                                if subtotal3 > max_inclusive:
                                    break
                                if valid(subtotal3):
                                    return [(pid1, q1), (pid2, q2), (pid3, q3)]

    return None


def _find_order_with_small_positive_total():
    """Find (items, coupon_code, total_after) with total_after in (0, 1)."""
    fixed_coupons = {
        code: info
        for code, info in COUPON_DATABASE.items()
        if info["type"] == "fixed" and info["value"] > 0
    }
    for code, info in fixed_coupons.items():
        val = info["value"]
        items = _find_items_for_subtotal(val, val + 1, min_lines=1, include_upper=False)
        if items is not None:
            subtotal = _subtotal(items)
            total_after = subtotal - val
            if 0 < total_after < 1:
                return items, code, total_after
    return None, None, None


# =============================================================================
# 2.1 Input validation
# =============================================================================

def test_invalid_order_when_not_a_dict():
    """Spec 2.1.1: non-dict input yields the invalid-format error."""
    result = process_order(None)
    assert result == {"status": "Error", "message": "Invalid order format."}

def test_invalid_order_when_missing_required_key():
    """Spec 2.1.1: a missing required key yields the invalid-format error."""
    order = _order(items=[("P002", 1)])
    del order["coupon_code"]
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid order format."}

def test_is_weekday_rejects_integer_one():
    """Spec 2.1.2: integer 1 must NOT be accepted as a boolean is_weekday."""
    order = _order(items=[("P002", 1)])
    order["is_weekday"] = 1
    result = process_order(order)
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}

def test_empty_items_list_rejected():
    """Spec 2.1.3: an empty items list is rejected."""
    order = _order(items=[])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}

def test_non_list_items_rejected():
    """Spec 2.1.3: a non-list items value is rejected."""
    order = _order(items="P001")
    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}

def test_valid_single_item_basic_billing():
    """Spec 2.2.1/2.4: a valid single item accumulates subtotal and adds shipping."""
    order = _order(items=[("P002", 2)])
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(60.0)
    assert result["items"] == [{"name": "Mouse", "quantity": 2, "total": 50.0}]

def test_multi_item_subtotal_and_items_breakdown():
    """Spec 2.2.1: multiple valid items are summed and reported individually."""
    order = _order(items=[("P002", 2), ("P001", 1)])
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(1250.0)
    assert result["items"] == [
        {"name": "Mouse", "quantity": 2, "total": 50.0},
        {"name": "Laptop", "quantity": 1, "total": 1200.0},
    ]
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(0.0)  # total_after >= 200
    assert result["final_total"] == pytest.approx(1250.0)

def test_product_not_found():
    """Spec 2.2.1: an unknown product id produces the not-found message."""
    order = _order(items=[("X999", 1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Product 'X999' not found."}

def test_insufficient_stock():
    """Spec 2.2.1: requesting more than stock produces the stock message."""
    order = _order(items=[("P003", 1)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Insufficient stock for Keyboard. Available: 0, Requested: 1.",
    }

def test_error_aggregation_not_found_and_stock():
    """Spec 2.2.2: not-found and stock errors are all aggregated."""
    order = _order(items=[("X999", 1), ("P003", 1)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Product 'X999' not found. Insufficient stock for Keyboard. Available: 0, Requested: 1.",
    }

def test_invalid_item_quantity_zero():
    """Spec 2.2.1: a zero quantity is an invalid item format."""
    order = _order(items=[("P002", 0)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}

def test_invalid_item_product_id_not_string():
    """Spec 2.2.1: a non-string product id is invalid item data."""
    order = _order(items=[(123, 1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product '123'."}

def test_invalid_item_quantity_negative():
    """Spec 2.2.1: a negative quantity is invalid item data."""
    order = _order(items=[("P002", -1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}

def test_stock_boundary_exact_stock_succeeds():
    """Spec 2.2.1: requesting exactly the available stock is allowed."""
    product_id = None
    for pid, info in PRODUCT_DATABASE.items():
        if info["stock"] > 0:
            product_id = pid
            break
    assert product_id is not None, "No product with stock > 0 available for test"
    stock = PRODUCT_DATABASE[product_id]["stock"]
    order = _order(items=[(product_id, stock)])
    result = process_order(order)
    assert result["status"] == "Success"
    expected_subtotal = PRODUCT_DATABASE[product_id]["price"] * stock
    assert result["subtotal"] == pytest.approx(expected_subtotal)

def test_fixed_coupon_applies_discount():
    """Spec 2.3: a fixed coupon subtracts its value from the subtotal."""
    fixed_coupons = [
        (code, info["value"])
        for code, info in COUPON_DATABASE.items()
        if info["type"] == "fixed" and info["value"] > 0
    ]
    assert fixed_coupons, "No fixed coupon available for test"
    coupon_code, coupon_value = min(fixed_coupons, key=lambda x: x[1])
    items = _find_items_for_subtotal(coupon_value, 100000, min_lines=1)
    assert items is not None, "Could not find items with subtotal greater than fixed coupon"
    order = _order(items=items, coupon_code=coupon_code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(coupon_value)

def test_percent_coupon_applies_discount_for_multi_item_above_threshold():
    """Spec 2.3: percent coupon applies only for >1 item and subtotal > 50."""
    percent_coupons = [
        (code, info["value"])
        for code, info in COUPON_DATABASE.items()
        if info["type"] == "percent" and info["value"] != 0
    ]
    assert percent_coupons, "No percent coupon available for test"
    coupon_code, coupon_value = percent_coupons[0]
    items = _find_items_for_subtotal(50.0, 100000, min_lines=2)
    assert items is not None, "Could not find multi-item order with subtotal > 50"
    order = _order(items=items, coupon_code=coupon_code)
    result = process_order(order)
    assert result["status"] == "Success"
    expected_subtotal = _subtotal(items)
    assert result["subtotal"] == pytest.approx(expected_subtotal)
    assert result["discount"] == pytest.approx(expected_subtotal * coupon_value)

def test_percent_coupon_no_discount_when_multi_item_below_threshold():
    """Spec 2.3: percent coupon gives no discount if subtotal <= 50."""
    percent_coupons = [
        code
        for code, info in COUPON_DATABASE.items()
        if info["type"] == "percent"
    ]
    assert percent_coupons, "No percent coupon available for test"
    coupon_code = percent_coupons[0]
    items = _find_items_for_subtotal(0.0, 50.0, min_lines=2, include_upper=True)
    assert items is not None, "Could not find multi-item order with subtotal <= 50"
    order = _order(items=items, coupon_code=coupon_code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(0.0)

def test_member_weekday_discount():
    """Spec 2.3: member gets $5 discount on weekdays if subtotal > 100."""
    items = _find_items_for_subtotal(100.0, 100000, min_lines=1)
    assert items is not None, "Could not find order with subtotal > 100"
    order = _order(items=items, is_member=True, is_weekday=True)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(5.00)

def test_member_no_discount_on_weekend():
    """Spec 2.3: member discount does not apply on weekends."""
    items = _find_items_for_subtotal(100.0, 100000, min_lines=1)
    assert items is not None, "Could not find order with subtotal > 100"
    order = _order(items=items, is_member=True, is_weekday=False)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(0.0)

def test_non_member_no_discount():
    """Spec 2.3: non-members never get the member discount."""
    items = _find_items_for_subtotal(100.0, 100000, min_lines=1)
    assert items is not None, "Could not find order with subtotal > 100"
    order = _order(items=items, is_member=False, is_weekday=True)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(0.0)

def test_invalid_coupon_code_no_discount():
    """Spec 2.3: an unknown coupon code yields no discount (and no error)."""
    invalid_code = "NONEXISTENT_COUPON"
    while invalid_code in COUPON_DATABASE:
        invalid_code += "_X"
    items = _find_items_for_subtotal(0.0, 1000, min_lines=1)
    assert items is not None, "Could not find items for invalid coupon test"
    order = _order(items=items, coupon_code=invalid_code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(0.0)

def test_member_discount_not_applied_at_exact_100():
    """Spec 2.3: member weekday discount requires subtotal strictly greater than 100."""
    items = _find_items_for_subtotal(99.999, 100.0, min_lines=1, include_upper=True)
    if items is None:
        pytest.skip("No order with subtotal exactly 100.0 available")
    subtotal = _subtotal(items)
    if abs(subtotal - 100.0) > 1e-9:
        pytest.skip("Could not construct an order with subtotal exactly 100.0")
    order = _order(items=items, is_member=True, is_weekday=True)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(0.0)

def test_member_discount_applies_just_above_100():
    """Spec 2.3: member weekday discount applies for subtotal just above 100."""
    items = _find_items_for_subtotal(100.0, 101.0, min_lines=1, include_upper=True)
    if items is None:
        pytest.skip("No order with subtotal in (100, 101] available")
    subtotal = _subtotal(items)
    assert subtotal > 100.0 and subtotal <= 101.0
    order = _order(items=items, is_member=True, is_weekday=True)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(5.00)

def test_percent_coupon_applies_for_subtotal_just_above_50():
    """Spec 2.3: percent coupon threshold is strictly subtotal > 50."""
    percent_coupons = [
        (code, info["value"])
        for code, info in COUPON_DATABASE.items()
        if info["type"] == "percent" and info["value"] != 0
    ]
    if not percent_coupons:
        pytest.skip("No non-zero percent coupon available")
    coupon_code, coupon_value = percent_coupons[0]
    items = _find_items_for_subtotal(50.0, 51.0, min_lines=2, include_upper=True)
    if items is None:
        pytest.skip("No multi-item order with subtotal in (50, 51] available")
    subtotal = _subtotal(items)
    assert subtotal > 50.0 and subtotal <= 51.0
    order = _order(items=items, coupon_code=coupon_code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(subtotal * coupon_value)

def test_final_total_uses_member_discount_subtraction():
    """Spec 2.4: final total uses subtotal - discount, not subtotal + discount."""
    # Pick a subtotal where the shipping-band coincidence cannot hide a +/- mutation.
    items = _find_items_for_subtotal(100.0, 194.999, min_lines=1)
    if items is None:
        items = _find_items_for_subtotal(204.999, 100000, min_lines=1)
    if items is None:
        pytest.skip("No suitable member-discount order available")

    subtotal = _subtotal(items)
    order = _order(items=items, is_member=True, is_weekday=True)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(5.00)

    total_after_discount = subtotal - 5.00
    expected_shipping = 0.0 if total_after_discount >= 200.0 else 10.0
    assert result["final_total"] == pytest.approx(total_after_discount + expected_shipping)

def test_small_positive_total_after_fixed_coupon_not_clamped():
    """Spec 2.3: a small non-negative total after discount must not be zeroed."""
    items, coupon_code, total_after = _find_order_with_small_positive_total()
    if items is None:
        pytest.skip("No fixed-coupon order with total_after in (0, 1) available")

    subtotal = _subtotal(items)
    coupon_value = COUPON_DATABASE[coupon_code]["value"]
    assert 0 < subtotal - coupon_value < 1

    order = _order(items=items, coupon_code=coupon_code)
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(coupon_value)

    # total_after is in (0, 1), so standard shipping applies and clamping must not occur.
    assert result["final_total"] == pytest.approx((subtotal - coupon_value) + 10.0)

def test_total_after_discount_clamped_to_zero():
    """Spec 2.3/2.4: if discount exceeds subtotal, total_after is clamped to 0."""
    fixed_coupons = [
        (code, info["value"])
        for code, info in COUPON_DATABASE.items()
        if info["type"] == "fixed" and info["value"] > 0
    ]
    for coupon_code, coupon_value in sorted(fixed_coupons, key=lambda x: x[1], reverse=True):
        for pid, info in PRODUCT_DATABASE.items():
            if info["stock"] > 0 and info["price"] < coupon_value:
                items = [(pid, 1)]
                order = _order(items=items, coupon_code=coupon_code)
                result = process_order(order)
                assert result["status"] == "Success"
                assert result["discount"] == pytest.approx(coupon_value)
                # total_after is negative and must be clamped to 0; shipping is standard.
                assert result["final_total"] == pytest.approx(10.0)
                return

    # A percent coupon with rate > 1 can also make discount exceed subtotal.
    for coupon_code, info in COUPON_DATABASE.items():
        if info["type"] == "percent" and info["value"] > 1.0:
            items = _find_items_for_subtotal(50.0, 100000, min_lines=2)
            if items is not None:
                subtotal = _subtotal(items)
                order = _order(items=items, coupon_code=coupon_code)
                result = process_order(order)
                assert result["status"] == "Success"
                assert result["discount"] == pytest.approx(subtotal * info["value"])
                # total_after is negative and must be clamped to 0; shipping is standard.
                assert result["final_total"] == pytest.approx(10.0)
                return

    pytest.skip("No reachable scenario where discount exceeds subtotal with available data")

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.2 requires full error aggregation across all items, including after invalid item format errors.]
def test_error_aggregation_with_invalid_item_format():
    """Spec 2.2.2: a format error must NOT abort; it is aggregated with later errors."""
    order = _order(items=[("P002", 0), ("X999", 1)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Invalid item data for product 'P002'. Product 'X999' not found.",
    }

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.2 requires aggregating all item errors and returning them joined by spaces.]
def test_error_aggregation_format_error_after_other_errors():
    """Spec 2.2.2: a trailing format error must preserve errors already collected."""
    order = _order(items=[("X999", 1), ("P002", 0)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Product 'X999' not found. Invalid item data for product 'P002'.",
    }

# [Oracle Guard: Confirmed SUT Defect | Spec 2.2.1: quantity must be a positive integer and bool values must be rejected.]
def test_bool_quantity_is_rejected_as_invalid():
    """Spec 2.2.1: bool is NOT a valid positive integer quantity."""
    order = _order(items=[("P002", True)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.1: HALFPRICE percent coupon applies when subtotal > 50.0, regardless of number of item entries]
def test_percent_coupon_single_item_above_threshold():
    """Spec 2.3.1: HALFPRICE applies to subtotal > 50 even for a single item line."""
    order = _order(items=[("P002", 3)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(37.5)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(47.5)

# [Oracle Guard: Confirmed SUT Defect | Spec 2.3.3: coupon discount and member discount must be summed, not overwritten.]
def test_member_and_coupon_discount_stack():
    """Spec 2.3.3: coupon discount and member discount must be summed (10 + 5)."""
    order = _order(items=[("P001", 1)], coupon_code="SAVE10", is_member=True, is_weekday=True)
    result = process_order(order)
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(15.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1185.0)
