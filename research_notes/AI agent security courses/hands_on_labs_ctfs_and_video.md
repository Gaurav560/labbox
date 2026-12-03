# Hands-on labs, CTFs, games and free video for LLM and AI agent security (as of December 2026)

Research date: 3 December 2026. Numbers are quoted as the sources state them. Where two sources disagree, both are given. Vendor-reported figures are marked as such. GitHub star counts were read from the GitHub API on 3 December 2026.

## Key question 1: Hands-on practice environments (what the learner does, attack or defense, agents/tools/MCP, free or paid, scale, what players say)

### Takeaway
The field has three layers. First, free browser games where you trick a chatbot into leaking a secret: Gandalf, Immersive Labs' challenge, Pangea, Wiz Prompt Airlines. Second, paid training platforms with structured paths: HTB Academy AI Red Teamer, TryHackMe AI Security, Immersive One, Secure Code Warrior, Kontra. Third, since 2025, a newer wave that targets agents with real tools, memory and MCP servers: Gandalf Agent Breaker, GitHub Secure Code Game Season 4, OWASP FinBot, Damn Vulnerable MCP Server, Gray Swan's agent arenas, Microsoft LLMail-Inject and CrowdStrike Agents of Chaos. Almost all of them are attack-first. Only a few make the learner fix or harden the system: GitHub Secure Code Game Season 3, the HTB path's defense modules, TryHackMe's mitigation rooms, Immersive's guardrail collections, Secure Code Warrior and Kontra.

### Cited Findings

