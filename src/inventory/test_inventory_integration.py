
from src.inventory import (
    UnitConverter,
    PackCalculator,
    StockCalculator,
)

from src.ingestion.excel_reader import read_excel_file
from src.ingestion.column_mapper import (
    map_columns,
    standardize_dataframe,
)
from src.preprocessing.data_cleaner import DataCleaner
from src.matching.matching_engine import MatchingEngine


def test_inventory_components_together():

    print("\nINVENTORY COMPONENT INTEGRATION TEST")
    print("=" * 60)

    # ---------------------------------------------
    # 1. Test Unit Converter
    # ---------------------------------------------

    converted = UnitConverter.convert(
        2,
        "kg",
        "g",
    )

    assert converted == 2000

    print("Unit Converter integration passed!")

    # ---------------------------------------------
    # 2. Test Pack Calculator
    # ---------------------------------------------

    pack_result = PackCalculator.calculate_total_quantity(
        pack_size=500,
        pack_unit="g",
        count_of_pack=4,
        output_unit="kg",
    )

    assert pack_result["total_quantity"] == 2

    print("Pack Calculator integration passed!")

    # ---------------------------------------------
    # 3. Test Stock Calculator
    # ---------------------------------------------

    stock_result = StockCalculator.calculate_proposed_stock(
        current_stock=990,
        delivered_quantity=45,
        stock_unit="bundle",
        delivered_unit="bundle",
        stock_semantics_confirmed=True,
    )

    assert stock_result["proposed_stock"] == 1035
    assert stock_result["status"] == "READY_FOR_REVIEW"

    print("Stock Calculator integration passed!")

    # ---------------------------------------------
    # 4. Load real Excel files
    # ---------------------------------------------

    catalogue_raw = read_excel_file(
        "input/product_catalogue.xlsx"
    )

    farmer_raw = read_excel_file(
        "input/farmer_extract.xlsx"
    )

    # ---------------------------------------------
    # 5. Map columns
    # ---------------------------------------------

    catalogue_mapping = map_columns(
        catalogue_raw,
        "catalogue",
    )

    farmer_mapping = map_columns(
        farmer_raw,
        "farmer",
    )

    assert catalogue_mapping["status"] == "SUCCESS"
    assert farmer_mapping["status"] == "SUCCESS"

    catalogue_mapped = standardize_dataframe(
        catalogue_raw,
        catalogue_mapping,
    )

    farmer_mapped = standardize_dataframe(
        farmer_raw,
        farmer_mapping,
    )

    # ---------------------------------------------
    # 6. Clean data
    # ---------------------------------------------

    cleaner = DataCleaner()

    catalogue_clean = cleaner.clean_catalogue(
        catalogue_mapped
    )

    farmer_clean = cleaner.clean_farmer_extract(
        farmer_mapped
    )

    # Preserve original catalogue stock
    original_stock = catalogue_clean[
        "stock_quantity"
    ].copy(deep=True)

    # ---------------------------------------------
    # 7. Run Matching Engine
    # ---------------------------------------------

    engine = MatchingEngine()

    matching_results = engine.run(
        farmer_clean,
        catalogue_clean,
    )

    exact_results = matching_results["exact_results"]

    exact_matches = exact_results[
        exact_results["match_status"] == "EXACT_MATCH"
    ]

    print("\nREAL EXCEL INVENTORY PROPOSALS")
    print("=" * 60)

    proposals = []

    # ---------------------------------------------
    # 8. Calculate stock proposals
    # ---------------------------------------------

    for _, match_record in exact_matches.iterrows():

        farmer_index = match_record["farmer_index"]

        catalogue_index = match_record[
            "matched_catalogue_index"
        ]

        farmer_row = farmer_clean.loc[farmer_index]

        catalogue_row = catalogue_clean.loc[catalogue_index]

        proposal = StockCalculator.calculate_from_matching_record(
            match_record=match_record,
            farmer_row=farmer_row,
            catalogue_row=catalogue_row,
            stock_semantics_confirmed=True,
        )

        proposals.append({
            "farmer_product": match_record[
                "farmer_product_name"
            ],
            "item_code": match_record[
                "matched_item_code"
            ],
            "current_stock": proposal["current_stock"],
            "delivered_quantity": proposal[
                "delivered_quantity"
            ],
            "unit": proposal["stock_unit"],
            "proposed_stock": proposal["proposed_stock"],
            "status": proposal["status"],
        })

    # ---------------------------------------------
    # 9. Display proposals
    # ---------------------------------------------

    if proposals:

        for proposal in proposals:
            print(proposal)

    else:
        print("No exact matches available for stock proposals.")

    # ---------------------------------------------
    # 10. Validate stock calculations
    # ---------------------------------------------

    assert len(proposals) == len(exact_matches)

    assert all(
        proposal["status"] == "READY_FOR_REVIEW"
        for proposal in proposals
    )

    assert all(
        proposal["proposed_stock"] is not None
        for proposal in proposals
    )

    # Validate the actual Palak result.
    assert len(proposals) == 1

    assert proposals[0]["farmer_product"] == "spinach"
    assert proposals[0]["current_stock"] == 990
    assert proposals[0]["delivered_quantity"] == 45
    assert proposals[0]["unit"] == "bundle"
    assert proposals[0]["proposed_stock"] == 1035

    # ---------------------------------------------
    # 11. Verify original stock is unchanged
    # ---------------------------------------------

    assert catalogue_clean[
        "stock_quantity"
    ].equals(original_stock), (
        "Original catalogue stock was modified!"
    )

    # ---------------------------------------------
    # 12. Final summary
    # ---------------------------------------------

    print("\nINVENTORY INTEGRATION TEST SUMMARY")
    print("=" * 60)

    print("Unit Converter: PASSED")
    print("Pack Calculator: PASSED")
    print("Stock Calculator: PASSED")

    print(f"Exact matches processed: {len(exact_matches)}")
    print(f"Stock proposals created: {len(proposals)}")

    print("Catalogue stock unit: bundle")
    print("Palak current stock: 990 bundles")
    print("Palak delivered quantity: 45 bundles")
    print("Palak proposed stock: 1035 bundles")

    print("Stock approval status: READY_FOR_REVIEW")
    print("Original catalogue stock: UNCHANGED")

    print("\nAll inventory integration tests passed!")


if __name__ == "__main__":

    test_inventory_components_together()
