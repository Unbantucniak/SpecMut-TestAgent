import pytest

from sut.order_processor import process_order, PRODUCT_DATABASE, COUPON_DATABASE


# -----------------------------------------------------------------------------
# Helper: build a valid order dict, allowing per-test overrides.
# -----------------------------------------------------------------------------
def make_order(**overrides):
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


# =============================================================================
# Module 1: Input validation
# =============================================================================
def test_non_dict_order_returns_invalid_format():
    result = process_order("this is not a dict")
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_missing_single_required_key_returns_invalid_format():
    order = make_order()
    del order["coupon_code"]
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_missing_customer_id_returns_invalid_format():
    order = make_order()
    del order["customer_id"]
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid order format."}


def test_is_weekday_string_is_rejected():
    result = process_order(make_order(is_weekday="yes"))
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_is_weekday_integer_one_is_rejected():
    # Spec: integers 1/0 are NOT valid booleans and must be rejected.
    result = process_order(make_order(is_weekday=1))
    assert result == {"status": "Error", "message": "is_weekday must be a boolean."}


def test_items_not_a_list_is_rejected():
    result = process_order(make_order(items="P002"))
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


def test_empty_items_list_is_rejected():
    result = process_order(make_order(items=[]))
    assert result == {"status": "Error", "message": "Order must contain at least one item."}


# =============================================================================
# Module 2: Item validation / error messages
# =============================================================================
def test_non_string_product_id_is_invalid_item_data():
    result = process_order(make_order(items=[(123, 1)]))
    assert result == {"status": "Error", "message": "Invalid item data for product '123'."}


def test_zero_quantity_is_invalid_item_data():
    result = process_order(make_order(items=[("P001", 0)]))
    assert result == {"status": "Error", "message": "Invalid item data for product 'P001'."}


def test_negative_quantity_is_invalid_item_data():
    result = process_order(make_order(items=[("P001", -2)]))
    assert result == {"status": "Error", "message": "Invalid item data for product 'P001'."}


def test_boolean_quantity_is_invalid_item_data():
    # Spec: quantity must be int AND not bool. True must be rejected.
    result = process_order(make_order(items=[("P002", True)]))
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}


def test_unknown_product_reports_not_found():
    result = process_order(make_order(items=[("P999", 1)]))
    assert result == {"status": "Error", "message": "Product 'P999' not found."}


def test_insufficient_stock_for_out_of_stock_product():
    result = process_order(make_order(items=[("P003", 1)]))
    assert result == {
        "status": "Error",
        "message": "Insufficient stock for Keyboard. Available: 0, Requested: 1.",
    }


def test_insufficient_stock_for_laptop():
    result = process_order(make_order(items=[("P001", 11)]))
    assert result == {
        "status": "Error",
        "message": "Insufficient stock for Laptop. Available: 10, Requested: 11.",
    }


# =============================================================================
# Module 2b: Full error aggregation (requirement 2.2.2)
# =============================================================================
def test_missing_product_and_stock_errors_are_aggregated():
    result = process_order(make_order(items=[("P999", 1), ("P003", 1)]))
    assert result == {
        "status": "Error",
        "message": "Product 'P999' not found. "
                   "Insufficient stock for Keyboard. Available: 0, Requested: 1.",
    }


def test_format_error_is_aggregated_with_missing_product():
    # Spec requires format errors to be accumulated, not returned immediately.
    result = process_order(make_order(items=[("P999", 1), ("P001", 0)]))
    assert result == {
        "status": "Error",
        "message": "Product 'P999' not found. Invalid item data for product 'P001'.",
    }


def test_format_error_first_then_missing_product_are_aggregated():
    result = process_order(make_order(items=[("P001", 0), ("P999", 1)]))
    assert result == {
        "status": "Error",
        "message": "Invalid item data for product 'P001'. Product 'P999' not found.",
    }


def test_error_result_contains_only_status_and_message():
    result = process_order(make_order(items=[("P999", 1)]))
    assert set(result.keys()) == {"status", "message"}


# =============================================================================
# Module 3: Coupon discounts
# =============================================================================
def test_fixed_coupon_save10_large_order():
    result = process_order(make_order(items=[("P001", 1)], coupon_code="SAVE10"))
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1190.0)


