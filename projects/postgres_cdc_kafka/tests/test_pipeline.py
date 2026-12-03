"""Tests for the CDC parsing in the Kafka to Delta pipeline.

The Kafka and Delta parts need a broker and a table, so they are not
tested here. The parsing is the part where a mistake is silent -- a
mis-parsed event writes wrong rows into the lake and nobody notices
until a dashboard is wrong -- so it is tested with a local Spark
session and no infrastructure.
"""

from __future__ import annotations

import json

import pytest
from pyspark.sql import SparkSession
from pyspark.sql.types import (
    DoubleType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

from kafka_to_delta import (
    CDCConfig,
    DeltaConfig,
    KafkaConfig,
    KafkaToDeltaPipeline,
    create_sample_table_schema,
)


@pytest.fixture(scope="module")
def spark() -> SparkSession:
    """A local Spark session. No Kafka, no Delta."""
    session = (
        SparkSession.builder
        .appName("cdc-tests")
        .master("local[1]")
        .config("spark.sql.shuffle.partitions", "1")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield session
    session.stop()


@pytest.fixture
def pipeline(spark: SparkSession) -> KafkaToDeltaPipeline:
    """A pipeline with a local session attached."""
    p = KafkaToDeltaPipeline(
        kafka_config=KafkaConfig(topic="dbserver1.public.orders"),
        delta_config=DeltaConfig(output_path="/tmp/delta/orders"),
    )
    p._spark = spark
    return p


def _kafka_df(spark: SparkSession, payloads: list[str]):
    """A DataFrame shaped like the Kafka reader's output.

    The Kafka source gives a "value" column holding the raw bytes of
    each message. That is what _parse_cdc_events reads.
    """
    rows = [(p.encode("utf-8"),) for p in payloads]
    return spark.createDataFrame(rows, "value binary")


def _envelope(op: str, after: dict | None) -> str:
    """A Debezium CDC event as it comes off the wire."""
    return json.dumps(
        {
            "op": op,
            "before": None,
            "after": json.dumps(after) if after is not None else None,
            "ts_ms": 1_700_000_000_000,
            "source": json.dumps({"db": "postgres"}),
        }
    )


class TestConfig:
    """The configuration objects are frozen, so a run cannot change
    its own settings halfway through."""

    def test_the_configs_are_immutable(self):
        config = KafkaConfig()
        with pytest.raises(Exception):
            config.topic = "something else"  # type: ignore[misc]

    def test_the_defaults_are_sensible(self):
        assert KafkaConfig().starting_offsets == "latest"
        assert KafkaConfig().max_offsets_per_trigger is None


class TestSampleSchema:
    """The sample schema describes the table inside the 'after'
    field."""

    def test_the_schema_has_the_expected_fields(self):
        schema = create_sample_table_schema()
        names = [f.name for f in schema.fields]
        assert names == ["id", "user_id", "amount", "status", "created_at"]

    def test_the_id_is_required(self):
        schema = create_sample_table_schema()
        id_field = next(f for f in schema.fields if f.name == "id")
        assert id_field.nullable is False


class TestParseCdcEvents:
    """A CDC event is a JSON string. Parsing it has to survive the
    shapes Debezium actually emits."""

    def test_an_event_is_parsed_into_its_fields(self, pipeline, spark):
        payload = _envelope("c", {"id": 1, "user_id": "u1", "amount": 10.5})
        df = _kafka_df(spark, [payload])
        parsed = pipeline._parse_cdc_events(df)

        rows = parsed.collect()
        assert len(rows) == 1
        assert rows[0]["op"] == "c"
        assert rows[0]["ts_ms"] == 1_700_000_000_000

    def test_the_after_field_stays_a_json_string(self, pipeline, spark):
        """The 'after' field is a JSON string inside the envelope.
        It is parsed against the table schema, not the CDC schema."""
        payload = _envelope("c", {"id": 1})
        df = _kafka_df(spark, [payload])
        parsed = pipeline._parse_cdc_events(df)

        row = parsed.collect()[0]
        assert row["after"] is not None
        assert json.loads(row["after"])["id"] == 1

    def test_a_delete_event_has_a_null_after(self, pipeline, spark):
        """A delete carries the old row in 'before' and nothing in
        'after'."""
        payload = _envelope("d", None)
        df = _kafka_df(spark, [payload])
        parsed = pipeline._parse_cdc_events(df)

        row = parsed.collect()[0]
        assert row["op"] == "d"
        assert row["after"] is None

    def test_an_empty_corpus_parses_to_nothing(self, pipeline, spark):
        df = _kafka_df(spark, [])
        parsed = pipeline._parse_cdc_events(df)
        assert parsed.count() == 0

    def test_the_cdc_schema_has_the_envelope_fields(self):
        names = [f.name for f in CDCConfig.schema.fields]
        assert names == ["op", "before", "after", "ts_ms", "source"]


class TestExtractRowData:
    """The 'after' field is parsed against the table's own schema, so
    the columns come out typed rather than as one JSON string."""

    def test_the_row_data_is_flattened_into_columns(self, pipeline, spark):
        table_schema = create_sample_table_schema()
        payload = _envelope("c", {"id": 7, "user_id": "u7", "amount": 42.0, "status": "new"})
        df = _kafka_df(spark, [payload])
        cdc = pipeline._parse_cdc_events(df)

        rows = pipeline._extract_row_data(cdc, table_schema).collect()
        assert len(rows) == 1
        row = rows[0]
        # The parsed struct is exploded into top-level columns, so
        # the row has "id" on it, not a nested "data" struct.
        assert row["id"] == 7
        assert row["user_id"] == "u7"
        assert row["amount"] == 42.0
        assert row["status"] == "new"

    def test_the_cdc_metadata_is_kept(self, pipeline, spark):
        table_schema = create_sample_table_schema()
        payload = _envelope("u", {"id": 7})
        df = _kafka_df(spark, [payload])
        cdc = pipeline._parse_cdc_events(df)

        row = pipeline._extract_row_data(cdc, table_schema).collect()[0]
        assert row["op"] == "u"
        assert row["ts_ms"] == 1_700_000_000_000

    def test_a_delete_row_has_no_data(self, pipeline, spark):
        table_schema = create_sample_table_schema()
        payload = _envelope("d", None)
        df = _kafka_df(spark, [payload])
        cdc = pipeline._parse_cdc_events(df)

        row = pipeline._extract_row_data(cdc, table_schema).collect()[0]
        # A delete has no 'after', so the exploded columns are all
        # null -- but the CDC metadata is still there.
        assert row["op"] == "d"
        assert row["id"] is None
        assert row["user_id"] is None

    def test_several_events_are_all_kept(self, pipeline, spark):
        table_schema = create_sample_table_schema()
        payloads = [
            _envelope("c", {"id": i, "user_id": f"u{i}"}) for i in range(5)
        ]
        df = _kafka_df(spark, payloads)
        cdc = pipeline._parse_cdc_events(df)

        rows = pipeline._extract_row_data(cdc, table_schema).collect()
        assert len(rows) == 5
        assert sorted(r["id"] for r in rows) == [0, 1, 2, 3, 4]

    def test_a_column_missing_from_the_after_field_is_null(self, pipeline, spark):
        """Not every event carries every column. A missing one is
        null, not a parse failure."""
        table_schema = create_sample_table_schema()
        payload = _envelope("c", {"id": 7})
        df = _kafka_df(spark, [payload])
        cdc = pipeline._parse_cdc_events(df)

        row = pipeline._extract_row_data(cdc, table_schema).collect()[0]
        assert row["id"] == 7
        assert row["amount"] is None
