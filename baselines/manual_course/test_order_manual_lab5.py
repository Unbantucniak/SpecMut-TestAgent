# test_order.py (Final Definitive Version, NO Mocking)
import pytest
from sut.order_processor import process_order

# --- 测试用例数据库 ---
# 学生只需要在这里添加和修改测试用例即可
test_cases = [
    ("Initial_Cover_Bug1_But_Pass",
     {
         "customer_id": "C_Multi_Item",
         "is_member": False,
         "items": [
             ("P002", 2), # 商品条目1
             ("P002", 1)  # 商品条目2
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

    # --- 在下方开始补充你为提升覆盖率而设计的白盒测试用例 ---
    # 订单类型错误；外层 OR 左条件为真、短路；源文件行 45,47
    ('V01_NotDictionary', None, {'status': 'Error', 'message': 'Invalid order format.'}),

    # 只缺少必需字段 customer_id，验证字段检查；源文件行 45,46,47
    ('V02_Missing_customer_id',
     {'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': 'Invalid order format.'}),

    # 只缺少必需字段 is_member，验证字段检查；源文件行 45,46,47
    ('V03_Missing_is_member',
     {'customer_id': 'C_Test',
      'items': [('P002', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': 'Invalid order format.'}),

    # 只缺少必需字段 items，验证字段检查；源文件行 45,46,47
    ('V04_Missing_items',
     {'customer_id': 'C_Test',
      'is_member': False,
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': 'Invalid order format.'}),

    # 只缺少必需字段 coupon_code，验证字段检查；源文件行 45,46,47
    ('V05_Missing_coupon_code',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': 'Invalid order format.'}),

    # 只缺少必需字段 shipping_address，验证字段检查；源文件行 45,46,47
    ('V06_Missing_shipping_address',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': None,
      'is_weekday': True},
     {'status': 'Error', 'message': 'Invalid order format.'}),

    # 只缺少必需字段 is_weekday，验证字段检查；源文件行 45,46,47
    ('V07_Missing_is_weekday',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'}},
     {'status': 'Error', 'message': 'Invalid order format.'}),

    # 整数 1 不应替代布尔型工作日标记；源文件行 48,49
    ('V08_WeekdayInteger',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': 1},
     {'status': 'Error', 'message': 'is_weekday must be a boolean.'}),

    # 商品集合类型错误；OR 左条件为真；源文件行 52,53
    ('V09_ItemsNotList',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': 'P002',
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': 'Order must contain at least one item.'}),

    # 商品列表为空；OR 左假右真；源文件行 52,53
    ('V10_ItemsEmpty',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': 'Order must contain at least one item.'}),

    # 商品 ID 类型错误，AND 第一条件为假；源文件行 70,71
    ('I01_ProductIDNotString',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [(123, 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': "Invalid item data for product '123'."}),

    # 数量为小数，AND 第二条件为假；源文件行 70,71
    ('I02_QuantityNotInteger',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1.5)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': "Invalid item data for product 'P002'."}),

    # 数量为零，AND 第三条件为假；源文件行 70,71
    ('I03_ZeroQuantity',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 0)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': "Invalid item data for product 'P002'."}),

    # 数量负数边界；源文件行 70,71
    ('I04_NegativeQuantity',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', -1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': "Invalid item data for product 'P002'."}),

    # 不存在商品，覆盖 continue 与错误返回；源文件行 74,75,76,86,87
    ('I05_UnknownProduct',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P999', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': "Product 'P999' not found."}),

    # 零库存商品正数量请求；源文件行 78,79,80,86,87
    ('I06_ZeroStock',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P003', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': 'Insufficient stock for Keyboard. Available: 0, Requested: 1.'}),

    # 库存上界加一；源文件行 78,79,80
    ('I07_StockAbove',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 31)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': 'Insufficient stock for Mouse. Available: 30, Requested: 31.'}),

    # 购买量等于库存应成功；源文件行 78,82,83,84,127,128
    ('I08_StockEqual',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 30)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 750.0,
      'discount': 0.0,
      'shipping_cost': 0.0,
      'final_total': 750.0}),

    # 购买量等于库存减一应成功；源文件行 78,82,83,84
    ('I09_StockBelow',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 29)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 725.0,
      'discount': 0.0,
      'shipping_cost': 0.0,
      'final_total': 725.0}),

    # 两类错误按商品顺序汇总；源文件行 75,79,87
    ('I10_AggregateKnownErrors',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P999', 1), ('P003', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error',
      'message': "Product 'P999' not found. Insufficient stock for Keyboard. Available: 0, Requested: "
                 '1.'}),

    # 合法商品处理后仍以错误终止整个订单；源文件行 82,83,84,75,87
    ('I11_ValidThenInvalid',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1), ('P999', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': "Product 'P999' not found."}),

    # BUG：后续商品数据错误直接返回，丢失已收集错误；源文件行 66,71,75,87
    ('B03_EarlyReturnLosesPreviousError',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P999', 1), ('P002', 0)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error', 'message': "Product 'P999' not found. Invalid item data for product 'P002'."}),

    # BUG：首商品数据错误提前返回，后续库存错误未检查；源文件行 66,71,79,87
    ('B03_EarlyReturnSkipsLaterError',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 0), ('P003', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Error',
      'message': "Invalid item data for product 'P002'. Insufficient stock for Keyboard. Available: 0, "
                 'Requested: 1.'}),

    # 无券且普通城市，基础运费；源文件行 101,111,125,127,137,139
    ('D01_NoCouponOrdinaryCity',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 25.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 35.0}),

    # 非空但不存在的券；券条件左真右假；源文件行 101
    ('D02_UnknownCoupon',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': 'UNKNOWN',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 25.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 35.0}),

    # 固定减十元券；源文件行 103,104
    ('D03_FixedCoupon',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': 'SAVE10',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 25.0,
      'discount': 10.0,
      'shipping_cost': 10.0,
      'final_total': 25.0}),

    # 百分比券低于 50 元不生效；源文件行 105,106
    ('D04_PercentBelow50',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': 'HALFPRICE',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 25.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 35.0}),

    # 单条目金额恰为 50 元，未超过门槛；源文件行 106
    ('D05_PercentEqual50Single',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 2)],
      'coupon_code': 'HALFPRICE',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 50.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 60.0}),

    # 多条目金额等于 50；AND 左真右假；源文件行 106
    ('D06_PercentEqual50Multiple',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1), ('P002', 1)],
      'coupon_code': 'HALFPRICE',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 50.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 60.0}),

    # BUG：单条目金额超过 50，百分比券应生效；与原始用例金额相同；源文件行 94,106,107
    ('B01_PercentAbove50Single',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 3)],
      'coupon_code': 'HALFPRICE',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 75.0,
      'discount': 37.5,
      'shipping_cost': 10.0,
      'final_total': 47.5}),

    # 会员且工作日，但金额低于 100；源文件行 111
    ('D07_MemberBelow100',
     {'customer_id': 'C_Test',
      'is_member': True,
      'items': [('P002', 3)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 75.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 85.0}),

    # 会员门槛等于 100，不满足严格大于；源文件行 111
    ('D08_MemberEqual100',
     {'customer_id': 'C_Test',
      'is_member': True,
      'items': [('P002', 4)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 100.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 110.0}),

    # 会员三条件全真，专属减五元；源文件行 111,112
    ('D09_MemberAbove100Weekday',
     {'customer_id': 'C_Test',
      'is_member': True,
      'items': [('P002', 5)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 125.0,
      'discount': 5.0,
      'shipping_cost': 10.0,
      'final_total': 130.0}),

    # 会员与金额为真，工作日条件为假；源文件行 111
    ('D10_MemberAbove100Weekend',
     {'customer_id': 'C_Test',
      'is_member': True,
      'items': [('P002', 5)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': False},
     {'status': 'Success',
      'subtotal': 125.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 135.0}),

    # 会员条件为假；与 D09 形成独立影响对照；源文件行 111
    ('D11_NonMemberAbove100Weekday',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 5)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 125.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 135.0}),

    # BUG：券减十元应与会员减五元叠加；源文件行 96,104,111,112
    ('B02_FixedAndMemberStack',
     {'customer_id': 'C_Test',
      'is_member': True,
      'items': [('P002', 5)],
      'coupon_code': 'SAVE10',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 125.0,
      'discount': 15.0,
      'shipping_cost': 10.0,
      'final_total': 120.0}),

    # BUG：百分比券减 62.5 元应与会员减五元叠加；多条目隔离 B01；源文件行 96,107,111,112
    ('B02_PercentAndMemberStack',
     {'customer_id': 'C_Test',
      'is_member': True,
      'items': [('P002', 4), ('P002', 1)],
      'coupon_code': 'HALFPRICE',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 125.0,
      'discount': 67.5,
      'shipping_cost': 10.0,
      'final_total': 67.5}),

    # 普通城市，运费门槛下方可达金额；源文件行 127
    ('S01_Below200',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 7)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 175.0,
      'discount': 0.0,
      'shipping_cost': 10.0,
      'final_total': 185.0}),

    # 普通城市，恰好 200 元包邮；源文件行 127,128
    ('S02_Equal200',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 8)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 200.0,
      'discount': 0.0,
      'shipping_cost': 0.0,
      'final_total': 200.0}),

    # 普通城市，高于 200 元包邮；源文件行 127,128
    ('S03_Above200',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 9)],
      'coupon_code': None,
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 225.0,
      'discount': 0.0,
      'shipping_cost': 0.0,
      'final_total': 225.0}),

    # 原价 200，折后 190，按折后金额收运费；源文件行 104,114,127
    ('S04_DiscountCrosses200',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 8)],
      'coupon_code': 'SAVE10',
      'shipping_address': {'city': 'Beijing'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 200.0,
      'discount': 10.0,
      'shipping_cost': 10.0,
      'final_total': 200.0}),

    # 金额不达门槛但广州免运费；源文件行 127,128
    ('S05_GuangzhouBelow200',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Guangzhou'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 25.0,
      'discount': 0.0,
      'shipping_cost': 0.0,
      'final_total': 25.0}),

    # 金额不达门槛但深圳免运费；源文件行 127,128
    ('S06_ShenzhenBelow200',
     {'customer_id': 'C_Test',
      'is_member': False,
      'items': [('P002', 1)],
      'coupon_code': None,
      'shipping_address': {'city': 'Shenzhen'},
      'is_weekday': True},
     {'status': 'Success',
      'subtotal': 25.0,
      'discount': 0.0,
      'shipping_cost': 0.0,
      'final_total': 25.0}),
]


