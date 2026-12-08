
from pathlib import Path

import yaml

from src.preprocessing.text_normalizer import normalize_text


DEFAULT_SYNONYM_FILE = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "synonyms.yaml"
)


class SynonymManagerError(Exception):
    """Raised when synonym configuration is invalid."""


class SynonymManager:

    def __init__(self, config_path=DEFAULT_SYNONYM_FILE):

        self.config_path = Path(config_path)

        self.synonym_map = {}
        self.reverse_map = {}

        self.load_synonyms()

    def load_synonyms(self):
        """
        Load synonyms from the YAML configuration.
        """

        if not self.config_path.exists():
            raise SynonymManagerError(
                f"Synonym file not found: {self.config_path}"
            )

        try:
            with open(
                self.config_path,
                "r",
                encoding="utf-8"
            ) as file:

                config = yaml.safe_load(file) or {}

        except yaml.YAMLError as error:
            raise SynonymManagerError(
                f"Invalid YAML configuration: {error}"
            ) from error

        synonyms = config.get("synonyms", {})

        if not isinstance(synonyms, dict):
            raise SynonymManagerError(
                "'synonyms' must be a dictionary"
            )

        self.synonym_map = {}
        self.reverse_map = {}

        for canonical_name, aliases in synonyms.items():

            canonical = normalize_text(canonical_name)

            if not canonical:
                raise SynonymManagerError(
                    "Canonical product name cannot be empty"
                )

            if aliases is None:
                aliases = []

            if not isinstance(aliases, list):
                raise SynonymManagerError(
                    f"Aliases for '{canonical}' must be a list"
                )

            normalized_aliases = set()

            for alias in aliases:

                normalized_alias = normalize_text(alias)

                if not normalized_alias:
                    raise SynonymManagerError(
                        f"Empty alias found for '{canonical}'"
                    )

                normalized_aliases.add(normalized_alias)

            self.synonym_map[canonical] = normalized_aliases

        self.build_reverse_map()

    def build_reverse_map(self):
        """
        Build a lookup dictionary that maps every
        synonym to its canonical product name.
        """

        self.reverse_map = {}

        for canonical, aliases in self.synonym_map.items():

            all_names = aliases | {canonical}

            for name in all_names:

                existing = self.reverse_map.get(name)

                if existing and existing != canonical:
                    raise SynonymManagerError(
                        f"Synonym '{name}' belongs to multiple "
                        f"products: '{existing}' and '{canonical}'"
                    )

                self.reverse_map[name] = canonical

    def get_canonical_name(self, product_name):
        """
        Return the canonical name if a synonym exists.
        Otherwise, return the normalized original name.
        """

        normalized_name = normalize_text(product_name)

        if not normalized_name:
            return ""

        return self.reverse_map.get(
            normalized_name,
            normalized_name
        )

    def are_synonyms(self, first_name, second_name):
        """
        Check whether two complete product names
        resolve to the same canonical name.
        """

        first = self.get_canonical_name(first_name)
        second = self.get_canonical_name(second_name)

        return bool(first) and first == second

    def get_all_synonyms(self, product_name):
        """
        Return all configured names for a product.
        """

        canonical = self.get_canonical_name(product_name)

        if not canonical:
            return []

        aliases = self.synonym_map.get(canonical, set())

        return sorted({canonical} | aliases)
