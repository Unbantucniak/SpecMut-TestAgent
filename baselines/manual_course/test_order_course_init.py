# Original 1-case starter test provided in Lab 5 (adapted import to sut.order_processor)
import pytest
from sut.order_processor import process_order

test_cases = [
    ("Initial_Cover_Bug1_But_Pass",
     {
         "customer_id": "C_Multi_Item",
         "is_member": False,
         "items": [
             ("P002", 2),
             ("P002", 1)
         ],
         "coupon_code": "HALFPRICE",
         "shipping_address": {"city": "Guangzhou"},
         "is_weekday": True
     },
     {
         "status": "Success",
         "subtotal": 75.0,
         "discount": 37.5,
         "shipping_cost": 0.0,
         "final_total": 37.50
     }),
]


@pytest.mark.parametrize("case_id, order_details, expected_result", test_cases)
def test_order_processing_scenarios(case_id, order_details, expected_result):
    actual_result = process_order(order_details)
    assert actual_result["status"] == expected_result["status"]
    if expected_result["status"] == "Success":
        assert actual_result["subtotal"] == pytest.approx(expected_result["subtotal"])
        assert actual_result["discount"] == pytest.approx(expected_result["discount"])
        assert actual_result["shipping_cost"] == pytest.approx(expected_result["shipping_cost"])
        assert actual_result["final_total"] == pytest.approx(expected_result["final_total"])
    elif expected_result["status"] == "Error":
        assert expected_result["message"] in actual_result["message"]
