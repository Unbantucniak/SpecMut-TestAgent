# Automated Test Defect Report — `order_processor` (v2_specmut_code_spec)

- Total confirmed spec-violating defect tests preserved: **5**

## Defect Candidate #1: `test_error_aggregation_with_invalid_item_format`
- **Spec Clause**: Spec 2.2.2 requires full error aggregation across all items, including after invalid item format errors.
- **Oracle Judge Rationale**: The test correctly expects both the invalid P002 quantity error and the later X999 not-found error to be aggregated, but the SUT returned only the first error, violating the full error aggregation requirement.
- **Observed Failure**: `assert {'message': "...tus': 'Error'} == {'message': "...tus': 'Error'}
  
  Omitting 1 identical items, use -vv to show
  Differing items:
  {'message': "Invalid item data for product 'P002'."} != {'message': "Invalid item data for product 'P002'. Product 'X999' not found."}
  Use -v to get more diff`

```python
def test_error_aggregation_with_invalid_item_format():
    """Spec 2.2.2: a format error must NOT abort; it is aggregated with later errors."""
    order = _order(items=[("P002", 0), ("X999", 1)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Invalid item data for product 'P002'. Product 'X999' not found.",
    }
```

## Defect Candidate #2: `test_error_aggregation_format_error_after_other_errors`
- **Spec Clause**: Spec 2.2.2 requires aggregating all item errors and returning them joined by spaces.
- **Oracle Judge Rationale**: The test correctly expects both the not-found error for X999 and the invalid quantity error for P002 to be preserved, but the SUT only returned the latter, violating full error aggregation.
- **Observed Failure**: `assert {'message': "...tus': 'Error'} == {'message': "...tus': 'Error'}
  
  Omitting 1 identical items, use -vv to show
  Differing items:
  {'message': "Invalid item data for product 'P002'."} != {'message': "Product 'X999' not found. Invalid item data for product 'P002'."}
  Use -v to get more diff`

```python
def test_error_aggregation_format_error_after_other_errors():
    """Spec 2.2.2: a trailing format error must preserve errors already collected."""
    order = _order(items=[("X999", 1), ("P002", 0)])
    result = process_order(order)
    assert result == {
        "status": "Error",
        "message": "Product 'X999' not found. Invalid item data for product 'P002'.",
    }
```

## Defect Candidate #3: `test_bool_quantity_is_rejected_as_invalid`
- **Spec Clause**: Spec 2.2.1: quantity must be a positive integer and bool values must be rejected.
- **Oracle Judge Rationale**: The test correctly supplies a bool quantity and expects the specified invalid-item error, but the SUT incorrectly accepts True as a valid quantity and returns Success.
- **Observed Failure**: `assert {'discount': ...t': 10.0, ...} == {'message': "...tus': 'Error'}
  
  Differing items:
  {'status': 'Success'} != {'status': 'Error'}
  Left contains 5 more items:
  {'discount': 0.0,
   'final_total': 35.0,
   'items': [{'name': 'Mouse', 'quantity': True, 'total': 25.0}],...
  
  ...Full output truncated (5 lines hidden), use '-vv' to show`

```python
def test_bool_quantity_is_rejected_as_invalid():
    """Spec 2.2.1: bool is NOT a valid positive integer quantity."""
    order = _order(items=[("P002", True)])
    result = process_order(order)
    assert result == {"status": "Error", "message": "Invalid item data for product 'P002'."}
```

## Defect Candidate #4: `test_percent_coupon_single_item_above_threshold`
- **Spec Clause**: Spec 2.3.1: HALFPRICE percent coupon applies when subtotal > 50.0, regardless of number of item entries
- **Oracle Judge Rationale**: The test correctly expects a 50% discount on a single-item subtotal of 75.0, but the SUT returned 0.0 discount, violating the specification.
- **Observed Failure**: `assert 0.0 == 37.5 ± 3.7e-05
  
  comparison failed
  Obtained: 0.0
  Expected: 37.5 ± 3.7e-05`

```python
def test_percent_coupon_single_item_above_threshold():
    """Spec 2.3.1: HALFPRICE applies to subtotal > 50 even for a single item line."""
    order = _order(items=[("P002", 3)], coupon_code="HALFPRICE")
    result = process_order(order)
    assert result["subtotal"] == pytest.approx(75.0)
    assert result["discount"] == pytest.approx(37.5)
    assert result["shipping_cost"] == pytest.approx(10.0)
    assert result["final_total"] == pytest.approx(47.5)
```

## Defect Candidate #5: `test_member_and_coupon_discount_stack`
- **Spec Clause**: Spec 2.3.3: coupon discount and member discount must be summed, not overwritten.
- **Oracle Judge Rationale**: The test correctly expects SAVE10's 10.00 coupon discount plus the 5.00 member weekday discount for a total discount of 15.00, but the SUT returned only 5.00, violating the stacking rule.
- **Observed Failure**: `assert 5.0 == 15.0 ± 1.5e-05
  
  comparison failed
  Obtained: 5.0
  Expected: 15.0 ± 1.5e-05`

```python
def test_member_and_coupon_discount_stack():
    """Spec 2.3.3: coupon discount and member discount must be summed (10 + 5)."""
    order = _order(items=[("P001", 1)], coupon_code="SAVE10", is_member=True, is_weekday=True)
    result = process_order(order)
    assert result["subtotal"] == pytest.approx(1200.0)
    assert result["discount"] == pytest.approx(15.0)
    assert result["shipping_cost"] == pytest.approx(0.0)
    assert result["final_total"] == pytest.approx(1185.0)
```