def test_fixed_coupon_save10_small_order():
    result = process_order(make_order(items=[("P002", 1)], coupon_code="SAVE10"))
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(10.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(25.0)


def test_percent_coupon_single_item_above_threshold_applies_discount():
    # Spec: subtotal 75 > 50 -> 50% discount, regardless of number of item entries.
    result = process_order(make_order(items=[("P002", 3)], coupon_code="HALFPRICE"))
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(37.5)
    assert result["final_total"] == pytest.approx(47.5)


def test_percent_coupon_multi_item_above_threshold_applies_discount():
    result = process_order(
        make_order(items=[("P002", 2), ("P002", 1)], coupon_code="HALFPRICE")
    )
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(37.5)


def test_percent_coupon_at_threshold_does_not_apply():
    # Spec: subtotal strictly greater than 50 is required; exactly 50 -> no discount.
    result = process_order(make_order(items=[("P002", 2)], coupon_code="HALFPRICE"))
    assert result["subtotal"] == pytest.approx(50.0)
    assert result["discount"] == pytest.approx(0.0)


def test_percent_coupon_below_threshold_does_not_apply():
    result = process_order(make_order(items=[("P002", 1)], coupon_code="HALFPRICE"))
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(35.0)


def test_invalid_coupon_code_gives_no_discount():
    result = process_order(make_order(items=[("P002", 1)], coupon_code="BOGUS"))
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(0.0)


def test_empty_coupon_code_gives_no_discount():
    result = process_order(make_order(items=[("P002", 1)], coupon_code=""))
    assert result["status"] == "Success"
    assert result["discount"] == pytest.approx(0.0)


# =============================================================================
# Module 3b: Member weekday discount
# =============================================================================
def test_member_weekday_large_order_gets_member_discount():
    result = process_order(
        make_order(is_member=True, is_weekday=True, items=[("P001", 1)], coupon_code=None)
    )
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(5.0)
    assert result["final_total"] == pytest.approx(1195.0)


def test_member_not_weekday_gets_no_member_discount():
    result = process_order(
        make_order(is_member=True, is_weekday=False, items=[("P001", 1)], coupon_code=None)
    )
    assert result["discount"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1200.0)


def test_non_member_large_order_gets_no_member_discount():
    result = process_order(
        make_order(is_member=False, is_weekday=True, items=[("P001", 1)], coupon_code=None)
    )
    assert result["discount"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1200.0)


def test_member_subtotal_exactly_100_no_member_discount():
    # Spec: subtotal must be strictly greater than 100.
    result = process_order(
        make_order(is_member=True, is_weekday=True, items=[("P002", 4)], coupon_code=None)
    )
    assert result["subtotal"] == pytest.approx(100.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(110.0)


def test_member_subtotal_just_above_100_gets_member_discount():
    result = process_order(
        make_order(is_member=True, is_weekday=True, items=[("P002", 5)], coupon_code=None)
    )
    assert result["subtotal"] == pytest.approx(125.0)
    assert result["discount"] == pytest.approx(5.0)
    assert result["final_total"] == pytest.approx(130.0)


# =============================================================================
# Module 3c: Discount stacking (coupon + member must add, requirement 2.3.3)
# =============================================================================
def test_fixed_coupon_and_member_discounts_stack():
    result = process_order(
        make_order(is_member=True, is_weekday=True, items=[("P001", 1)], coupon_code="SAVE10")
    )
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(15.0)  # 10 fixed coupon + 5 member
    assert result["final_total"] == pytest.approx(1185.0)


def test_percent_coupon_and_member_discounts_stack():
    result = process_order(
        make_order(
            is_member=True,
            is_weekday=True,
            items=[("P001", 1), ("P002", 1)],
            coupon_code="HALFPRICE",
        )
    )
    # subtotal = 1225; percent = 612.5; member = 5; total discount = 617.5
    assert result["subtotal"] == pytest.approx(1225.0)
    assert result["discount"] == pytest.approx(617.5)
    assert result["final_total"] == pytest.approx(607.5)  # >= 200 -> free shipping


# =============================================================================
# Module 4: Shipping
# =============================================================================
def test_free_shipping_when_total_at_least_200():
    result = process_order(make_order(items=[("P002", 8)], coupon_code=None))
    assert result["subtotal"] == pytest.approx(200.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(200.0)


def test_free_shipping_for_guangzhou():
    result = process_order(
        make_order(items=[("P002", 1)], shipping_address={"city": "Guangzhou"})
    )
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(25.0)


def test_free_shipping_for_shenzhen():
    result = process_order(
        make_order(items=[("P002", 1)], shipping_address={"city": "Shenzhen"})
    )
    assert result["shipping_cost"] == pytest.approx(0.0)


def test_shipping_charged_for_other_city():
    result = process_order(
        make_order(items=[("P002", 1)], shipping_address={"city": "Shanghai"})
    )
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)


# =============================================================================
# Module 5: Successful bill structure and processed items
# =============================================================================
def test_basic_successful_order_structure():
    result = process_order(make_order(items=[("P002", 1)], coupon_code=None))
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(25.0)
    assert result["discount"] == pytest.approx(0.0)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(35.0)
    assert result["items"] == [{"name": "Mouse", "quantity": 1, "total": 25.0}]


def test_multi_item_processed_items_structure():
    result = process_order(
        make_order(items=[("P002", 2), ("P001", 1)], coupon_code=None)
    )
    assert result["status"] == "Success"
    assert result["subtotal"] == pytest.approx(1250.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1250.0)
    assert result["items"] == [
        {"name": "Mouse", "quantity": 2, "total": 50.0},
        {"name": "Laptop", "quantity": 1, "total": 1200.0},
    ]
