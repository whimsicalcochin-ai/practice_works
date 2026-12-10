import time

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


def suggest_match(column, known_columns, ask_model):
    if not isinstance(column, str):
        raise TypeError("column must be text")

    column = column.strip()

    if not column:
        return None

    prompt = (
        "Choose exactly one allowed column or reply NONE.\n"
        f"Header: {column}\n"
        f"Allowed columns: {known_columns}"
    )

    reply = call_with_retry(lambda: ask_model(prompt))

    cleaned_reply = reply.strip().lower()

    if cleaned_reply == "none":
        return None

    for known in known_columns:
        if cleaned_reply == known.strip().lower():
            return known

    return None


def should_not_run(prompt):
    raise AssertionError("Model should not be called")


calls = 0


def fails_twice(prompt):
    global calls
    calls += 1

    if calls < 3:
        raise TemporaryError("busy")

    return "Taxable Value"



known_columns = ["Taxable Value", "Invoice No"]

assert suggest_match(
    "Taxable Val.", known_columns,
    lambda prompt: " TAXABLE VALUE "
) == "Taxable Value"

print("Test 1 passed")


assert suggest_match(
    "Taxable Val.", known_columns,
    lambda prompt: "Unknown Column"
) is None

print("Test 2 passed")

try:
    suggest_match(123, known_columns, should_not_run)

except TypeError as e:
    assert str(e) == "column must be text"

else:
    raise AssertionError("Expected TypeError")

print("Test 3 passed")


result = suggest_match(
    "Taxable Val.", known_columns, fails_twice
)

assert result == "Taxable Value"
assert calls == 3

print("Test 4 passed")
print("Model calls:", calls)

print("No real API call was made.")
print("All tests passed")
