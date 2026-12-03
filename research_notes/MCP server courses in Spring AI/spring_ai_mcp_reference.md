# Spring AI 2.1.0 and the MCP Java SDK: building MCP servers and clients (technical inventory)

Scope: what Spring AI 2.1.0 (on Spring Boot 4.2) and the MCP Java SDK 2.2.0 offer for MCP servers and clients, mapped to the reference documentation's own section names. Research date: 3 December 2026. Sources are the live 2.1.0 reference pages (each page's "Edit this Page" link points at tag `v2.1.0`), the Spring AI source at tag `v2.1.0` on GitHub, the MCP Java SDK repository, its documentation site, and Maven Central metadata.

Version anchors confirmed from source:
- Spring AI `2.1.0` root `pom.xml` sets `<spring-boot.version>4.2.0</spring-boot.version>` and `<mcp.sdk.version>2.2.0</mcp.sdk.version>` and imports `io.modelcontextprotocol.sdk:mcp-bom` at that version. ([spring-ai v2.1.0 pom.xml](https://github.com/spring-projects/spring-ai/blob/v2.1.0/pom.xml))
- Maven Central release dates (Last-Modified of the POMs): `spring-ai-bom` 2.0.0 on 12 June 2026, 2.1.0 on 19 November 2026; `io.modelcontextprotocol.sdk:mcp` 2.0.0 on 11 June 2026, 2.1.0 on 15 October 2026, 2.2.0 on 13 November 2026. ([Maven Central spring-ai-bom](https://repo1.maven.org/maven2/org/springframework/ai/spring-ai-bom/), [Maven Central mcp](https://repo1.maven.org/maven2/io/modelcontextprotocol/sdk/mcp/))

## 1. Reference documentation: MCP section titles and structure

### Takeaway
The 2.1.0 reference has one MCP block with eight server-side pages, one client page, a security page marked "(WIP)" and four annotation pages; a "MCP 2026-07-28 (Modern) Servers" page is new and covers the stateless 2026-07-28 spec revision. A course can map its parts one to one onto these titles.

### Cited Findings
- The docs version selector shows 2.1.0 as Stable, with 2.0.2, 1.1.8 and 1.0.9 also Stable, 2.0.0-RC2 as Preview, and 2.1.1-SNAPSHOT and 2.0.4-SNAPSHOT as snapshots. ([MCP overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html))
- Navigation tree under the MCP block, exact titles and pages ([MCP overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html)):
  - "Model Context Protocol (MCP)": `mcp-overview.html`
  - "MCP Client Boot Starters": `mcp-client-boot-starter-docs.html`
  - "MCP Server Boot Starters": `mcp-server-boot-starter-docs.html`
    - "STDIO and SSE MCP Servers": `mcp-stdio-sse-server-boot-starter-docs.html`
    - "Streamable-HTTP MCP Servers": `mcp-streamable-http-server-boot-starter-docs.html`
    - "Stateless Streamable-HTTP MCP Servers": `mcp-stateless-server-boot-starter-docs.html`
    - "MCP 2026-07-28 (Modern) Servers": `mcp-modern-server-boot-starter-docs.html`
  - "MCP Security (WIP)": `mcp-security.html`
  - "MCP Annotations": `mcp-annotations-overview.html`
    - "Client Annotations": `mcp-annotations-client.html`
    - "Server Annotations": `mcp-annotations-server.html`
    - "Special Parameters": `mcp-annotations-special-params.html`
    - "MCP Annotations Examples": `mcp-annotations-examples.html`
- "MCP Utilities Documentation" (`mcp-helpers.html`) is linked only from "Additional Resources" on the overview page, not in the navigation tree. ([MCP overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html))
- The overview describes the SDK in three layers: Client/Server (`McpClient`, `McpServer`), Session (`McpSession`, `McpClientSession`, `McpServerSession`) and Transport (`McpTransport`, JSON-RPC serialization). ([MCP overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html))
- The overview's starter table lists server protocols `SSE` (or empty), `STREAMABLE`, `STATELESS`, `MODERN` for WebMVC and WebFlux, and STDIO via `spring.ai.mcp.server.stdio=true` ("Modern STDIO also sets `protocol=MODERN`"). ([MCP overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html))
- The overview page also has a "2.0 upgrade" passage saying Spring AI 2.0 requires "MCP Java SDK 1.0.0 (RC1 or later)". ([MCP overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html)); contradicted by the source: Spring AI v2.0.0 pins `<mcp.sdk.version>2.0.0</mcp.sdk.version>` ([spring-ai v2.0.0 pom.xml](https://github.com/spring-projects/spring-ai/blob/v2.0.0/pom.xml)) and v2.1.0 pins 2.2.0 ([spring-ai v2.1.0 pom.xml](https://github.com/spring-projects/spring-ai/blob/v2.1.0/pom.xml)).

### Inferences
- The overview page has stale passages (SDK "1.0.0" requirement; "SSE (or empty)" implying SSE is the default protocol). A course should take versions and defaults from the sub-pages and the source, not from the overview.
- Natural course part names: "MCP Server Boot Starters" (STDIO, Streamable-HTTP, Stateless, Modern), "MCP Annotations", "MCP Client Boot Starters", "MCP Security".

### Gaps
- I did not open `mcp-stdio-sse-server-boot-starter-docs.html`, `mcp-stateless-server-boot-starter-docs.html`, `mcp-annotations-client.html`, `mcp-annotations-examples.html` or `mcp-helpers.html` page by page; their contents are inferred from the parent pages and source only where stated.

## 2. MCP Server Boot Starters: artifacts, protocols, properties, registration

### Takeaway
Three starters (`spring-ai-starter-mcp-server`, `-webmvc`, `-webflux`); five protocols (`STDIO` via a flag, then `SSE` deprecated, `STREAMABLE` the default, `STATELESS`, `MODERN`); tools come from `@McpTool` beans, from Spring AI `ToolCallback`/`ToolCallbackProvider` beans (including `@Tool` via `MethodToolCallbackProvider`), or from low-level `List<McpServerFeatures.Sync*Specification>` beans.

### Cited Findings
Starters
- `spring-ai-starter-mcp-server` (STDIO), `spring-ai-starter-mcp-server-webmvc` (SSE, STREAMABLE, STATELESS on Spring MVC), `spring-ai-starter-mcp-server-webflux` (the same on WebFlux). ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))
- The 2.1.0 `spring-ai-starter-mcp-server-webmvc` POM pulls in `spring-boot-starter-web`, `spring-ai-autoconfigure-mcp-server-webmvc`, `spring-ai-mcp`, `spring-ai-mcp-annotations` and `mcp-spring-webmvc`. ([starter pom v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/starters/spring-ai-starter-mcp-server-webmvc/pom.xml))

Protocols (enum `McpServerProperties.ServerProtocol` in 2.1.0 source: `SSE`, `STREAMABLE`, `STATELESS`, `MODERN`)
- Source Javadoc: `SSE` = "Legacy HTTP+SSE transport (2024-11-05 revision)"; `STREAMABLE` = "Streamable-HTTP transport with sessions (2025-03-26 revision and later)"; `STATELESS` = "Session-less Streamable-HTTP transport"; `MODERN` = "The 2026-07-28 specification revision: stateless, server/discover based, multi round-trip requests, no sessions". Field default: `private ServerProtocol protocol = ServerProtocol.STREAMABLE;`. ([McpServerProperties.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/auto-configurations/mcp/spring-ai-autoconfigure-mcp-server-common/src/main/java/org/springframework/ai/mcp/server/common/autoconfigure/properties/McpServerProperties.java))
- SSE is "Deprecated since 2.0.0; use STREAMABLE instead". STDIO is selected with `spring.ai.mcp.server.stdio=true`. ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))
- `spring.ai.mcp.server.type`: `SYNC` (default, `McpSyncServer`, registers only synchronous annotated methods) or `ASYNC` (`McpAsyncServer`, only reactive ones). ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))

