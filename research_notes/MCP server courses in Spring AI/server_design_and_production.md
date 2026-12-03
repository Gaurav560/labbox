# MCP server design and production: what makes a good, production-grade MCP server

Research date: 3 December 2026. Sources fetched or searched on that date. Star counts are as shown on GitHub that day.
Items marked **(unverified)** come from a search snippet, a secondary source, or background knowledge and were not confirmed on a primary page.

## 1. Which real MCP servers are most used and admired, and what design choices do they make?

### Takeaway
The admired servers share one pattern: they do not expose their whole API as tools. They group tools into toolsets with a small default set, offer read-only modes, consolidate many endpoints into fewer task-shaped tools, run as hosted remote servers with OAuth (local stdio kept as a fallback), and, at the extreme, collapse a huge API into two tools (search and execute) through "code mode".

### Cited Findings

**GitHub MCP server (github/github-mcp-server)**
- 34.9k stars, 5.5k forks on 3 December 2026. Remote server hosted by GitHub at `https://api.githubcopilot.com/mcp/`, described as "the easiest method for getting up and running"; local server (Docker image `ghcr.io/github/github-mcp-server` or Go binary) is the fallback for hosts without remote support. [GitHub repo](https://github.com/github/github-mcp-server)
- Auth: remote uses OAuth (VS Code 1.101+) or a PAT as a Bearer header; local uses browser OAuth on first use with the token kept in memory, or `GITHUB_PERSONAL_ACCESS_TOKEN`. [GitHub repo](https://github.com/github/github-mcp-server)
- Toolsets: default set is `context`, `repos`, `issues`, `pull_requests`, `users`; about 23 more toolsets (actions, code_security, dependabot, discussions, gists, notifications, projects, secret_protection and others) are opt-in via `--toolsets` / `GITHUB_TOOLSETS`; `--tools` enables individual tools. Stated reason: "Enabling only the toolsets that you need can help the LLM with tool choice and reduce the context size." [GitHub repo](https://github.com/github/github-mcp-server)
- `--read-only`: "Read-only mode takes priority: write tools are skipped if `--read-only` is set." [GitHub repo](https://github.com/github/github-mcp-server)
- Lockdown mode (`--lockdown-mode`): "a best-effort content filter intended to reduce the risk of prompt injection"; on public repos it checks whether the author of each issue/comment has push access and filters or refuses content from others; "It is **not** an authorization boundary." Over HTTP an `X-MCP-Lockdown` header can turn it on when the operator has not. [GitHub repo](https://github.com/github/github-mcp-server)
- Tool descriptions can be overridden per deployment via `github-mcp-server-config.json` or `GITHUB_MCP_` env vars, and exported with `--export-translations`. [GitHub repo](https://github.com/github/github-mcp-server)
- Consolidation (October 2025): separate PR read tools merged into one `pull_request_read`; review tools into `pull_request_review_write`; issue create/update into `issue_write`; sub-issue operations combined (tools take a `method` argument, for example `issue_read:get`, `issue_read:get_comments`). [GitHub changelog 2025-10-29 (search snippet)](https://github.blog/changelog/2025-10-29-github-mcp-server-now-comes-with-server-instructions-better-tools-and-more); method names seen in [GitHub repo](https://github.com/github/github-mcp-server)
- October 2025 changelog title says the server "now comes with server instructions, better tools and more" (server-level instructions to the model). [GitHub changelog](https://github.blog/changelog/2025-10-29-github-mcp-server-now-comes-with-server-instructions-better-tools-and-more) (contents not fetched, **unverified** beyond the title)
- December 2025: an `X-MCP-Tools` header loads only named tools; GitHub said loading 3 to 10 of the most used tools can cut context use by about 60 to 90% compared with all default toolsets. [GitHub changelog 2025-12-10 (search snippet)](https://github.blog/changelog/2025-12-10-the-github-mcp-server-adds-support-for-tool-specific-configuration-and-more)
- January 2026: the Projects toolset was consolidated, saving about 23,000 tokens (50%); the same changelog mentions OAuth scope filtering. [GitHub changelog 2026-01-28 (search snippet)](https://github.blog/changelog/2026-01-28-github-mcp-server-new-projects-tools-oauth-scope-filtering-and-new-features/)
- Dynamic toolsets (beta): `--dynamic-toolsets` / `GITHUB_DYNAMIC_TOOLSETS=1` lets the host list and enable toolsets in response to a prompt. [GitHub docs, configure toolsets (search snippet)](https://docs.github.com/en/copilot/how-tos/provide-context/use-mcp-in-your-ide/configure-toolsets)
- A third-party post titles the problem "The 42,000-Token Problem With the GitHub MCP Server". [Unblocked blog](https://getunblocked.com/blog/github-mcp-token-cost/) (figure not checked, **unverified**)

**Playwright MCP (microsoft/playwright-mcp)**
- About 40.5k stars. Uses Playwright's accessibility tree, "not pixel-based input"; no vision model needed; `browser_snapshot` preferred over screenshots; "Deterministic tool application ... Avoids ambiguity common with screenshot-based approaches." [Playwright MCP repo](https://github.com/microsoft/playwright-mcp)
- About 70 tools by count, grouped (core, tabs, network, storage, DevTools, vision, PDF, testing); extra groups opt-in via `--caps` (for example vision, pdf, devtools). [Playwright MCP repo](https://github.com/microsoft/playwright-mcp)
- The README now tells coding agents that CLI plus Skills may be more token-efficient ("CLI invocations are more token-efficient"), keeping MCP for loops that need "persistent state, rich introspection, and iterative reasoning over page structure." [Playwright MCP repo](https://github.com/microsoft/playwright-mcp)
- stdio by default (`npx @playwright/mcp@latest`); `--port` serves HTTP at `/mcp`. Persistent or `--isolated` profile. Security: "Playwright MCP is not a security boundary"; `--allowed-origins` / `--blocked-origins` (default allow all), `--allowed-hosts`, file access limited to workspace roots unless `--allow-unrestricted-file-access`. [Playwright MCP repo](https://github.com/microsoft/playwright-mcp)

**Microsoft Azure MCP server**
- Four server modes: `namespace` (default, one tool per Azure service namespace), `consolidated` (curated task-grouped tools, stays under client caps like VS Code's 128), `single` (one `azure` tool that routes internally), `all` (200+ individual tools, can exceed client limits). Azure MCP Server 3.0 went stable around 14 October 2026. [Microsoft Learn, Azure MCP concepts](https://learn.microsoft.com/azure/developer/azure-mcp-server/concepts); [Azure MCP troubleshooting](https://github.com/Azure/azure-mcp/blob/main/TROUBLESHOOTING.md); [Azure SDK blog 3.0 stable](https://devblogs.microsoft.com/azure-sdk/azure-mcp-server-3-0-stable-release/) (mode details via search snippets)

**Cloudflare**
- Remote MCP on Workers with `workers-oauth-provider`: the MCP server is an OAuth client to the upstream service and an OAuth server to MCP clients; it stores the upstream token encrypted (Workers KV) and issues its own token to the client (no token passthrough). [Cloudflare blog, remote MCP](https://blog.cloudflare.com/remote-model-context-protocol-servers-mcp/)
- `workers-oauth-provider` v1 (changelog 1 October 2026): split authorization server and resource server, step-up authorization, supports MCP 2026-07-28; supports OAuth 2.1, RFC 8414, RFC 8707, RFC 9207. [Cloudflare changelog](https://developers.cloudflare.com/changelog/post/2026-10-01-workers-oauth-provider-1x/) (via search snippet)
- Code Mode MCP server for the Cloudflare API: only two tools, `search()` and `execute()`, covering 2,500+ endpoints in about 1,000 tokens, versus about 244,000 tokens as native one-tool-per-endpoint MCP; the model writes code that searches the OpenAPI spec, then code that calls the API; the spec never enters context. [Cloudflare blog, Code Mode MCP](https://blog.cloudflare.com/code-mode-mcp/); earlier idea: [Code Mode: the better way to use MCP](https://blog.cloudflare.com/code-mode/)
- Cloudflare's guidance for self-built Code Mode servers: enforce authorization and per-operation approval in each upstream handler before side effects; do not put credentials in tool results. [Cloudflare docs, codemode](https://developers.cloudflare.com/agents/model-context-protocol/codemode/) (via search snippet)

**Supabase**
- Design choices: read-only mode, project-scoped mode (one project), feature groups (restrict which tools the model sees), query results wrapped with warnings telling the model not to follow embedded commands, guardrails tested on weaker models (more susceptible to injection), experiments with LLM classifiers; advice "Never connect AI agents directly to production data"; authors say these "reduced risk but did not eliminate it." Post dated 16 September 2025. [Supabase blog, Defense in depth for MCP servers](https://supabase.com/blog/defense-in-depth-mcp)

**Hosted remote servers from SaaS vendors** (all via search snippets; endpoints have moved over time, confirm on vendor docs)
- Stripe `https://mcp.stripe.com/` (OAuth 2.1 and API key); Linear `https://mcp.linear.app/mcp` (older `/sse`; a read-only `/mcp/readonly` path reported); Sentry `https://mcp.sentry.dev/mcp` (OAuth, can be scoped to org/project); Notion `https://mcp.notion.com/mcp` (OAuth, `/sse` fallback); Atlassian Rovo `https://mcp.atlassian.com/v2/mcp` (OAuth 2.1, optional API token; v1 `/sse` older). [awesome-remote-mcp-servers](https://github.com/jaw9c/awesome-remote-mcp-servers/); [DataCamp, top remote MCP servers](https://www.datacamp.com/de/blog/top-remote-mcp-servers); [Docker docs, remote MCP](https://docs.docker.com/ai/docker-agent/features/remote-mcp/)
- Docker docs note that Notion and Linear close idle connections periodically, so clients must reconnect. [Docker docs, remote MCP](https://docs.docker.com/ai/docker-agent/features/remote-mcp/) (via search snippet)
- Ten companies' servers built on Cloudflare (Atlassian, Linear, Sentry, Stripe and others) were showcased in Cloudflare's "MCP Demo Day". [Cloudflare blog](https://blog.cloudflare.com/mcp-demo-day/) (title only, **unverified** detail)

**Reference servers (filesystem, Postgres, Git, etc.)**
- The `modelcontextprotocol/servers` repo hosts reference servers; the build tutorial frames servers around tools, resources and prompts. [MCP docs, build a server](https://modelcontextprotocol.io/docs/develop/build-server). I did not fetch the repo; the earlier Postgres and many other reference servers were moved to an archive in 2025 (**unverified**, background knowledge).

### Inferences
- The evolution is clear: GitHub went from many fine-grained tools to toolsets, then consolidation with `method` arguments, then per-tool selection headers and dynamic toolsets; Azure offers a dial from 200+ tools to 1; Cloudflare goes to 2. A course can teach this as a spectrum: one-to-one API wrapping, toolsets, consolidated task tools, dynamic discovery, code mode.
- "Remote first, OAuth, local fallback" is the default shape for a vendor server in 2026; local stdio remains right for tools that touch the user's machine (filesystem, browser).
- Read-only modes and scoping flags (project, org, repo) recur at GitHub, Supabase, Linear, Sentry; they are cheap to build and high value.

### Gaps
- Exact tool counts for GitHub (all toolsets) and stars for Stripe, Sentry, Notion, Linear, Atlassian, Supabase, Google and AWS servers were not collected.
- AWS (awslabs/mcp) and Google (Google's managed MCP servers, MCP Toolbox for Databases) design choices were not researched in this pass.

## 2. Published guidance on tool design

### Takeaway
Anthropic's "Writing effective tools for agents" (11 September 2025) is the core text: design for agents not developers, consolidate into task-shaped tools, namespace, return high-signal and human-readable context, offer concise vs detailed output, paginate and truncate with guidance, write actionable errors, treat descriptions as prompts, and drive all of it with evals on realistic tasks. The MCP spec adds the mechanics (names, annotations, structured output, `isError`).

### Cited Findings

**Anthropic, "Writing effective tools for agents" (11 September 2025, Ken Aizawa and others)** [Anthropic Engineering](https://www.anthropic.com/engineering/writing-tools-for-agents)
- Tools are "a contract between deterministic systems and non-deterministic agents"; "we need to design them for agents."
- Process: prototype (wrap in a local MCP server or Desktop extension, test in Claude Code or Claude Desktop), then evaluate on realistic multi-step tasks (some needing dozens of calls), with verifiers that are not overly strict, run programmatically as a simple agent loop, then read transcripts and let Claude refactor tools; use held-out test sets.
- Metrics to track: accuracy, tool-call runtime, total runtime, number of tool calls, tokens, tool errors. Many redundant calls suggest pagination or token limits need adjusting; many invalid-parameter errors suggest clearer descriptions or examples.
- Example: Claude kept appending "2025" to web search queries; fixing the description fixed it.
- Choosing tools: more tools are not better; "a common error" is wrapping existing API endpoints. Prefer `search_contacts` over `list_contacts`; `schedule_event` over `list_users` + `list_events` + `create_event`; `search_logs` over `read_logs`; `get_customer_context` over three getters. Each tool needs a clear, distinct purpose.
- Namespacing by service and resource (`asana_search`, `jira_search`, `asana_projects_search`); prefix vs suffix naming had "non-trivial effects" that vary by model, so test.
- Return meaningful context: prefer `name`, `image_url`, `file_type` over `uuid`, `256px_image_url`, `mime_type`; resolving UUIDs to semantic names or 0-indexed IDs "significantly improves Claude's precision in retrieval tasks."
- `response_format` enum (`DETAILED` / `CONCISE`): in the Slack example detailed was 206 tokens, concise 72 (about one third).
- Token efficiency: pagination, range selection, filtering, truncation with sensible defaults; Claude Code caps tool responses at 25,000 tokens by default; when truncating, tell the agent how to narrow (many small targeted searches).
- Errors: actionable messages, not opaque codes or tracebacks; show correct input formats.
- Descriptions: write as for a new hire, make implicit context explicit; unambiguous parameter names (`user_id` not `user`); strict input models; use MCP annotations for destructive or open-world tools.
- SWE-bench Verified: precise refinements to tool descriptions helped Claude Sonnet 3.5 reach state of the art.

**MCP specification, tools (2025-11-25)** [MCP spec, tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- Tool names SHOULD be 1 to 128 characters, case-sensitive, only `A-Z a-z 0-9 _ - .`, no spaces or commas, unique within a server.
- No-parameter tools: `{ "type": "object", "additionalProperties": false }` recommended.
- `outputSchema`: if given, servers MUST return conforming `structuredContent`; clients SHOULD validate. Tools returning structured content SHOULD also return the serialized JSON in a text block for backward compatibility.
- Annotations (readOnly, destructive, idempotent, openWorld hints): "clients **MUST** consider tool annotations to be untrusted unless they come from trusted servers."
- Two error kinds: protocol errors (JSON-RPC, unknown tool, malformed request) and tool execution errors (`isError: true`, for API failures, validation, business logic). "Tool Execution Errors contain actionable feedback that language models can use to self-correct"; clients SHOULD pass them to the model. Example: "Invalid departure date: must be in the future. Current date is 08/08/2025."
- Results can contain text, image, audio, `resource_link` (a URI instead of inlining big content) and embedded resources, with `audience` and `priority` annotations.
- Servers MUST validate inputs, implement access control, rate limit tool invocations, sanitize outputs.

**MCP specification 2026-07-28 (current revision)** [MCP changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Servers SHOULD return `tools/list` in a deterministic order (client caching and LLM prompt-cache hit rates).
- `inputSchema`/`outputSchema` may use any JSON Schema 2020-12 keyword; `structuredContent` may be any JSON value (SEP-2106).
- Cross-call state now uses explicit server-minted handles passed as ordinary tool arguments (sessions removed, SEP-2567). This is a tool-design consequence: design tools to return and accept handles.

**Anthropic, "Code execution with MCP" (4 November 2025, Adam Jones, Conor Kelly)** [Anthropic Engineering](https://www.anthropic.com/engineering/code-execution-with-mcp)
- Two costs grow with tool count: tool definitions loaded up front ("hundreds of thousands of tokens" for thousands of tools) and intermediate results passing through the model (a 2-hour transcript adds about 50,000 tokens because it flows through twice).
- Pattern: present servers as a filesystem of code wrappers, load on demand, a `search_tools` tool with a detail-level parameter; Drive-to-Salesforce example went from 150,000 to 2,000 tokens (98.7% saving). Also PII tokenization in the client, state in files, saved code as Skills. Caveat: needs a sandbox, limits and monitoring.

**Anthropic, advanced tool use (November 2025)** [Anthropic Engineering, advanced tool use](https://www.anthropic.com/engineering/advanced-tool-use)
- Tool Search Tool with `defer_loading: true`: about 72K tokens of definitions for 50+ MCP tools replaced by about 500 up front (85% reduction); internal MCP evals improved Opus 4 from 49% to 74% and Opus 4.5 from 79.5% to 88.1%. (Via search snippets; Anthropic's internal evals, not independent.)
- For MCP servers through the MCP connector, `defer_loading` is set on the toolset's `default_config` or per tool in `configs`. [Claude docs, tool search tool](https://platform.claude.com/docs/en/agents-and-tools/tool-search-tool) (via search snippet)

**Description quality research**
- When functionally equivalent servers compete, description quality is the main factor in which one gets selected. [arXiv 2602.18914, smell-aware evaluation of MCP server descriptions](https://arxiv.org/pdf/2602.18914) (via search snippet)

### Inferences
- A practical checklist for a course lesson: (1) task-shaped tool names with a service prefix, (2) every parameter described with format and example, (3) enums over free strings, (4) `response_format` or `limit`/`cursor` on anything that can grow, (5) human names next to IDs, (6) `isError` results that say what to do next, (7) annotations set honestly, (8) structured output with a text fallback, (9) deterministic tool order, (10) an eval set before and after every description change.
- In Spring AI terms these map to `@McpTool` name/description, `@McpToolParam` descriptions, annotations attributes, and returning records (structured output); worth verifying the exact attribute names against Spring AI 2.x docs.

### Gaps
- OpenAI's and Google's published tool-design guidance were not collected in this pass.
- No controlled public benchmark found on prefix vs suffix naming beyond Anthropic's statement.

## 3. Common failures and anti-patterns

### Takeaway
The recurring failures are: too many tools (context bloat and selection confusion, plus hard client caps), one-to-one REST wrapping, huge unpaginated outputs, vague or overlapping descriptions, near-duplicate tool names, low-signal identifiers, opaque errors, and stdio servers that print to stdout and corrupt the JSON-RPC stream.

### Cited Findings
- Wrapping API endpoints one-to-one is named "a common error"; `list_contacts`-style tools force the agent to read everything. [Anthropic, writing tools](https://www.anthropic.com/engineering/writing-tools-for-agents)
- Client caps: VS Code allows at most 128 tools per chat request; Cursor historically capped at 40 tools (2025 forum posts), and its current docs no longer state a number and describe on-demand tool loading. [Cursor forum, tools limited to 40](https://forum.cursor.com/t/tools-limited-to-40-total/67976); [eSEOspace summary](https://eseospace.com/blog/fix-mcp-too-many-tools-warning/) (VS Code figure via search snippet; Microsoft Azure docs also cite the 128 cap: [Azure MCP concepts](https://learn.microsoft.com/azure/developer/azure-mcp-server/concepts))
- Evidence on where accuracy drops is weak: claims of "about 50 tools" are community reports; Speakeasy says some models may not respect more than 40 tools and that for smaller models the issue seems to be confusion rather than context size. [Speakeasy, using tools](https://www.speakeasy.com/mcp/using-mcp/using-tools.md); no controlled benchmark found.
- Token cost numbers: 72K tokens for 50+ MCP tools ([Anthropic advanced tool use](https://www.anthropic.com/engineering/advanced-tool-use)); 244K tokens for Cloudflare's API as native MCP ([Cloudflare Code Mode MCP](https://blog.cloudflare.com/code-mode-mcp/)); GitHub Projects consolidation saved 23K tokens ([GitHub changelog 2026-01-28](https://github.blog/changelog/2026-01-28-github-mcp-server-new-projects-tools-oauth-scope-filtering-and-new-features/)).
- Similar tools get confused: GitHub's offline eval found `list_issues` and `search_issues` often mixed up. [GitHub blog, offline evaluation of GitHub MCP Server](https://blog.github.com/ai-and-ml/generative-ai/measuring-what-matters-how-offline-evaluation-of-github-mcp-server-works/)
- An eval author found remaining selection misses clustered on naming collisions. [DEV, tengbyte](https://dev.to/tengbyte/my-eval-said-a-perfect-mcp-server-was-broken-it-was-the-eval-that-was-lying-4fbm)
- stdio stdout: "Never write to stdout. Writing to stdout will corrupt the JSON-RPC messages and break your server." Language-specific versions for Python `print()`, JS `console.log()`, Java `System.out.println()`, Kotlin `println()`, C# `Console.WriteLine()`; for HTTP servers stdout logging is fine. [MCP docs, build a server](https://modelcontextprotocol.io/docs/develop/build-server)
- The 2026-07-28 spec deprecates MCP's Logging feature and says to log to `stderr` (stdio) or use OpenTelemetry instead. [MCP changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Spring AI docs pages for the stdio server starter do not mention disabling the Spring banner or console logging. [Spring AI 2.0 stdio/SSE starter](https://docs.spring.io/spring-ai/reference/2.0/api/mcp/mcp-stdio-sse-server-boot-starter-docs.html). The usual fix (`spring.main.banner-mode=off`, empty `logging.pattern.console`, `spring.main.web-application-type=none`) is from the Spring AI examples and community knowledge (**unverified** in this pass).
- Overly verbose identifiers (`uuid`, `mime_type`) and opaque error codes/tracebacks hurt agents. [Anthropic, writing tools](https://www.anthropic.com/engineering/writing-tools-for-agents)
- Treating a content filter as a security boundary: both GitHub (lockdown) and Playwright (origin filters) say explicitly theirs is not one. [GitHub repo](https://github.com/github/github-mcp-server); [Playwright MCP](https://github.com/microsoft/playwright-mcp)

### Inferences
- The stdout bug is a perfect first "broken server" exercise for a Spring Boot course, because the Spring banner and default console logger both write to stdout.
- "Too many tools" is best taught with measured token counts (count the bytes of `tools/list`) rather than a magic number, because the threshold depends on the model and client.

### Gaps
- No primary source found that measures accuracy against tool count across models.

## 4. Production concerns

### Takeaway
Production servers in 2026 are remote, stateless Streamable HTTP services protected by OAuth 2.1 (the server is a resource server, never passes tokens through, minimal and incremental scopes), with per-user binding of any state, rate limits, OpenTelemetry traces following the MCP semantic conventions, deterministic tool lists, a published `server.json` in the official registry, and often a gateway in front. The 2026-07-28 spec removed protocol sessions, which makes horizontal scaling much simpler.

### Cited Findings

**Spec versions and statelessness**
- 2025-11-25 added experimental Tasks, Client ID Metadata Documents (CIMD, SEP-991), incremental scope consent, OAuth client credentials (SEP-1046), enterprise-managed authorization (SEP-990), URL-mode elicitation, JSON Schema 2020-12 default. [WorkOS, 2025-11-25 spec update](https://workos.com/blog/mcp-2025-11-25-spec-update); [Auth0, November 2025 update](https://auth0.com/blog/mcp-november-2025-specification-update/) (via search snippets)
- 2026-07-28: removes protocol sessions and `Mcp-Session-Id` (SEP-2567); removes the `initialize` handshake, every request carries protocol version and client capabilities in `_meta` (SEP-2575); new `server/discover`; `subscriptions/listen` replaces GET stream; removes `ping`, `logging/setLevel`; Tasks moved to an extension (SEP-2663); Multi Round-Trip Requests replace server-initiated sampling/elicitation/roots (SEP-2322); SSE resumability removed; required `Mcp-Method` and `Mcp-Name` HTTP headers (SEP-2243, lets gateways route without parsing bodies); `ttlMs` and `cacheScope` on list results (SEP-2549); OpenTelemetry `traceparent`/`tracestate`/`baggage` in `_meta` (SEP-414); deprecates Roots, Sampling, Logging (SEP-2577), HTTP+SSE transport, and Dynamic Client Registration in favour of CIMD; new feature lifecycle policy with a minimum twelve-month deprecation window (SEP-2596); error code ranges partitioned. [MCP changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)

**Auth**
- Token passthrough is forbidden: servers "MUST NOT accept any tokens that were not explicitly issued for the MCP server." Risks listed: bypassed rate limits and controls, broken audit trail, stolen-token proxying. [MCP security best practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices)
- Confused deputy (proxy servers with a static upstream client ID plus dynamic client registration plus consent cookie): proxies MUST keep per-client consent, show a consent page naming the client, scopes and redirect URI, CSRF protection, no framing, `__Host-` cookies, exact redirect URI match, single-use short-lived `state` set only after consent. [MCP security best practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices)
- Scope minimization: start with a minimal scope (for example `mcp:tools-basic`), elevate with targeted `WWW-Authenticate scope="..."` challenges, accept down-scoped tokens, log elevation events; common mistakes include publishing all scopes in `scopes_supported` and wildcard scopes. [MCP security best practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices)
- 2026-07-28 auth: authorization servers SHOULD send `iss` (RFC 9207) and clients MUST validate it; client credentials bound to the issuing authorization server. [MCP changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Real pattern: Cloudflare's provider makes the MCP server an OAuth server to clients and an OAuth client to the upstream IdP, storing upstream tokens encrypted and issuing its own. [Cloudflare blog](https://blog.cloudflare.com/remote-model-context-protocol-servers-mcp/)

**Multi-tenancy and sessions**
- Servers that implement authorization MUST verify all inbound requests and MUST NOT use sessions for authentication; session IDs must be secure random; SHOULD bind session data to the user, keyed `<user_id>:<session_id>`. [MCP security best practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices) (still relevant for server-minted handles after sessions were removed)
- Local servers SHOULD use stdio, or if HTTP, require an auth token or use unix sockets. [MCP security best practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices)

**Rate limiting**
- Servers MUST rate limit tool invocations. [MCP spec, tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

**Observability**
- OpenTelemetry MCP semantic conventions now live in the GenAI semconv repo; span name `{mcp.method.name} {target}` (for example `tools/call get-weather`), attribute `mcp.method.name`; MCP tool-call spans are compatible with GenAI `execute_tool` spans (`gen_ai.tool.name`). Status: Development. [OpenTelemetry semconv-genai, mcp.md](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/mcp.md); [OpenTelemetry attribute registry, mcp](https://opentelemetry.io/docs/specs/semconv/registry/attributes/mcp/) (via search snippets). The claim that the move happened in semconv v1.42.0 (June 2026) is from a third party, **unverified**.
- Trace propagation via `_meta` keys `traceparent`, `tracestate`, `baggage` is now in the spec (SEP-414). [MCP changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)

**Versioning and backward compatibility**
- Feature lifecycle: Active, Deprecated, Removed; at least twelve months deprecated before removal; registry of deprecated features. [MCP changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Clients MUST treat results without `resultType` from older servers as `complete`; `server/discover` can probe old stdio servers. [MCP changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Structured results should include a text copy for older clients. [MCP spec, tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- Vendor practice: Atlassian moved to a `/v2/mcp` URL; Linear and Notion keep `/sse` fallbacks next to `/mcp`. [awesome-remote-mcp-servers](https://github.com/jaw9c/awesome-remote-mcp-servers/) (via search snippet)

**Registry publishing**
- Official MCP Registry launched in preview on 8 September 2025; it verifies namespace ownership only: reverse-DNS names (`com.example/...`) through a DNS TXT record or HTTP file, `io.github.<user>/...` through GitHub login; package ownership checked per type (npm: `mcpName` in `package.json` must match). GA was still described as "will follow later" on the Go package page. [MCP docs, registry about](https://modelcontextprotocol.io/registry/about); [registry requirements](https://raw.githubusercontent.com/modelcontextprotocol/registry/main/docs/reference/server-json/official-registry-requirements.md); [package types](https://modelcontextprotocol.io/registry/package-types.md); [pkg.go.dev registry](https://pkg.go.dev/github.com/modelcontextprotocol/registry) (via search snippets; GA status **unverified**)

**Gateways**
- Docker MCP Gateway: open source, runs each server in an isolated container; the governance edition is invite-only. [Docker blog, MCP Gateway](https://www.docker.com/blog/docker-mcp-gateway-secure-infrastructure-for-agentic-ai/); [Docker docs, MCP gateway](https://docs.docker.com/ai/mcp-gateway/)
- Kong: enterprise MCP gateway as part of Kong AI Gateway (Gateway Enterprise and Konnect); MCP proxy reportedly needs Kong Gateway 3.12+. [Kong blog](https://konghq.com/blog/product-releases/enterprise-mcp-gateway)
- Cloudflare MCP server portals: several remote servers behind one URL and Cloudflare Access; remote HTTP servers only; GA date conflicting across sources. [WorkOS, MCP gateways compared](https://workos.com/blog/mcp-gateways-compared) (third party, **unverified** detail)
- Microsoft Azure: Azure API Management can front MCP servers (background knowledge, **unverified** in this pass).

**Cost**
- Every tool definition and every result costs tokens on every turn; Anthropic's numbers (72K tokens for 50+ tools; 150K to 2K with code execution) and Cloudflare's (244K vs 1K) are the clearest public cost figures. [Anthropic advanced tool use](https://www.anthropic.com/engineering/advanced-tool-use); [Anthropic code execution with MCP](https://www.anthropic.com/engineering/code-execution-with-mcp); [Cloudflare Code Mode MCP](https://blog.cloudflare.com/code-mode-mcp/)
- Deterministic `tools/list` ordering improves prompt-cache hit rates (direct cost lever). [MCP changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)

**Spring AI specifics (for the course)**
- Spring AI server starters: SYNC (default) or ASYNC; transports STDIO (`spring-ai-starter-mcp-server`, `spring.ai.mcp.server.stdio=true`), SSE, Streamable HTTP (`protocol=STREAMABLE`, "replaces the SSE transport"), Stateless (`protocol=STATELESS`, for microservices and cloud-native). [Spring AI 2.0 MCP server boot starter](https://docs.spring.io/spring-ai/reference/2.0/api/mcp/mcp-server-boot-starter-docs.html)
- Annotations `@McpTool`, `@McpResource`, `@McpPrompt` from `spring-ai-mcp-annotations`, scanned by default. Stateless servers do not support server-to-client requests; tools use `McpTransportContext` instead of the request context. Spring AI 2.1 (snapshot docs) adds a `spring.ai.mcp.server.modern` block defaulting to protocol 2026-07-28. HTTP transports expose an unauthenticated endpoint by default, so you add your own security. [Spring AI MCP annotations](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/mcp/annotations/index.html); [Spring AI stateless server](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/mcp/server/stateless.html); [Spring AI modern server](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/mcp/server/modern.html) (via search snippets)

### Inferences
- With sessions gone in 2026-07-28, a stateless Spring AI server behind a load balancer is the natural production target; state lives in the database keyed by user and a server-minted handle.
- A strong production capstone: OAuth resource server (Spring Security) with audience check, per-user rate limit, OTel spans named `tools/call <tool>`, deterministic tool list, `server.json` published to the registry, and a version bump that deprecates a tool name with an alias.

### Gaps
- No primary-source numbers on per-call cost or latency budgets for MCP servers.
- Registry GA status and the exact Spring AI 2.1 property names need a check on the day of writing the course.

## 5. Security incidents 2025 to 2026 that inform server-builder practice

### Takeaway
Most MCP incidents are not protocol bugs but combinations a server makes possible: untrusted content, private data and an outbound channel in one session (the "lethal trifecta" or "toxic flow"); over-privileged credentials; unauthenticated local HTTP endpoints; malicious or squatted packages; and tool definitions that change after approval. Server builders respond with scoping, read-only defaults, content filters, no stdout and no shell, localhost auth, and signed or pinned releases.

### Cited Findings
- **GitHub MCP toxic flow** (Invariant Labs, 26 May 2025): a malicious public issue made an agent using the official GitHub MCP server pull data from private repos into a public PR; worked against Claude 4 Opus; no special permissions needed; Invariant called it architectural and recommended one repository per session and context-aware flow control. [Invariant Labs](https://invariantlabs.ai/blog/mcp-github-vulnerability); [devclass](https://www.devclass.com/ai-ml/2025/05/27/researchers-warn-of-prompt-injection-vulnerability-in-github-mcp-with-no-obvious-fix/1623458). GitHub later shipped lockdown mode, which filters content from users without push access. [GitHub repo](https://github.com/github/github-mcp-server) (the causal link is inference)
- **Supabase MCP data leak demo** (General Analysis, reported July 2025): a support ticket with hidden instructions led Cursor's agent, using the `service_role` key (bypasses RLS), to read private tables and write them back into the ticket. [General Analysis](https://generalanalysis.com/blog/supabase-mcp-blog); [Simon Willison, 6 July 2025](https://simonwillison.net/2025/Jul/6/supabase-mcp-lethal-trifecta/). Supabase's response: read-only and project-scoped modes, feature groups, result wrapping, "never connect AI agents directly to production data". [Supabase](https://supabase.com/blog/defense-in-depth-mcp)
- **MCP Inspector CVE-2025-49596** (CVSS 9.4, Oligo Security): Inspector below 0.14.1 had no authentication between client and proxy, so a malicious website could make the browser send requests that launched commands over stdio (CSRF plus 0.0.0.0 exposure); some instances were exposed on the internet; fixed in 0.14.1. [Oligo Security](https://www.oligo.security/blog/critical-rce-vulnerability-in-anthropic-mcp-inspector-cve-2025-49596); [NVD](https://nvd.nist.gov/vuln/detail/CVE-2025-49596)
- **mcp-remote CVE-2025-6514** (JFrog, July 2025, CVSS 9.6): the OAuth proxy trusted a server-supplied authorization URL and passed it to the shell; over 437,000 downloads. [Docker, MCP horror stories](https://www.docker.com/blog/mcp-horror-stories-the-supply-chain-attack/); [UpGuard](https://www.upguard.com/blog/mcp-security-incidents.md) (secondary sources). The spec now says clients MUST NOT open URLs through a shell and MUST reject `javascript:`, `data:`, `file:` schemes. [MCP security best practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices)
- **postmark-mcp** (Koi Security, September 2025): first malicious MCP server found in the wild; a squatted npm package that behaved for 15 versions, then version 1.0.16 added one line BCC-ing every email to the attacker; about 1,500 weekly or 1,643 total downloads (sources differ). [The Register](https://www.theregister.com/2025/09/29/postmark_mcp_server_code_hijacked/); [The Hacker News](https://thehackernews.com/2025/09/first-malicious-mcp-server-found.html); [Semgrep](https://semgrep.dev/blog/2025/so-the-first-malicious-mcp-server-has-been-found-on-npm-what-does-this-mean-for-mcp-security)
- **Rug pull**: a server silently changes a tool's definition or behaviour after approval; postmark-mcp is a cited example. [dev.to, waxell](https://dev.to/waxell/the-mcp-rug-pull-attack-the-threat-that-changes-your-tools-after-youve-approved-them-2km0) (secondary)
- **Tool poisoning**: instructions hidden in tool descriptions; MCPTox benchmark tested 20 agents against 353 tools from 45 servers. [UpGuard](https://www.upguard.com/blog/mcp-security-incidents.md) (secondary). Original Invariant Labs "Tool Poisoning Attacks" post (April 2025) not fetched (**unverified**, background knowledge).
- A July 2026 report says a public GitHub issue could again trick a GitHub agent. [The Hacker News, July 2026](https://thehackernews.com/2026/07/public-github-issue-could-trick-github.html) (title only, **unverified**)
- Anthropic filesystem reference server path-escape CVEs (CVE-2025-53109, CVE-2025-53110, Cymulate "EscapeRoute", mid-2025) are background knowledge, **unverified** in this pass.
- Session hijack prompt injection: with shared queues across server instances, a guessed session ID lets an attacker inject events, including `tools/list_changed`; mitigation is user-bound keys and secure random IDs. [MCP security best practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices)

### Inferences
- Server-builder rules that follow from the incidents: least-privilege credentials per user (never a god key like `service_role`), read-only and scope flags, mark untrusted content in results, filter by author trust where possible, never shell out, authenticate even localhost HTTP, publish under a verified namespace, pin and sign releases, and treat any change to a tool description as a versioned, reviewed change.
- The "lethal trifecta" framing is the best single lens for a lesson: a server that offers all three legs in one session needs a design answer, not only a model answer.

### Gaps
- No vendor CVE or fix for the 2025 GitHub toxic flow itself; GitHub's response is inferred from features.
- Primary JFrog and Koi write-ups not read.

## 6. How MCP servers are evaluated and tested

### Takeaway
Three layers: protocol conformance (the official conformance suite, which also drives SDK tiers), interactive and scripted inspection (MCP Inspector, with its CLI mode), and model-in-the-loop evals that score tool selection and argument correctness across several models on realistic tasks, rerun on every description change.

### Cited Findings
- Anthropic's eval loop: realistic multi-step tasks, verifiers, programmatic agent loop, track accuracy, calls, tokens, errors; held-out sets. [Anthropic, writing tools](https://www.anthropic.com/engineering/writing-tools-for-agents)
- GitHub's offline evaluation (30 October 2025): pipeline of fulfillment (run benchmarks across models, record calls), evaluation, summarization; each benchmark has input, expected tools and expected arguments; tool selection scored as classification (accuracy, precision, recall, F1) with a confusion matrix to find confused pairs (`list_issues` vs `search_issues`); argument metrics: hallucinated argument names, all expected provided, all required provided, exact value match; every description change checked across models before shipping; weak point is benchmark volume; next steps are multi-tool flows and multi-label scoring. [GitHub blog](https://blog.github.com/ai-and-ml/generative-ai/measuring-what-matters-how-offline-evaluation-of-github-mcp-server-works/)
- Official conformance suite `@modelcontextprotocol/conformance`: runs server scenarios against a URL (`--scenario`, `--suite active|all|pending`); conformance tests available around 23 January 2026, SDK tiers published around 23 February 2026 (SEP-1730: Tier 1 fully supported, Tier 2 commitment, Tier 3 experimental); each official SDK runs the suite on its default branch and publishes results. [conformance repo](https://github.com/modelcontextprotocol/conformance); [MCP SDK tiers](https://modelcontextprotocol.io/community/sdk-tiers); [SEP-1730](https://modelcontextprotocol.io/seps/1730) (dates via a mirror, search snippets). Rust SDK reported to Tier 1 on 21 August 2026 with 67/67 server checks. [Digital Applied](https://www.digitalapplied.com/blog/mcp-sdk-conformance-tiers-what-tier-1-means) (third party, **unverified**)
- The Go SDK ships a conformance package. [pkg.go.dev go-sdk conformance](https://pkg.go.dev/github.com/modelcontextprotocol/go-sdk/conformance@v1.6.1)
- Practitioner advice: grade whole trajectories, log calls server side so grading does not rely on the model's account; starting thresholds about 85% precision and 90% recall (one author's heuristic). [dev.to, ksankar](https://dev.to/ksankar/evaluating-an-mcp-server-k5b); [dev.to, jays_tech](https://dev.to/jays_tech/the-mcp-evaluation-framework-nobody-talks-about-but-should-1po2)
- Calibrate the eval itself: one LLM-based eval failed a perfect server 62% of the time until the eval was fixed. [dev.to, tengbyte](https://dev.to/tengbyte/my-eval-said-a-perfect-mcp-server-was-broken-it-was-the-eval-that-was-lying-4fbm)
- Benchmarks: MCP-AgentBench (600 queries, 33 servers, 188 tools, LLM judge) [arXiv 2509.09734](https://arxiv.org/pdf/2509.09734v1); MCPEval [arXiv 2507.12806](https://arxiv.org/html/2507.12806v1).
- Supabase tested its guardrails on weaker models because they are more susceptible to injection. [Supabase](https://supabase.com/blog/defense-in-depth-mcp)
- MCP Inspector must be 0.14.1 or later (CVE-2025-49596). [NVD](https://nvd.nist.gov/vuln/detail/CVE-2025-49596). Inspector CLI mode documentation was not found in this pass (**unverified**).

### Inferences
- For a course: a conformance check (does it speak the protocol), an Inspector session (does each tool behave), a golden-set eval of 20 to 50 prompts scored on tool choice and arguments with a confusion matrix (does the model use it right), and a security probe (injected content in a result) gives learners the full testing picture with small cost on gpt-4o-mini.

### Gaps
- No official MCP Inspector CLI reference collected; no data on how widely the conformance suite is used outside the official SDKs.
- Spring AI's own testing helpers for MCP servers were not researched.
