from decimal import Decimal, InvalidOperation


def parse_amount(text):

    if not isinstance(text, str):
        raise TypeError("amount must be text")

    text = text.replace("₹", "").replace(",", "").strip()

    if not text:
        raise ValueError("amount is empty")

    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"Invalid amount: {text}") from None
    if not amount.is_finite():
        raise ValueError(f"Amount must be finite: {text}")

    return amount

assert parse_amount(" ₹ 1,234.50 ") == Decimal("1234.50")
print("Test 1 passed")

assert parse_amount("1234") == Decimal("1234")
print("Test 2 passed")

try:
    parse_amount(1234)
except TypeError as e:
    assert str(e) == "amount must be text"
    print("Test 3 passed")
else:
    raise AssertionError("Expected TypeError")

try:
    parse_amount("   ")
except ValueError as e:
    assert str(e) == "amount is empty"
    print("Test 4 passed")
else:
    raise AssertionError("Expected ValueError")

try:
    parse_amount("12abc")
except ValueError as e:
    assert str(e) == "Invalid amount: 12abc"
    print("Test 5 passed")
else:
    raise AssertionError("Expected ValueError")

try:
    parse_amount("NaN")
except ValueError as e:
    assert str(e) == "Amount must be finite: NaN"
    print(f"Test 6 passed: {e}")
else:
    raise AssertionError("Expected ValueError")


print("All tests passed.")