Common properties, prefix `spring.ai.mcp.server` ([Streamable-HTTP MCP Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html); defaults cross-checked in [McpServerProperties.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/auto-configurations/mcp/spring-ai-autoconfigure-mcp-server-common/src/main/java/org/springframework/ai/mcp/server/common/autoconfigure/properties/McpServerProperties.java)):

| Property | Default |
|---|---|
| `enabled` | `true` |
| `stdio` | `false` |
| `protocol` | `STREAMABLE` (source) |
| `tool-callback-converter` | `true` (convert Spring AI ToolCallbacks into MCP tools) |
| `name` | `mcp-server` |
| `version` | `1.0.0` |
| `instructions` | `null` |
| `type` | `SYNC` |
| `capabilities.resource` / `capabilities.tool` / `capabilities.prompt` / `capabilities.completion` | `true` each |
| `resource-change-notification` / `prompt-change-notification` / `tool-change-notification` | `true` each |
| `expose-mcp-client-tools` | `false` (re-expose downstream MCP client tools) |
| `tool-response-mime-type` | map, per tool name, none by default |
| `request-timeout` | `20s` |
| `annotation-scanner.enabled` | `true` |

- Streamable-HTTP properties, prefix `spring.ai.mcp.server.streamable-http`: `mcp-endpoint` (default `/mcp`), `keep-alive-interval` (default `null`, disabled), `disallow-delete` (default `false`). Keep-alive applies only to the GET "listening for messages from the server (SSE)" stream. ([Streamable-HTTP MCP Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html); [McpServerStreamableHttpProperties.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/auto-configurations/mcp/spring-ai-autoconfigure-mcp-server-common/src/main/java/org/springframework/ai/mcp/server/common/autoconfigure/properties/McpServerStreamableHttpProperties.java))
- SSE properties (source, prefix `spring.ai.mcp.server`): `base-url` (default `""`), `sse-endpoint` (default `/sse`), `sse-message-endpoint` (default `/mcp/message`). ([McpServerSseProperties.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/auto-configurations/mcp/spring-ai-autoconfigure-mcp-server-common/src/main/java/org/springframework/ai/mcp/server/common/autoconfigure/properties/McpServerSseProperties.java))
- Documented example YAML: `protocol: STREAMABLE`, `name`, `version`, `type: SYNC`, `instructions`, the three `*-change-notification` flags, `streamable-http.mcp-endpoint: /api/mcp`, `streamable-http.keep-alive-interval: 30s`. ([Streamable-HTTP MCP Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html))
- The same page has a stale YAML comment naming `spring-ai-starter-mcp-server-streamable-webmvc`, which is not a real starter; the dependency section names `spring-ai-starter-mcp-server-webmvc`. ([Streamable-HTTP MCP Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html))

Capabilities listed: Tools, Resources, Prompts, Utility/Completions, Utility/Logging, Utility/Progress, Utility/Ping, root list changes. ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))

Registration
- Annotation route: Boot auto-configuration scans beans for `@McpTool`, `@McpResource`, `@McpPrompt`, `@McpComplete` and registers them. ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))
- Spring AI tool callbacks ("recommended" on the Streamable page): individual `ToolCallback` beans, lists of them, or `ToolCallbackProvider` beans; de-duplicated by name, first wins; switched off by `tool-callback-converter=false`. `@Tool` methods are exposed with `MethodToolCallbackProvider.builder().toolObjects(weatherService).build()` returned as a `ToolCallbackProvider` bean. ([Streamable-HTTP MCP Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html))
- Low-level beans: `List<McpServerFeatures.SyncToolSpecification>`, `List<McpServerFeatures.SyncResourceSpecification>`, `List<McpServerFeatures.SyncPromptSpecification>`, `List<McpServerFeatures.SyncCompletionSpecification>`, and a `BiConsumer<McpSyncServerExchange, List<McpSchema.Root>>` roots-change handler. Schema objects use builders such as `McpSchema.Prompt.builder("greeting")`, `ReadResourceResult.builder(...)`, `TextResourceContents.builder(uri, json).mimeType("application/json")`. ([Streamable-HTTP MCP Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html))
- Inside a `@Tool` method, `ToolContext` carries the `McpSyncServerExchange` under key `exchange`; read it with `McpToolUtils.getMcpExchange(toolContext)`. ([Streamable-HTTP MCP Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html))
- Logging, progress and ping from handlers: `exchange.loggingNotification(LoggingMessageNotification.builder(LoggingLevel.INFO, "...").logger("test-logger").build())`, `exchange.progressNotification(ProgressNotification.builder(token, 0.25).total(1.0).message("...").build())`, `exchange.ping()`. ([Streamable-HTTP MCP Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html))

