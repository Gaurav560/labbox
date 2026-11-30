import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { printCredit } from "./UkiyoArt";

/*
 * The home page hero's pictures (owner, 30 November): the AI courses, one print each, changing by themselves. First
 * the Forward Deployed Engineer, then the AI labs already built, then the five planned next (marked "Coming soon").
 * Each lab's own woodblock print (public/ukiyo/labs/). Pauses while the pointer is over it; still for people who ask
 * for less motion.
 */
type Slide = { id: string; title: string; live: boolean; line: string };
export const HERO_SLIDES: Slide[] = [
  { id: "forward-deployed-engineer", title: "Forward Deployed Engineer", live: true, line: "Ship AI inside a real company: claims, emails, agents and evals, end to end." },
  { id: "rag-vector-databases", title: "RAG and vector databases", live: true, line: "Search your own documents and answer with sources you can check." },
  { id: "langchain", title: "LangChain", live: true, line: "Build LLM apps in Python, from the first model call to agents." },
  { id: "langgraph", title: "LangGraph", live: true, line: "Agents with state, memory and a human in the loop." },
  { id: "langchain4j", title: "LangChain4j", live: true, line: "AI apps and agents in Java, the way companies run them." },
  { id: "spring-ai", title: "Spring AI", live: true, line: "Add AI to Spring Boot: chat, RAG and tools." },
  { id: "evals-and-observability", title: "Evals and observability", live: false, line: "Prove your AI app works, and catch it the moment it breaks." },
  { id: "coding-agents", title: "Coding agents on a real machine", live: false, line: "Work with Claude Code and Codex like a professional engineer." },
  { id: "mcp-servers", title: "Build your own MCP servers", live: false, line: "Give AI agents real tools: build and secure MCP servers." },
  { id: "ai-security", title: "AI security: hack and defend AI agents", live: false, line: "Attack an AI agent, then learn to defend it." },
  { id: "agent-from-scratch", title: "Build your own AI agent from scratch", live: false, line: "Write the agent loop yourself: tools, context and memory." },
];
export const HERO_SLIDE_SECONDS = 3;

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
  return (
    <div className="uh-hero-print uh-slides" role="region" aria-roledescription="carousel" aria-label="LabBox AI courses"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      {HERO_SLIDES.map((x, n) => (
        <img key={x.id} src={`/ukiyo/labs/${x.id}.webp`} width={1280} height={850} alt=""
          className={n === on ? "is-on" : ""} loading={n < 2 ? "eager" : "lazy"} />
      ))}
      <div className="uh-slide-cap" aria-live="polite">
        <span className={`uh-slide-tag ${s.live ? "is-live" : ""}`}>{s.live ? "AI lab" : "Coming soon"}</span>
        {s.live ? <Link to={`/courses/${s.id}`} className="uh-slide-title">{s.title} →</Link> : <strong className="uh-slide-title">{s.title}</strong>}
        <p className="uh-slide-line">{s.line}</p>
        <small>{printCredit(s.id)}</small>
      </div>
      <div className="uh-slide-dots">
        {HERO_SLIDES.map((x, n) => (
          <button key={x.id} type="button" aria-label={x.title} aria-current={n === on} onClick={() => setOn(n)} />
        ))}
      </div>
    </div>
  );
}
