
import pandas as pd

from src.validation import (
    SchemaValidator,
    BusinessValidator,
    UpdateValidator,
    UpdateValidationError,
)


def valid_catalogue():
    return pd.DataFrame({
        "parent_product_name": ["Spinach", "Milk"],
        "child_product_name": ["Fresh Bundle", None],
        "item_code": ["22004", "22005"],
        "sale_price": [40, 60],
        "mrp": [50, 70],
        "stock_quantity": [990, 500],
        "quantity": [1, 500],
        "normalized_unit": ["bundle", "ml"],
    })


def valid_farmer():
    return pd.DataFrame({
        "canonical_farmer_name": ["spinach", "papaya"],
        "delivered_quantity": [45, 20],
        "normalized_unit": ["bundle", "kg"],
    })


def test_schema_validator():

    validator = SchemaValidator()

    catalogue_result = validator.validate_catalogue(
        valid_catalogue()
    )

    farmer_result = validator.validate_farmer_extract(
        valid_farmer()
    )

    assert catalogue_result["status"] == "VALID"
    assert farmer_result["status"] == "VALID"

    print("Schema validation tests passed!")


def test_schema_missing_column():

    catalogue = valid_catalogue().drop(
        columns=["item_code"]
    )

    result = SchemaValidator().validate_catalogue(catalogue)

    assert result["status"] == "INVALID"
    assert "MISSING_REQUIRED_COLUMN" in (
        result["issues"]["code"].values
    )

    print("Missing column validation passed!")


def test_business_validator():

    validator = BusinessValidator()

    catalogue_result = validator.validate_catalogue(
        valid_catalogue()
    )

    farmer_result = validator.validate_farmer_extract(
        valid_farmer()
    )

    assert catalogue_result["status"] == "VALID"
    assert farmer_result["status"] == "VALID"

    print("Business validation tests passed!")


def test_negative_stock():

    catalogue = valid_catalogue()
    catalogue.loc[0, "stock_quantity"] = -10

    result = BusinessValidator().validate_catalogue(catalogue)

    assert result["status"] == "INVALID"
    assert "NEGATIVE_STOCK" in (
        result["issues"]["code"].values
    )

    print("Negative stock validation passed!")


def test_sale_price_above_mrp():

    catalogue = valid_catalogue()
    catalogue.loc[0, "sale_price"] = 100

    result = BusinessValidator().validate_catalogue(catalogue)

    assert result["status"] == "INVALID"
    assert "SALE_PRICE_ABOVE_MRP" in (
        result["issues"]["code"].values
    )

    print("Sale price and MRP validation passed!")


def test_duplicate_item_codes():

    catalogue = valid_catalogue()
    catalogue.loc[1, "item_code"] = "22004"

    result = BusinessValidator().validate_catalogue(catalogue)

    assert result["status"] == "VALID_WITH_WARNINGS"
    assert result["warning_count"] == 2

    print("Duplicate item code validation passed!")


def test_zero_delivery_warning():

    farmer = valid_farmer()
    farmer.loc[0, "delivered_quantity"] = 0

    result = BusinessValidator().validate_farmer_extract(farmer)

    assert result["status"] == "VALID_WITH_WARNINGS"
    assert "ZERO_DELIVERED_QUANTITY" in (
        result["issues"]["code"].values
    )

    print("Zero delivery warning test passed!")


def test_valid_stock_update():

    update = {
        "match_status": "EXACT_MATCH",
        "item_code": "22004",
        "current_stock": 990,
        "delivered_quantity": 45,
        "proposed_stock": 1035,
        "stock_unit": "bundle",
        "delivered_unit": "bundle",
    }

    result = UpdateValidator().validate_stock_update(update)

    assert result["status"] == "READY_FOR_REVIEW"
    assert result["approved_for_review"] is True

    print("Valid stock update test passed!")


def test_non_exact_stock_update_rejected():

    update = {
        "match_status": "VARIANT_REVIEW",
        "item_code": "22004",
        "current_stock": 990,
        "delivered_quantity": 45,
        "proposed_stock": 1035,
        "stock_unit": "bundle",
        "delivered_unit": "bundle",
    }

    result = UpdateValidator().validate_stock_update(update)

    assert result["status"] == "REJECTED"
    assert result["approved_for_review"] is False

    print("Non-exact stock update rejection passed!")


def test_incompatible_stock_unit_rejected():

    update = {
        "match_status": "EXACT_MATCH",
        "item_code": "22004",
        "current_stock": 990,
        "delivered_quantity": 45,
        "proposed_stock": 1035,
        "stock_unit": "bundle",
        "delivered_unit": "kg",
    }

    result = UpdateValidator().validate_stock_update(update)

    assert result["status"] == "REJECTED"

    print("Stock unit compatibility validation passed!")


def test_incorrect_proposed_stock_rejected():

    update = {
        "match_status": "EXACT_MATCH",
        "item_code": "22004",
        "current_stock": 990,
        "delivered_quantity": 45,
        "proposed_stock": 1000,
        "stock_unit": "bundle",
        "delivered_unit": "bundle",
    }

    result = UpdateValidator().validate_stock_update(update)

    assert result["status"] == "REJECTED"

    print("Incorrect proposed stock validation passed!")


def test_valid_price_update():

    update = {
        "match_status": "EXACT_MATCH",
        "item_code": "22004",
        "sale_price": 40,
        "mrp": 50,
    }

    result = UpdateValidator().validate_price_update(update)

    assert result["status"] == "READY_FOR_REVIEW"

    print("Valid price update test passed!")


def test_invalid_price_update():

    update = {
        "match_status": "EXACT_MATCH",
        "item_code": "22004",
        "sale_price": 100,
        "mrp": 50,
    }

    result = UpdateValidator().validate_price_update(update)

    assert result["status"] == "REJECTED"

    print("Invalid price update rejection passed!")


def test_missing_item_code_rejected():

    update = {
        "match_status": "EXACT_MATCH",
        "item_code": "",
        "current_stock": 990,
        "delivered_quantity": 45,
        "proposed_stock": 1035,
        "stock_unit": "bundle",
        "delivered_unit": "bundle",
    }

    result = UpdateValidator().validate_stock_update(update)

    assert result["status"] == "REJECTED"

    print("Missing item code validation passed!")


if __name__ == "__main__":

    print("\nMODULE 12 VALIDATION TESTS")
    print("=" * 60)

    test_schema_validator()
    test_schema_missing_column()

    test_business_validator()
    test_negative_stock()
    test_sale_price_above_mrp()
    test_duplicate_item_codes()
    test_zero_delivery_warning()

    test_valid_stock_update()
    test_non_exact_stock_update_rejected()
    test_incompatible_stock_unit_rejected()
    test_incorrect_proposed_stock_rejected()

    test_valid_price_update()
    test_invalid_price_update()
    test_missing_item_code_rejected()

    print("\nAll Module 12 validation tests passed!")
