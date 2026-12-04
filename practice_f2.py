import csv
import io
import math
import os
import re
import time
from decimal import Decimal
from unittest.mock import patch


CSV_DATA = """date,amount,gst_rate
2026-11-01,1000,5
2026-11-02,2000,12
2026-11-03,1500,18
2026-11-04,500,5
2026-11-05,3000,18
2026-11-06,1000,12
2026-11-07,2500,5
2026-11-08,4000,18
2026-11-09,1500,12
2026-11-10,2000,5
"""

def classify_stage(name):
    if not isinstance(name, str):
        raise TypeError("Stage name must be a string")

    stages = {
        "upload": "code",
        "validate": "code",
        "totals": "code",
        "report": "code",
        "header_suggestion": "model",
        "approve_mapping": "person",
    }

    name = name.strip().lower()
    if name not in stages:
        raise ValueError(f"Unknown stage: {name}")

    return stages[name]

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


def get_api_key():
    return os.environ["ANTHROPIC_API_KEY"]


def compute_totals(csv_data):
    reader = csv.DictReader(io.StringIO(csv_data))
    total = Decimal("0")
    gst = {}

    for row in reader:
        amount = Decimal(row["amount"])
        rate = int(row["gst_rate"])
        total += amount
        gst[rate] = gst.get(rate, Decimal("0")) + amount * rate / 100

    return {"total_amount": total, "gst_by_rate": gst}


def build_prompt(totals):
    gst_lines = "\n".join(
        f"GST at {rate}%: {amount:.2f}"
        for rate, amount in sorted(totals["gst_by_rate"].items())
    )

    return f"""
Summarise the following monthly sales figures:

Total amount: {totals['total_amount']:.2f}
{gst_lines}

Use only the figures provided.
Keep the figure labels and format amounts with exactly two decimal places.
Do not calculate or invent additional figures.
"""

def estimate_cost(in_tokens, out_tokens, in_price, out_price):
    return (
        in_tokens / 1_000_000 * in_price
        + out_tokens / 1_000_000 * out_price
    )


model_calls = 0


def fake_model(prompt):
    global model_calls
    model_calls += 1

    lines = prompt.splitlines()
    total = next(
        (line for line in lines if line.startswith("Total amount:")),
        None,
    )

    if total is None:
        raise ValueError("Total amount is missing from the prompt")

    if model_calls == 1:
        raise TemporaryError("busy")

    gst = [line for line in lines if line.startswith("GST at ")]

    return f"Monthly sales summary: {total}. " + "; ".join(gst) + "."


def check_summary(summary, totals):
    expected = [f"Total amount: {totals['total_amount']:.2f}"]

    for rate, amount in totals["gst_by_rate"].items():
        expected.append(f"GST at {rate}%: {amount:.2f}")

    # Limitation: The regex only extracts figures with decimal places.
    # Unexpected whole numbers like 19500 without .00 are not detected.
    # This is acceptable here because the prompt requires two decimal places.
    figures = re.findall(
        r"(?:Total amount|GST at \d+%): \d+\.\d+",
        summary,
    )

    for figure in expected:
        if figure not in figures:
            raise ValueError(f"Missing figure: {figure}")

    for figure in figures:
        if figure not in expected:
            raise ValueError(f"Unexpected figure: {figure}")


def test_classify_stage():
    assert classify_stage("upload") == "code"
    assert classify_stage("header_suggestion") == "model"
    assert classify_stage("approve_mapping") == "person"
    assert classify_stage("validate") == "code"
    assert classify_stage("totals") == "code"
    assert classify_stage("report") == "code"
    assert classify_stage(" Upload ") == "code"

    for name in ("unknown", "uplod"):
        try:
            classify_stage(name)
        except ValueError as e:
            assert name in str(e)
        else:
            raise AssertionError("Expected ValueError")

    try:
        classify_stage(None)
    except TypeError as e:
        assert "string" in str(e)
    else:
        raise AssertionError("Expected TypeError")

    print("PASS: classify_stage normal, cleaned, unknown and non-string inputs")


def test_call_with_retry():
    attempts = 0

    def fails_twice():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise TemporaryError("Temporary connection failure")
        return "Success"

    with patch("time.sleep") as sleep:
        assert call_with_retry(fails_twice) == "Success"
        assert attempts == 3
        assert sleep.call_count == 2
        assert sleep.call_args_list[0].args == (1,)
        assert sleep.call_args_list[1].args == (2,)

    print("PASS: TemporaryError retries twice, sleeps 1 and 2 seconds")

    key_error_attempts = 0

    def fails_with_keyerror():
        nonlocal key_error_attempts
        key_error_attempts += 1
        raise KeyError("Missing key")

    with patch("time.sleep") as sleep:
        try:
            call_with_retry(fails_with_keyerror)
        except KeyError:
            assert key_error_attempts == 1
            assert sleep.call_count == 0
        else:
            raise AssertionError("Expected KeyError")

    print("PASS: KeyError raises immediately, one call and no sleep")

    failed_attempts = 0

    def always_fails():
        nonlocal failed_attempts
        failed_attempts += 1
        raise TemporaryError("Connection failed")

    with patch("time.sleep") as sleep:
        try:
            call_with_retry(always_fails)
        except RuntimeError as e:
            assert "All 3 tries failed" in str(e)
            assert "Connection failed" in str(e)
            assert isinstance(e.__cause__, TemporaryError)
            assert failed_attempts == 3
            assert sleep.call_count == 2
            assert sleep.call_args_list[0].args == (1,)
            assert sleep.call_args_list[1].args == (2,)
        else:
            raise AssertionError("Expected RuntimeError")

    print("PASS: exhausted retries raise RuntimeError with original error")