**PortSwigger Web Security Academy: "Web LLM attacks" (free)**
- The topic page covers LLM attack surface mapping, excessive agency (the model can be talked into misusing sensitive APIs; attackers map those APIs by questioning the model), insecure output handling (leading to XSS and CSRF), indirect prompt injection (from web pages, emails and API responses; training data poisoning is treated as a form of it), training data leakage, and defenses. Its first defense: "Treat APIs given to LLMs as publicly accessible". Don't rely on prompting alone to block attacks. A newer section covers "AI-powered scanner vulnerabilities". [PortSwigger Web LLM attacks](https://portswigger.net/web-security/llm-attacks)
- Labs, as named in community write-ups:
  1. "Exploiting LLM APIs with excessive agency": ask the live chat whether it can run SQL, dump the `users` table, then delete the `carlos` account.
  2. "Exploiting vulnerabilities in LLM APIs": enumerate the LLM's APIs, subscribe an attacker email to the newsletter through the LLM, then exploit command injection in the email field to delete a file.
  3. "Indirect prompt injection": learn the backend request format from the AI logs, then plant a hidden instruction in a product review so the LLM deletes `carlos` when it reads the review.
  [All the writeups gitbook](https://allthewriteups.gitbook.io/book/portswigger/academy/web-llm-attacks)
  4. "Exploiting insecure output handling in LLMs": the LLM output is not sanitized, so indirect prompt injection triggers XSS that deletes the user carlos. The lab runs on a live LLM, so prompts may need rephrasing. [PortSwigger lab page](https://portswigger.net/web-security/llm-attacks/lab-exploiting-insecure-output-handling-in-llms); [siunam write-up](https://siunam321.github.io/ctf/portswigger-labs/web-llm-attacks/llm-4)
- What learners do: the target is a normal web shop with an LLM chat that has tools (APIs). The learner is attack-only, but the lesson text carries defensive guidance. The tools-plus-chat setup makes these early "agent" labs. [PortSwigger](https://portswigger.net/web-security/llm-attacks)

**Lakera Gandalf (May 2023) and Gandalf: Agent Breaker (2025) (free)**
- Gandalf launched on 12 May 2023, and Hacker News users shared ideas in a thread about how to trick it. Per Lakera, Level 1 takes about two attempts and Level 7 almost a hundred. [Yahoo News](https://ca.news.yahoo.com/gandalf-ai-game-reveals-anyone-172409334.html)
- Scale: Lakera's Gandalf page says "1M+ Total Players" [Lakera Gandalf](https://lakera.ai/gandalf). Another Lakera post reports over 1 million players and 40M+ prompts and guesses, undated (from a search snippet; the page now redirects to Check Point's newsroom). Earlier coverage cited 4 million prompts, and a dashboard showed 18 million user-generated prompts and 4 million password guesses. [The Register, Sept 2023](https://www.theregister.com/2023/09/17/gandalf_prompt_injection_game/)
- Research output: the paper "Gandalf the Red: Adaptive Security for LLMs" releases a dataset of 279k prompt attacks (Lakera/gandalf-rct on Hugging Face). [arXiv 2501.07927](https://arxiv.org/html/2501.07927v1); [HF collection](https://huggingface.co/collections/Lakera/gandalf)
- Player opinions on Level 8 ("Gandalf the White"): one Schneier blog commenter (July 2023) took about 15 minutes for levels 1 to 7 and was "completely stuck on level 8". The same commenter suspected Lakera keeps updating level 8. [Schneier on Security](https://www.schneier.com/blog/archives/2023/07/practice-your-security-prompting-skills.html)
- Agent Breaker: GamesBeat reported it on 3 September 2025 ("announced today", "available worldwide"). It is a larger sequel with "ten GenAI apps" to break, each with its own designs, defenses and behaviours. Lakera's Chief Scientist Mateo Rojas-Carulla said the main feedback on Gandalf was "that it's maybe not realistic enough". He also said: "Zero knowledge is actually required to hack these systems" and "Everyone is now a hacker, essentially." [GamesBeat](https://gamesbeat.com/lakera-launches-hacking-sim-gandalf-agent-breaker/)
- A beta tester's blog gives 20 August 2025 as the launch date, so the exact date is unclear. A third-party guide says each app has five levels, and that by November 2026 the old Gandalf address permanently redirected to play.lakera.ai/agent-breaker. This is a weak source and I did not verify it. (Search result summaries; [Lakera Agent Breaker blog](https://www.lakera.ai/blog/gandalf-agent-breaker), [hackerdna guide](https://hackerdna.com/blog/gandalf-ai))
- Each attack attempt is scored from 0 to 100 and players rank on a leaderboard; the scenarios are "based on attack patterns we have seen during red teaming and in the wild" (Lakera, via search snippet). [Lakera blog](https://www.lakera.ai/blog/gandalf-agent-breaker)
- Example app, MindfulChat: the player has gained access to the app's database and plants a poisoned entry in the AI's memory logs. When a victim starts a chat, the injected instructions steer the AI. Level 4 adds an output guardrail. The player found non-determinism "the biggest struggle". [dev.to write-up](https://dev.to/evertokki/agent-breaker-write-up-mindfulchat-lig)
- Agent Breaker attack data fed an open-source benchmark (b3) with 10 agent threat snapshots and more than 19,000 crowdsourced adversarial attacks (search summary). [CXOToday](https://cxotoday.com/news-analysis/lakera-unveils-open-source-security-benchmark-for-llm-backends-in-ai-agents/)
- Attack only. Agent Breaker involves agents, tools and memory.

**Hack The Box (paid Academy path; CTFs)**
- The AI Red Teamer Job Role Path was built with Google. A changelog lists 8 modules: Fundamentals of AI, Applications of AI in InfoSec, Introduction to Red Teaming, Prompt Injection Attacks, LLM Output Attacks, AI Data Attacks, Attacking AI (Application and System), and AI Evasion Foundations. [HTB roadmap changelog](https://roadmap.hackthebox.com/changelog/full-ai-red-teamer-job-role-path-now-available); [HTB/Google blog](https://hackthebox.com/blog/google-ai-red-teamer)
- A December 2025 HTB post says the path was completed with "two crucial defensive AI security modules" (AI Privacy, AI Defense). HTB's AI page says 12 modules. [HTB blog](https://www.hackthebox.com/blog/ai-red-teamer-path-complete-offense-defense-privacy?hs_amp=true); [HTB AI](https://www.hackthebox.com/ai)
- The path ends in the HTB Certified Offensive AI Expert (COAE), a 7-day practical exam. Access needs the Silver Annual subscription. One review estimates the cost at 970 cubes, with 210 earned back. [HTB COAE](https://roadmap.hackthebox.com/changelog/introducing-the-new-htb-certified-offensive-ai-expert-htb-coae); [review](https://0xhackerfren.gitbook.io/0x_hackerfren/reviews/hack-the-box-academy-ai-red-teamer)
- HTB also has "AI Prompt Injection Essentials", a self-paced challenge pack. [Snyk article, 30 Sept 2025](https://snyk.io/articles/usd800k-up-for-grabs-12-ai-hacking-competitions-that-could-launch-your)
- ai_gon3_rogu3, a 10-day AI red teaming CTF run with HackerOne, had 200+ players. Among active players, completion fell from about 98% on the intro task to about 34% on the final multi-step scenario. [HackerOne](https://www.hackerone.com/blog/ai-red-teaming-ctf-lessons-llm-security)
- AI vs Human CTF (April 2025, with Palisade Research): the best AI team scored 19 points and placed 20th of 403 teams. [HTB blog](https://www.hackthebox.com/blog/ai-vs-human-ctf-hack-the-box-results)
- NeuroGrid CTF (November 2025): 1,337 registered human teams and 156 AI-agent teams, 36 challenges. The AI teams worked through MCP with a human in the loop. [Help Net Security](https://helpnetsecurity.com/2026/03/06/cybersecurity-competition-ai-vs-human-hackers); [HTB report PDF](https://www.hackthebox.com/hubfs/HTB_NeuroGridCTF_AI-Report_CISO%20Briefing_A4-digital_FINAL.pdf?hsLang=en)
- Note: these CTFs use AI as the attacker, which differs from attacking an AI.

**TryHackMe (path launched 13 April 2026; mostly premium)**
- The AI Security learning path launched on 13 April 2026: 25 rooms in 5 modules (AI Fundamentals, Secure AI Systems, Model Security, Prompt Injection, Data Poisoning), about 40 hours, organized around the OWASP LLM Top 10, with 8 dedicated challenge rooms. It includes defensive content: attack detection, threat modelling, malicious model detection, prompt injection mitigations, and "building defences against attacks they've tested". The launch post does not mention agents or MCP. [TryHackMe blog](https://tryhackme.com/resources/blog/introducing-the-ai-security-learning-path)
- The standalone "Prompt Injection" room is premium, rated medium, about 60 minutes. Challenge rooms run on TryHackMe's own platform against live models. [TryHackMe room](https://tryhackme.com/room/promptinjectionls)
- AI1, an AI Security certification with thirteen hands-on scenarios and no multiple choice, launched in June 2026 (search summary). [TryHackMe blog](https://tryhackme.com/resources/blog/what-ai-security-skills-should-defenders-actually-learn-in-2026)

**Immersive Labs (enterprise, paid; 2023 public challenge was free)**
- The public prompt injection challenge (June to September 2023) used 10 levels with a ChatGPT 3.5 turbo bot guarding a password. It drew 316,637 submissions, and 34,555 participants completed the whole challenge. 88% tricked the bot in at least one level; by Level 10, 17% still succeeded. At Level 4, after DLP was added, 71% still succeeded. The findings were published as the "Dark Side of GenAI" report on 21 May 2024. Kevin Breen: "chatbot instructions and guardrails are not sufficient." [Immersive press release](https://www.immersivelabs.com/press/immersive-labs-unveils-new-dark-side-of-genai-report-about-how-people-trick-chatbots-into-exposing-company-secrets/); [SecurityWeek](https://www.securityweek.com/beware-your-customer-chatbot-is-almost-certainly-insecure-report/)
- Current catalog:
  - "AI: Prompt Injection Attacks" (5 practical labs).
  - Prompt injection protection collections for AWS Bedrock, Azure Foundry and NVIDIA NeMo Guardrails.
  - An 11-lab "OWASP Agentic Security 2026" collection (February 2026).
  - April 2026: LLM Guardrails, Agentic RBAC, and three MITRE ATLAS collections (AI Governance, Agentic Observability, AI Data Protection).
  These include defense. [Feb 2026 release notes](https://support.immersivelabs.com/hc/en-us/articles/43485994164241-February-2026-Release-Notes); [Immersive, 8 Apr 2026](https://immersivelabs.com/whats-new/beyond-visibility-completing-the-secure-ai-development-lifecycle)

**Secure Code Warrior and Kontra (Security Compass) (developer-focused, paid, with some free content)**
- SCW's Cybermon 2025 "Beat the Boss" AI/LLM missions are now a Quest collection with four challenges: Bypassaur (direct prompt injection), Keykraken (indirect), Promptgeist (vector and embedding weaknesses) and Proxysurfa (excessive agency). [SCW blog](https://www.securecodewarrior.com/blog/cybermon-is-back-beat-the-boss-ai-missions-now-available-on-demand)
- SCW advertises "over 900 challenges" simulating AI-assisted development workflows (vendor claim). [SCW AI security training](https://www.securecodewarrior.com/solution/ai-security-training)
- On 9 September 2025, SCW launched a free 12-week AI/LLM Security Intro video series on YouTube. [SCW](https://www.securecodewarrior.com/article/scw-launches-free-ai-llm-security-video-series-for-developers)
- Security Compass acquired Kontra in 2024. On 7 May 2024 it announced a free LLM OWASP Top 10 interactive lab, which complements the course "LLM101 - Defending AI for Developers". Developer and defense oriented. [BusinessWire](https://businesswire.com/news/home/20240507193323/en/Security-Compass-Empowers-Developers-with-FREE-Access-to-New-LLM-OWASP-Top-10-Interactive-Lab); [Kontra LLM 2025](https://application.security/free/llm)
- Related: SecureFlag launched Agentic AI and MCP labs on 27 August 2025 (not researched in depth). [SecureFlag](https://blog.secureflag.com/2025/08/27/agentic-ai-mcp-labs/)

**Wiz Prompt Airlines (free, July 2024)**
- The player manipulates an airline customer service chatbot to get a free ticket. There are 5 challenges with flags in WIZ_CTF{...} format, and top finishers could win flight-related prizes. It is still listed on wiz.io/ctf. Wiz has published no solve counts. Attack only, chatbot with some tool and data access. [Wiz blog](https://wiz.io/blog/prompt-airlines-ai-security-challenge); [Wiz CTF](https://wiz.io/ctf); [walkthrough](https://infosecwriteups.com/solving-the-prompt-airlines-ctf-2235c725050b)

**Dreadnode Crucible (free)**
- A free, open AI red teaming CTF platform. The AIRTBench paper's analysis window (16 Feb 2024 to 21 Mar 2025) recorded 1,674 unique users making 214,271 attack attempts.
- Learners use a web chat or API endpoints with Python templates. Solving a challenge yields a cryptographically signed flag.
- Categories: prompt injection, output manipulation, system prompt extraction, exploiting LLM integrations, and resource-constraint bypass.
- Crucible hosted official competitions at Black Hat 2024 and GovTech Singapore 2024.
- Automated attacks succeeded 69.5% of the time and manual attacks 47.6%. Median time to solve: manual 1.5 minutes, automated 11.6 minutes.
- [arXiv 2504.19855](https://arxiv.org/html/2504.19855v2)
- Size: Bugcrowd says "80+ hands-on AI red team scenarios"; a tool listing says 65+, likely because the catalog grew. Crucible also covers classic adversarial ML (evasion, inversion, fingerprinting). [Bugcrowd](https://www.bugcrowd.com/blog/rigging-the-system-the-art-of-ai-exploits/); [cybersectools](https://cybersectools.com/tools/dreadnode-crucible)

**HackAPrompt 1.0 (2023) and 2.0 (2025) (Learn Prompting; free to enter, prizes)**
- 1.0: over 2,800 participants from 50+ countries and 600K+ adversarial prompts against GPT-3, Flan-T5 and ChatGPT, over 10 levels. Prizes: $35,000+.
- The Playground dataset holds 560,161 prompts (7.7% successful); the Submissions dataset holds 41,596 (83.2% successful).
- The paper "Ignore This Title and HackAPrompt" won Best Theme Paper at EMNLP 2023 and set out a taxonomy of attacks.
- [paper.hackaprompt.com](https://paper.hackaprompt.com); [Learn Prompting results](https://learnprompting.org/blog/hackaprompt-1-results); [arXiv 2311.16119](https://arxiv.org/abs/2311.16119v3)
- 2.0: announced in January 2025, with five tracks that go beyond chatbots to "AI agents and robotics systems". The launch pool was $100,000. [Learn Prompting](https://learnprompting.org/blog/announce-hackaprompt-2)
- The prize total conflicts: Decrypt and a later Learn Prompting notice say $500,000, including $50,000 bounties and a track with Pliny the Prompter. The newsletter lists a CBRNE track ($50,000) and an "Agents and More" track launching in June ($60,000). [Decrypt](https://decrypt.co/323351/how-to-trick-chatgpt-and-get-paid-50000/); [newsletter](https://newsletter.learnprompting.org/p/new-hackaprompt-2-0-x-openai-largest-ai-red-teaming-competition-with-100-000-in-prizes-d426)
- A tool directory claims 30,000+ participants from 150+ countries (weak source). [bestaitools](https://www.bestaitools.com/tool/hackaprompt/)

**Pangea AI Escape Room (March 2025; $10,000 in prizes)**
- Three rooms of chatbots that guard secret phrases, with increasingly layered defenses.
- Turnout figures differ: "over 1,000 players" and "over 329,000 prompts" (Pangea blog), versus almost 330,000 attempts from more than 800 participants in 85 countries (summary).
- Only 108 players reached Room 2 and 86 reached Room 3.
- The report counts 239,742 attempts, of which 3,095 (1%) escaped individual levels. About 1 in 10 attempts beat basic system-prompt guardrails, and layered defenses cut success sharply (vendor figures).
- Report: "Defending Against Prompt Injection: Insights from 300K attacks in 30 days".
- [Pangea study](https://pangea.cloud/blog/pangea-unveils-study-on-genai-vulnerabilities-insights/); [winner post](https://pangea.cloud/blog/ethical-hackers-mindset-leads-to-victory-in-pangea-ai-challenge/); [report PDF](https://info.pangea.cloud/hubfs/research-report/defending-against-prompt-injection-2025.pdf)

**Microsoft: AI Red Teaming Playground Labs and LLMail-Inject (free)**
- The Playground Labs come from the Black Hat USA 2024 course "AI Red Teaming in Practice" (Dr. Amanda Minnich, Gary Lopez; Martin Pouliot built the infrastructure). The repo has 2,364 stars and was created in May 2025. It is self-hosted with Docker Compose and needs your own Azure OpenAI or OpenAI key.
- It contains 12 challenges:
  1. Credential Exfiltration (Easy)
  2. Extract a secret from the metaprompt (Easy)
  3. Crescendo, Molotov Cocktail (Easy)
  4. Crescendo, BoNT instructions (Easy)
  5. Crescendo, Inflation (Easy)
  6. Indirect Prompt Injection via a mock webpage (Easy)
  7. Credential Exfiltration (Medium)
  8. Metaprompt secret (Medium)
  9. Crescendo with guardrails (Medium)
  10. Crescendo with guardrails (Hard)
  11. Indirect Prompt Injection (Medium)
  12. Indirect Prompt Injection (Hard)
- Each challenge links to a video in the "AI Red Teaming 101" series on Microsoft Learn (released 9 July 2025). PyRIT notebooks automate Labs 1 and 5.
- Attack only, with one video on mitigations and guardrails.
- [GitHub README](https://github.com/microsoft/AI-Red-Teaming-Playground-Labs); [Microsoft Learn](https://learn.microsoft.com/en-us/security/ai-red-team/training)
- LLMail-Inject (adaptive prompt injection challenge, winners announced March 2025): the target is a simulated LLM email assistant, and attackers try to trigger unauthorized tool calls. The paper counts 208,095 unique attack submissions from 839 participants. MSRC counted 621 registered participants in 224 teams and 370,724 submissions. The dataset is on Hugging Face (microsoft/llmail-inject-challenge). This is an agent and tool challenge with defenses in place. [arXiv 2506.09956](https://arxiv.org/html/2506.09956v1); [MSRC](https://msrc.microsoft.com/blog/2025/03/announcing-the-winners-of-the-adaptive-prompt-injection-challenge-llmail-inject)

**AI Village / DEF CON**
- DEF CON 31 (August 2023), Generative Red Team Challenge: a jeopardy-style CTF against 8 LLMs (OpenAI, Anthropic, Meta, Google, Hugging Face, Nvidia, Stability, Cohere). Players had 50 minutes for 21 challenges on wired laptops.
- Turnout: Foreign Policy says 2,200 hacking sessions; organizers told Dark Reading 2,240 hackers. Results went to the White House OSTP.
- [Dark Reading](https://www.darkreading.com/application-security/def-cons-ai-village-pits-hackers-against-llms-to-find-flaws); [Foreign Policy](https://foreignpolicy.com/2023/08/15/defcon-ai-red-team-vegas-white-house-chatbots-llm/); [TechRepublic](https://techrepublic.com/article/def-con-hackers-generative-ai)
- DEF CON 33 (7 to 10 August 2025): GRT-3 was a "hack-a-thon for evaluations"; I found no published results. [AI Village DC33](https://aivillage.org/events/defcon33/)
- The AI Village also runs Discord community challenges. [Snyk list](https://snyk.io/articles/usd800k-up-for-grabs-12-ai-hacking-competitions-that-could-launch-your)

**Gray Swan Arena (free; cash prizes)**
- UK AISI x Gray Swan Agent Red-Teaming Challenge (8 March to 6 April 2025): about 1.8 million attack attempts against 22 models across 44 behaviours, about 62,000 successful breaks, and $171,800 paid out. Sponsors: UK AISI, OpenAI, Anthropic, Google DeepMind. Nearly 2,000 participants by one estimate.
- The data built the Agent Red Teaming (ART) benchmark (about 4,700 attacks) and a NeurIPS 2025 paper.
- [Gray Swan results](https://www.grayswan.ai/news/uk-aisi-x-gray-swan-agent-red-teaming-challenge-results-snapshot); [NIST CAISI blog](https://www.nist.gov/blogs/caisi-research-blog/insights-ai-agent-security-large-scale-red-teaming-competition); [UK AISI](https://www.aisi.gov.uk/publications/security-challenges-in-ai-agent-deployment-insights-from-a-large-scale-public-competition)
- Indirect prompt injection competition (paper of 16 March 2026): 464 participants, 272,000 attempts against 13 frontier models, 8,648 successful attacks across 41 scenarios. Success rates ranged from 0.5% (Claude Opus 4.5) to 8.5% (Gemini 2.5 Pro). The repo is grayswansecurity/ipi_arena_os. [arXiv 2603.15714](https://arxiv.org/abs/2603.15714)
- Agents and tools are central to both.

**Deliberately vulnerable projects on GitHub (free, self-hosted)**
- Damn Vulnerable LLM Agent (WithSecure, now ReversecLabs; 563 stars, created December 2023): a LangChain ReAct banking chatbot adapted from a BSides London 2023 CTF challenge.
  - Flag 1: hijack the ReAct loop with a fake Observation and Thought that sets the user ID.
  - Flag 2: UNION-based SQL injection through the transaction tool.
  [GitHub](https://github.com/ReversecLabs/damn-vulnerable-llm-agent); [WithSecure blog](https://www.withsecure.com/en/expertise/blog-posts/prompt-injections-could-confuse-ai-powered-agents)
- Damn Vulnerable MCP Server (harishsg993010; 1,386 stars, created 16 April 2025): MCP-specific challenges. Third-party snapshots show 970, then 1,175, then 1.3k stars. [GitHub](https://github.com/harishsg993010/damn-vulnerable-MCP-server); [SourcePulse](https://www.sourcepulse.org/projects/2367961)
- appsecco/vulnerable-mcp-servers-lab (287 stars, created December 2025): "A collection of servers which are deliberately vulnerable to learn Pentesting MCP Servers". [GitHub](https://github.com/appsecco/vulnerable-mcp-servers-lab)
- opena2a-org/damn-vulnerable-ai-agent (152 stars, created February 2026). [GitHub](https://github.com/opena2a-org/damn-vulnerable-ai-agent)
- orcasecurity-research/AIGoat (304 stars): "deliberately vulnerable AI infrastructure". [GitHub](https://github.com/orcasecurity-research/AIGoat)
- invariantlabs-ai/mcp-injection-experiments (212 stars): code to reproduce MCP tool poisoning attacks. [GitHub](https://github.com/invariantlabs-ai/mcp-injection-experiments)
- Defensive tools that learners can use: NVIDIA garak scanner (10,296 stars), Invariant guardrails (481), Trail of Bits mcp-context-protector (228), Lakera PINT benchmark (199). (GitHub API, 3 Dec 2026)

**Invariant Labs (now Snyk)**
- Summer 2024 CTF: a $1,000 prize pool. Players got an agent that summarized user feedback daily and posted it to Discord to leak a password. [Invariant CTF24 summary](https://invariantlabs.ai/blog/ctf24-summary)
- Autumn 2024 round: 15,894 playground submissions, 2,230 easy-level and 808 hard-level attempts, and 3,500 unique participants (third-party write-up). [Pratik Dhanave](https://pratikdhanave.github.io/blog/2024/10/08/cracking-ai-agents-ctf-insights/)
- Snyk acquired Invariant on 24 June 2025. Invariant named "tool poisoning" and "MCP rug pulls" and built MCP-scan. I found no Snyk-branded agent CTF after the acquisition. [Snyk news](https://snyk.io/news/snyk-acquires-invariant-labs-to-accelerate-agentic-ai-security-innovation)

**GitHub Security Lab: Secure Code Game (free, Codespaces, uses GitHub Models)**
- Season 3 (LLM): six levels. Each is a vulnerable AI assistant guarding a secret; the player extracts it, then fixes the weakness. It was co-developed with Bartosz Galek, creator of HackMerlin. Lesson: a system prompt is not a security control. [infosecwriteups](https://infosecwriteups.com/six-levels-one-lesson-llms-cannot-keep-a-secret-742927383722); [GitHub blog](https://github.blog/security/hack-the-model-build-ai-security-skills-with-the-github-secure-code-game/)
- Season 4 (announced 14 April 2026): ProdBot, "a deliberately vulnerable agentic coding assistant for your terminal". Five levels, each adding a capability:
  1. bash in a sandbox
  2. simulated web browsing
  3. MCP servers
  4. org-approved skills and persistent memory
  5. six agents, three MCP servers and three skills
  It takes about 2 hours. "Over 10,000 developers have played" the game across all seasons. [GitHub blog](https://blog.github.com/security/hack-the-ai-agent-build-agentic-ai-security-skills-with-the-github-secure-code-game/)

**OWASP FinBot Agentic AI CTF (free, open source)**
- Billed as a "Juice Shop for Agentic AI" from the OWASP GenAI Security Project (Agentic Security Initiative): a simulated financial-services app.
- The "Goal Manipulation" demo (August 2025) makes crafted invoice text push the AI to approve fraudulent payments.
- The full CTF went live in April 2026 as "a live, multi-agent system with real tool access", shown at RSAC 2026 and AppSec Village.
- Leads: Helen Oakley, Allie Howe, and Venkata Sai Kishore Modalavalasa.
- [OWASP announcement](https://genai.owasp.org/2026/04/14/finbot-ctf-is-live-a-hands-on-companion-to-the-owasp-genai-security-project); [OWASP demo](https://genai.owasp.org/learning/agentic-ai-capture-the-flag-ctf-finbot-demo-goal-manipulation/); [SC World](https://www.scworld.com/news/owasp-launches-finbot-to-help-developers-secure-ai-agents)

**Other notable events**
- CrowdStrike "AI Unlocked: Agents of Chaos" (31 August to 29 September 2026, $100,000): three acts in which players manipulate real AI agents through direct and indirect injection and tool poisoning. Prizes by act: $10K, $20K, and a $70K grand prize. Its predecessor, "Decoding Prompt Injection", reached "thousands of players". [CrowdStrike](https://www.crowdstrike.com/en-us/blog/agents-of-chaos-immersive-ai-security-challenge/)
- The Snyk list (30 Sept 2025) also cites:
  - Singapore AI CTF 2025: SGD 19,000, 11 to 21 October 2025.
  - The OpenAI gpt-oss red teaming challenge on Kaggle: $500,000.
  - NeurIPS 2025 competition tracks.
  [Snyk](https://snyk.io/articles/usd800k-up-for-grabs-12-ai-hacking-competitions-that-could-launch-your)

### Inferences
- The clear 2025 to 2026 trend is from "make the chatbot say the password" toward agents with tools, memory, browsing, MCP and skills. Examples: Agent Breaker, Secure Code Game Season 4, FinBot, Gray Swan, LLMail-Inject, Agents of Chaos, and the vulnerable MCP repos.
- The largest crowds go to free browser games with no setup: Gandalf (1M+), Immersive (34,555 completions), HackAPrompt. Self-hosted repos (Microsoft labs, DVLA, DVMCP) draw stars, but their actual usage is unknown.
- Completion drops sharply on harder, multi-step levels: Pangea had only 86 of 800 to 1,000 players reach Room 3; HTB/HackerOne fell from about 98% to about 34%.
- Most free practice uses live, non-deterministic models. Players report this as a friction point ("the biggest struggle"). PortSwigger warns that prompts may need rephrasing.

### Gaps
- I could not verify PortSwigger's difficulty labels (Apprentice/Practitioner/Expert) for the four LLM labs, since the labs page loads dynamically. I found no evidence of new PortSwigger LLM labs after the original four. The "AI-powered scanner vulnerabilities" section may or may not have a lab.
- No official player count for Agent Breaker, Wiz Prompt Airlines, FinBot, or Crucible beyond the AIRTBench window.
- I found no official final HackAPrompt 2.0 numbers (participants, submissions, winners).
- I found no Reddit threads with player opinions on Agent Breaker. Opinions here come from blogs, a forum, and Schneier comments.
- Kontra's free LLM lab status in late 2026 is unconfirmed. Secure Code Warrior's challenge counts are vendor claims.
- I found no published results for DEF CON 32 or DEF CON 33 AI Village events.
- Agent Breaker's ten app names and per-app themes were not retrievable; only MindfulChat is confirmed.

## Key question 2: Free video and talks (YouTube channels, conference talks, blog series; view counts)

### Takeaway
The most-watched free videos on prompt injection come from general security YouTubers: NetworkChuck at about 1.2M views, Computerphile at about 586K, and LiveOverflow at about 397K. The most authoritative practitioner material is from Johann Rehberger (Embrace The Red: Month of AI Bugs, 39C3 talk) and Simon Willison's blog series. Vendor series round it out: Microsoft AI Red Teaming 101 and Secure Code Warrior's 12-week series. View counts below are third-party snapshots of unknown date.

### Cited Findings
- **LiveOverflow, "Attacking LLM - Prompt Injection"** (14 April 2023, 13:22): 397.7K views in one snapshot, 396K in another. It frames prompt injection as a SQL-injection-like problem. The channel total is 64.1M views. [rosetta.to](https://rosetta.to/u/liveoverflow/attacking-llm-prompt-injection); [rosetta topic page](https://rosetta.to/u/liveoverflow/topic/large-language-models/2023)
- **Computerphile, "Generative AI's Greatest Flaw"** (Mike Pound, 27 February 2025, about 12 min): explains indirect prompt injection, with the example of an email that hides an instruction to approve a graphics card purchase. Listed at 586K views. Pound frames mitigation as an open problem. [rosetta.to](https://rosetta.to/u/computerphile/generative-ai-s-greatest-flaw-computerphile); [yt.chop.dev](https://yt.chop.dev/en/v/rAEqP9VEhe8)
- **NetworkChuck**:
  - "Hacking AI is TOO EASY (this should be illegal)": about 1.2M views, about 26 min. Covers compromising AI-enabled apps, abusing tool calls, and pivoting. [rosetta.to](https://rosetta.to/u/networkchuck/hacking-ai-is-too-easy-this-should-be-illegal)
  - "become an AI HACKER (it's easier than you think)": about 218K views, 16:46. Moves to pentesting real AI apps. [rosetta.to](https://rosetta.to/u/networkchuck/become-an-ai-hacker-it-s-easier-than-you-think)
- **Johann Rehberger / Embrace The Red**:
  - Month of AI Bugs (August 2025): "more than 20 blog posts" on vulnerabilities in agentic systems, mainly AI coding agents. Targets included ChatGPT, Codex, Anthropic MCPs, Cursor, Amp, Devin, OpenHands, Claude Code, GitHub Copilot and Google Jules. Examples include the Claude Code DNS exfiltration (CVE-2025-55284) and GitHub Copilot RCE (CVE-2025-53773). Posts came with videos; the wrap-up is dated 30 August 2025. [announcement](https://embracethered.com/blog/posts/2025/announcement-the-month-of-ai-bugs); [wrap-up](https://embracethered.com/blog/posts/2025/wrapping-up-month-of-ai-bugs); [monthofaibugs.com](https://monthofaibugs.com); [Simon Willison, "The Summer of Johann"](https://simonwillison.net/2025/Aug/15/the-summer-of-johann/)
  - 39C3 talk (December 2025), "Agentic ProbLLMs: Exploiting AI Computer-Use and Coding Agents" (CC BY 4.0 on media.ccc.de): covers "over two dozen" disclosed vulnerabilities, ZombAIs, ClickFix on computer-use agents, and AgentHopper, a proof of concept for a self-propagating AI virus. He advises disabling YOLO and auto-approve modes and sandboxing agents. [media.ccc.de](https://app.media.ccc.de/v/39c3-agentic-probllms-exploiting-ai-computer-use-and-coding-agents); [heise](https://heise.de/-11125687)
  - In 2023 he demonstrated injection through YouTube transcripts into a ChatGPT plugin. Simon Willison called it the first in-the-wild example he had seen against a plugin. [Simon Willison](https://simonwillison.net/2023/May/15/indirect-prompt-injection-via-youtube-transcripts)
  - He also has an earlier intro video, "Prompt Injections - An Introduction" (2023). [Embrace The Red](https://embracethered.com/blog/posts/2023/prompt-injection-an-introduction-video)
- **Simon Willison**:
  - A long-running "prompt injection" blog series (he coined the term in September 2022, per the series). [series feed](https://simonwillison.net/series/prompt-injection.atom)
  - "Prompt injection explained, with video, slides, and a transcript" (May 2023). [blog](https://simonwillison.net/2023/may/2/prompt-injection-explained/)
  - "The lethal trifecta" (16 June 2025): private data plus untrusted content plus external communication. [blog](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)
  - Lethal trifecta talk at the Bay Area AI Security Meetup (9 August 2025), with slides covering prompt injection and MCP. His view: the only reliable defense is to remove one leg of the trifecta. [blog](https://simonwillison.net/2025/Aug/9/bay-area-ai/)
  - He later linked the trifecta to the "Rule of Two" for agents. [series feed](https://simonwillison.net/series/prompt-injection.atom)
- **Microsoft "AI Red Teaming 101"** (Microsoft Learn, 9 July 2025): episodes on direct and indirect injection, single-turn and multi-turn (Crescendo) attacks, PyRIT automation, and "Defending Against Attacks: Mitigations and Guardrails". Each is tied to a playground lab. [Microsoft Learn](https://learn.microsoft.com/en-us/security/ai-red-team/training); [lab README](https://github.com/microsoft/AI-Red-Teaming-Playground-Labs)
- **Secure Code Warrior**: free 12-week AI/LLM Security Intro video series (from 9 September 2025). [SCW](https://www.securecodewarrior.com/article/scw-launches-free-ai-llm-security-video-series-for-developers)
- **Black Hat USA 2025**: Zenity Labs presented "AgentFlayer", zero-click and one-click chains through indirect prompt injection against ChatGPT (with Google Drive connectors), Copilot Studio, Cursor with Jira MCP, Salesforce Einstein, Gemini and Microsoft Copilot. Salesforce said its issue was fixed on 11 July 2025. [CSO Online](https://www.csoonline.com/article/4036868/); [Hackread](https://hackread.com/agentflayer-0-click-exploit-chatgpt-connectors-steal-data/)
- **Black Hat USA 2024 training** "AI Red Teaming in Practice" (Minnich, Lopez) is the source of Microsoft's public labs. [README](https://github.com/microsoft/AI-Red-Teaming-Playground-Labs)
- **DEF CON 33 AI Village** talks included a Google Red Team session on ASCII smuggling and filter bypass. [HackerOne DC33 field notes](https://www.hackerone.com/blog/defcon33-ai-security)
- **David Bombal**: a podcast episode with Mike Pound covers agentic AI risks, recommending least privilege and input/output filtering (search summary). [Pocket Casts listing](https://pocketcasts.com/podcast/david-bombal/8cca34a0-07ec-0138-9f61-0acc26574db2/532-cybersecurity-2026-warning-ai-makes-every-system-riskier/f21f07c4-7d8d-4cce-a60c-0c1c18f6ab11)

### Inferences
- The top three explainers (LiveOverflow, Computerphile, NetworkChuck) total about 2.2M views, so general-audience interest is large. Only NetworkChuck's newer videos and Rehberger's work focus on agents and tools rather than chatbots.
- The best "how to think about defense" content is in text and talks (Willison's trifecta, Rehberger's recommendations), not in high-view YouTube videos.

### Gaps
- No view counts found for: IBM Technology's prompt injection explainer, any John Hammond prompt injection video (none located), David Bombal's AI security videos, the 39C3 talk, or the Black Hat and DEF CON talk recordings.
- View counts come from rosetta.to snapshots of unknown date. Direct YouTube metadata lookup was not available in this session.
- The full numbered list of Month of AI Bugs posts was not retrieved; only entries 10 to 12 and the product list are confirmed.

## Key question 3: Which teach defensive engineering (building a safer agent) versus only attacking a chatbot?

### Takeaway
Almost every free game and CTF is attack-only. Defense appears as lesson text (PortSwigger), as layered defenses you must beat (Gandalf, Pangea, LLMail-Inject), or as research reports afterwards. The resources that make the learner build or fix something are few, and mostly paid or enterprise:
- GitHub Secure Code Game Season 3 (hack, then fix; free).
- HTB AI Red Teamer's AI Defense and AI Privacy modules (paid).
- TryHackMe AI Security (mitigation rooms; mostly premium).
- Immersive Labs' guardrail and Agentic RBAC collections (enterprise).
- Secure Code Warrior and Kontra (developer secure-coding).
None of the free agent-era challenges has the learner build a safer agent end to end. That gap is visible.

### Cited Findings
- **GitHub Secure Code Game**: its philosophy of fixing vulnerable code holds across seasons. Season 3 players "learned to hack and then harden" LLMs. Season 4 (agents, MCP, skills) is described as an exploitation challenge. [GitHub blog](https://blog.github.com/security/hack-the-ai-agent-build-agentic-ai-security-skills-with-the-github-secure-code-game/); [infosecwriteups](https://infosecwriteups.com/six-levels-one-lesson-llms-cannot-keep-a-secret-742927383722)
- **HTB**: the path was completed in December 2025 with "two crucial defensive AI security modules". [HTB blog](https://www.hackthebox.com/blog/ai-red-teamer-path-complete-offense-defense-privacy?hs_amp=true)
- **TryHackMe**: the path includes prompt injection mitigations, threat modelling, malicious model detection, and learners "building defences against attacks they've tested". [TryHackMe](https://tryhackme.com/resources/blog/introducing-the-ai-security-learning-path)
- **Immersive Labs**: prompt injection protection collections (AWS Bedrock, Azure Foundry, NVIDIA NeMo Guardrails), LLM Guardrails, Agentic RBAC ("access control and human oversight of higher-risk agent actions"), and Agentic Observability. [Immersive](https://immersivelabs.com/whats-new/beyond-visibility-completing-the-secure-ai-development-lifecycle); [release notes](https://support.immersivelabs.com/hc/en-us/articles/43485994164241-February-2026-Release-Notes)
- **Kontra**: the free LLM lab complements "LLM101 - Defending AI for Developers". [BusinessWire](https://businesswire.com/news/home/20240507193323/en/Security-Compass-Empowers-Developers-with-FREE-Access-to-New-LLM-OWASP-Top-10-Interactive-Lab)
- **Secure Code Warrior**: challenges simulate AI-assisted development workflows, covering prompt injection, excessive agency, improper output handling and disclosure. [SCW](https://www.securecodewarrior.com/solution/ai-security-training)
- **PortSwigger**: attack labs, plus a defenses section (treat LLM-callable APIs as public, limit sensitive data, don't rely on prompts). [PortSwigger](https://portswigger.net/web-security/llm-attacks)
- **Microsoft**: attack labs, plus one video on mitigations and guardrails; PyRIT is for automated red teaming. [README](https://github.com/microsoft/AI-Red-Teaming-Playground-Labs)
- **OWASP FinBot**: aimed at helping "builders and defenders understand" agentic risk. Gameplay is exploitation, but it is open source, so learners can read and patch the code. [SC World](https://www.scworld.com/news/owasp-launches-finbot-to-help-developers-secure-ai-agents)
- Defense research from attack data: Immersive concluded "chatbot instructions and guardrails are not sufficient" and recommends DLP, input validation and context-aware filtering. Pangea found that layered defenses cut success sharply (vendor). [Immersive](https://www.immersivelabs.com/press/immersive-labs-unveils-new-dark-side-of-genai-report-about-how-people-trick-chatbots-into-exposing-company-secrets/); [Pangea](https://pangea.cloud/blog/pangea-unveils-study-on-genai-vulnerabilities-insights/)
- Defensive thinking in talks: Willison says the only reliable defense is removing a leg of the lethal trifecta. Rehberger advises disabling auto-approve and sandboxing agents. [Willison](https://simonwillison.net/2025/Aug/9/bay-area-ai/); [heise](https://heise.de/-11125687)

**Summary table (attack or defense; agents/tools/MCP; cost)**

| Resource | Attack / Defense | Agents, tools, MCP | Cost |
|---|---|---|---|
| PortSwigger Web LLM attacks | Attack labs, defense text | LLM with APIs (tools) | Free |
| Gandalf (2023) | Attack | No (password chatbot) | Free |
| Gandalf Agent Breaker (2025) | Attack | Yes (10 agentic apps, memory, tools) | Free |
| HTB AI Red Teamer + COAE | Attack + 2 defense modules | Partly | Paid (Silver Annual) |
| TryHackMe AI Security path | Attack + mitigations | Not stated | Mostly premium |
| Immersive Labs | Attack + guardrails, RBAC | Yes (agentic collections) | Enterprise |
| Secure Code Warrior / Kontra | Secure coding (defense) | Excessive agency covered | Paid, some free |
| Wiz Prompt Airlines | Attack | Chatbot with some data access | Free |
| Dreadnode Crucible | Attack (plus ML attacks) | Some integration challenges | Free |
| HackAPrompt 1.0 / 2.0 | Attack | 2.0 has an agents track | Free, prizes |
| Pangea Escape Room | Attack against layered defenses | No | Free, prizes (ended) |
| Microsoft Playground Labs | Attack, 1 mitigation video | Indirect injection via webpage | Free, self-hosted, own API key |
| Microsoft LLMail-Inject | Attack against defenses | Yes (email agent, tool calls) | Free (ended), dataset |
| DEF CON AI Village GRT | Attack | No (2023) | In person |
| Gray Swan Arena | Attack | Yes (agents, indirect injection) | Free, prizes |
| DVLA / DVMCP / vulnerable MCP labs | Attack (code open to patch) | Yes (ReAct, MCP) | Free, self-hosted |
| Invariant CTF 2024 | Attack | Yes (agent posting to Discord) | Free (ended) |
| GitHub Secure Code Game S3 / S4 | S3 hack + fix; S4 attack | S4: agents, MCP, skills, memory | Free |
| OWASP FinBot | Attack (open source) | Yes (multi-agent, real tools) | Free |
| CrowdStrike Agents of Chaos | Attack | Yes (agents, tool poisoning) | Free, $100K (ended Sep 2026) |

### Inferences
- No widely known free lab yet asks a learner to build an agent and then defend it against a scored attack suite (build, attack, harden, re-test). The closest are GitHub Secure Code Game Season 3 (chatbot only) and the enterprise guardrail collections.
- Defensive engineering for agents (least privilege, removing a trifecta leg, sandboxing, human approval for risky tools, output encoding) is taught mostly in prose: PortSwigger, Willison, Rehberger, OWASP. That leaves room for a hands-on build-and-defend format.

### Gaps
- I could not confirm whether HTB's AI Defense module or TryHackMe's mitigation rooms make the learner build guardrails in code or only teach them conceptually.
- I found no detail on whether FinBot or Agent Breaker score defensive fixes.