Customizers and transport context
- `McpServerCustomizer<B>` beans; type argument must match exactly or the customizer is silently skipped. Types: `McpServer.SyncSpecification<?>`, `McpServer.AsyncSpecification<?>`, `McpServer.StatelessSyncSpecification`, `McpServer.StatelessAsyncSpecification`, `WebMvcStreamableServerTransportProvider.Builder`, `WebFluxStreamableServerTransportProvider.Builder`, `WebMvcStatelessServerTransport.Builder`, `WebFluxStatelessServerTransport.Builder`, `WebMvcSseServerTransportProvider.Builder`, `WebFluxSseServerTransportProvider.Builder`, and for Modern `io.modelcontextprotocol.modern.server.McpServer.Builder`, `WebMvcModernServerTransport.Builder`, `WebFluxMcpTransport.Builder`. ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))
- `McpTransportContext` is `McpTransportContext.EMPTY` by default; a `contextExtractor` on the transport builder can copy headers (for example `Authorization`) in; tools read it via `McpSyncRequestContext.transportContext()`. ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))

Modern (2026-07-28) servers
- Enabled with `spring.ai.mcp.server.protocol=MODERN` on WebMVC, WebFlux or STDIO; "requires the MCP Java SDK 2.2.0 line or later". Stateless, no initialize handshake, no session; `_meta` carries protocol version and client capabilities; clients learn features through `server/discover`; POST only; multi round-trip requests (`InputRequiredResult`, retry with `inputResponses` and sealed `requestState`) replace server-initiated elicitation/sampling; list-changed notifications over `subscriptions/listen`; ping removed; logging deprecated and per request. ([MCP 2026-07-28 (Modern) Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html))
- Modern properties `spring.ai.mcp.server.modern.*`: `mcp-endpoint` (`/mcp`), `supported-versions` (`2026-07-28`), `discover-ttl` (`0`), `discover-cache-scope` (`PRIVATE`), `list-ttl` (`0`), `list-cache-scope` (`PRIVATE`), `page-size` (unset), `keep-alive-interval` (`30s`), `max-request-size` (`16MB`), `request-state-secret` (unset; random per instance), `request-state-ttl` (`10m`), `subscriptions` (`true`), `resource-subscribe` (`false`). ([MCP 2026-07-28 (Modern) Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html))
- Modern servers skip methods that declare `McpSyncServerExchange` or `McpSyncRequestContext` (no session) and use `McpModernRequestContext`, `McpRequestContext`, `McpSyncNotifier` instead; tool returns may be `CallToolOutcome` (`CallToolResult` or `InputRequiredResult`). The HTTP transports reject any request carrying an `Origin` header with 403 by default (`ServerHttpHeaderValidator` bean to allow origins). Clients must send `Mcp-Method` and `MCP-Protocol-Version` headers, plus `Mcp-Name` for `tools/call`, `prompts/get`, `resources/read`; mismatches give `-32020`. ([MCP 2026-07-28 (Modern) Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html))
- Runtime add/remove on Modern: inject in-memory repositories (`InMemorySyncToolRepository` etc.); `InMemorySyncResourceRepository.resourceUpdated(uri)` notifies subscribers. ([MCP 2026-07-28 (Modern) Servers](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html))

Security warning on the server page
- HTTP transports (SSE, STREAMABLE, STATELESS) expose an unauthenticated JSON-RPC endpoint by default and do not validate `Origin`, leaving localhost servers open to DNS rebinding; mitigations named are Spring Security, MCP Security, a reverse proxy, or a transport bean with `DefaultServerTransportSecurityValidator` via `securityValidator(...)`. ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))

Example apps named on the page: `starter-webflux-server` (SSE WebFlux), `starter-stdio-server`, `manual-webflux-server`; Streamable and Stateless examples are listed as "TODO". ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))

### Inferences
- For a Boot 4.2 course the simplest correct path is: `spring-ai-starter-mcp-server-webmvc`, no `protocol` line needed (STREAMABLE is the default in source) but set it explicitly for teaching clarity, endpoint `POST /mcp`.
- STDIO chapters need `spring.main.web-application-type=none` and a quiet banner/logging so stdout stays clean; this is standard practice but I did not confirm the exact wording on the 2.1.0 STDIO page (see Gaps).
- `MODERN` is very new (SDK 2.2.0 on 13 Nov 2026, Spring AI 2.1.0 on 19 Nov 2026) and most hosts (Claude Desktop, Inspector) may still speak 2025-11-25; a course should teach STREAMABLE first and treat MODERN as a final "what is next" chapter.

### Gaps
- The STDIO-specific properties and advice (`spring.main.banner-mode=off`, logging to file) on `mcp-stdio-sse-server-boot-starter-docs.html` were not fetched.
- The Stateless page's exact property list was not fetched; it presumably reuses `streamable-http.mcp-endpoint`.

## 3. MCP Annotations: what each does and where it lives

### Takeaway
Since Spring AI 2.0 the annotations live in Spring AI itself: artifact `org.springframework.ai:spring-ai-mcp-annotations`, package `org.springframework.ai.mcp.annotation` (in 1.1.x they came from the community `org.springaicommunity:mcp-annotations` 0.7.0, wrapped by Spring AI). `@McpTool(generateOutputSchema = true)` gives structured output; `McpSyncRequestContext` is the unified context for logging, progress, elicitation, sampling, roots and ping.

