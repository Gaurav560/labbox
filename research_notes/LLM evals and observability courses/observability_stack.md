# Observability for LLM applications and AI agents (as of 4 December 2026), with self-hosting next to a small lab machine

Notes by a research sub-agent, written 4 December 2026. Every fact has a URL. Where a page gave only day and month, the year is inferred from the order of the releases and is marked "(year inferred)".

## 1. OpenTelemetry GenAI semantic conventions: status, version, span names, attributes, events, metrics, content opt-in

### Takeaway
The GenAI conventions are still at **Development** status (not stable), and in June 2026 they **left the main semantic-conventions repo**. They now live in `open-telemetry/semantic-conventions-genai`, whose first standalone release is **v0.1.0** (built on core semconv v1.45.0). v0.1.0 made breaking changes: per-operation duration and token metrics replace `gen_ai.client.token.usage`, the client agent span is renamed `gen_ai.client.invoke_agent`, `invoke_workflow` becomes an internal agent span, and content capture uses `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` (default `NO_CONTENT`). Most shipped instrumentation libraries still emit the older v1.3x names, so a course should teach both the stable core ideas and the version skew.

### Cited Findings

**Where the spec lives and its timeline**
- The old pages on opentelemetry.io (gen-ai-spans, gen-ai-agent-spans, gen-ai-metrics) now only say: "GenAI semantic conventions have moved to the OpenTelemetry GenAI semantic conventions repository" and point to github.com/open-telemetry/semantic-conventions-genai — [opentelemetry.io gen-ai spans](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-spans/); [agent spans](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/); [metrics](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics/)
- semantic-conventions **v1.42.0 (12 June, 2026 inferred)**, breaking: "Move Generative AI semantic conventions to a dedicated repository". All `gen_ai.*` attributes, metrics, events and spans are deprecated in the core repo, and instrumentations should use the new repo's schema URL — [semantic-conventions releases](https://github.com/open-telemetry/semantic-conventions/releases)
- Latest core semconv releases: v1.45.0 (2 Nov), v1.44.0 (4 Aug), v1.43.0 (3 Jul) (year 2026 inferred) — [semantic-conventions releases](https://github.com/open-telemetry/semantic-conventions/releases)
- History of the GenAI changes inside core semconv (years inferred):
  - v1.37.0 (25 Aug 2025), breaking:
    - chat history moved from per-message events to the attributes `gen_ai.system_instructions`, `gen_ai.input.messages` and `gen_ai.output.messages`
    - the events `gen_ai.system.message`, `gen_ai.user.message`, `gen_ai.assistant.message`, `gen_ai.tool.message` and `gen_ai.choice` are deprecated
    - **`gen_ai.system` renamed to `gen_ai.provider.name`**
    - `gen_ai.openai.*` loses its `gen_ai` prefix
  - v1.38.0 (29 Oct 2025): adds `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result` on `execute_tool`, `gen_ai.tool.definitions`, an Evaluation event, span-kind guidance for `invoke_agent`, reasoning message parts and `gen_ai.embeddings.dimension.count`
  - v1.39.0 (12 Jan 2026): adds the MCP conventions
  - v1.40.0 (19 Feb 2026): adds retrieval spans, `gen_ai.agent.version`, `gen_ai.usage.cache_read.input_tokens` and `gen_ai.usage.cache_creation.input_tokens`, and a "sampling-relevant" flag on attributes
  - v1.41.0 (28 Apr 2026):
    - breaking: the `execute_tool` span name must include the tool name
    - adds `gen_ai.usage.reasoning.output_tokens`, the `invoke_workflow` operation name, and the metrics `gen_ai.client.operation.time_to_first_chunk` and `time_per_output_chunk`
    - splits `invoke_agent` into a client span and an internal span
    - adds `gen_ai.request.stream` and `gen_ai.response.time_to_first_chunk`
  - Source: [semantic-conventions releases](https://github.com/open-telemetry/semantic-conventions/releases)
- The new repo describes itself as "Semantic Conventions for Generative AI (GenAI), including spans, metrics, and events for GenAI clients". It is Apache-2.0, generated with Weaver from YAML in `model/`, and its schema URL is still listed as "TODO" — [semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai)
- Its docs folder has: client-inference.md, client-embeddings.md, client-invoke-agent.md, execute-tool.md, retrieval.md, gen-ai-agent-spans.md, gen-ai-events.md, gen-ai-exceptions.md, gen-ai-metrics.md, gen-ai-token-metrics.md, gen-ai-realtime.md, mcp.md, a2a.md, openai.md, anthropic.md, aws-bedrock.md and azure-ai-inference.md — [docs/gen-ai tree](https://github.com/open-telemetry/semantic-conventions-genai/tree/main/docs/gen-ai)
- The CHANGELOG lists **v0.1.0** as "the first standalone release", with changes since v1.41.0, built on semantic-conventions v1.45.0. The page gives no date. v0.1.0 makes these changes — [CHANGELOG](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md):
  - **Agents:** `invoke_workflow` is merged into `gen_ai.invoke_agent.internal`, `gen_ai.workflow.name` is replaced by `gen_ai.agent.name`, and the client agent span is renamed `gen_ai.client.invoke_agent`. It adds inference-call and tool-call count metrics per agent invocation.
  - **Metrics:** the `gen_ai.client.token.usage` histogram is replaced by separate input and output token histograms, and token usage counters are added. New duration metrics cover inference, embeddings, agent invocation, tool execution and retrieval, so these operations are no longer reported on `gen_ai.client.operation.duration`.
  - **Time to first chunk:** `gen_ai.client.operation.time_to_first_chunk` is renamed `gen_ai.client.inference.time_to_first_chunk` (and likewise per chunk). The measurement boundaries, including authentication and retries, are clarified.
  - **Content:** `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` now defaults to `NO_CONTENT`. You opt in with `SPAN_ONLY`, `EVENT_ONLY` or `SPAN_AND_EVENT`, and external storage uploads are configured separately. The operation-details event becomes Recommended (it was Opt-in).
  - **Agent id:** `gen_ai.agent.id` is removed from internal agent spans, and transition guidance for v1.36.0 and earlier is dropped.
- Every GenAI page in the new repo is marked "**Status**: Development" — [gen-ai-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md); [client-inference.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)

**Inference (chat) span** — [client-inference.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)
- Name: `{gen_ai.operation.name} {gen_ai.request.model}` (for example `chat gpt-4o-mini`), or `{gen_ai.operation.name}` if the model is unknown. Span kind: `CLIENT`.
- **Required:** `gen_ai.operation.name` and `gen_ai.provider.name`.
- **Conditionally required:**
  - `error.type`
  - `gen_ai.conversation.id` ("if readily available")
  - `gen_ai.output.type`
  - `gen_ai.prompt.name` and `gen_ai.prompt.version` (when a named prompt template is used)
  - `gen_ai.request.model`
  - `gen_ai.request.choice.count` (when not 1)
  - `gen_ai.request.seed`, `gen_ai.request.top_k`, `gen_ai.request.service_tier`
  - `gen_ai.request.stream` (streaming only)
  - `gen_ai.response.service_tier`
  - `server.address` and `server.port`
- **Recommended:**
  - request settings: `gen_ai.request.temperature`, `gen_ai.request.top_p`, `gen_ai.request.max_tokens`, `gen_ai.request.frequency_penalty`, `gen_ai.request.presence_penalty`, `gen_ai.request.stop_sequences`, `gen_ai.request.reasoning.level`, `gen_ai.request.previous_response.id`
  - response: `gen_ai.response.id`, `gen_ai.response.model`, `gen_ai.response.finish_reasons`, `gen_ai.response.time_to_first_chunk` (streaming only)
  - usage: `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.reasoning.output_tokens`, `gen_ai.usage.cache_read.input_tokens`, `gen_ai.usage.cache_write.input_tokens`, plus per-modality variants
  - `gen_ai.conversation.compacted`
- **Opt-in (sensitive):** `gen_ai.input.messages` (and `_ref`), `gen_ai.output.messages` (and `_ref`), `gen_ai.system_instructions` (and `_ref`), `gen_ai.tool.definitions` (and `_ref`), and `gen_ai.prompt.variables`.
- Token counting rule: `gen_ai.usage.input_tokens` **includes cached tokens** and all modalities, the detailed attributes are subsets of the totals, and output tokens should include reasoning tokens.
- Name change to teach: v1.40.0 called it `gen_ai.usage.cache_creation.input_tokens`; the new repo calls it `gen_ai.usage.cache_write.input_tokens` — [releases](https://github.com/open-telemetry/semantic-conventions/releases); [client-inference.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)
- The document also lists these inference metrics and events (units and buckets were cut off in the fetch) — [client-inference.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md):
  - metrics: `gen_ai.client.inference.duration`, `gen_ai.client.inference.time_to_first_chunk`, `gen_ai.client.inference.time_per_output_chunk`, `gen_ai.client.inference.usage.input_tokens`, `gen_ai.client.inference.usage.output_tokens`, `gen_ai.client.inference.usage.cache_read.input_tokens`, `gen_ai.client.inference.usage.cache_write.input_tokens`, `gen_ai.client.inference.usage.reasoning.output_tokens`, `gen_ai.client.inference.operation.input_tokens`, `gen_ai.client.inference.operation.output_tokens`
  - events: `gen_ai.client.inference.operation.details` and `gen_ai.client.inference.exception`

**Well-known values** — [gen-ai-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md)
- `gen_ai.operation.name` includes `chat`, `embeddings`, `execute_tool`, `fetch_response` and `retrieval`, among others.
- `gen_ai.provider.name` includes `openai`, `anthropic`, `aws.bedrock`, `azure.ai.openai`, `gcp.gen_ai`, `gcp.vertex_ai` and `x_ai`, among others.
- There is also a `fetch_response` span (fetching a stored response by id). It requires `gen_ai.response.id` and has `gen_ai.response.status` with the values `cancelled`, `completed`, `failed`, `in_progress`, `incomplete` and `queued`.

**Tool span** — [execute-tool.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md)
- Name: `{gen_ai.operation.name} {gen_ai.tool.name}` (for example `execute_tool get_weather`). Kind: `INTERNAL`. `gen_ai.operation.name` = `execute_tool`.
- **Required:** `gen_ai.operation.name` and `gen_ai.tool.name`.
- **Conditionally required:**
  - `error.type`: set to the error code from the result, else `_OTHER`
  - `gen_ai.agent.name`
  - `gen_ai.conversation.id`
  - `gen_ai.tool.call.id`: "If and only if the model or provider supplied a tool call identifier"
- **Recommended:** `gen_ai.tool.description` and `gen_ai.tool.type` (`function`, `extension`, `datastore`).
- **Opt-in:** `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result`.
- Metric: `gen_ai.execute_tool.duration`.

**Agent spans** — [gen-ai-agent-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md)
- `create_agent`:
  - Name `create_agent {gen_ai.agent.name}`, kind `CLIENT`.
  - Required: `gen_ai.operation.name` and `gen_ai.provider.name`.
  - Conditional: `gen_ai.agent.name`, `gen_ai.agent.description`, `gen_ai.agent.version`, `gen_ai.agent.id` and `gen_ai.request.model`.
  - Opt-in: `gen_ai.system_instructions`.
- Internal agent span, kind `INTERNAL`, with one of three operation names:
  - `invoke_agent`: "an LLM drives control flow through tool calls"
  - `invoke_workflow`: "the application defines control flow" (examples: LangGraph StateGraph, CrewAI Crew, ADK Workflow, Microsoft Agent Framework Workflow)
  - `invoke_{framework_entrypoint}`: for example `invoke_runner`
- The internal span is named `{gen_ai.operation.name} {gen_ai.agent.name}`.
  - Conditional attributes: `gen_ai.agent.name`, `gen_ai.agent.description`, `gen_ai.conversation.id`, `gen_ai.data_source.id`, among others.
  - Recommended: `gen_ai.request.model` and the usage attributes.
  - Opt-in: the message and tool-definition content attributes.
  - It "SHOULD NOT be reported when the invocation is an internal implementation detail of another operation"; workflows "SHOULD be reported even when nested".
- The exception event is `gen_ai.invoke_agent.exception` (severity WARN).
- The client span for remote agents (`gen_ai.client.invoke_agent`) is defined in client-invoke-agent.md.
- The metrics page names these agent metrics: `gen_ai.invoke_agent.duration`, `gen_ai.invoke_agent.inference_calls` and `gen_ai.invoke_agent.tool_calls` — [gen-ai-metrics.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md)

**Metrics with full definitions** — [gen-ai-metrics.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md)

| Metric | Type, unit | Bucket boundaries | Notes |
|---|---|---|---|
| `gen_ai.client.operation.duration` | histogram, `s` | 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60 | Required attribute: `gen_ai.operation.name`. Now "SHOULD NOT" be reported for inference, embeddings, execute tool, invoke agent or retrieval, which have their own duration metrics. |
| `gen_ai.server.request.duration` | histogram, `s` | same as above | Server side |
| `gen_ai.server.time_to_first_token` | histogram, `s` | 0.001 … 10 | Includes queue time and prefill |
| `gen_ai.server.time_per_output_token` | histogram, `s` | 0.001 … 1 | (request duration − TTFT) / (output tokens − 1) |

**Content capture opt-in**
- In the spec, capturing "model instructions, prompts, completions, tool definitions" and similar content "is gated by an explicit user opt-in". The variable is `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` with the values `NO_CONTENT` (default), `SPAN_ONLY`, `EVENT_ONLY` and `SPAN_AND_EVENT` — [gen-ai-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md); [CHANGELOG](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md)
- The shipped Python OpenAI instrumentation uses a different name, `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT`. With it:
  - `true` is legacy: content goes on `gen_ai.{role}.message` and `gen_ai.choice` events
  - `span_only`, `event_only` and `span_and_event` apply when `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental` is set
  - an upload hook (`OTEL_INSTRUMENTATION_GENAI_COMPLETION_HOOK=upload` plus `OTEL_INSTRUMENTATION_GENAI_UPLOAD_BASE_PATH`, an fsspec path, needs `opentelemetry-util-genai[upload]`) stores content outside the span
  - Source: [PyPI opentelemetry-instrumentation-openai-v2](https://pypi.org/project/opentelemetry-instrumentation-openai-v2/)

### Inferences
- What to teach as stable: span-per-model-call named `chat <model>`; `gen_ai.operation.name`, `gen_ai.provider.name`, `gen_ai.request.model`, `gen_ai.response.model`, `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`; `execute_tool <tool>` child spans; `invoke_agent <agent>` parents; content off by default. These names held from v1.37 through the new repo.
- What to teach as moving: the metric names. Most libraries released before the new repo (for example openai-v2 2.4b0, May 2026) will still emit `gen_ai.client.token.usage` and `gen_ai.client.operation.duration` for chat. The new spec wants `gen_ai.client.inference.*`. Dashboards should be written against what the chosen library actually emits, checked in the collector's debug exporter. (Inference from the dates; not verified per library.)
- Older libraries and old tutorials still use `gen_ai.system`; it is deprecated since v1.37.0.
- Messages-as-events (`gen_ai.user.message`, and so on) is the old model. Since v1.37 content goes on span attributes (`gen_ai.input.messages`), and in the new repo an optional `gen_ai.client.inference.operation.details` event carries it.

### Gaps
- No release date was visible for semantic-conventions-genai v0.1.0, and its Releases page was empty when fetched.
- Units and bucket boundaries of `gen_ai.client.inference.*` and the token histograms were cut off in the fetch, as were the full contents of gen-ai-token-metrics.md and retrieval.md.
- No official statement was found on when GenAI conventions might go stable.

## 2. Instrumentation libraries (versions, conventions, Python usage)

### Takeaway
There are four families:
- **OTel contrib `opentelemetry-instrumentation-openai-v2`**: official, beta, strict `gen_ai.*`, content off by default.
- **OpenLLMetry / `traceloop-sdk`**: Apache-2.0, broad provider and framework coverage, decorators.
- **OpenLIT**: Apache-2.0, `gen_ai.*`, cost metrics, content **on** by default.
- **OpenInference (Arize)**: Apache-2.0, its own `llm.*` / `input.value` / `openinference.span.kind` convention, native to Phoenix.

Langfuse and MLflow ingest all of them over OTLP.

### Cited Findings
- **opentelemetry-instrumentation-openai-v2** — [PyPI](https://pypi.org/project/opentelemetry-instrumentation-openai-v2/)
  - Latest **2.4b0 (1 May 2026)**; earlier 2.3b0 (24 Dec 2025), 2.2b0 (25 Nov 2025), 2.1b0 (18 Jan 2025) and 2.0b0 (8 Nov 2024).
  - Classifier "4 - Beta", Apache-2.0, Python ≥3.10.
  - Usage: `from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor; OpenAIInstrumentor().instrument()`. It traces chat completions and embeddings and emits operation-duration and token-usage metrics.
  - Default alignment is **semconv v1.30.0**; `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental` turns on the later experimental conventions (may break).
- **OpenLLMetry (Traceloop)** — [GitHub traceloop/openllmetry](https://github.com/traceloop/openllmetry); [PyPI traceloop-sdk](https://pypi.org/project/traceloop-sdk/)
  - Apache-2.0. `pip install traceloop-sdk`; `from traceloop.sdk import Traceloop; Traceloop.init(app_name=...)` (`disable_batch=True` for local runs); `@workflow(name=...)` decorator.
  - Latest `traceloop-sdk` **0.63.1 (16 Nov 2026)**; 0.63.0 (5 Nov 2026); 0.62.4 (29 Sep 2026).
  - The README says "Traceloop's semantic conventions are now part of OpenTelemetry".
  - Providers: OpenAI/Azure, Anthropic, Bedrock, Gemini, Vertex, Mistral, Ollama, Groq and others.
  - Vector DBs: Chroma, Qdrant, Pinecone, Milvus, Weaviate, LanceDB, Marqo.
  - Frameworks: LangChain, LangGraph, LlamaIndex, CrewAI, Haystack, LiteLLM, OpenAI Agents, Agno, Strands; MCP.
  - The SDK no longer collects telemetry from v0.49.2.
- **OpenLIT** — [GitHub openlit/openlit](https://github.com/openlit/openlit); [OpenLIT SDK configuration](https://docs.openlit.io/latest/sdk/configuration)
  - Apache-2.0. `pip install openlit`; `import openlit; openlit.init(otlp_endpoint="http://127.0.0.1:4318")`. Traces and metrics use the `gen_ai.*` OTel conventions.
  - `init` parameters:
    - `service_name` (`OTEL_SERVICE_NAME`)
    - `environment`
    - `otlp_endpoint` and `otlp_headers`
    - **`capture_message_content` (env `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT`, default `True`)**
    - `disable_batch`
    - `disable_metrics`
    - `pricing_json` (custom prices)
    - `disabled_instrumentors`
  - Its self-hosted platform is an OTLP receiver (:4317/:4318) plus ClickHouse plus a UI on :3000 via `docker compose up -d`. It adds cost tracking, LLM-as-judge evals, guardrails, a prompt hub and GPU monitoring.
- **OpenInference (Arize)** — [GitHub Arize-ai/openinference](https://github.com/Arize-ai/openinference); [OpenInference semantic conventions](https://openinf.dev/spec/attributes/semantic-conventions.html)
  - Apache-2.0, OTel-based, for Python, JS, Java and Go. Packages: `openinference-semantic-conventions`, `openinference-instrumentation`, `openinference-instrumentation-openai`, `-anthropic`, `-langchain`, `-llama-index`, `-claude-agent-sdk` and others.
  - Attributes:
    - span kind: `openinference.span.kind` (`LLM`, `CHAIN`, `TOOL`, `RETRIEVER`, `EMBEDDING`, …)
    - model: `llm.model_name`, `llm.provider`, `llm.system`
    - tokens: `llm.token_count.prompt`, `llm.token_count.completion`, `llm.token_count.total`, `llm.token_count.prompt_details.cache_read`, `llm.token_count.completion_details.reasoning`
    - cost: `llm.cost.prompt`, `llm.cost.completion`, `llm.cost.total`
    - messages and values: `llm.input_messages`, `llm.output_messages`, `input.value`, `output.value`, `input.mime_type`
    - context: `session.id`, `user.id`, `metadata`, `tag.tags`
    - tools: `tool.name`, `tool.parameters`, `tool.json_schema`
    - retrieval and embeddings: `retrieval.documents`, `embedding.embeddings`
  - The Go package honours `OPENINFERENCE_HIDE_*` variables for masking — [GitHub Arize-ai/openinference](https://github.com/Arize-ai/openinference)
- **Langfuse** accepts all of these. On OTLP ingest it maps, in order of preference:
  - `langfuse.*` attributes first, then `gen_ai.*`
  - model from `gen_ai.request.model`, `gen_ai.response.model` or `llm.model_name`
  - usage from `gen_ai.usage.*` or `llm.token_count.*`
  - input and output from `gen_ai.prompt` / `gen_ai.completion`, OpenInference `input.value` / `output.value`, or MLflow `mlflow.spanInputs`
  - session from `langfuse.session.id`, `session.id` or `gen_ai.conversation.id`
  - user from `langfuse.user.id` or `user.id`
  - Its docs name OpenLLMetry, OpenLIT, Arize/OpenInference and MLflow as supported sources — [Langfuse OpenTelemetry](https://langfuse.com/integrations/native/opentelemetry)
- **MLflow Tracing** — [MLflow tracing docs](https://mlflow.org/docs/latest/genai/tracing/)
  - `mlflow.openai.autolog()` and `@mlflow.trace`. It is described as "fully OpenTelemetry-compatible, with native support for GenAI Semantic Conventions for export and ingestion".
  - A light `mlflow-tracing` SDK is meant for production.

### Inferences
- For a course on OTel, the contrib `openai-v2` instrumentor with `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=span_only` is the cleanest way to show real `gen_ai.*` spans. Use OpenLLMetry or OpenLIT when agent or framework coverage matters.
- OpenLIT capturing content by default is a good teaching point for PII: the default differs from the spec's `NO_CONTENT`.
- OpenInference is the natural choice if the backend is Phoenix. Note that its names (`llm.token_count.prompt`) differ from OTel (`gen_ai.usage.input_tokens`), so dashboards are not portable between them.

### Gaps
- No exact list of `gen_ai.*` names emitted by OpenLLMetry 0.63.x or OpenLIT was found; the pages only claim alignment with OTel.
- The latest OpenLIT SDK and `openinference-instrumentation-openai` versions were not retrieved (the PyPI fetch for openlit failed).
- The exact Python environment variable names for OpenInference masking (for example `OPENINFERENCE_HIDE_INPUTS`) were not confirmed from a primary page.

## 3. What to trace in an LLM app, and how evals connect to traces

### Takeaway
Trace each model call (with tokens, cost and time to first chunk), each tool call, retrieval and agent step under one root trace per request. Tag traces with session and user ids so conversations group, and attach scores (human, user feedback, LLM judges) to traces. Then turn production traces into datasets and run experiments on them. Langfuse, Phoenix, Opik, MLflow and LangSmith all implement this loop.

### Cited Findings
- **Span types:** inference, embeddings, retrieval, `execute_tool`, `create_agent`, `invoke_agent` / `invoke_workflow`; see section 1 — [gen-ai-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md); [gen-ai-agent-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md)
- **Sessions and conversations:**
  - The spec uses `gen_ai.conversation.id`.
  - Langfuse maps it, plus `session.id` / `langfuse.session.id` and `user.id`, and warns these "must be set on every span, not just the root". It recommends OTel Baggage with a `BaggageSpanProcessor`, or the Langfuse SDK's `propagate_attributes()`.
  - Real-time OTLP ingestion needs the header `x-langfuse-ingestion-version: 4`; without it, data can take up to 10 minutes to appear.
  - The endpoint is `/api/public/otel` (traces at `/api/public/otel/v1/traces`), HTTP/JSON or HTTP/protobuf only, no gRPC, with Basic auth from `pk-lf-…:sk-lf-…`.
  - Source: [Langfuse OpenTelemetry](https://langfuse.com/integrations/native/opentelemetry)
- **Tokens and cost:**
  - The spec counts cached tokens inside `gen_ai.usage.input_tokens` and reasoning tokens inside output tokens — [client-inference.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)
  - Langfuse reads cost from `gen_ai.usage.cost` or `langfuse.observation.cost_details` — [Langfuse OpenTelemetry](https://langfuse.com/integrations/native/opentelemetry)
  - OpenInference uses `llm.cost.*` — [OpenInference conventions](https://openinf.dev/spec/attributes/semantic-conventions.html)
  - OpenLIT computes cost with `pricing_json` for custom prices — [OpenLIT config](https://docs.openlit.io/latest/sdk/configuration)
- **Latency:**
  - client time to first chunk: `gen_ai.response.time_to_first_chunk` on the span, and the metric `gen_ai.client.inference.time_to_first_chunk` — [client-inference.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)
  - server side: `gen_ai.server.time_to_first_token` and `gen_ai.server.time_per_output_token` — [gen-ai-metrics.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md)
- **Sampling:**
  - v1.40.0 added a "sampling-relevant" flag on GenAI span attributes (attributes a head sampler can see at span start) — [semconv releases](https://github.com/open-telemetry/semantic-conventions/releases)
  - Tempo 3.1.0 adds TraceQL metric extrapolation from the sampling probability (`with(extrapolate=true)`) and a service-graph gauge for "detecting topology under heavy sampling" — [Tempo releases](https://github.com/grafana/tempo/releases)
- **PII:**
  - Content is opt-in in the spec — [gen-ai-spans.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md)
  - An upload hook can store content outside spans — [openai-v2 PyPI](https://pypi.org/project/opentelemetry-instrumentation-openai-v2/)
  - Tempo 3.1.0 adds "query-based trace redaction" — [Tempo releases](https://github.com/grafana/tempo/releases)
- **Online evals on sampled traces (Langfuse)** — [Langfuse LLM-as-a-judge](https://langfuse.com/docs/evaluation/evaluation-methods/llm-as-a-judge)
  - An evaluator is attached to a rule with filters (observation type, name, metadata, tags, user, session) and a "sampling rate".
  - Observation rules score each matching observation; trace rules score the whole trace once it stops receiving observations.
  - Scores are Numeric, Categorical or Boolean, with reasoning, and are written back to the trace. Judge runs show under the `langfuse-llm-as-a-judge` environment.
  - Batch evaluation on historical traces: Actions → Evaluate, or "Also run on past observations". "Observation evaluators also work in batch evaluation and prompt experiments". Score Analytics compares human and AI judge agreement.
- **Annotation queues (Langfuse)** — [Langfuse annotation queues](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues)
  - A queue needs at least one score config.
  - Traces, observations or sessions are added with Actions → Add to queue.
  - Reviewers score items and move on with "Complete + next".
  - Queues are also used to add corrected outputs and to measure human-vs-judge agreement.
- **Langfuse v4 (changelog 17 August 2026)** — [Langfuse v4 changelog](https://langfuse.com/changelog/2026-08-17-langfuse-v4)
  - Quality thresholds can feed Alerts (Slack, PagerDuty, webhooks, GitHub Actions).
  - Scores are queryable through the v2 Metrics API.
  - Evals can be deterministic Python or TS checks.
- **Phoenix:** tracing, LLM-based response and retrieval evals, versioned datasets, experiments, prompt management, and a playground that replays traced calls — [GitHub Arize-ai/phoenix](https://github.com/Arize-ai/phoenix)
- **Opik:** `@track` tracing; datasets, experiments, LLM-judge and code metrics, and a PyTest integration; "Online evaluation rules" run judges on production traces; feedback scores on traces and spans; dashboards of scores, trace counts and tokens; first-party OTel — [GitHub comet-ml/opik](https://github.com/comet-ml/opik)
- **MLflow:** sessions, human feedback attached to traces, tracing linked to MLflow Evaluation, and "datasets can be built from production traces" — [MLflow tracing](https://mlflow.org/docs/latest/genai/tracing/)
- **OpenLIT:** LLM-as-judge and programmatic evals on traces with CI gating (hallucination, bias, toxicity, faithfulness); guardrail checks are traced — [GitHub openlit](https://github.com/openlit/openlit)
- **Spec-level eval link:** v1.38.0 added an "Evaluation Event" to the GenAI conventions — [semconv releases](https://github.com/open-telemetry/semantic-conventions/releases)

### Inferences
- A course loop:
  1. Instrument the app.
  2. Group traces by session and user.
  3. Build a Grafana dashboard from the collector's spanmetrics or the GenAI metrics (p95 duration, TTFT, tokens and cost per model, error rate).
  4. Sample, for example, 10% of traces into an online judge.
  5. Send low scores to an annotation queue.
  6. Copy the reviewed traces into a dataset.
  7. Run an experiment on that dataset before each prompt change.
- Prometheus and Grafana integration: the GenAI metrics are standard OTel histograms. A Collector with a Prometheus exporter, or Tempo's metrics-generator, produces Prometheus series. Alert on cost per hour, TTFT p95 and the error rate.

### Gaps
- No primary source was fetched on Langfuse's "add trace to dataset" UI wording or its v4 dataset API.
- No sourced, vendor-neutral sampling guidance specific to LLM traces was found (for example tail sampling on errors or high cost).
- No ready-made Grafana dashboard for GenAI metrics was located.

## 4. Self-hostable tools: versions, licences, resource needs, and fit next to a lab machine (1 to 2 GB)

### Takeaway
Only single-process tools fit in 1 to 2 GB:
- **Arize Phoenix** (one container, SQLite, ELv2)
- **Jaeger v2 all-in-one** (memory or Badger storage, Apache-2.0)
- **Grafana Tempo** in monolithic mode with local storage (AGPL)
- the **OpenTelemetry Collector** (tens of MB)
- an MLflow tracking server with SQLite

**Langfuse** (v4, ClickHouse plus Postgres plus Redis plus S3; 16 GiB VM suggested), **SigNoz** (≥4 GB), **Opik** (MySQL, ClickHouse, Redis, MinIO, ZooKeeper), **OpenLIT** (ClickHouse), **Helicone** (ClickHouse plus Postgres plus MinIO; about 8 GB per mirrors) and **LangSmith** (Enterprise licence, Kubernetes) are too heavy or not free.

### Cited Findings

**Langfuse**
- Licence: "MIT licensed, except for the `ee` folders" — [GitHub langfuse](https://github.com/langfuse/langfuse)
- v4 is GA for self-hosting (changelog 17 Aug 2026). It uses an observations-first, append-only data model and needs Python SDK ≥4.7.0 / JS SDK ≥5.4.0. Cloud became v4-only on 16 Nov 2026, and self-hosted v3 gets security patches until January 2027 — [Langfuse v4 changelog](https://langfuse.com/changelog/2026-08-17-langfuse-v4)
- v4 needs ClickHouse ≥25.12 (26.4 recommended). Per-project retention needs an Enterprise licence when self-hosted; the free option is ClickHouse TTL — [Langfuse upgrade v3→v4](https://langfuse.com/self-hosting/upgrade/upgrade-guides/upgrade-v3-to-v4) (summarised in search results; page not fetched in full)
- Components: web, worker, PostgreSQL, ClickHouse, Redis/Valkey, S3/blob, and an optional AI Gateway (beta) — [Langfuse self-hosting](https://langfuse.com/self-hosting)
- Docker Compose deployment — [Langfuse Docker Compose](https://langfuse.com/self-hosting/deployment/docker-compose):
  - VM size: "at least 4 cores, 16 GiB memory, and 100 GiB disk" (for example t3.xlarge)
  - 7 services: langfuse-web :3000, langfuse-worker :3030, langfuse-ai-gateway :3031, Postgres, ClickHouse, Redis and MinIO (:9090), about 980 MB of images compressed
  - "for local use and testing", with no high availability or backups
- Per-service minimums — [Langfuse scaling](https://langfuse.com/self-hosting/configuration/scaling):

| Service | Minimum |
|---|---|
| web | 2 CPU / 4 GiB |
| worker | 2 CPU / 4 GiB |
| Postgres | 2 CPU / 4 GiB |
| Redis/Valkey | 1 CPU / 1.5 GiB |
| ClickHouse | 2 CPU / 8 GiB (16 GiB for larger deployments) |
| MinIO/SeaweedFS | 2 CPU / 4 GiB |

**Arize Phoenix**
- Latest **arize-phoenix 22.1.0 (26 Nov 2026)**; 22.0.0 (20 Nov 2026); 21.0.0 (30 Oct 2026). Licence **Elastic-2.0**, Python ≥3.11. Quick start: `pip install arize-phoenix; phoenix serve` or `uvx arize-phoenix serve` — [PyPI arize-phoenix](https://pypi.org/project/arize-phoenix/)
- ELv2 is "not OSI open source" — [GitHub phoenix](https://github.com/Arize-ai/phoenix)
- Self-hosting is "free to self-host with no feature limitations" and can be air-gapped. Image `arizephoenix/phoenix` (root, nonroot and debug variants); pin a version. Auth: OAuth2, LDAP or local accounts — [Phoenix self-hosting](https://arize.com/docs/phoenix/self-hosting)
- Ports: `PHOENIX_PORT` 6006 serves the UI and OTLP HTTP at `/v1/traces`; `PHOENIX_GRPC_PORT` is 4317 — [Phoenix configuration](https://arize.com/docs/phoenix/self-hosting/configuration)
- Storage — [Phoenix configuration](https://arize.com/docs/phoenix/self-hosting/configuration):
  - `PHOENIX_WORKING_DIR` (default `~/.phoenix/`)
  - `PHOENIX_SQL_DATABASE_URL` takes Postgres or SQLite; when unset, SQLite goes in a temporary folder
  - `PHOENIX_DEFAULT_RETENTION_POLICY_DAYS` (default 0 = keep forever)
  - the default admin password is `admin`
- Architecture — [Phoenix architecture](https://arize.com/docs/phoenix/self-hosting/architecture):
  - web UI, trace collector and SQL database in one container
  - SQLite for single-user use; Postgres ≥14 for production
  - one instance per tenant
- Memory, with no official figure:
  - The production guide says memory grows with ingest volume and retention — [Phoenix production guide](https://www.arize.com/docs/phoenix/production-guide)
  - A third-party Railway template suggests 512 MB minimum and 1 GB recommended, 2 GB+ for heavy volume. It notes that by default Phoenix queues up to 20,000 spans in memory at about 50 KiB each — [Railway Phoenix template](https://railway.com/deploy/arize-phoenix)
  - An Arize forum reply says hosted instances use 2 GB RAM and 1 CPU — [Arize community](https://community.arize.com/x/phoenix-support/msg_chXLFz8YFu9w/recommended-specs-for-self-hosting-ecs-with-postgr)
  - Quick start: `docker run -p 6006:6006 -p 4317:4317 arizephoenix/phoenix:latest` — [Phoenix Docker](https://www.arize.com/docs/phoenix/self-hosting/deployment-options/docker.md) (via search summary)

**Jaeger**
- Latest v2 is **2.23.0**, image `cr.jaegertracing.io/jaegertracing/jaeger:2.23.0` — [Jaeger download](https://www.jaegertracing.io/download/)
- v2 is built on the OpenTelemetry Collector framework (released November 2024) — [CNCF Jaeger v2](https://www.cncf.io/blog/2024/11/12/jaeger-v2-released-opentelemetry-in-the-core/)
- v1 reached end of life on 31 December 2025, and all-in-one uses in-memory storage by default (data lost on restart; for development) — [Jaeger architecture](https://www.jaegertracing.io/docs/architecture/) (via search summary)

**Grafana Tempo**
- Latest **v3.1.1** (21 Oct, security), v3.0.5 and v2.10.10. The v3.1.0 feature release (29 Sep) brings TraceQL metrics arithmetic, vParquet5 as the default block format, query-based trace redaction and sampling extrapolation (years 2026 inferred) — [Tempo releases](https://github.com/grafana/tempo/releases)

**OpenTelemetry Collector**
- Latest **v0.166.0** (24 Nov 2026), core and contrib. Distributions: `otelcol`, `otelcol-contrib`, `otelcol-k8s` — [collector releases](https://github.com/open-telemetry/opentelemetry-collector-releases/releases)

**SigNoz**
- "At least 4GB of memory allocated to Docker" — [SigNoz Docker install](https://signoz.io/docs/install/docker/)
- Stack: ClickHouse 25.5.6, ClickHouse Keeper, Postgres 16, signoz-otel-collector and signoz. UI on 8080, OTLP on 4317/4318.
- The install script was deprecated in v0.130.0.

**Opik (Comet)**
- Apache-2.0, "free to self-host"; `@track` decorator; claims 40M+ traces a day — [GitHub opik](https://github.com/comet-ml/opik)
- Local: `./opik.sh`, UI on :5173, data in `~/opik`. Infrastructure: MySQL, Redis, ClickHouse, ZooKeeper, MinIO. Compose is "not meant for production"; use Helm. No RAM figure is given — [Opik local deployment](https://www.comet.com/docs/opik/self-host/local_deployment)

**MLflow**
- Open source and free; `mlflow.openai.autolog()`, `@mlflow.trace`; OTel GenAI semconv for export and ingestion — [MLflow tracing](https://mlflow.org/docs/latest/genai/tracing/)

**Helicone**
- `helicone/helicone-all-in-one:latest` bundles web (3000), Jawn API (8585), MinIO (9080), Postgres (5432) and ClickHouse (8123). "Jawn no longer proxies LLM traffic"; requests go through a separately deployed AI Gateway. Port 8585 has no auth for proxying — [Helicone Docker](https://docs.helicone.ai/getting-started/self-host/docker)
- Third-party mirrors cite 4 cores / 8 GB RAM as the minimum for development — [Mintlify Helicone mirror](https://www.mintlify.com/Helicone/helicone/self-hosting/docker)

**Lunary**
- The official Docker image comes from a private registry: "the access token will be provided by Lunary when your subscription is activated". Postgres ≥15 — [Lunary self-host](https://lunary.ai/docs/self-host)
- A third-party post says Docker or Kubernetes deployment needs an Enterprise licence — [DEV Community comparison](https://dev.to/dbolotov/open-source-llmops-langsmith-alternatives-langfuse-vs-lunaryai-2cl6)

**LangSmith self-hosted**
- "an add-on to the Enterprise plan" and needs an Enterprise licence key — [LangSmith self-hosted](https://docs.langchain.com/langsmith/self-hosted)
- Services: frontend, backend, queue and ingest queue, platform backend, playground, ACE backend, and Insights and Chat agents.
- Storage: ClickHouse (optional from 0.17), SmithDB (needs Postgres 18), Postgres, Redis/Valkey, and blob storage (required from v0.18).
- Deployment is mainly Kubernetes/Helm or Terraform.

**OpenLIT platform**
- OTLP receiver plus ClickHouse plus UI (:3000) via `docker compose up -d`; no resource figure — [GitHub openlit](https://github.com/openlit/openlit)

### Inferences

**Fit next to a lab machine, with about 1 to 2 GB:**

| Tool | Fits? | Why |
|---|---|---|
| Phoenix (SQLite, retention set, single container) | Yes | Best LLM-specific UI that fits. Has evals, datasets and experiments. Licence ELv2: free to self-host, but not OSI. |
| Jaeger v2 all-in-one (memory or Badger) | Yes | Generic traces only: no token or cost views, no evals. |
| Tempo monolithic plus Grafana | Likely (about 1 to 2 GB together) | Needs Grafana for the UI. Good for TraceQL and Prometheus-style dashboards. |
| OTel Collector (contrib) | Yes, small | The hub: fan out to Phoenix and Jaeger or Tempo, redact attributes, tail-sample. |
| MLflow tracking server (SQLite) | Probably | Apache-2.0, has evals. |
| Langfuse v4 | No | ClickHouse alone needs 8 GiB minimum; the compose guide asks for a 16 GiB VM. |
| SigNoz, Opik, OpenLIT platform, Helicone | No | All ClickHouse-based; 4 to 8 GB+. |
| LangSmith | No | Licensed, Kubernetes. |
| Lunary | No | Subscription token for Docker. |

**For a course:** Phoenix (or MLflow) shows "LLM observability plus evals" in about 1 GB. A Collector plus Jaeger or Tempo shows "plain OTel" and the `gen_ai.*` attributes raw. Langfuse can be shown through its cloud free tier, or described architecturally as the "full stack" (Postgres + ClickHouse + Redis + S3) without running it.

### Gaps
- No official memory figure for Phoenix, Jaeger all-in-one, Tempo monolithic, the OTel Collector, MLflow or OpenLIT was found.
- The Jaeger 2.23.0 release date was not shown, and Jaeger storage backends were not listed on the fetched page.
- Licences: Tempo and Grafana (AGPL-3.0, from prior knowledge, not fetched), Jaeger (Apache-2.0, not fetched), SigNoz, Helicone and Lunary were not confirmed from primary pages here.
- Current version numbers for Langfuse v4.x, SigNoz, Opik, MLflow and LangSmith were not found. Langfuse's compose page mentions "Langfuse newer than v4.75.0" for the gateway, but the current exact version was not shown.
- The Lunary licence is unclear: sources conflict, and one secondary source lists ELv2 in a garbled table.
