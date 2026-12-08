
import pandas as pd
import pytest

from src.updates.transaction_manager import (
    TransactionManager,
    TransactionError,
)


def sample_catalogue():

    return pd.DataFrame([
        {
            "item_code": "ITEM001",
            "sale_price": 50,
            "mrp": 60,
            "stock": 10,
        },
        {
            "item_code": "ITEM002",
            "sale_price": 100,
            "mrp": 120,
            "stock": 20,
        },
    ])


def test_start_transaction():

    manager = TransactionManager()
    catalogue = sample_catalogue()

    transaction_id = manager.start_transaction(
        catalogue
    )

    transaction = manager.get_transaction(
        transaction_id
    )

    assert transaction["status"] == "STARTED"
    assert transaction["transaction_id"] == transaction_id
    assert manager.active_transaction_id == transaction_id


def test_original_catalogue_snapshot_is_preserved():

    manager = TransactionManager()
    catalogue = sample_catalogue()

    original = catalogue.copy(deep=True)

    transaction_id = manager.start_transaction(
        catalogue
    )

    catalogue.loc[0, "sale_price"] = 999

    transaction = manager.get_transaction(
        transaction_id
    )

    snapshot = transaction["original_catalogue"]

    assert snapshot.equals(original)


def test_successful_commit():

    manager = TransactionManager()
    catalogue = sample_catalogue()

    transaction_id = manager.start_transaction(
        catalogue
    )

    updated = catalogue.copy(deep=True)

    updated.loc[0, "sale_price"] = 55

    result = manager.commit_transaction(
        transaction_id,
        updated,
    )

    assert result["status"] == "COMMITTED"

    transaction = manager.get_transaction(
        transaction_id
    )

    assert transaction["status"] == "COMMITTED"

    assert transaction["updated_catalogue"].loc[
        0, "sale_price"
    ] == 55

    assert manager.active_transaction_id is None


def test_rollback_restores_original_catalogue():

    manager = TransactionManager()
    catalogue = sample_catalogue()

    original = catalogue.copy(deep=True)

    transaction_id = manager.start_transaction(
        catalogue
    )

    result = manager.rollback_transaction(
        transaction_id,
        error="Simulated update failure",
    )

    restored = result["restored_catalogue"]

    assert result["status"] == "ROLLED_BACK"
    assert restored.equals(original)

    transaction = manager.get_transaction(
        transaction_id
    )

    assert transaction["status"] == "ROLLED_BACK"
    assert transaction["updated_catalogue"] is None


def test_second_active_transaction_is_blocked():

    manager = TransactionManager()
    catalogue = sample_catalogue()

    manager.start_transaction(catalogue)

    with pytest.raises(TransactionError):

        manager.start_transaction(catalogue)


def test_invalid_transaction_id_is_blocked():

    manager = TransactionManager()

    with pytest.raises(TransactionError):

        manager.get_transaction("INVALID-ID")


def test_commit_with_different_columns_is_blocked():

    manager = TransactionManager()
    catalogue = sample_catalogue()

    transaction_id = manager.start_transaction(
        catalogue
    )

    updated = catalogue.copy(deep=True)

    updated["unexpected_column"] = 100

    with pytest.raises(TransactionError):

        manager.commit_transaction(
            transaction_id,
            updated,
        )

    # Failed commit must leave transaction active,
    # so rollback remains possible.
    assert manager.active_transaction_id == transaction_id

    manager.rollback_transaction(
        transaction_id,
        error="Invalid output columns",
    )


def test_rollback_with_error_records_reason():

    manager = TransactionManager()
    catalogue = sample_catalogue()

    transaction_id = manager.start_transaction(
        catalogue
    )

    manager.rollback_transaction(
        transaction_id,
        error="Validation failed",
    )

    transaction = manager.get_transaction(
        transaction_id
    )

    assert transaction["error"] == "Validation failed"


def test_transaction_summary():

    manager = TransactionManager()
    catalogue = sample_catalogue()

    first = manager.start_transaction(catalogue)

    manager.commit_transaction(
        first,
        catalogue.copy(deep=True),
    )

    second = manager.start_transaction(catalogue)

    manager.rollback_transaction(
        second,
        error="Test rollback",
    )

    summary = manager.get_summary()

    assert summary["total_transactions"] == 2
    assert summary["committed"] == 1
    assert summary["rolled_back"] == 1
    assert summary["started"] == 0


if __name__ == "__main__":

    pytest.main([__file__, "-v"])
