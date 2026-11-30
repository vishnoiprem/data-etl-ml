"""Tests for the feature store's core data structures.

These are the definitions that everything else is built on: a feature,
an entity, and a view that groups features for serving. They are pure
Python, so they can be tested without Redis, Iceberg, or a running
service.
"""

from __future__ import annotations

import json

import pytest

from core.entity import Entity, EntityType, user_entity
from core.feature import (
    DataType,
    Feature,
    FeatureType,
    categorical_feature,
    embedding_feature,
    numeric_feature,
)
from core.feature_view import FeatureView


class TestFeatureValidation:
    """A feature that declares the wrong shape is a bug that shows up
    at serving time, hours later. It has to be caught at definition
    time."""

    def test_a_numeric_feature_is_accepted(self):
        feature = numeric_feature("spend_30d", "user", dtype=DataType.FLOAT64)
        assert feature.feature_type == FeatureType.NUMERIC
        assert feature.dtype == DataType.FLOAT64

    def test_a_dimension_on_a_numeric_feature_is_rejected(self):
        """A dimension only means something for an embedding or an
        array. On a number it is a mistake."""
        with pytest.raises(ValueError, match="dimension only valid"):
            numeric_feature("spend_30d", "user", dtype=DataType.FLOAT64, dimension=128)

    def test_a_dimension_on_an_embedding_is_accepted(self):
        feature = embedding_feature("user_vec", "user", dimension=384)
        assert feature.dimension == 384

    def test_a_default_value_that_matches_the_dtype_is_accepted(self):
        feature = numeric_feature("spend_30d", "user", dtype=DataType.FLOAT64, default_value=0.0)
        assert feature.default_value == 0.0

    def test_a_default_value_that_does_not_match_the_dtype_is_rejected(self):
        """A string default on a float feature would blow up on the
        first row that fell back to it."""
        with pytest.raises(ValueError, match="doesn't match dtype"):
            numeric_feature("spend_30d", "user", dtype=DataType.FLOAT64, default_value="n/a")

    def test_an_int_default_on_a_float_feature_is_accepted(self):
        """An int is a valid float. Rejecting it would be pedantic."""
        feature = numeric_feature("spend_30d", "user", dtype=DataType.FLOAT64, default_value=0)
        assert feature.default_value == 0

    def test_a_bool_is_not_an_int(self):
        """In Python a bool is an int, so the int validator would
        accept True for a float feature."""
        with pytest.raises(ValueError, match="doesn't match dtype"):
            numeric_feature("spend_30d", "user", dtype=DataType.INT64, default_value=True)


class TestFeatureSerialisation:
    """A feature is written to the registry and read back."""

    def test_a_feature_round_trips_through_a_dict(self):
        feature = numeric_feature("spend_30d", "user", dtype=DataType.FLOAT64, default_value=0.0)
        restored = Feature.from_dict(feature.to_dict())
        assert restored.name == feature.name
        assert restored.dtype == feature.dtype
        assert restored.feature_type == feature.feature_type

    def test_a_feature_round_trips_through_json(self):
        feature = categorical_feature("plan_tier", "user")
        restored = Feature.from_json(feature.to_json())
        assert restored.name == "plan_tier"
        assert restored.dtype == DataType.STRING

    def test_the_dict_carries_the_enum_values_not_the_enums(self):
        """The registry stores JSON, so the enums have to be written
        as their values."""
        payload = numeric_feature("spend_30d", "user").to_dict()
        assert payload["feature_type"] == "numeric"
        assert payload["dtype"] == "float64"
        json.dumps(payload)

    def test_the_transformation_config_survives_the_round_trip(self):
        feature = numeric_feature("spend_30d", "user")
        feature.transformation = "SELECT SUM(amount) FROM transactions"
        feature.transformation_config = {"window": "30d"}
        restored = Feature.from_dict(feature.to_dict())
        assert restored.transformation_config == {"window": "30d"}


class TestEntity:
    """The entity is the key everything is looked up by."""

    def test_the_primary_key_becomes_the_join_key(self):
        entity = user_entity()
        assert entity.join_keys == [entity.primary_key]

    def test_the_primary_key_is_first_when_there_are_other_join_keys(self):
        entity = Entity(
            name="user_item",
            primary_key="user_id",
            entity_type=EntityType.CUSTOM,
            join_keys=["item_id"],
        )
        assert entity.join_keys == ["user_id", "item_id"]

    def test_an_entity_round_trips_through_a_dict(self):
        entity = user_entity()
        restored = Entity.from_dict(entity.to_dict())
        assert restored.name == entity.name
        assert restored.entity_type == entity.entity_type
        assert restored.join_keys == entity.join_keys


class TestFeatureView:
    """A view groups the features that are served together."""

    def test_a_feature_from_another_entity_is_rejected(self):
        """Serving a view would join on the wrong key."""
        user = user_entity()
        with pytest.raises(ValueError, match="belongs to entity"):
            FeatureView(
                name="mixed",
                entity=user,
                features=[numeric_feature("price", "item")],
            )

    def test_a_feature_is_found_by_name(self):
        view = FeatureView(
            name="user_spend",
            entity=user_entity(),
            features=[
                numeric_feature("spend_30d", "user"),
                numeric_feature("orders_30d", "user"),
            ],
        )
        assert view.get_feature("orders_30d") is not None
        assert view.get_feature("spend_30d") is not None

    def test_an_unknown_feature_is_none_not_an_error(self):
        view = FeatureView(
            name="user_spend",
            entity=user_entity(),
            features=[numeric_feature("spend_30d", "user")],
        )
        assert view.get_feature("nope") is None

    def test_the_feature_names_are_listed_in_order(self):
        view = FeatureView(
            name="user_spend",
            entity=user_entity(),
            features=[
                numeric_feature("spend_30d", "user"),
                numeric_feature("orders_30d", "user"),
            ],
        )
        assert view.get_feature_names() == ["spend_30d", "orders_30d"]