@pytest.mark.parametrize("case_id, order_details, expected_result", test_cases)
def test_order_processing_scenarios(case_id, order_details, expected_result):
    """
    一个健robust的测试函数，能自动处理成功和失败两种情况的断言。
    学生只需要填充上面的 test_cases 列表即可。
    """
    actual_result = process_order(order_details)

    # --- 断言部分 ---
    assert actual_result["status"] == expected_result["status"], f"Test case '{case_id}' failed: Status mismatch."
    
    if expected_result["status"] == "Success":
        assert actual_result["subtotal"] == pytest.approx(expected_result["subtotal"]), f"Test case '{case_id}' failed: Subtotal mismatch."
        assert actual_result["discount"] == pytest.approx(expected_result["discount"]), f"Test case '{case_id}' failed: Discount mismatch."
        assert actual_result["shipping_cost"] == pytest.approx(expected_result["shipping_cost"]), f"Test case '{case_id}' failed: Shipping cost mismatch."
        assert actual_result["final_total"] == pytest.approx(expected_result["final_total"]), f"Test case '{case_id}' failed: Final total mismatch."
    
    elif expected_result["status"] == "Error":
        assert "message" in actual_result, f"Test case '{case_id}' failed: Error response should contain a 'message' field."
        assert expected_result["message"] in actual_result["message"], f"Test case '{case_id}' failed: Expected error message snippet not found."