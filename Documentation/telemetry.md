---
title: OpenTelemetry
description: Trace Chronicle client operations, collect metrics, and propagate W3C trace context over gRPC.
---

The Python client uses the [Cratis OpenTelemetry convention](https://github.com/Cratis/Architecture/blob/main/decisions/0001-opentelemetry-convention.md).
Its tracer and meter use the `Cratis.Chronicle.Client` scope and the installed `cratis-chronicle` package version.
The client uses only `opentelemetry-api` at runtime. It does not install or configure a provider, set the
application's resource attributes, or export data. Without an SDK, there are no recorded spans or metrics.

## Collect traces and metrics

Install the [OpenTelemetry Python distribution](https://opentelemetry.io/docs/zero-code/python/) and the OTLP
exporter in the host application. With an OTLP collector running locally and listening for OTLP/gRPC, launch your
application with the standard OpenTelemetry settings:

```bash
python -m pip install opentelemetry-distro opentelemetry-exporter-otlp

OTEL_SERVICE_NAME=inventory-worker \
OTEL_TRACES_EXPORTER=otlp \
OTEL_METRICS_EXPORTER=otlp \
OTEL_LOGS_EXPORTER=none \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 \
opentelemetry-instrument python -m inventory_worker
```

Replace `inventory_worker` with your application's module. Append an event and look for
`cratis.chronicle.client.event_sequence.append` in your trace backend and
`cratis.chronicle.event_sequence.appended` in your metrics backend. You can also register your own SDK providers
in the application instead of using the launcher. To avoid duplicate RPC spans, do not instrument the same
operation twice in your application: generic gRPC instrumentation traces the transport, while Chronicle traces
its client operations.

## Trace and correlation propagation

The async gRPC channel injects the current context with the global propagator. By default, this sends W3C
`traceparent` and `tracestate` when a valid trace is active, and `baggage` when a Chronicle correlation ID is
available. Only `cratis.correlation_id` is allowed in baggage, and it must be a GUID. This propagation also works
without a recording SDK when the caller already has an active trace context. The correlation ID is the business
correlation recorded with the event, not its trace ID.

Observer handler spans are independent Consumer spans. The current observer wire contract does not carry
stored W3C trace context or a retry attempt, so these spans record the delivered correlation and replay state,
but do not have links to the append trace or a retry attempt attribute.

## Signals

Append spans cover the RPC and its result, including keyed and routed appends. Batch appends use one span per
request, not one per event. Observer spans cover each delivered event handled by a reactor or reducer. Query
spans cover the by-key, all-instance, materialized page, and snapshot reads, not the lifetime of watch streams.

Every instrumented operation records an `outcome` event. Rejected appends and exceptions set Error status;
exception events contain the type only, not the message or stack trace. Payloads, event source IDs, user identity
and read-model keys are not recorded. Metric dimensions contain no correlation IDs or partition keys.

Metrics omit event store and namespace labels by default to limit cardinality. Spans still include both
attributes. If your store and namespace names are bounded, set `CRATIS_CHRONICLE_INCLUDE_METRIC_ROUTING_LABELS=true`
before starting your application to include both labels in metrics. Configure a 1,000-series limit where supported
by your metrics SDK; series over that limit carry `otel.metric.overflow=true`.

The public `cratis_chronicle.WellKnownTelemetryNames` constants define the names below. To update this reference
after editing the constants, run `python scripts/update_telemetry_reference.py` from the repository root.

<!-- telemetry-reference:start -->

| Signal | Name |
| --- | --- |
| Scope | `Cratis.Chronicle.Client` |
| Span | `cratis.chronicle.client.event_sequence.append` |
| Span | `cratis.chronicle.client.event_sequence.append_many` |
| Span | `cratis.chronicle.client.reactor.handle` |
| Span | `cratis.chronicle.client.reducer.handle` |
| Span | `cratis.chronicle.client.read_model.query` |
| Counter | `cratis.chronicle.event_sequence.appended` |
| Counter | `cratis.chronicle.event_sequence.batch_appends` |
| Histogram | `cratis.chronicle.event_sequence.append_duration` |
| Histogram | `cratis.chronicle.event_sequence.append_many_duration` |
| Counter | `cratis.chronicle.event_sequence.constraint_violations` |
| Counter | `cratis.chronicle.event_sequence.append_errors` |
| Histogram | `cratis.chronicle.observer.handle_duration` |
| Histogram | `cratis.chronicle.read_model.query_duration` |
| Attribute | `cratis.correlation_id` |
| Attribute | `cratis.event_store.name` |
| Attribute | `cratis.event_store.namespace` |
| Attribute | `cratis.event_sequence.id` |
| Attribute | `cratis.event_sequence.number` |
| Attribute | `cratis.event_type.id` |
| Attribute | `cratis.event_type.generation` |
| Attribute | `cratis.event_source.type` |
| Attribute | `cratis.event.count` |
| Attribute | `cratis.observer.id` |
| Attribute | `cratis.observer.type` |
| Attribute | `cratis.replay` |
| Attribute | `cratis.chronicle.read_model.id` |
| Attribute | `cratis.chronicle.read_model.operation` |
| Attribute | `cratis.chronicle.event_sequence.outcome` |
| Attribute | `cratis.chronicle.observer.outcome` |
| Attribute | `cratis.chronicle.read_model.outcome` |
| Attribute | `error.type` |
| Attribute | `exception.type` |
| Span event | `exception` |
| Span event | `outcome` |

<!-- telemetry-reference:end -->
