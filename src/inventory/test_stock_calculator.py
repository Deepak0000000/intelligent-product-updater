
from src.inventory.stock_calculator import (
    StockCalculator,
    StockCalculationError,
)


def test_pending_stock_semantics():

    result = StockCalculator.calculate_proposed_stock(
        current_stock=100,
        delivered_quantity=20,
        stock_unit="kg",
        delivered_unit="kg",
    )

    assert result["proposed_stock"] is None
    assert result["status"] == "PENDING_STOCK_SEMANTICS"

    print("Pending stock semantics test passed!")


def test_confirmed_stock_calculation():

    result = StockCalculator.calculate_proposed_stock(
        current_stock=100,
        delivered_quantity=20,
        stock_unit="kg",
        delivered_unit="kg",
        stock_semantics_confirmed=True,
    )

    assert result["proposed_stock"] == 120
    assert result["status"] == "READY_FOR_REVIEW"

    print("Confirmed stock calculation test passed!")


def test_stock_unit_conversion():

    result = StockCalculator.calculate_proposed_stock(
        current_stock=1000,
        delivered_quantity=2,
        stock_unit="g",
        delivered_unit="kg",
        stock_semantics_confirmed=True,
    )

    assert result["converted_delivery"] == 2000
    assert result["proposed_stock"] == 3000

    print("Stock unit conversion test passed!")


def test_non_exact_match_rejected():

    match_record = {
        "match_status": "VARIANT_REVIEW"
    }

    farmer_row = {
        "delivered_quantity": 20,
        "normalized_unit": "kg",
    }

    catalogue_row = {
        "stock_quantity": 100,
        "normalized_unit": "kg",
    }

    try:
        StockCalculator.calculate_from_matching_record(
            match_record,
            farmer_row,
            catalogue_row,
        )

    except StockCalculationError:
        print("Non-exact match rejection test passed!")
        return

    raise AssertionError(
        "Non-exact match was incorrectly accepted."
    )


def test_invalid_delivered_quantity():

    invalid_values = [0, -5, None, "abc"]

    for value in invalid_values:

        try:
            StockCalculator.calculate_proposed_stock(
                current_stock=100,
                delivered_quantity=value,
                stock_unit="kg",
                delivered_unit="kg",
                stock_semantics_confirmed=True,
            )

        except StockCalculationError:
            continue

        raise AssertionError(
            f"Invalid delivered quantity accepted: {value}"
        )

    print("Invalid delivered quantity test passed!")


def test_incompatible_units_rejected():

    try:
        StockCalculator.calculate_proposed_stock(
            current_stock=100,
            delivered_quantity=10,
            stock_unit="kg",
            delivered_unit="bundle",
            stock_semantics_confirmed=True,
        )

    except StockCalculationError:
        print("Incompatible stock units test passed!")
        return

    raise AssertionError(
        "Incompatible units were incorrectly accepted."
    )


def test_manual_review_required():

    result = StockCalculator.calculate_proposed_stock(
        current_stock=100,
        delivered_quantity=20,
        stock_unit="kg",
        delivered_unit="kg",
        stock_semantics_confirmed=True,
    )

    assert result["status"] == "READY_FOR_REVIEW"
    assert "Manual approval" in result["reason"]

    print("Manual review safety test passed!")


if __name__ == "__main__":

    print("\nSTOCK CALCULATOR TESTS")
    print("=" * 50)

    test_pending_stock_semantics()
    test_confirmed_stock_calculation()
    test_stock_unit_conversion()
    test_non_exact_match_rejected()
    test_invalid_delivered_quantity()
    test_incompatible_units_rejected()
    test_manual_review_required()

    print("\nAll Stock Calculator tests passed successfully!")
