#!/usr/bin/env python3
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0
"""Convert an OTLP/HTTP JSON traces payload into Weaver live-check samples.

Usage:
    python3 otlp_json_to_weaver_samples.py <otlp-traces.json> <samples.json>

The output is a JSON array of Weaver live-check samples
(`resource`, `instrumentation_scope` and `span` entries) as accepted by
`weaver registry live-check --input-source=<file> --input-format=json`.

Only standard library modules are used.
"""

import json
import sys
from datetime import datetime, timezone

SPAN_KINDS = {
    0: "unspecified",
    1: "internal",
    2: "server",
    3: "client",
    4: "producer",
    5: "consumer",
}

STATUS_CODES = {0: "unset", 1: "ok", 2: "error"}


def any_value(value):
    """Map an OTLP JSON AnyValue to a plain JSON value."""
    if not isinstance(value, dict):
        return value
    if "stringValue" in value:
        return value["stringValue"]
    if "boolValue" in value:
        return value["boolValue"]
    if "intValue" in value:
        return int(value["intValue"])
    if "doubleValue" in value:
        return value["doubleValue"]
    if "bytesValue" in value:
        return value["bytesValue"]
    if "arrayValue" in value:
        return [any_value(v) for v in value["arrayValue"].get("values", [])]
    if "kvlistValue" in value:
        return {
            kv["key"]: any_value(kv.get("value"))
            for kv in value["kvlistValue"].get("values", [])
        }
    return None


def attributes(key_values):
    return [
        {"name": kv["key"], "value": any_value(kv.get("value"))}
        for kv in key_values or []
    ]


def rfc3339(nanos):
    if not nanos:
        return None
    return (
        datetime.fromtimestamp(int(nanos) / 1e9, tz=timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )


def span_status(status):
    code = (status or {}).get("code", 0)
    if isinstance(code, str):
        code = {"STATUS_CODE_UNSET": 0, "STATUS_CODE_OK": 1, "STATUS_CODE_ERROR": 2}.get(
            code, 0
        )
    return {
        "code": STATUS_CODES.get(code, "unset"),
        "message": (status or {}).get("message", ""),
    }


def convert(data):
    samples = []
    for resource_span in data.get("resourceSpans", []):
        resource = resource_span.get("resource") or {}
        samples.append({"resource": {"attributes": attributes(resource.get("attributes"))}})
        for scope_span in resource_span.get("scopeSpans", []):
            scope = scope_span.get("scope") or {}
            samples.append(
                {
                    "instrumentation_scope": {
                        "name": scope.get("name", ""),
                        "version": scope.get("version"),
                        "schema_url": scope_span.get("schemaUrl") or scope_span.get("schema_url"),
                        "attributes": [],
                        "dropped_attributes_count": scope_span.get(
                            "droppedAttributesCount", 0
                        ),
                    }
                }
            )
            for span in scope_span.get("spans", []):
                kind = span.get("kind", 0)
                if isinstance(kind, str):
                    kind = {
                        "SPAN_KIND_UNSPECIFIED": 0,
                        "SPAN_KIND_INTERNAL": 1,
                        "SPAN_KIND_SERVER": 2,
                        "SPAN_KIND_CLIENT": 3,
                        "SPAN_KIND_PRODUCER": 4,
                        "SPAN_KIND_CONSUMER": 5,
                    }.get(kind, 0)
                sample_span = {
                    "name": span.get("name", ""),
                    "kind": SPAN_KINDS.get(kind, "unspecified"),
                    "attributes": attributes(span.get("attributes")),
                    "span_events": [
                        {
                            "name": event.get("name", ""),
                            "attributes": attributes(event.get("attributes")),
                            **(
                                {"timestamp": rfc3339(event.get("timeUnixNano"))}
                                if rfc3339(event.get("timeUnixNano"))
                                else {}
                            ),
                        }
                        for event in span.get("events", [])
                    ],
                    "span_links": [
                        {
                            "attributes": attributes(link.get("attributes")),
                            **(
                                {"trace_id": link.get("traceId")}
                                if link.get("traceId")
                                else {}
                            ),
                            **(
                                {"span_id": link.get("spanId")}
                                if link.get("spanId")
                                else {}
                            ),
                        }
                        for link in span.get("links", [])
                    ],
                }
                status = span.get("status")
                if status:
                    sample_span["status"] = span_status(status)
                for key, field in (
                    ("traceId", "trace_id"),
                    ("spanId", "span_id"),
                    ("parentSpanId", "parent_span_id"),
                    ("traceState", "trace_state"),
                ):
                    if span.get(key):
                        sample_span[field] = span[key]
                start, end = rfc3339(span.get("startTimeUnixNano")), rfc3339(
                    span.get("endTimeUnixNano")
                )
                if start:
                    sample_span["start_time"] = start
                if end:
                    sample_span["end_time"] = end
                samples.append({"span": sample_span})
    return samples


def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)
    samples = convert(data)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(samples, f, indent=2)
        f.write("\n")
    print(f"wrote {dst}: {len(samples)} samples")


if __name__ == "__main__":
    main()
