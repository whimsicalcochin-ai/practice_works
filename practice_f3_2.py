from decimal import Decimal, InvalidOperation
import time


# Shared retry function from F2
class TemporaryError(Exception):
    pass


def call_with_retry(fn, tries=3):
    if tries < 1:
        raise ValueError("tries must be at least 1")

    delay = 1
    for attempt in range(1, tries + 1):
        try:
            return fn()
        except TemporaryError as e:
            if attempt == tries:
                raise RuntimeError(
                    f"All {tries} tries failed. Last error: {e}"
                ) from e

            time.sleep(delay)
            delay *= 2


# Exercise 1: Suggest a column mapping

def suggest_match(column, known_columns, ask_model):
    if not isinstance(column, str):
        raise TypeError("column must be text")

    column = column.strip()

    # Blank headers are a normal no-match case.
    if not column:
        return None

    prompt = (
        "Choose one of the allowed column names or reply NONE.\n"
        f"Header: {column}\n"
        f"Allowed columns: {known_columns}"
    )

    reply = call_with_retry(lambda: ask_model(prompt))
    cleaned_reply = reply.strip().lower()

    for known in known_columns:
        if cleaned_reply == known.strip().lower():
            return known

    return None


def test_suggest_match():
    known_columns = ["Phone", "email"]

    # Test 1: Valid answer
    assert suggest_match(
        "mobile", known_columns, lambda prompt: "Phone"
    ) == "Phone"
    print("Test 1 passed: Valid answer")

    # Test 2: Answer with spaces and capitals
    assert suggest_match(
        " mobile ", known_columns, lambda prompt: " PHONE "
    ) == "Phone"
    print("Test 2 passed: Spaces and capitals")

    # Test 3: Answer not in the known columns
    assert suggest_match(
        "mobile", known_columns, lambda prompt: "Cust. Ph. No."
    ) is None
    print("Test 3 passed: Unknown answer")

    # Test 4: Model fails all three attempts
    calls = []

    def always_fails(prompt):
        calls.append(1)
        raise TemporaryError("busy")

    try:
        suggest_match("mobile", known_columns, always_fails)
    except RuntimeError as e:
        assert str(e) == "All 3 tries failed. Last error: busy", (
            "Wrong error message"
        )
        assert len(calls) == 3, "Expected exactly 3 model calls"
        print("Test 4 passed: Model failure after three attempts")
    else:
        raise AssertionError("Expected RuntimeError")

    def should_not_run(prompt):
        raise AssertionError("Model should not be called")

    # Test 5: Bad input type
    try:
        suggest_match(123, known_columns, should_not_run)
    except TypeError as e:
        assert str(e) == "column must be text"
        print("Test 5 passed: Bad input type")
    else:
        raise AssertionError("Expected TypeError")

    # Test 6: Blank header, without calling the model
    assert suggest_match("   ", known_columns, should_not_run) is None
    print("Test 6 passed: Blank header")


# Exercise 2: Parse financial amounts

def parse_amount(text):
    if not isinstance(text, str):
        raise TypeError("amount must be text")

    # Remove formatting, including regular spaces inside the amount.
    # Limitation: comma placement is not validated.
    cleaned = text.replace("₹", "").replace(",", "").replace(" ", "").strip()

    if not cleaned:
        raise ValueError("amount is empty")

    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"Invalid amount: {text}") from None

    # Reject NaN, Infinity and -Infinity.
    if not amount.is_finite():
        raise ValueError(f"Amount must be finite: {text}")

    return amount


def test_parse_amount():
    # Test 1: Formatted amount
    assert parse_amount(" ₹ 1,234.50 ") == Decimal("1234.50")
    print("Test 1 passed: Formatted amount")

    # Test 2: Plain amount
    assert parse_amount("1234") == Decimal("1234")
    print("Test 2 passed: Plain amount")

    # Test 3: Invalid input type
    try:
        parse_amount(1234)
    except TypeError as e:
        assert str(e) == "amount must be text"
        print("Test 3 passed: Invalid input type")
    else:
        raise AssertionError("Expected TypeError")

    # Test 4: Blank input
    try:
        parse_amount("   ")
    except ValueError as e:
        assert str(e) == "amount is empty"
        print("Test 4 passed: Blank input")
    else:
        raise AssertionError("Expected ValueError")

    # Test 5: Invalid amount
    try:
        parse_amount("12abc")
    except ValueError as e:
        assert str(e) == "Invalid amount: 12abc"
        print("Test 5 passed: Invalid amount")
    else:
        raise AssertionError("Expected ValueError")

    # Test 6: Non-finite amount
    try:
        parse_amount("NaN")
    except ValueError as e:
        assert str(e) == "Amount must be finite: NaN"
        print("Test 6 passed: Non-finite amount")
    else:
        raise AssertionError("Expected ValueError")


# Exercise 3: Match approved ledger names

def pick_ledger(name, ledgers):
    if not isinstance(name, str):
        raise TypeError("name must be text")

    cleaned = name.strip().lower()

    # Blank names may occur in real files; a person must select a ledger.
    if not cleaned:
        return None

    for ledger in ledgers:
        if cleaned == ledger.strip().lower():
            return ledger

    return None


def test_pick_ledger():
    ledgers = ["HDFC Bank", "Cash", "Sales"]

    # Test 1: Exact match
    assert pick_ledger("HDFC Bank", ledgers) == "HDFC Bank"
    print("Test 1 passed: Exact match")

    # Test 2: Spaces and different capitalisation
    assert pick_ledger(" hdfc bank ", ledgers) == "HDFC Bank"
    print("Test 2 passed: Spaces and capitals")

    # Test 3: Unknown ledger
    assert pick_ledger("Unknown Bank", ledgers) is None
    print("Test 3 passed: Unknown ledger")

    # Test 4: Invalid input type
    try:
        pick_ledger(123, ledgers)
    except TypeError as e:
        assert str(e) == "name must be text"
        print("Test 4 passed: Invalid input type")
    else:
        raise AssertionError("Expected TypeError")

    # Test 5: Blank ledger name
    assert pick_ledger("   ", ledgers) is None
    print("Test 5 passed: Blank ledger name")


if __name__ == "__main__":
    start = time.perf_counter()

    print("\n--- suggest_match ---")
    test_suggest_match()

    print("\n--- parse_amount ---")
    test_parse_amount()

    print("\n--- pick_ledger ---")
    test_pick_ledger()

    print("\nAll 17 tests passed.")
    print(f"Elapsed time: {time.perf_counter() - start:.3f} seconds")
    print("No real API call was made.")
