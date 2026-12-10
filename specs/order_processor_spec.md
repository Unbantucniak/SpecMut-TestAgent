# 需求规格说明：电商订单处理系统 (`order_processor.py`)

## 1. 接口定义
- 入口函数：`process_order(order_details: dict) -> dict`
- 固定商品库 `PRODUCT_DATABASE`：
  - `"P001"`: Laptop，单价 `1200.00`，库存 `10`
  - `"P002"`: Mouse，单价 `25.00`，库存 `30`
  - `"P003"`: Keyboard，单价 `75.00`，库存 `0`
- 固定优惠券库 `COUPON_DATABASE`：
  - `"SAVE10"`: 固定满减型（`fixed`），减免 `10.00`
  - `"HALFPRICE"`: 百分比型（`percent`），折扣比例 `0.50`（即减免 50%）

## 2. 功能规格与业务规则

### 2.1 输入校验
1. `order_details` 必须为 `dict`，且同时包含 6 个必需键：`"customer_id"`, `"is_member"`, `"items"`, `"coupon_code"`, `"shipping_address"`, `"is_weekday"`；否则返回 `{"status": "Error", "message": "Invalid order format."}`。
2. `order_details["is_weekday"]` 必须严格为布尔型 `bool`（注意：在 Python 中整数 `1`/`0` 不是有效布尔标记，应拒绝）；否则返回 `{"status": "Error", "message": "is_weekday must be a boolean."}`。
3. `order_details["items"]` 必须为非空 `list`；否则返回 `{"status": "Error", "message": "Order must contain at least one item."}`。

### 2.2 商品处理与错误汇总
1. 系统逐一遍历 `items` 中的每个 `(product_id, quantity)` 条目：
   - 合法格式要求：`product_id` 为 `str`，`quantity` 为正整数（`isinstance(quantity, int) and not isinstance(quantity, bool) and quantity > 0`；提示：若格式非法，错误信息格式为 `"Invalid item data for product '{product_id}'."`）。
   - 若商品在 `PRODUCT_DATABASE` 中不存在，记录 `"Product '{product_id}' not found."`。
   - 若库存不足（`product["stock"] < quantity`），记录 `"Insufficient stock for {product['name']}. Available: {product['stock']}, Requested: {quantity}."`。
   - 若以上检查均通过，累加 `subtotal += price * quantity`，并将商品信息加入 `processed_items`。
2. **重要业务需求（全量错误汇总）**：在处理 `items` 列表时，**无论遇到商品格式错误、商品不存在还是库存不足，均应记录下所有错误信息，并在遍历检查完所有商品后以空格拼接统一返回**，不得因中途某一项出错而丢失前后其他商品的错误信息。

### 2.3 折扣计算（重要业务规则）
1. **优惠券折扣**：
   - 若 `coupon_code` 在 `COUPON_DATABASE` 中：
     - `"fixed"` 类型（`SAVE10`）：减免 `10.00` 元。
     - `"percent"` 类型（`HALFPRICE`）：**存在最低消费门槛 `subtotal > 50.0`**（严格大于 50 元，无论订单包含多少个商品条目）；满足门槛时减免 `subtotal * 0.50`，不满足时优惠券折扣为 `0.0`。
2. **会员工作日专属折扣**：
   - 当同时满足 `is_member == True`、`subtotal > 100.0`（严格大于 100 元）且 `is_weekday == True` 时，提供额外的 `5.00` 元会员专属折扣。
3. **折扣叠加与保底**：
   - **优惠券折扣与会员专属折扣必须累加（而非相互覆盖）**，即总折扣 `discount_amount = coupon_discount + member_discount`。
   - 折后金额 `total_after_discount = subtotal - discount_amount`，若小于 `0` 则截断为 `0`。

### 2.4 运费与最终账单
1. 默认基础运费为 `10.0` 元。
2. 免运费条件：若折后金额 `total_after_discount >= 200.0`，或收货城市 `shipping_address.get("city")` 为 `"Guangzhou"` 或 `"Shenzhen"`，则 `shipping_cost = 0.0`。
3. 最终总额 `final_total = total_after_discount + shipping_cost`，成功时返回：
   `{"status": "Success", "subtotal": ..., "discount": ..., "shipping_cost": ..., "final_total": ..., "items": ...}`。
