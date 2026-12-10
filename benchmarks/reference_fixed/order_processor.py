# Ground-truth fixed reference implementation of order_processor.py (NEVER exposed to Agent)

PRODUCT_DATABASE = {
    "P001": {"name": "Laptop", "price": 1200.00, "stock": 10},
    "P002": {"name": "Mouse", "price": 25.00, "stock": 30},
    "P003": {"name": "Keyboard", "price": 75.00, "stock": 0},
}

COUPON_DATABASE = {
    "SAVE10": {"type": "fixed", "value": 10.00},
    "HALFPRICE": {"type": "percent", "value": 0.50},
}


def process_order(order_details):
    if not isinstance(order_details, dict) or \
       not all(k in order_details for k in ["customer_id", "is_member", "items", "coupon_code", "shipping_address", "is_weekday"]):
        return {"status": "Error", "message": "Invalid order format."}
    if not isinstance(order_details["is_weekday"], bool):
        return {"status": "Error", "message": "is_weekday must be a boolean."}

    items = order_details["items"]
    if not isinstance(items, list) or not items:
        return {"status": "Error", "message": "Order must contain at least one item."}

    subtotal = 0.0
    processed_items = []
    error_messages = []

    for product_id, quantity in items:
        # [FIX EC-B3]: Append invalid item error and continue so all item errors are aggregated.
        if not (isinstance(product_id, str) and isinstance(quantity, int) and not isinstance(quantity, bool) and quantity > 0):
            error_messages.append(f"Invalid item data for product '{product_id}'.")
            continue

        product = PRODUCT_DATABASE.get(product_id)
        if not product:
            error_messages.append(f"Product '{product_id}' not found.")
            continue

        if product["stock"] < quantity:
            error_messages.append(f"Insufficient stock for {product['name']}. Available: {product['stock']}, Requested: {quantity}.")
            continue

        item_total = product["price"] * quantity
        subtotal += item_total
        processed_items.append({"name": product["name"], "quantity": quantity, "total": item_total})

    if error_messages:
        return {"status": "Error", "message": " ".join(error_messages)}

    discount_amount = 0.0
    coupon_code = order_details["coupon_code"]

    if coupon_code and coupon_code in COUPON_DATABASE:
        coupon = COUPON_DATABASE[coupon_code]
        if coupon["type"] == "fixed":
            discount_amount = coupon["value"]
        elif coupon["type"] == "percent":
            # [FIX EC-B1]: Only subtotal > 50.0 is required; remove spurious len(items) > 1 guard.
            if subtotal > 50.0:
                discount_amount = subtotal * coupon["value"]

    is_member = order_details["is_member"]
    is_weekday = order_details["is_weekday"]
    if is_member and subtotal > 100.0 and is_weekday:
        # [FIX EC-B2]: Accumulate member discount onto coupon discount instead of overwriting.
        discount_amount += 5.00

    total_after_discount = subtotal - discount_amount
    if total_after_discount < 0:
        total_after_discount = 0

    shipping_cost = 10.0
    city = order_details["shipping_address"].get("city")
    if total_after_discount >= 200.0 or city in ["Guangzhou", "Shenzhen"]:
        shipping_cost = 0.0

    final_total = total_after_discount + shipping_cost

    return {
        "status": "Success",
        "subtotal": subtotal,
        "discount": discount_amount,
        "shipping_cost": shipping_cost,
        "final_total": final_total,
        "items": processed_items
    }
