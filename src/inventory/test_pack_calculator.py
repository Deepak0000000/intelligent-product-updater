
from src.inventory.pack_calculator import (
    PackCalculator,
    PackCalculationError,
)


def test_basic_pack_calculation():

    result = PackCalculator.calculate_total_quantity(
        pack_size=500,
        pack_unit="g",
        count_of_pack=4,
    )

    assert result["total_quantity"] == 2000
    assert result["unit"] == "g"
    assert result["calculation_status"] == "SUCCESS"

    print("Basic pack calculation test passed!")


def test_pack_calculation_with_conversion():

    result = PackCalculator.calculate_total_quantity(
        pack_size=500,
        pack_unit="g",
        count_of_pack=4,
        output_unit="kg",
    )

    assert result["total_quantity"] == 2
    assert result["unit"] == "kg"

    print("Pack calculation with unit conversion passed!")


def test_volume_pack_calculation():

    result = PackCalculator.calculate_total_quantity(
        pack_size=500,
        pack_unit="ml",
        count_of_pack=6,
        output_unit="l",
    )

    assert result["total_quantity"] == 3
    assert result["unit"] == "l"

    print("Volume pack calculation test passed!")


def test_piece_pack_calculation():

    result = PackCalculator.calculate_total_quantity(
        pack_size=1,
        pack_unit="piece",
        count_of_pack=10,
    )

    assert result["total_quantity"] == 10
    assert result["unit"] == "piece"

    print("Piece pack calculation test passed!")


def test_invalid_pack_size():

    invalid_values = [0, -5, None, "abc"]

    for value in invalid_values:

        try:
            PackCalculator.calculate_total_quantity(
                pack_size=value,
                pack_unit="kg",
                count_of_pack=2,
            )

        except PackCalculationError:
            continue

        raise AssertionError(
            f"Invalid pack size accepted: {value}"
        )

    print("Invalid pack size validation passed!")


def test_invalid_pack_count():

    invalid_values = [0, -2, None, "abc"]

    for value in invalid_values:

        try:
            PackCalculator.calculate_total_quantity(
                pack_size=500,
                pack_unit="g",
                count_of_pack=value,
            )

        except PackCalculationError:
            continue

        raise AssertionError(
            f"Invalid pack count accepted: {value}"
        )

    print("Invalid pack count validation passed!")


def test_incompatible_units():

    try:
        PackCalculator.calculate_total_quantity(
            pack_size=500,
            pack_unit="g",
            count_of_pack=2,
            output_unit="piece",
        )

    except PackCalculationError:
        print("Incompatible pack unit test passed!")
        return

    raise AssertionError(
        "Incompatible units were incorrectly accepted."
    )


if __name__ == "__main__":

    print("\nPACK CALCULATOR TESTS")
    print("=" * 50)

    test_basic_pack_calculation()
    test_pack_calculation_with_conversion()
    test_volume_pack_calculation()
    test_piece_pack_calculation()
    test_invalid_pack_size()
    test_invalid_pack_count()
    test_incompatible_units()

    print("\nAll Pack Calculator tests passed successfully!")
