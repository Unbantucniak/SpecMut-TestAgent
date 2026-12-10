import pytest
from sut.order_processor import process_order, PRODUCT_DATABASE, COUPON_DATABASE


def make_order(**overrides):
    """Create a valid baseline order and apply overrides."""
    order = {
        "customer_id": "CUST-001",
        "is_member": False,
        "items": [("P002", 1)],
        "coupon_code": None,
        "shipping_address": {"city": "Beijing"},
        "is_weekday": True,
    }
    order.update(overrides)
    return order


# =============================================================================
# Module 1: Input validation
# =============================================================================

def test_invalid_order_not_a_dict():
    result = process_order("not a dict")
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_invalid_order_none():
    result = process_order(None)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_invalid_order_missing_required_fields():
    order = {"customer_id": "C001", "is_member": False}
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_invalid_order_missing_coupon_code():
    order = make_order()
    del order["coupon_code"]
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_is_weekday_must_be_boolean_string():
    order = make_order(is_weekday="yes")
    result = process_order(order)
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_is_weekday_must_be_boolean_int():
    order = make_order(is_weekday=1)
    result = process_order(order)
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_is_weekday_must_be_boolean_none():
    order = make_order(is_weekday=None)
    result = process_order(order)
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_items_must_be_a_list():
    order = make_order(items="P002")
    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


def test_items_must_be_a_list_not_tuple():
    order = make_order(items=(("P002", 1),))
    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


def test_items_must_not_be_empty():
    order = make_order(items=[])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


# =============================================================================
# Module 2: Item processing and stock validation
# =============================================================================

