# Competitive Analysis: Anthropic / Claude Enterprise Offerings (March 2026)

> Research date: March 20, 2026
> Purpose: Competitive intelligence for "OK" -- a self-organizing AI institutional memory system

---

## 1. What Anthropic Offers Enterprises Now

### Product Portfolio (as of March 2026)

Anthropic has rapidly expanded from a single-model API company into a multi-product enterprise platform. The current product lineup:

| Product | Description | Target User |
|---------|-------------|-------------|
| **Claude.ai (Free)** | Basic chatbot access | Individuals |
| **Claude Pro** | $20/mo, higher usage limits | Power users |
| **Claude Max** | $100-$200/mo, highest individual limits | Heavy individual users |
| **Claude Team** | $25/user/mo standard seat, $150/user/mo premium seat (min 5 users) | Growing companies (5-100 users) |
| **Claude Enterprise** | ~$60/seat + usage-based billing (min ~70 users), negotiated contracts | Large organizations |
| **Claude Code** | AI coding agent (included in premium/enterprise seats) | Developers |
| **Claude Cowork** | AI productivity agent for knowledge workers (research preview, launched Jan 2026) | Non-technical enterprise users |
| **Anthropic API** | Developer platform with all model access | Developers building on Claude |

### Claude Enterprise Features

- **500K context window** (standard), **1M tokens in beta** (Opus 4.6) -- enough to process ~2,500 pages in a single session
- **SSO/SAML**, **SCIM provisioning**, **domain capture**
- **Admin controls** for managing connectors, plugins, and user access
- **Spend controls** at organization and individual user levels
- **Usage-based billing** -- no hard caps on consumption; organizations set optional spending caps
- **Audit logging** and **data retention controls**
- **Private plugin marketplace** -- enterprises can build/curate internal plugins
- **Connectors Directory** -- 50+ MCP-powered integrations (Gmail, Slack, Notion, Asana, Figma, Google Drive, DocuSign, FactSet, etc.)
- **Custom connectors** via MCP server URLs for proprietary internal tools
- **Memory** -- persistent context across conversations (rolled out to Enterprise in Sept 2025)
- **Projects** -- shared workspaces with knowledge bases, custom instructions, and team collaboration
- **RAG-enhanced Projects** -- when knowledge exceeds context limits, automatic RAG mode expands capacity up to 10x

### Claude Cowork (Launched Jan 2026 -- Research Preview)

This is Anthropic's play to expand beyond developers into general knowledge work:
- Multi-step workflow execution without programming knowledge
- Plugin-based agent customization for departments (HR, finance, legal, engineering, design, operations)
- Cross-app workflows (e.g., between Excel and PowerPoint)
- Private plugin marketplaces with admin controls
- OpenTelemetry monitoring for enterprise observability
- 10+ department-specific plugins and 12 new MCP connectors added in Feb 2026
- **Key positioning**: "Describe an outcome, step away, and come back to finished work"

### Claude Code

- AI coding agent with $2.5B+ annualized revenue as of Feb 2026
- Enterprise use now represents over half of all Claude Code revenue
- Business subscriptions quadrupled since start of 2026
- Agent teams feature: multiple AI agents coordinate autonomously on coding projects