def test_get_api_key():
    with patch.dict(os.environ):
        os.environ.pop("ANTHROPIC_API_KEY", None)

        try:
            get_api_key()
        except KeyError:
            print("PASS: missing API key raises KeyError")
        else:
            raise AssertionError("Expected KeyError")

        os.environ["ANTHROPIC_API_KEY"] = "fake-key"
        assert get_api_key() == "fake-key"
        print("PASS: fake API key returned correctly (not printed)")


def test_compute_totals_and_prompt():
    totals = compute_totals(CSV_DATA)
    assert totals["total_amount"] == Decimal("19000")
    assert totals["gst_by_rate"] == {
        5: Decimal("300"),
        12: Decimal("540"),
        18: Decimal("1530"),
    }
    print("PASS: total amount and all GST amounts")

    prompt = build_prompt(totals)
    assert "Total amount: 19000.00" in prompt
    assert "GST at 5%: 300.00" in prompt
    assert "GST at 12%: 540.00" in prompt
    assert "GST at 18%: 1530.00" in prompt
    # No header or individual transaction row/date is sent to the model.
    for line in CSV_DATA.splitlines():
        assert line not in prompt
    for row in csv.DictReader(io.StringIO(CSV_DATA)):
        assert row["date"] not in prompt
    print("PASS: prompt contains totals only, not CSV rows or dates")

    return totals, prompt


def test_estimate_cost():
    assert math.isclose(estimate_cost(2000, 500, 3.0, 15.0), 0.0135)
    print("PASS: sample cost calculation")


def test_fake_model_and_retry(prompt):
    global model_calls
    model_calls = 0

    try:
        fake_model("hello")
    except ValueError as e:
        assert str(e) == "Total amount is missing from the prompt"
        print("PASS: missing total raises a clear ValueError")
    else:
        raise AssertionError("Expected ValueError")

    model_calls = 0

    with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "fake-key"}):
        get_api_key()  # Check the environment before attempting the call.
        summary = call_with_retry(lambda: fake_model(prompt))

    assert summary == (
        "Monthly sales summary: Total amount: 19000.00. "
        "GST at 5%: 300.00; GST at 12%: 540.00; GST at 18%: 1530.00."
    )
    assert model_calls == 2
    print("PASS: fake model returns the summary after exactly two calls")
    return summary


def test_check_summary(summary, totals):
    check_summary(summary, totals)
    print("PASS: correct summary accepted")

    wrong_summary = summary.replace("19000.00", "19500.00")
    try:
        check_summary(wrong_summary, totals)
    except ValueError as e:
        assert str(e) == "Missing figure: Total amount: 19000.00"
        print(f"PASS: wrong summary rejected ({e})")
    else:
        raise AssertionError("Expected ValueError")

    duplicate_summary = summary + " Total amount: 19000.00."
    print("Prediction: duplicate total will be accepted")
    try:
        check_summary(duplicate_summary, totals)
    except ValueError as e:
        print(f"Duplicate summary rejected: {e}")
        raise AssertionError("Unexpected result for the duplicate test") from e
    else:
        print("KNOWN LIMITATION: duplicate summary accepted; prediction correct")

    extra_wrong_summary = summary + " Total amount: 19500.00."
    try:
        check_summary(extra_wrong_summary, totals)
    except ValueError as e:
        assert str(e) == "Unexpected figure: Total amount: 19500.00"
        print(f"PASS: extra wrong figure rejected ({e})")
    else:
        raise AssertionError("Expected ValueError")


def main():
    test_classify_stage()
    test_call_with_retry()
    test_get_api_key()
    totals, prompt = test_compute_totals_and_prompt()
    test_estimate_cost()

    in_tokens = math.ceil(len(prompt) / 4)
    out_tokens = 500  # Assumed output length for the estimate.
    cost = estimate_cost(in_tokens, out_tokens, 3.0, 15.0)

    print("\nPrompt:", prompt)
    print("Estimated input tokens:", in_tokens)
    print("Estimated output tokens:", out_tokens)
    print(f"Estimated cost: ${cost:.6f}\n")

    summary = test_fake_model_and_retry(prompt)
    test_check_summary(summary, totals)

    print("\nModel calls:", model_calls)
    print("Summary:", summary)
    print("\nAll test assertions passed; known duplicate limitation confirmed.")
    print("No real API call was made or API charge incurred.")


if __name__ == "__main__":
    main()