def test_invalid_product_id_type():
    order = make_order(items=[(123, 1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product '123'."}


def test_invalid_quantity_zero():
    order = make_order(items=[("P002", 0)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}


def test_invalid_quantity_negative():
    order = make_order(items=[("P002", -1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}


def test_invalid_quantity_float():
    order = make_order(items=[("P002", 1.5)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}


def test_product_not_found():
    order = make_order(items=[("P999", 1)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Product 'P999' not found."}


def test_insufficient_stock():
    order = make_order(items=[("P003", 1)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Insufficient stock for Keyboard. Available: 0, Requested: 1.",
    }


def test_multiple_item_errors_are_collected():
    order = make_order(items=[("P999", 1), ("P003", 2)])
    result = process_order(order)
    assert result["status"] == "Error"
    assert "Product 'P999' not found." in result["message"]
    assert "Insufficient stock for Keyboard. Available: 0, Requested: 2." in result["message"]


def test_multiple_item_errors_joined_with_space():
    order = make_order(items=[("P999", 1), ("P003", 1)])
    result = process_order(order)
    assert result["message"] == (
        "Product 'P999' not found. "
        "Insufficient stock for Keyboard. Available: 0, Requested: 1."
    )


def test_multiple_stock_errors_are_collected():
    order = make_order(items=[("P003", 1), ("P001", 11)])
    result = process_order(order)
    assert result["status"] == "Error"
    assert "Insufficient stock for Keyboard. Available: 0, Requested: 1." in result["message"]
    assert "Insufficient stock for Laptop. Available: 10, Requested: 11." in result["message"]


def test_all_item_errors_are_collected_including_invalid_item_data():
    # Specification: "If any error is found during this process, the system should
    # record all error messages and return them together after checking every item."
    # Therefore an invalid item line must not prematurely abort processing.
    order = make_order(items=[("P002", 0), ("P999", 1)])
    result = process_order(order)
    assert result["status"] == "Error"
    assert "Invalid item data for product 'P002'." in result["message"]
    assert "Product 'P999' not found." in result["message"]


def test_stock_quantity_equal_is_allowed():
    order = make_order(items=[("P001", 10)])
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(12000.0)


def test_stock_quantity_exceeded_by_one():
    order = make_order(items=[("P002", 31)])
    result = process_order(order)
    assert result["status"] == "Error"
    assert "Insufficient stock for Mouse. Available: 30, Requested: 31." in result["message"]


# =============================================================================
# Module 3: Discount calculation
# =============================================================================

def test_single_item_success_basic():
    order = make_order(items=[("P002", 1)])
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)
    assert result["items"] == [{"name": "Mouse", "quantity": 1, "total": 25.0}]


def test_multiple_items_subtotal_and_processed_items():
    order = make_order(items=[("P001", 1), ("P002", 2)])
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(1250.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1250.0)
    assert result["items"] == [
        {"name": "Laptop", "quantity": 1, "total": 1200.0},
        {"name": "Mouse", "quantity": 2, "total": 50.0},
    ]


def test_fixed_coupon_discount():
    order = make_order(items=[("P002", 2)], coupon_code="SAVE10")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(50.0)


def test_unknown_coupon_code_no_discount():
    order = make_order(items=[("P002", 2)], coupon_code="SAVE20")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(0.0)


def test_none_coupon_code_no_discount():
    order = make_order(items=[("P002", 2)], coupon_code=None)
    result = process_order(order)
    assert result["discount"] == pytest.approx(0.0)


def test_empty_string_coupon_code_no_discount():
    order = make_order(items=[("P002", 2)], coupon_code="")
    result = process_order(order)
    assert result["discount"] == pytest.approx(0.0)


def test_percent_coupon_applies_for_multi_item_order_above_threshold():
    # Two item lines, subtotal 75 > 50 -> 50% discount = 37.5
    order = make_order(items=[("P002", 2), ("P002", 1)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(37.5)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(47.5)


def test_percent_coupon_should_apply_to_single_item_order_above_threshold():
    # Specification: percent coupon has only a minimum spending threshold
    # (subtotal > 50). It must not be disabled merely because the order
    # contains a single line item.
    order = make_order(items=[("P002", 3)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(37.5)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(47.5)


def test_percent_coupon_no_discount_when_subtotal_not_above_threshold():
    # subtotal == 50: threshold is strictly greater than 50
    order = make_order(items=[("P002", 1), ("P002", 1)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)


def test_percent_coupon_no_discount_when_subtotal_below_threshold():
    order = make_order(items=[("P002", 1)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["discount"] == pytest.approx(0.0)


def test_member_discount_applied():
    order = make_order(items=[("P002", 5)], is_member=True, is_weekday=True)
    # subtotal 125 > 100
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(125.0)
    assert result["discount"] == pytest.approx(5.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(130.0)


def test_member_discount_not_applied_on_weekend():
    order = make_order(items=[("P001", 1)], is_member=True, is_weekday=False)
    result = process_order(order)
    assert result["discount"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1200.0)


def test_member_discount_not_applied_below_spending_threshold():
    order = make_order(items=[("P002", 3)], is_member=True, is_weekday=True)
    # subtotal 75, not > 100
    result = process_order(order)
    assert result["discount"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(85.0)


def test_member_discount_not_applied_for_non_member():
    order = make_order(items=[("P001", 1)], is_member=False, is_weekday=True)
    result = process_order(order)
    assert result["discount"] == pytest.approx(0.0)


def test_member_discount_requires_subtotal_strictly_greater_than_100():
    order = make_order(items=[("P002", 4)], is_member=True, is_weekday=True)
    # subtotal == 100, not > 100
    result = process_order(order)
    assert result["subtotal"] == pytest.approx(100.0)
    assert result["discount"] == pytest.approx(0.0)


def test_member_discount_accumulates_with_fixed_coupon():
    # Specification: "all discounts are accumulated" (所有折扣会累加).
    # Fixed coupon (10) + member discount (5) = 15, not one overwriting the other.
    order = make_order(
        items=[("P001", 1)],
        coupon_code="SAVE10",
        is_member=True,
        is_weekday=True,
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(15.0)
    assert result["final_total"] == pytest.approx(1185.0)


def test_member_discount_accumulates_with_percent_coupon():
    # Percent coupon 37.5 + member discount 5 = 42.5.
    order = make_order(
        items=[("P002", 2), ("P002", 1)],
        coupon_code="HALFPRICE",
        is_member=True,
        is_weekday=True,
    )
    result = process_order(order)
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(42.5)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(42.5)


# =============================================================================
# Module 4: Shipping cost calculation
# =============================================================================

def test_free_shipping_when_total_at_or_above_200():
    order = make_order(items=[("P001", 1)])
    result = process_order(order)
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1200.0)


def test_free_shipping_at_exactly_200():
    order = make_order(items=[("P002", 8)])
    result = process_order(order)
    assert result["subtotal"] == pytest.approx(200.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(200.0)


def test_free_shipping_for_guangzhou():
    order = make_order(items=[("P002", 1)], shipping_address={"city": "Guangzhou"})
    result = process_order(order)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(25.0)


def test_free_shipping_for_shenzhen():
    order = make_order(items=[("P002", 1)], shipping_address={"city": "Shenzhen"})
    result = process_order(order)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(25.0)


def test_default_shipping_for_other_city_below_threshold():
    order = make_order(items=[("P002", 1)], shipping_address={"city": "Shanghai"})
    result = process_order(order)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


# =============================================================================
# Module 5: Final bill structure
# =============================================================================

def test_final_bill_contains_all_expected_fields():
    order = make_order(items=[("P002", 1)])
    result = process_order(order)
    assert set(result.keys()) == {
        "status",
        "subtotal",
        "discount",
        "shipping_cost",
        "final_total",
        "items",
    }


def test_processed_items_preserve_order_and_values():
    order = make_order(items=[("P002", 2), ("P001", 1)])
    result = process_order(order)
    assert result["items"] == [
        {"name": "Mouse", "quantity": 2, "total": 50.0},
        {"name": "Laptop", "quantity": 1, "total": 1200.0},
    ]
