"""Shared pilot and collection codecs for ordered date / integer tuples."""

import csv
from datetime import date
from io import BytesIO, StringIO


def csv_bytes(columns, records):
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(columns)
    for day, values in records:
        writer.writerow((day, *values))
    return output.getvalue().encode("utf-8")


def parse_csv(columns, raw):
    reader = csv.reader(StringIO(raw.decode("utf-8")), strict=True)
    if next(reader) != columns:
        raise ValueError("CSV columns changed")
    return [
        (date.fromisoformat(day), tuple(int(v) if v else None for v in row))
        for day, *row in reader
    ]


def parquet_codec(columns, records):
    import pyarrow as pa
    import pyarrow.parquet as pq

    def encode():
        arrays = [pa.array([d for d, _ in records], type=pa.date32())]
        for col in zip(*(row for _, row in records), strict=True):
            arrays.append(pa.array(col, type=pa.int16()))
        table = pa.Table.from_arrays(arrays, names=columns)
        output = BytesIO()
        pq.write_table(
            table,
            output,
            compression="zstd",
            compression_level=3,
            use_dictionary=False,
            row_group_size=len(records),
        )
        return output.getvalue()

    def decode(raw):
        table = pq.read_table(BytesIO(raw), use_threads=False)
        if table.column_names != columns:
            raise ValueError("Parquet columns changed")
        return [
            (day, tuple(row))
            for day, *row in zip(*(c.to_pylist() for c in table.columns), strict=True)
        ]

    return encode, decode