### Cited Findings
Location
- 2.1.0 module `mcp/mcp-annotations`, artifactId `spring-ai-mcp-annotations`, name "Spring AI MCP Java SDK - Annotations", depends on `io.modelcontextprotocol.sdk:mcp`, `spring-ai-model`, `spring-ai-mcp`. Annotation classes are in `org.springframework.ai.mcp.annotation`: `McpArg`, `McpClientCapability`, `McpComplete`, `McpElicitation`, `McpIcon`, `McpLogging`, `McpMeta`, `McpProgress`, `McpProgressToken`, `McpPrompt`, `McpPromptListChanged`, `McpResource`, `McpResourceListChanged`, `McpSampling`, `McpTool`, `McpToolListChanged`, `McpToolParam`; context types in `org.springframework.ai.mcp.annotation.context` (`McpSyncRequestContext`, `McpAsyncRequestContext`, `McpModernRequestContext`, `StructuredElicitResult`, `MetaProvider`). ([spring-ai v2.1.0 mcp-annotations pom](https://github.com/spring-projects/spring-ai/blob/v2.1.0/mcp/mcp-annotations/pom.xml); [source tree v2.1.0](https://github.com/spring-projects/spring-ai/tree/v2.1.0/mcp/mcp-annotations/src/main/java/org/springframework/ai/mcp/annotation))
- In 1.1.0, Spring AI's `mcp/mcp-annotations-spring` module (also artifactId `spring-ai-mcp-annotations`) depended on `org.springaicommunity:mcp-annotations` with `<mcp-annotations.version>0.7.0</mcp-annotations.version>`. ([spring-ai v1.1.0 pom.xml](https://github.com/spring-projects/spring-ai/blob/v1.1.0/pom.xml); [v1.1.0 mcp-annotations-spring pom](https://github.com/spring-projects/spring-ai/blob/v1.1.0/mcp/mcp-annotations-spring/pom.xml))
- Both server starters and client starters in 2.1.0 include `spring-ai-mcp-annotations`, so no extra dependency is needed. ([server webmvc starter pom](https://github.com/spring-projects/spring-ai/blob/v2.1.0/starters/spring-ai-starter-mcp-server-webmvc/pom.xml); [client starter pom](https://github.com/spring-projects/spring-ai/blob/v2.1.0/starters/spring-ai-starter-mcp-client/pom.xml))

Server annotations ([Server Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html); attribute defaults confirmed in [McpTool.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/mcp/mcp-annotations/src/main/java/org/springframework/ai/mcp/annotation/McpTool.java))
- `@McpTool`: `name` (default method name), `description`, `title` (`""`), `generateOutputSchema` (`false`; when true, a JSON output schema is generated for non-primitive return types), `annotations` (`@McpTool.McpAnnotations`: `title`, `readOnlyHint` false, `destructiveHint` true, `idempotentHint` false, `openWorldHint` true), `metaProvider` (`DefaultMetaProvider.class`), `icons` (`@McpIcon`: `src`, `mimeType`, `sizes`, `theme`), `requiredCapabilities` (`McpClientCapability`: `ELICITATION_FORM`, `ELICITATION_URL`, `SAMPLING`, `ROOTS`; enforced only by Modern servers with `-32021`, legacy servers ignore with a warning).
- Documented example: `@McpTool(name = "calculate-area", ..., generateOutputSchema = true, annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, idempotentHint = true))` returning a record `AreaResult`.
- Exceptions: a `RuntimeException` becomes an error `CallToolResult` the model sees; a declared checked exception or `Error` fails the call; `McpError` always propagates. (Changed in 2.0.1, see section 8.)
- `@McpToolParam`: `description`, `required`, and since 2.1.0 `header` (adds `x-mcp-header`; Streamable HTTP clients send `Mcp-Param-<name>`; only string/integer/boolean schemas).
- `@McpResource`: `uri` (URI or template with `{var}`), `name`, `title`, `description`, `mimeType` (default `"text/plain"`), `metaProvider`, `annotations` (`audience` default `{Role.USER}`, `priority` 0.5, `lastModified`), `ttlMs` and `cacheScope` (Modern only), `icons`, `size` (-1), `requiredCapabilities`.
- `@McpPrompt`: `name`, `title`, `description`, `metaProvider`, `icons`, `requiredCapabilities`. `@McpArg`: `name`, `description`, `required`, and since 2.1.0 `title`.
- `@McpComplete`: exactly one of `prompt` (name of an `@McpPrompt`) or `uri` (a resource template); method may take `String prefix` or `CompleteRequest.CompleteArgument` and return `List<String>` or `CompleteResult`.
- Return types: `CallToolResult` (`CallToolResult.builder().addTextContent(...)`), `ReadResourceResult`, `GetPromptResult`, `CompleteResult`, primitives, objects, collections; `Mono`/`Flux`/`Publisher` for async.
- Variant filtering table: Sync stateful accepts non-reactive + bidirectional context; Async stateful accepts reactive; Sync/Async stateless accept only `McpTransportContext` or no context; filtered methods log a warning.

Special parameters ([Special Parameters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-special-params.html); method list confirmed in [McpSyncRequestContext.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/mcp/mcp-annotations/src/main/java/org/springframework/ai/mcp/annotation/context/McpSyncRequestContext.java))
- `McpSyncRequestContext` getters: `request()` (with `progressToken()`), `exchange()` (null when stateless), `sessionId()`, `clientInfo()`, `clientCapabilities()`, `requestMeta()`, `transportContext()`.
- `McpSyncRequestContext` actions (source): `rootsEnabled()`, `roots()`; `elicitEnabled()`, `elicit(Class<T>)`, `elicit(ParameterizedTypeReference<T>)`, `elicit(Consumer<ElicitationSpec>, Class<T>)`, `elicit(ElicitRequest)` returning `StructuredElicitResult<T>` or `ElicitResult`; `sampleEnabled()`, `sample(String...)`, `sample(Consumer<SamplingSpec>)`, `sample(CreateMessageRequest)` returning `CreateMessageResult`; `progress(int percentage)`, `progress(Consumer<ProgressSpec>)`, `progress(ProgressNotification)`; `ping()`; `log(Consumer<LoggingSpec>)`, `debug(String)`, `info(String)`, `warn(String)`, `error(String)`.
- Documented elicitation: `StructuredElicitResult<UserInfo> r = context.elicit(e -> e.message("Need additional information"), UserInfo.class); if (r.action() == ElicitResult.Action.ACCEPT) { UserInfo u = r.structuredContent(); }`. Async variant uses `context.elicitation(UserInfo.class)` and `context.sampling("...")` returning `Mono`.
- Other injectables: `McpSyncServerExchange`/`McpAsyncServerExchange` (legacy, stateful only), `McpTransportContext` (stateless-safe), `McpMeta` (`meta.get("userRole")`, never null), `@McpProgressToken String progressToken` (null when absent), `CallToolRequest` (`request.arguments()` map, for dynamic schemas). All are excluded from the generated JSON schema.
- Client-side annotations: `@McpLogging`, `@McpSampling`, `@McpElicitation`, `@McpProgress`, `@McpToolListChanged`, `@McpResourceListChanged`, `@McpPromptListChanged`, each with a `clients` attribute naming the connection(s). ([MCP Client Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html))

### Inferences
- Structured output in a course: return a Java record from an `@McpTool` with `generateOutputSchema = true`; the tool's `outputSchema` is then advertised and the result can be read by clients as `structuredContent`. The docs describe the schema generation but do not spell out the `structuredContent` field on the result (see Gaps), so verify in a test before teaching.
- `McpSyncRequestContext` should be the one context type a course teaches; the exchange and `@McpProgressToken` are legacy-style.

### Gaps
- The docs do not explicitly state that `generateOutputSchema` also fills `CallToolResult.structuredContent`; confirm by running a tool and inspecting the JSON.
- `@McpTool` has no `returnDirect` attribute in 2.1.0 source (absent from the attribute list); the Spring AI `@Tool(returnDirect = ...)` is a different annotation.

## 4. MCP Client Boot Starters

### Takeaway
Two starters (`spring-ai-starter-mcp-client` on the JDK HttpClient, `spring-ai-starter-mcp-client-webflux`); named connections under `spring.ai.mcp.client.{stdio,streamable-http,sse}.connections.<name>`; discovered tools reach `ChatClient` through a `SyncMcpToolCallbackProvider` bean; customization through `McpClientCustomizer<McpClient.SyncSpec>` and the client handler annotations.

### Cited Findings
All from [MCP Client Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html) unless noted.
- Starters: `spring-ai-starter-mcp-client` (STDIO, SSE, Streamable-HTTP, Stateless Streamable-HTTP using the JDK HttpClient) and `spring-ai-starter-mcp-client-webflux` (WebFlux Streamable-HTTP, Stateless and SSE; recommended for production).
- Common properties `spring.ai.mcp.client.*`: `enabled` (`true`), `name` (`spring-ai-mcp-client`), `version` (`1.0.0`), `initialized` (`true`), `request-timeout` (`20s`), `type` (`SYNC`/`ASYNC`, no mixing), `root-change-notification` (`true`), `toolcallback.enabled` (`true`), `annotation-scanner.enabled` (`true`).
- STDIO: `spring.ai.mcp.client.stdio.connections.[name].command`, `.args`, `.env`; or `spring.ai.mcp.client.stdio.servers-configuration: classpath:mcp-servers.json` in Claude Desktop format (`{"mcpServers": {"filesystem": {"command": "npx", "args": [...]}}}`); on Windows wrap with `cmd.exe /c`.
- Streamable-HTTP: `spring.ai.mcp.client.streamable-http.connections.[name].url`, `.endpoint` (default `/mcp`).
- SSE: `spring.ai.mcp.client.sse.connections.[name].url`, `.sse-endpoint` (default `/sse`); split full URLs into base URL and endpoint.
- Modern connections (on a streamable-http connection): `.protocol` (`LEGACY` default, or `MODERN`), `.client-scope` (`PER_REQUEST` default, `SHARED`, `CUSTOM`), `.listen` (`false`); `spring.ai.mcp.client.modern.call-timeout`, `spring.ai.mcp.client.modern.unreachable-cool-down` (`30s`).
- Beans: `List<McpSyncClient>` (or `List<McpAsyncClient>`), one per connection, application-scoped singletons; the MCP session is shared by all callers and is "not a per-user boundary".
- ChatClient: inject `SyncMcpToolCallbackProvider` (or `AsyncMcpToolCallbackProvider`), call `getToolCallbacks()`, or pass the provider: `ChatClient.builder(chatModel).defaultToolCallbacks(toolCallbackProvider)`. Disable with `spring.ai.mcp.client.toolcallback.enabled=false`.
- Tool naming: `McpToolNamePrefixGenerator` (default `DefaultMcpToolNamePrefixGenerator`: non-alphanumerics to `_`, `alt_N_` prefixes for duplicates, 64-char cap; `McpToolNamePrefixGenerator.noPrefix()` makes duplicates throw `IllegalStateException`).
- Filtering: one `McpToolFilter` bean, `test(McpConnectionInfo, McpSchema.Tool)`; `McpConnectionInfo` has `clientCapabilities`, `clientInfo`, `initializeResult`.
- Customizers: `McpClientCustomizer<McpClient.SyncSpec>` with `customize(String serverConfigurationName, McpClient.SyncSpec spec)`, used for `requestTimeout`, `roots`, `sampling`, `elicitation`, `progressConsumer`, `toolsChangeConsumer`, `resourcesChangeConsumer`, `promptsChangeConsumer`, `loggingConsumer`; `McpClientCustomizer<HttpClientMcpTransport.Builder>` for connect timeout (SDK default 10 s).
- Auth headers: legacy connections use `McpSyncHttpClientRequestCustomizer` (or `transportContextProvider(...)`, or a WebClient `ExchangeFilterFunction`); modern connections use `McpHttpRequestCustomizer.fromSync((request, headers, context) -> headers.set("Authorization", ...))` and `McpHttpAuthorizationErrorHandler`.
- Handler annotations example: `@McpLogging(clients = "server1") void handle(LoggingMessageNotification n)`, `@McpSampling(clients = "server1") CreateMessageResult handle(CreateMessageRequest r)` returning `CreateMessageResult.builder(Role.ASSISTANT, response, "gpt-4").build()`, `@McpToolListChanged(clients = "server1") void handle(List<McpSchema.Tool> tools)`. `@McpSampling` and `@McpLogging` are not called for modern connections.
- Client properties classes in 2.1.0 source: `McpClientCommonProperties`, `McpClientModernProperties`, `McpSseClientProperties`, `McpStdioClientProperties`, `McpStreamableHttpClientProperties`. ([source tree v2.1.0](https://github.com/spring-projects/spring-ai/tree/v2.1.0/auto-configurations/mcp/spring-ai-autoconfigure-mcp-client-common/src/main/java/org/springframework/ai/mcp/client/common/autoconfigure/properties))

### Inferences
- The docs page names the customizer `McpClientCustomizer`, while the MCP Security page uses `McpCustomizer<McpClient.SyncSpec>`; one of them is stale. Compile against 2.1.0 before writing the lesson.

### Gaps
- No documented example of passing a per-request `ToolContext` value (like the user id) through to the client `@McpElicitation` handler on legacy connections; the Special Parameters page says `ToolContext` is null for legacy connections.

## 5. MCP Security

### Takeaway
There is no official Spring AI security module in 2.1.0; the reference page "MCP Security (WIP)" documents the community project `spring-ai-community/mcp-security` (`org.springaicommunity:mcp-server-security`, `mcp-client-security`, `mcp-authorization-server`, plus `-spring-boot` auto-configuration modules). Latest on Maven Central is 0.1.15 (2 December 2026), built on MCP SDK 2.2.0 and Spring Security 7.2; the README's compatibility note conflicts with that (see below).

### Cited Findings
- Page status: "Work in progress", community project, "not officially endorsed by Spring AI or MCP". Modules: `org.springaicommunity:mcp-server-security`, `org.springaicommunity:mcp-client-security`, `org.springaicommunity:mcp-authorization-server`. Server needs `spring-boot-starter-security` (+ optional `spring-boot-starter-oauth2-resource-server`). No versions given on the page. ([MCP Security (WIP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html))
- Server OAuth2: `http.authorizeHttpRequests(auth -> auth.anyRequest().authenticated()).with(McpServerOAuth2Configurer.mcpServerOAuth2(), mcp -> { mcp.authorizationServer(issuerUrl); mcp.validateAudienceClaim(true); })`; supported protocols `STREAMABLE`, `STATELESS`; WebMVC only; JWT only (no opaque tokens); SSE not supported. ([MCP Security (WIP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html))
- Securing only tool calls: permit `/mcp`, add `@EnableMethodSecurity`, put `@PreAuthorize("isAuthenticated()")` on the `@McpTool` method; user read via `SecurityContextHolder`. The docs page names the configurer `McpResourceServerConfigurer.mcpServerOAuth2()` in this example, while the README uses `McpServerOAuth2Configurer.mcpServerOAuth2()` for both. ([MCP Security (WIP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html); [mcp-security README](https://github.com/spring-ai-community/mcp-security))
- README adds `mcpAuthorization.sessionBinding(Customizer.withDefaults())` to bind an MCP session to the user. ([mcp-security README](https://github.com/spring-ai-community/mcp-security))
- API keys: `.with(mcpServerApiKey(), apiKey -> apiKey.apiKeyRepository(apiKeyRepository()))`, optional `headerName(...)` or `authenticationConverter(...)`; sample `ApiKeyEntityImpl.builder().name(...).id(...).secret(...).build()` in `new InMemoryApiKeyEntityRepository<>(List.of(apiKey))` (bcrypt, not for high traffic); header example `X-API-key: api01.mycustomapikey`. ([MCP Security (WIP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html))
- Origin validation: with `mcp-server-security-spring-boot` it is on by default and allows only local origins; properties `spring.ai.mcp.server.security.allowed-origins` (default `http://localhost:*`, `http://127.0.0.1:*`, `http://[::1]:*`, `http://[::]:*`) and `spring.ai.mcp.server.security.allowed-hosts`; works on WebMVC and WebFlux; manual `mcp-server-security` wiring does not enable it unless configured. ([mcp-security README](https://github.com/spring-ai-community/mcp-security))
- Client: properties `spring.security.oauth2.client.registration.<id>.*` for `authorization_code`, `client_credentials` or hybrid; HttpClient customizers `OAuth2AuthorizationCodeSyncHttpRequestCustomizer`, `OAuth2ClientCredentialsSyncHttpRequestCustomizer`, `OAuth2HybridSyncHttpRequestCustomizer` plus `AuthenticationMcpTransportContextProvider`; WebClient filters `McpOAuth2AuthorizationCodeExchangeFilterFunction`, `McpOAuth2ClientCredentialsExchangeFilterFunction`, `McpOAuth2HybridExchangeFilterFunction`; `McpSyncClient` only; per-request tokens do not give per-user sessions. ([MCP Security (WIP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html))
- Authorization server: `.with(McpAuthorizationServerConfigurer.mcpAuthorizationServer(), withDefaults())` on Spring Authorization Server; adds Dynamic Client Registration and Resource Indicators; sample redirect URIs include `http://localhost:6274/oauth/callback` (MCP Inspector) and `https://claude.ai/api/mcp/auth_callback`; WebFlux not supported. ([MCP Security (WIP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html))
- Versions: README says "Versions 0.2.x of `mcp-security` require Spring AI 2.1.x. For Spring AI 2.0.x, use version `0.1.14`. For Spring AI 1.1.x, use version `0.0.6`", yet its code samples use `0.1.14`. ([mcp-security README](https://github.com/spring-ai-community/mcp-security)); contradicted by Maven Central, where the newest is `0.1.15` (POM dated 2 December 2026), `0.2.0` returns 404, and `0.1.15` depends on `io.modelcontextprotocol.sdk:mcp-core` 2.2.0, `spring-security-web` 7.2.0 and `spring-core` 7.1.0. ([Maven Central mcp-server-security](https://repo1.maven.org/maven2/org/springaicommunity/mcp-server-security/))

### Inferences
- 0.1.15 is built on the same MCP SDK (2.2.0) as Spring AI 2.1.0, so it is the most likely working version today, but a course must verify with a build before committing; the README note suggests a 0.2.0 for 2.1.x is planned.
- Built-in, non-community protections a course can teach without the community library: Spring Security on `/mcp` (plain `SecurityFilterChain`), the transport's `securityValidator(...)` with `DefaultServerTransportSecurityValidator`, and (Modern only) the default Origin rejection.

### Gaps
- No released `0.2.x`; whether `0.1.15` officially supports Spring AI 2.1.0 is unconfirmed.
- MCP authorization spec version targeted by mcp-security 0.1.15 (2025-06-18 is linked on the docs page; the SDK auth conformance runs `--spec-version 2025-11-25`) was not confirmed.

## 6. Testing an MCP server

### Takeaway
The reference docs have no testing section; Spring AI's own integration tests show the pattern: start the server (Boot context or `ApplicationContextRunner` plus an embedded server on `TestSocketUtils` port), build an `McpSyncClient` over `HttpClientStreamableHttpTransport`, `initialize()`, `listTools()`, `callTool(...)`. The SDK ships `io.modelcontextprotocol.sdk:mcp-test` (shared test facilities, no longer Spring-dependent from 2.2.0).

### Cited Findings
- SDK client API for tests: `McpSyncClient client = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10)).capabilities(ClientCapabilities.builder().roots(true).sampling().elicitation().build()).sampling(...).elicitation(...).build(); client.initialize(); ListToolsResult tools = client.listTools(); CallToolResult r = client.callTool(CallToolRequest.builder("calculator").arguments(Map.of("operation","add","a",2,"b",3)).build());`. Transports: `StdioClientTransport` with `ServerParameters`, `HttpClientStreamableHttpTransport`, `HttpClientSseClientTransport` (deprecated), all in the core module. ([MCP Java SDK client docs](https://java.sdk.modelcontextprotocol.io/latest/client/))
- Spring AI 2.1.0 server integration tests that run a real client against a real server include `StreamableMcpAnnotationsIT`, `StreamableMcpAnnotationsManualIT`, `StreamableWebClientWebFluxServerIT` (WebFlux) and `ModernMcpClientWebMvcServerIT` (WebMVC); `StreamableMcpAnnotationsIT` uses `ApplicationContextRunner`, `TestSocketUtils`, a Reactor Netty `HttpServer`, `McpSyncClient`, and assertions on tools, prompts, resources, completions, logging, progress, sampling and elicitation via the `@McpLogging`, `@McpProgress`, `@McpSampling`, `@McpElicitation` client annotations. ([StreamableMcpAnnotationsIT.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/auto-configurations/mcp/spring-ai-autoconfigure-mcp-server-webflux/src/test/java/org/springframework/ai/mcp/server/webflux/autoconfigure/StreamableMcpAnnotationsIT.java))
- `mcp-test` 2.2.0 description "Provides some shared test fasilities for the MCP Java SDK"; depends on `mcp-core`, reactor, AssertJ, JUnit Jupiter, Mockito. ([mcp-test 2.2.0 pom](https://repo1.maven.org/maven2/io/modelcontextprotocol/sdk/mcp-test/2.2.0/mcp-test-2.2.0.pom)); "mcp-test no longer depends on Spring" in v2.2.0. ([java-sdk releases](https://github.com/modelcontextprotocol/java-sdk/releases))
- MCP Inspector is listed as a tested integration for mcp-security (callback `http://localhost:6274/oauth/callback`; "you may need to disable CSRF and CORS"). ([MCP Security (WIP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html))
- The SDK validates against the MCP conformance suite 0.1.15: server 40/40, client 3/4 scenarios, auth (Spring) 12/14, run with `npx @modelcontextprotocol/conformance server --url http://localhost:8080/mcp --suite active`. ([java-sdk README](https://github.com/modelcontextprotocol/java-sdk))

### Inferences
- For a Boot 4.2 WebMVC course the simplest learner-facing test is `@SpringBootTest(webEnvironment = RANDOM_PORT)` with `@LocalServerPort`, then `HttpClientStreamableHttpTransport.builder("http://localhost:" + port).build()` into `McpClient.sync(...)`. This mirrors Spring AI's own IT tests but is not shown as such in the reference docs; verify the builder signature against SDK 2.2.0 when writing.
- The conformance suite (`npx @modelcontextprotocol/conformance server --url ...`) is a good "is my server spec-correct" chapter check.

### Gaps
- No official Spring AI testing guide or test slice (`@McpServerTest` or similar) found.
- I did not confirm the exact `HttpClientStreamableHttpTransport.builder(...)` signature in SDK 2.2.0 (the MCP Security page shows `HttpClientStreamableHttpTransport.builder(url)`).

## 7. MCP Java SDK: version, spec, modules, features

### Takeaway
As of December 2026 the SDK is `io.modelcontextprotocol.sdk` 2.2.0 (Spring AI 2.1.0 pins it). Its "legacy" client and server implement spec 2025-11-25 (and earlier, minus 2024-11-05 on Streamable HTTP since 2.1.0), and a new `io.modelcontextprotocol.modern` package implements 2026-07-28. Modules: `mcp-bom`, `mcp-core`, `mcp` (= `mcp-core` + `mcp-json-jackson3`), `mcp-json-jackson2`, `mcp-json-jackson3`, `mcp-test`; the Spring transports moved into Spring AI.

### Cited Findings
- Release line ([java-sdk releases](https://github.com/modelcontextprotocol/java-sdk/releases); dates per GitHub, Maven Central POM dates in the header can differ by a few days):
  - v2.0.0 (11 Jun): GA tracking the 2025-11-25 spec; URL and form elicitation, tool input validation, icons (SEP-973); SSE transports deprecated in favour of Streamable HTTP.
  - v2.0.1 (19 Aug): conformance upgrades, pagination fixes, bounded HTTP and STDIO reads.
  - v2.1.0 (16 Oct): tool list filtering, Publisher-based HTTP client transport rework, `extensions` on capabilities (SEP-2133); removes the 2024-11-05 protocol from Streamable HTTP.
  - v2.2.0-M1 (16 Oct): first modern stateless server for 2026-07-28 (37 required conformance scenarios), no modern client.
  - v2.2.0 (16 Nov): adds 2026-07-28 in `io.modelcontextprotocol.modern`; legacy client and server unchanged; roots, sampling and logging deprecated; `mcp-test` no longer depends on Spring.
  - Maintenance lines still published: 1.1.5 and 0.18.5 (16 Oct).
- Versions on Maven Central for `io.modelcontextprotocol.sdk:mcp` include 0.18.x, 1.0.0 to 1.0.2, 1.1.0 to 1.1.5, 2.0.0-M1 to 2.0.1, 2.1.0, 2.2.0-M1, 2.2.0-M2, 2.2.0. ([Maven Central mcp](https://repo1.maven.org/maven2/io/modelcontextprotocol/sdk/mcp/maven-metadata.xml))
- `mcp-bom` 2.2.0 manages `mcp-core`, `mcp`, `mcp-json-jackson2`, `mcp-json-jackson3`, `mcp-test`; `mcp` 2.2.0 depends on `mcp-json-jackson3` and `mcp-core`. ([mcp-bom 2.2.0](https://repo1.maven.org/maven2/io/modelcontextprotocol/sdk/mcp-bom/2.2.0/mcp-bom-2.2.0.pom); [mcp 2.2.0](https://repo1.maven.org/maven2/io/modelcontextprotocol/sdk/mcp/2.2.0/mcp-2.2.0.pom))
- Java 17+. ([java-sdk README](https://github.com/modelcontextprotocol/java-sdk))
- The legacy client implements 2025-11-25 and earlier; a separate client exists for 2026-07-28. Elicitation: `.elicitation()` or `.elicitation(true, false)` for form-only, `.urlElicitation(...)` for URL mode, `ElicitResult` ACCEPT/DECLINE/CANCEL, `applyElicitationDefaults(true)`; "Roots are deprecated as of MCP protocol version 2026-07-28"; sampling also deprecated. ([MCP Java SDK client docs](https://java.sdk.modelcontextprotocol.io/latest/client/))
- Spring AI 2.1.0 uses Jackson 3 in its MCP tests (`io.modelcontextprotocol.json.jackson3.JacksonMcpJsonMapper`, `tools.jackson.databind.json.JsonMapper`). ([McpServerStreamableHttpWebMvcAutoConfigurationIT.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/auto-configurations/mcp/spring-ai-autoconfigure-mcp-server-webmvc/src/test/java/org/springframework/ai/mcp/server/webmvc/autoconfigure/McpServerStreamableHttpWebMvcAutoConfigurationIT.java))

### Inferences
- "Tasks" (long-running task primitives) are not mentioned in any SDK 2.x release note or the Spring AI 2.1.0 pages I read; treat them as unsupported for a course.
- Structured output (`outputSchema`/`structuredContent`) is part of the 2025-06-18+ spec and the 2.x SDK; Spring AI exposes it through `generateOutputSchema`.

### Gaps
- No explicit SDK statement found on `structuredContent` handling; not verified in code.
- Whether the modern client is fully conformant (the README says client conformance 3/4 scenarios) applies to which client (legacy or modern) is not stated.

## 8. What changed for MCP between Spring AI 1.0, 1.1, 2.0 and 2.1

### Takeaway
1.0 (Boot 3.4.5, SDK 0.10.0) had STDIO and SSE only; 1.1 (Boot 3.5.7, SDK 0.16.0) added Streamable-HTTP/Stateless and the community annotations (`org.springaicommunity:mcp-annotations` 0.7.0); 2.0 (Boot 4.1.0, SDK 2.0.0) moved annotations and the Spring transports into Spring AI (`org.springframework.ai` packages and group id), deprecated SSE, and adopted Jackson 3; 2.1 (Boot 4.2.0, SDK 2.2.0) made STREAMABLE the default, added `MODERN` (2026-07-28), `@McpToolParam(header)`, `@McpArg(title)`, and Modern client connections.

### Cited Findings
- 1.0.0: `<spring-boot.version>3.4.5`, `<mcp.sdk.version>0.10.0`; MCP client properties classes `McpClientCommonProperties`, `McpSseClientProperties`, `McpStdioClientProperties` and a single `McpServerProperties` (no Streamable-HTTP properties class). ([spring-ai v1.0.0 pom.xml](https://github.com/spring-projects/spring-ai/blob/v1.0.0/pom.xml); [v1.0.0 source tree](https://github.com/spring-projects/spring-ai/tree/v1.0.0/auto-configurations/mcp))
- 1.1.0: `<spring-boot.version>3.5.7`, `<mcp.sdk.version>0.16.0`, `<mcp-annotations.version>0.7.0` (`org.springaicommunity:mcp-annotations` wrapped by `mcp/mcp-annotations-spring`); starters under `spring-ai-spring-boot-starters/`. ([spring-ai v1.1.0 pom.xml](https://github.com/spring-projects/spring-ai/blob/v1.1.0/pom.xml))
- 2.0.0: `<spring-boot.version>4.1.0`, `<mcp.sdk.version>2.0.0`; modules `mcp/mcp-annotations`, `mcp/transport/mcp-spring-webflux`, `mcp/transport/mcp-spring-webmvc`. ([spring-ai v2.0.0 pom.xml](https://github.com/spring-projects/spring-ai/blob/v2.0.0/pom.xml))
- 2.0 upgrade: `mcp-spring-webflux` and `mcp-spring-webmvc` moved from group `io.modelcontextprotocol.sdk` to `org.springframework.ai`; transport classes moved to `org.springframework.ai.mcp.server.webflux.transport` (`WebFluxSseServerTransportProvider`, `WebFluxStreamableServerTransportProvider`, `WebFluxStatelessServerTransport`), `org.springframework.ai.mcp.server.webmvc.transport` (`WebMvcSseServerTransportProvider`, `WebMvcStreamableServerTransportProvider`, `WebMvcStatelessServerTransport`) and `org.springframework.ai.mcp.client.webflux.transport` (`WebFluxSseClientTransport`, `WebClientStreamableHttpTransport`); starter-only users change only coordinates. ([MCP overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html))
- SSE server protocol "Deprecated since 2.0.0". ([MCP Server Boot Starters](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html))
- 2.0.1: `@McpTool` exception handling now matches `@Tool` (RuntimeException becomes an error result; checked exceptions surface as `UndeclaredThrowableException`; `Error` and `McpError` propagate); the `toolCallExceptionClass` constructor parameter was deprecated "to be removed in 2.1.0". ([Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html))
- 2.1.0 (from 2.1.0-RC2): with `protocol=MODERN`, `List<SyncCompletionRegistration>` and `McpSyncCompletionRepository` are removed; completions attach via `withCompletionHandler` on the prompt or template; `SyncResourceTemplateRegistration` accessor renamed `resourceTemplate()` to `template()`. ([Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html))
- 2.1.0 source: `MODERN` added to `ServerProtocol`; default `protocol = STREAMABLE`. ([McpServerProperties.java v2.1.0](https://github.com/spring-projects/spring-ai/blob/v2.1.0/auto-configurations/mcp/spring-ai-autoconfigure-mcp-server-common/src/main/java/org/springframework/ai/mcp/server/common/autoconfigure/properties/McpServerProperties.java))
- 2.1.0 docs mark `@McpToolParam.header` and `@McpArg.title` as "since 2.1.0". ([Server Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html))

### Inferences
- A tutorial written for 1.x that imports `org.springaicommunity.mcp.annotation.McpTool` or `io.modelcontextprotocol.server.transport.WebMvcSseServerTransportProvider` will not compile on 2.1.0; course code should import `org.springframework.ai.mcp.annotation.*`.
- The default-protocol change (SSE implied in older docs, STREAMABLE in 2.1.0 source) is the most likely trap for learners following older blog posts; set `spring.ai.mcp.server.protocol=STREAMABLE` explicitly in every starter.

### Gaps
- I did not find the release that first made STREAMABLE the default (1.1.x or 2.0.x); only the 2.1.0 value is confirmed.
- Upgrade notes for 1.0 to 1.1 and 1.1 to 2.0 MCP changes are not on the current Upgrade Notes page (it starts at 2.0.0 and does not mention MCP there), and the second half of that long page (after 100,000 characters) was not read.
- No Spring blog post specifically about MCP in 2.1 was read.
