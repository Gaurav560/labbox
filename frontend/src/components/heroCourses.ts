/* The AI courses the hero designs show (owner, 30 November): the Forward Deployed Engineer first, then the AI labs
 * already built, then the five planned next ("Coming soon"). Each has its own woodblock print in public/ukiyo/labs/. */
export type HeroCourse = { id: string; title: string; short: string; live: boolean; line: string };
// Order (owner, 1 December): FDE, Agent security (live 3 December), Spring AI, Evals, LangChain, then the rest.
// LangGraph is left out of the hero (owner, 30 November: "remove LangGraph"); its course is unchanged.
export const HERO_COURSES: HeroCourse[] = [
  { id: "forward-deployed-engineer", title: "Forward Deployed Engineer", short: "Forward Deployed Engineer", live: true, line: "Ship AI inside a real company: claims, emails, agents and evals, end to end." },
  { id: "agent-security", title: "Agent security: attack and defend AI agents", short: "Agent security", live: true, line: "Attack an AI agent the way real ones were attacked, then make it safe." },
  { id: "spring-ai", title: "Spring AI", short: "Spring AI", live: true, line: "Add AI to Spring Boot: chat, RAG and tools." },
  { id: "evals-and-observability", title: "Evals and observability", short: "Evals and observability", live: false, line: "Prove your AI app works, and catch it the moment it breaks." },
  { id: "langchain", title: "LangChain", short: "LangChain", live: true, line: "Build LLM apps in Python, from the first model call to agents." },
  { id: "rag-vector-databases", title: "RAG and vector databases", short: "RAG and vector databases", live: true, line: "Search your own documents and answer with sources you can check." },
  { id: "langchain4j", title: "LangChain4j", short: "LangChain4j", live: true, line: "AI apps and agents in Java, the way companies run them." },
  { id: "coding-agents", title: "Coding agents on a real machine", short: "Coding agents", live: false, line: "Work with Claude Code and Codex like a professional engineer." },
  { id: "mcp-servers", title: "Build MCP servers with Spring AI", short: "MCP servers", live: true, line: "Build an MCP server in Spring AI that any AI assistant can use, lock its door, and connect your own assistant to it." },
  { id: "agent-from-scratch", title: "Build your own AI agent from scratch", short: "AI agents from scratch", live: false, line: "Write the agent loop yourself: tools, context and memory." },
];
