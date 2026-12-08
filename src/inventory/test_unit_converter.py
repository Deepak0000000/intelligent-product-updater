
from src.inventory.unit_converter import (
    UnitConverter,
    UnitConversionError,
)


def test_unit_normalization():

    assert UnitConverter.normalize_unit("kilograms") == "kg"
    assert UnitConverter.normalize_unit("gm") == "g"
    assert UnitConverter.normalize_unit("litre") == "l"
    assert UnitConverter.normalize_unit("milliliters") == "ml"
    assert UnitConverter.normalize_unit("pcs") == "piece"

    print("Unit normalization test passed!")


def test_weight_conversion():

    assert UnitConverter.convert(2, "kg", "g") == 2000
    assert UnitConverter.convert(500, "g", "kg") == 0.5

    print("Weight conversion test passed!")


def test_volume_conversion():

    assert UnitConverter.convert(2, "l", "ml") == 2000
    assert UnitConverter.convert(500, "ml", "l") == 0.5

    print("Volume conversion test passed!")


def test_same_unit_conversion():

    assert UnitConverter.convert(10, "kg", "kg") == 10
    assert UnitConverter.convert(5, "piece", "piece") == 5

    print("Same unit conversion test passed!")


def test_compatible_units():

    assert UnitConverter.are_compatible("kg", "g")
    assert UnitConverter.are_compatible("l", "ml")

    assert not UnitConverter.are_compatible("kg", "piece")
    assert not UnitConverter.are_compatible("bundle", "kg")
    assert not UnitConverter.are_compatible("piece", "bundle")

    print("Unit compatibility test passed!")


def test_incompatible_conversion():

    invalid_conversions = [
        (10, "bundle", "kg"),
        (5, "piece", "kg"),
        (2, "l", "g"),
    ]

    for quantity, source, target in invalid_conversions:

        try:
            UnitConverter.convert(
                quantity,
                source,
                target,
            )

        except UnitConversionError:
            continue

        raise AssertionError(
            f"Invalid conversion was accepted: {source} to {target}"
        )

    print("Incompatible conversion safety test passed!")


def test_invalid_quantities():

    invalid_quantities = [
        -5,
        "abc",
        None,
        float("nan"),
        float("inf"),
    ]

    for quantity in invalid_quantities:

        try:
            UnitConverter.convert(quantity, "kg", "g")

        except UnitConversionError:
            continue

        raise AssertionError(
            f"Invalid quantity was accepted: {quantity}"
        )

    print("Invalid quantity validation test passed!")


def test_conversion_factor():

    assert UnitConverter.get_conversion_factor(
        "kg", "g"
    ) == 1000

    assert UnitConverter.get_conversion_factor(
        "ml", "l"
    ) == 0.001

    print("Conversion factor test passed!")


if __name__ == "__main__":

    print("\nUNIT CONVERTER TESTS")
    print("=" * 50)

    test_unit_normalization()
    test_weight_conversion()
    test_volume_conversion()
    test_same_unit_conversion()
    test_compatible_units()
    test_incompatible_conversion()
    test_invalid_quantities()
    test_conversion_factor()

    print("\nAll Unit Converter tests passed successfully!")
