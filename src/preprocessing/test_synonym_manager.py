
from src.preprocessing.synonym_manager import SynonymManager


def test_load_synonyms():
    manager = SynonymManager("config/synonyms.yaml")

    assert manager.get_canonical_name("palak") == "spinach"
    assert manager.get_canonical_name("bhindi") == "okra"
    assert manager.get_canonical_name("shimla mirch") == "capsicum"

    print("Synonym loading tests passed!")


def test_canonical_names():
    manager = SynonymManager("config/synonyms.yaml")

    assert manager.get_canonical_name("spinach") == "spinach"
    assert manager.get_canonical_name("okra") == "okra"
    assert manager.get_canonical_name("potato") == "potato"

    print("Canonical name tests passed!")


def test_custom_aliases():
    manager = SynonymManager("config/synonyms.yaml")

    assert manager.get_canonical_name("palak spinach natural") == "spinach"
    assert manager.get_canonical_name("yellow capsicum natural") == "yellow capsicum"
    assert manager.get_canonical_name("rose apple panneer natural") == "rose apple"

    print("Custom alias tests passed!")


def test_are_synonyms():
    manager = SynonymManager("config/synonyms.yaml")

    assert manager.are_synonyms("palak", "spinach")
    assert manager.are_synonyms("bhindi", "okra")
    assert not manager.are_synonyms("palak", "potato")

    print("Synonym comparison tests passed!")


def test_get_all_synonyms():
    manager = SynonymManager("config/synonyms.yaml")

    spinach_synonyms = manager.get_all_synonyms("spinach")

    assert "palak" in spinach_synonyms
    assert "palak spinach natural" in spinach_synonyms

    print("Get all synonyms tests passed!")


if __name__ == "__main__":
    test_load_synonyms()
    test_canonical_names()
    test_custom_aliases()
    test_are_synonyms()
    test_get_all_synonyms()

    print("\nAll synonym manager tests passed successfully!")