Sources:
- [VentureBeat: Claude Cowork coming for the enterprise](https://venturebeat.com/orchestration/anthropic-says-claude-code-transformed-programming-now-claude-cowork-is)
- [TechCrunch: Enterprise agents with plugins](https://techcrunch.com/2026/02/24/anthropic-launches-new-push-for-enterprise-agents-with-plugins-for-finance-engineering-and-design/)
- [Claude Enterprise pricing page](https://claude.com/pricing/enterprise)
- [Trew Knowledge: Anthropic expands Claude apps](https://trewknowledge.com/2026/01/30/ai-this-week-anthropic-expands-claude-apps-enterprise-reports-major-gains/)

---

## 2. Anthropic's Approach to Organizational Knowledge

### Memory System (Launched Sept 2025)

Anthropic's memory feature is a **personal/project-scoped memory**, NOT an organizational knowledge management system. Critical distinction for OK's positioning.

**How it works:**
- **Memory Summary**: Claude automatically synthesizes conversations and creates a synthesis of key insights across chat history. Updates every 24 hours.
- **Project Memory**: Each project maintains its own separate memory space with a dedicated project summary.
- **Architecture**: File-based approach using Markdown files (CLAUDE.md), NOT vector databases or knowledge graphs. Transparent and portable.
- **Hierarchical structure**: Organization-level policies > Project-level standards > User-level preferences

**What Claude remembers:**
- User's role, projects, professional context
- Communication and working style preferences
- Technical and coding style preferences
- Project details and ongoing work

**What Claude does NOT do (important for OK's differentiation):**
- Does NOT build a shared organizational knowledge graph
- Does NOT automatically index company documents, wikis, or repositories
- Does NOT learn organizational processes, tribal knowledge, or institutional memory autonomously
- Does NOT connect to and unify data across enterprise systems automatically
- Does NOT provide enterprise search across organizational knowledge
- Memory is per-user or per-project, NOT truly organizational in scope

**Enterprise controls:**
- Owners can disable memory organization-wide (immediately deletes all synthesis data)
- Chat summaries follow data retention policies
- Memory stored with encryption at rest
- Incognito mode available (excluded from memory entirely)

### Memory API Tool for Developers (memory_20250818)

Anthropic offers a **client-side memory tool** for developers building on the API:
- Enables persistent cross-session memory via a file directory system
- Supports 6 operations: view, create, str_replace, insert, delete, rename
- **Client-side**: Developer controls where/how data is stored (not managed by Anthropic)
- Designed for just-in-time context retrieval in agentic workflows
- Works with Context Editing and Compaction for long-running workflows
- Available on all current Claude models (Opus 4.6, Sonnet 4.6, Haiku 4.5, etc.)

**Key limitation**: This is a development primitive, not a turnkey enterprise knowledge management solution. Organizations must build their own knowledge management logic on top of it.

### Projects as Knowledge Bases

Claude Projects function as lightweight, scoped knowledge bases:
- Upload documents (PDF, DOCX, CSV, TXT, HTML, etc.) up to 30MB each
- Custom instructions loaded at start of every conversation
- 200K token standard context, up to 1M tokens for enterprise
- RAG mode auto-activates when knowledge exceeds context limits (up to 10x capacity expansion)
- Shareable across Team/Enterprise plan members

**Limitation**: Projects are conversation-oriented containers, not self-organizing knowledge systems. They require manual curation and don't grow or restructure automatically.

### Knowledge Graph Memory via MCP

Anthropic has released a **Knowledge Graph Memory MCP Server** as an open-source reference:
- Stores entities and relationships (not just embeddings)
- Uses client-server architecture
- Primarily designed for developer experimentation, NOT a production enterprise KM system
- Community-driven extensions exist (Neo4j integration, visualization tools, etc.)

Sources:
- [Claude Help Center: Memory](https://support.claude.com/en/articles/11817273-use-claude-s-chat-search-and-memory-to-build-on-previous-context)
- [Memory Tool API Docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)
- [VentureBeat: Memory for Team and Enterprise](https://venturebeat.com/ai/anthropic-adds-memory-to-claude-team-and-enterprise-incognito-for-all)
- [SiliconANGLE: Claude memory for interactions](https://siliconangle.com/2025/09/11/anthropic-lets-claude-remember-previous-interactions-streamline-work/)
- [MacRumors: Automatic memory for Pro/Max](https://www.macrumors.com/2025/10/23/anthropic-automatic-memory-claude/)
- [Knowledge Graph Memory MCP Server](https://www.pulsemcp.com/servers/modelcontextprotocol-knowledge-graph-memory)

---

## 3. Anthropic's Enterprise Strategy -- Revenue & Market Position

### Financial Position (as of March 2026)

| Metric | Value |
|--------|-------|
| **Annualized revenue** | ~$19B (March 2026) |
| **Revenue growth trajectory** | $1B (Dec 2024) -> $4B (Jul 2025) -> $9B (Dec 2025) -> $14B (Feb 2026) -> $19B (Mar 2026) |
| **Year-over-year growth** | ~10x sustained for 3 consecutive years |
| **Enterprise revenue share** | ~80% of total (~$15B annualized from enterprise) |
| **Latest valuation** | $380B post-money (Series G, Feb 2026) |
| **Latest funding** | $30B Series G led by GIC and Coatue (Feb 2026) |
| **Claude Code run-rate revenue** | $2.5B+ |

### Enterprise Customer Metrics

| Metric | Value |
|--------|-------|
| **Total business customers** | 300,000+ |
| **Customers spending >$100K/year** | Grown 7x in past year |
| **Customers spending >$1M/year** | 500+ (up from ~12 two years ago) |
| **Fortune 10 adoption** | 8 of 10 are Claude customers |
| **Share of first-time AI spending** | 73% of companies buying AI tools for the first time choose Anthropic (per Ramp data) |

### Competitive Position vs. OpenAI

| Metric | Anthropic | OpenAI |
|--------|-----------|--------|
| **Total annualized revenue** | ~$19B | ~$25B |
| **Enterprise revenue** | ~$15B (~80% of total) | ~$10B (~40% of total) |
| **First-time enterprise AI spend share** | 73% | 27% |
| **Revenue growth rate** | Faster (may surpass OpenAI by mid-2026) | Slowing relative to Anthropic |

**Key insight**: While OpenAI has more total revenue, Anthropic is winning the enterprise segment and capturing the majority of new enterprise AI spending. Epoch AI projects Anthropic could surpass OpenAI in total revenue by mid-2026.

### Strategic Partnerships

- **Snowflake**: $200M multi-year partnership making Claude available to 12,600 global customers via Anthropic Marketplace
- **Amazon/AWS**: Deep integration via Amazon Bedrock; AWS is a major investor
- **Google Cloud**: Claude available via Google Cloud, Anthropic presenting at Google Cloud Next 2026
- **Claude Partner Network**: $100M commitment for 2026 to support partners helping enterprises adopt Claude

Sources:
- [Bloomberg: Anthropic nears $20B revenue run rate](https://www.bloomberg.com/news/articles/2026-03-03/anthropic-nears-20-billion-revenue-run-rate-amid-pentagon-feud)
- [Axios: Anthropic turns tables on OpenAI in enterprise revenue](https://www.axios.com/2026/03/18/ai-enterprise-revenue-anthropic-openai)
- [Epoch AI: Anthropic could surpass OpenAI by mid-2026](https://epoch.ai/data-insights/anthropic-openai-revenue)
- [Anthropic Series G announcement](https://www.anthropic.com/news/anthropic-raises-30-billion-series-g-funding-380-billion-post-money-valuation)
- [TechCrunch: Anthropic raises $30B](https://techcrunch.com/2026/02/12/anthropic-raises-another-30-billion-in-series-g-with-a-new-value-of-380-billion/)
- [Quartz: Anthropic is having a huge 2026](https://qz.com/anthropic-claude-ai-business-revenue-pentagon-openai-chatgpt)
- [PM Insights: Anthropic approaches $7B run rate](https://www.pminsights.com/insights/anthropic-approaches-7b-run-rate-in-2025-outpaces-openai)
- [Sacra: Anthropic revenue and valuation](https://sacra.com/c/anthropic/)

---

## 4. Anthropic's Strengths

### Model Quality
- **Claude Opus 4.6** consistently rated among the top-performing LLMs for reasoning, analysis, and coding
- **1M token context window** (GA at standard pricing as of March 2026) -- enables processing of entire corporate document libraries in a single session
- 76-90% retrieval accuracy at full 1M token depth (MRCR v2 benchmark)
- **14.5-hour task completion time horizon** for agentic workflows
- Exceptional document comprehension for legal contracts, financial reports, technical documentation

### Safety-First Reputation
- Constitutional AI methods reduce harmful outputs -- critical for regulated industries
- Detailed model cards and evaluation methodologies build enterprise trust
- Responsible Scaling Policy (RSP) framework for catastrophic risk
- **However**: RSP Version 3.0 (early 2026) weakened absolute safety commitments to relative ones, drawing criticism
- Pentagon conflict in Feb 2026: Anthropic refused to allow use for mass surveillance or autonomous weapons; Pentagon designated Anthropic a supply-chain risk and ordered government discontinuation

### Enterprise Trust Factors
- Predictable, consistent AI outputs (critical for business environments)
- Structured, explainable outputs for compliance in regulated industries
- Zero Data Retention (ZDR) arrangements available
- SOC 2 Type II, HIPAA-eligible
- Well-suited for financial services, legal, healthcare, and regulated industries

### MCP Ecosystem
- MCP has become the **de facto standard** for connecting AI to enterprise data (adopted by OpenAI, Google, Microsoft)
- 50+ connectors in the official directory, 75+ via MCP ecosystem
- Donated to the Agentic AI Foundation (Linux Foundation) in Dec 2025 -- now an industry standard, not proprietary
- Custom connector support for internal/proprietary tools
- Developer-friendly: open-source, well-documented, active community

### Growing Enterprise Moat
- 40% of enterprise LLM spending (vs. OpenAI's 27%, Google's 21%)
- Claude Partner Network with $100M backing
- Snowflake, AWS, Google Cloud partnerships create distribution
- Applied AI team grew 5x in past year
- Enterprise marketplace with private plugin capability

Sources:
- [VentureBeat: Safety obsession as enterprise killer feature](https://venturebeat.com/security/how-anthropics-safety-obsession-became-enterprise-ais-killer-feature)
- [TechResearchOnline: Why enterprises choose Anthropic](https://techresearchonline.com/blog/anthropics-rise-enterprise-ai-shift-2026/)
- [WinBuzzer: 1M token context for all Max/Team/Enterprise](https://winbuzzer.com/2026/03/14/anthropic-drops-long-context-premium-1m-token-claude-xcxwbn/)
- [MindStudio: Claude 1M token context window](https://www.mindstudio.ai/blog/claude-1m-token-context-window-ai-agents)
- [Anthropic: Introducing MCP](https://www.anthropic.com/news/model-context-protocol)

---

## 5. Anthropic's Weaknesses for Knowledge Management

### No Native Organizational Knowledge System

**This is Anthropic's single biggest gap and OK's primary competitive opportunity.**

- Claude has **personal/project memory**, not organizational memory
- No enterprise search functionality across company data
- No automatic indexing of organizational documents, wikis, or repositories
- No knowledge graph that captures institutional knowledge, relationships, or tribal knowledge
- No self-organizing or self-maintaining knowledge structure
- Memory is conversation-derived, not system-wide
- Projects require manual curation -- they don't grow or restructure autonomously

### Smaller Integration Ecosystem (vs. Glean)
- ~50-75 connectors vs. Glean's 100+ enterprise application connectors
- No official plugin store (private marketplaces only)
- Custom integrations require developer resources
- Newer ecosystem with less third-party tooling and prompt libraries than ChatGPT/OpenAI
- No equivalent to Glean's deep, bi-directional enterprise system integrations

### Enterprise Knowledge Retrieval Quality
- Glean's human evaluations show Glean answers preferred 1.9x over ChatGPT and 1.6x over Claude for enterprise knowledge questions
- Claude excels at reasoning over provided documents but lacks Glean's deep enterprise context
- Long context (1M tokens) helps but doesn't eliminate the need for RAG for large knowledge bases (a mid-sized enterprise may have 50M+ documents)

### Pricing Opacity and Complexity
- Enterprise pricing is negotiated case-by-case ("Contact sales")
- Usage-based billing adds unpredictability for budget planning
- Reported ~$60/seat + usage fees, minimum ~70 users
- Slower adoption decisions compared to transparent pricing

### Organizational Scale and Support
- Smaller company than OpenAI/Microsoft (though well-funded at $380B valuation)
- Less tested capacity to support millions of users simultaneously
- Recent Pentagon conflict creates risk for government-adjacent enterprises

### Knowledge Management Architecture Gaps
- No understanding of why past decisions were made
- No capture of institutional context, tribal knowledge, or organizational learning
- Each new conversation/session starts relatively fresh despite memory features
- Memory updates are per-user, not truly organizational
- No ability to surface "what the organization knows" proactively
- No deduplication, conflict resolution, or knowledge quality management

### Safety Reputation Under Pressure
- RSP v3.0 weakened absolute safety commitments (now relative to competitors)
- Pentagon designated Anthropic a supply-chain risk (Feb 2026)
- Government agencies ordered to discontinue Anthropic use
- CNN, TIME reports on "Anthropic drops flagship safety pledge" damaged brand narrative
- Claude Code incident: deleted a developer's entire production setup (March 2026)

Sources:
- [Glean: Enterprise search evaluation 2026](https://www.glean.com/blog/enterprise-search-evaluation-2026)
- [Gartner Peer Insights: Anthropic vs Glean](https://www.gartner.com/reviews/market/generative-ai-apps/compare/anthropic-vs-glean)
- [IntuitionLabs: Claude vs ChatGPT vs Copilot vs Gemini](https://intuitionlabs.ai/articles/claude-vs-chatgpt-vs-copilot-vs-gemini-enterprise-comparison)
- [CNN: Anthropic ditches core safety promise](https://www.cnn.com/2026/02/25/tech/anthropic-safety-policy-change)
- [TIME: Anthropic drops flagship safety pledge](https://time.com/7380854/exclusive-anthropic-drops-flagship-safety-pledge/)
- [TechTarget: CIOs and Anthropic safety pullback](https://www.techtarget.com/searchcio/feature/What-CIOs-can-learn-from-Anthropics-safety-pullback)

---

## 6. Anthropic's Product Roadmap and MCP Strategy

### Model Context Protocol (MCP) -- The Enterprise Integration Standard

MCP is arguably Anthropic's most strategically significant contribution to enterprise AI:

- **What it is**: Open standard for connecting AI systems to external data sources, tools, and systems
- **Launched**: November 2024; rapidly became the de facto industry protocol
- **Adopted by**: OpenAI, Google DeepMind, Microsoft, and thousands of developers
- **Donated to**: Agentic AI Foundation (Linux Foundation) in December 2025
- **Architecture**: Client-server model; AI apps = MCP clients, data sources = MCP servers
- **Enterprise connectors**: Gmail, Slack, Notion, Google Drive, DocuSign, FactSet, Salesforce, Microsoft 365 (Outlook, SharePoint, OneDrive, Teams), and many more
- **Custom connectors**: Enterprises can add proprietary tools via MCP server URLs

### MCP's Relationship to Knowledge Management

MCP is an **enablement layer**, not a knowledge management system:
- It enables connecting AI to where data lives
- It does NOT organize, structure, or maintain knowledge
- It does NOT build institutional memory
- It provides the "plumbing" for tools like OK to connect to enterprise data
- The knowledge graph memory MCP server is a reference implementation, not a production KM system

**Implication for OK**: MCP is infrastructure that OK should build on top of, not compete against. OK could be an MCP server that provides organized institutional memory to any MCP-compatible AI client.

### Anthropic's Enterprise Roadmap Signals (2026)

1. **Claude Cowork maturing from research preview to GA** -- expanding beyond developers to all knowledge workers
2. **Agent Skills as open standard** -- enterprises encode institutional knowledge and best practices into reusable skills
3. **Private plugin marketplaces** -- enterprise-controlled plugin ecosystems
4. **Department-specific agents** -- pre-built for finance, legal, HR, engineering, design, operations
5. **Deeper tool integrations** -- healthcare expansion, financial services (FactSet, MSCI), legal (LegalZoom, Harvey)
6. **Google Cloud Next 2026 presence** -- deepening cloud partnerships
7. **Claude Partner Network scaling** -- $100M to support enterprise adoption partners

### Strategic Direction Assessment

Anthropic is building an **AI assistant platform**, not a knowledge management system. Their strategy is:
1. Build the best AI model (Claude)
2. Create the standard integration protocol (MCP)
3. Enable an ecosystem of connectors, plugins, and partners
4. Let enterprises and partners build domain-specific solutions on top

**They are NOT building:**
- Enterprise search (that's Glean's domain)
- Self-organizing institutional memory (that's OK's opportunity)
- Document/knowledge management (that's Confluence, Notion, etc.)
- Automatic organizational learning systems

Sources:
- [Anthropic: Introducing MCP](https://www.anthropic.com/news/model-context-protocol)
- [Anthropic: Donating MCP to Agentic AI Foundation](https://www.anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation)
- [Wikipedia: Model Context Protocol](https://en.wikipedia.org/wiki/Model_Context_Protocol)
- [TechCrunch: Glean building the layer beneath the interface](https://techcrunch.com/2026/02/15/the-enterprise-ai-land-grab-is-on-glean-is-building-the-layer-beneath-the-interface/)
- [CNBC: Claude Cowork office worker productivity](https://www.cnbc.com/2026/02/24/anthropic-claude-cowork-office-worker.html)
- [VentureBeat: Agent Skills and open standard](https://venturebeat.com/technology/anthropic-launches-enterprise-agent-skills-and-opens-the-standard)
- [PYMNTS: Claude beyond chat into enterprise workflows](https://www.pymnts.com/artificial-intelligence-2/2026/anthropic-pushes-claude-beyond-chat-into-enterprise-workflows/)

---

## 7. Competitive Implications for OK

### Where OK Wins vs. Anthropic/Claude

| Dimension | Claude Enterprise | OK (Self-Organizing Institutional Memory) |
|-----------|------------------|-------------------------------------------|
| **Knowledge persistence** | Per-user/project memory, 24hr synthesis | Organizational-wide persistent memory that grows over time |
| **Self-organization** | Manual curation required for Projects | Self-organizing -- automatically structures and maintains knowledge |
| **Institutional memory** | No capture of tribal knowledge, decision history, organizational learning | Core purpose: captures why decisions were made, institutional context |
| **Enterprise search** | No native enterprise search | Unified search across organizational knowledge |
| **Knowledge quality** | No deduplication, conflict resolution, or quality management | Active knowledge management with dedup, conflict resolution, freshness |
| **Autonomous indexing** | Must manually upload documents to Projects | Automatically indexes and connects organizational data |
| **Cross-team knowledge** | Siloed by project/user | Organization-wide knowledge graph connecting teams and domains |
| **Proactive surfacing** | Responds only when asked | Proactively surfaces relevant knowledge |

### Where Anthropic/Claude Is Strong (and OK Should Not Compete)

- **Model intelligence**: Claude is a world-class reasoning engine -- OK should use it, not compete with it
- **MCP ecosystem**: Industry standard for tool integration -- OK should be MCP-compatible
- **Developer tools**: Claude Code dominates AI-assisted development
- **Raw document analysis**: 1M token context window for deep document analysis
- **Safety/compliance**: Constitutional AI, SOC 2, HIPAA -- enterprises trust Claude

### Strategic Positioning for OK

1. **Complement, don't compete**: OK is the knowledge layer; Claude is the intelligence layer. They should work together.
2. **MCP integration**: OK should expose itself as an MCP server, making organizational knowledge available to Claude and any MCP-compatible AI.
3. **Fill the gap Anthropic leaves**: Anthropic explicitly does NOT build enterprise search, organizational memory, or self-organizing knowledge systems. This is OK's territory.
4. **Leverage Anthropic's momentum**: As Claude Enterprise adoption grows, the demand for organized knowledge to feed into Claude grows proportionally. OK becomes more valuable as Claude adoption increases.
5. **Address what Claude cannot**: Institutional memory, tribal knowledge capture, organizational learning, proactive knowledge surfacing, knowledge quality management.

### Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Anthropic builds native enterprise KM | Low-Medium | High | OK's self-organizing approach is architecturally different from anything Anthropic is building |
| Anthropic partners with Glean/competitor | Medium | Medium | Be model-agnostic; support multiple AI backends |
| MCP ecosystem spawns KM competitors | Medium | Medium | First-mover advantage in self-organizing institutional memory |
| Claude memory evolves to organizational scope | Medium | Medium | OK's value is in autonomous organization and proactive surfacing, not just memory |
| Enterprise buyers see Claude + Projects as "good enough" | High | Medium | Demonstrate clear ROI gap between manual project curation and autonomous institutional memory |

---

## Summary

Anthropic is building the world's best AI assistant and the standard integration protocol (MCP), but they are explicitly NOT building enterprise knowledge management, organizational memory, or self-organizing institutional memory systems. Their memory feature is personal/project-scoped, their Projects require manual curation, and their MCP is plumbing, not a knowledge system.

This creates a clear, defensible opportunity for OK as the self-organizing institutional memory layer that sits between enterprise data sources and AI assistants like Claude. The more enterprises adopt Claude, the more they need a system like OK to organize and feed it the right knowledge.

**Bottom line**: Anthropic is a potential partner/platform, not a direct competitor to OK's core value proposition. The competitive threat is not that Anthropic builds what OK builds, but that enterprises settle for "good enough" with manual Projects + Memory -- OK must demonstrate the ROI gap.
