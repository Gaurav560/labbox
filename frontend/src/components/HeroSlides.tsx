import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

/*
 * The home page hero's pictures (owner, 30 November): the AI courses, one print each, changing by themselves. First
 * the Forward Deployed Engineer, then the AI labs already built, then the five planned next (marked "Coming soon").
 * Each lab's own woodblock print (public/ukiyo/labs/). Pauses while the pointer is over it; still for people who ask
 * for less motion.
 */
type Slide = { id: string; title: string; short: string; live: boolean; line: string };
export const HERO_SLIDES: Slide[] = [
  { id: "forward-deployed-engineer", title: "Forward Deployed Engineer", short: "Forward Deployed Engineering", live: true, line: "Ship AI inside a real company: claims, emails, agents and evals, end to end." },
  { id: "rag-vector-databases", title: "RAG and vector databases", short: "RAG and vector databases", live: true, line: "Search your own documents and answer with sources you can check." },
  { id: "langchain", title: "LangChain", short: "LangChain", live: true, line: "Build LLM apps in Python, from the first model call to agents." },
  { id: "langgraph", title: "LangGraph", short: "LangGraph", live: true, line: "Agents with state, memory and a human in the loop." },
  { id: "langchain4j", title: "LangChain4j", short: "LangChain4j", live: true, line: "AI apps and agents in Java, the way companies run them." },
  { id: "spring-ai", title: "Spring AI", short: "Spring AI", live: true, line: "Add AI to Spring Boot: chat, RAG and tools." },
  { id: "evals-and-observability", title: "Evals and observability", short: "Evals and observability", live: false, line: "Prove your AI app works, and catch it the moment it breaks." },
  { id: "coding-agents", title: "Coding agents on a real machine", short: "Coding agents", live: false, line: "Work with Claude Code and Codex like a professional engineer." },
  { id: "mcp-servers", title: "Build your own MCP servers", short: "MCP servers", live: false, line: "Give AI agents real tools: build and secure MCP servers." },
  { id: "ai-security", title: "AI security: hack and defend AI agents", short: "AI security", live: false, line: "Attack an AI agent, then learn to defend it." },
  { id: "agent-from-scratch", title: "Build your own AI agent from scratch", short: "AI agents from scratch", live: false, line: "Write the agent loop yourself: tools, context and memory." },
];
export const HERO_SLIDE_SECONDS = 3;

/** The hero's headline (owner, 30 November, picked from three designs: "rotating headline"): "Learn" and a course name
 * in large red letters that changes every few seconds, with what the course teaches, its label and a link below. The
 * course name is the biggest thing on the page; the picture beside it stays calm. */
export default function HeroSlides() {
  const [on, setOn] = useState(0);
  const [paused, setPaused] = useState(false);
  const still = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    if (paused || still) return;
    const t = window.setInterval(() => setOn((n) => (n + 1) % HERO_SLIDES.length), HERO_SLIDE_SECONDS * 1000);
    return () => window.clearInterval(t);
  }, [paused, still]);
  const s = HERO_SLIDES[on];
  const all = HERO_SLIDES.map((x) => x.short).join(", ");
  return (
    <div className="uh-rot" role="region" aria-roledescription="carousel" aria-label="LabBox AI courses"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <h1 id="hero-title" aria-label={`Learn AI by building: ${all}`}>
        <span className="uh-rot-pre" aria-hidden="true">Learn</span>
        <span key={s.id} className="uh-rot-name" aria-hidden="true">{s.short}</span>
      </h1>
      <div key={`${s.id}-meta`} className="uh-rot-meta" aria-live="polite">
        <span className={`uh-slide-tag ${s.live ? "is-live" : ""}`}>{s.live ? "AI lab" : "Coming soon"}</span>
        <span className="uh-rot-line">{s.line}</span>
        {s.live && <Link to={`/courses/${s.id}`} className="uh-rot-link" aria-label={`See the ${s.title} course`}>See the course →</Link>}
      </div>
      <div className="uh-slide-dots">
        {HERO_SLIDES.map((x, n) => (
          <button key={x.id} type="button" aria-label={x.title} aria-current={n === on} onClick={() => setOn(n)} />
        ))}
      </div>
    </div>
  );
}
