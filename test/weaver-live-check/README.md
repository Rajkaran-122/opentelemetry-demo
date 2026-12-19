# Weaver live-check fixtures

Recorded telemetry used by the `Weaver Live Check` workflow
(`.github/workflows/weaver-live-check.yml`) to validate that
`telemetry-schema/` definitions match what the services actually emit.

## Files

- `ad-otlp-traces.json` - raw OTLP/HTTP JSON trace export captured from the
  `ad` service (`service.name=ad`) while exercising `GetAds`, including the
  flagd `ResolveBoolean` client spans.
- `ad-weaver-samples.json` - the same telemetry converted to the Weaver
  live-check JSON sample format. This is the file the workflow feeds to
  `weaver registry live-check --input-source=... --input-format=json`.
- `otlp_json_to_weaver_samples.py` - stdlib-only converter used to produce
  `ad-weaver-samples.json` from `ad-otlp-traces.json`.

## Regenerating the samples file

```bash
python3 otlp_json_to_weaver_samples.py ad-otlp-traces.json ad-weaver-samples.json
```

## Capturing new fixtures

Point a service's OTLP HTTP exporter at a debug collector (for example
`otel/opentelemetry-collector` with the `debug` exporter), exercise the code
paths of interest, then copy the exported `ExportTraceServiceRequest` JSON.

Note that Weaver's OTLP receiver only accepts uncompressed protobuf bodies,
so JSON fixtures must go through the file ingester via the converter above
rather than being POSTed directly.
