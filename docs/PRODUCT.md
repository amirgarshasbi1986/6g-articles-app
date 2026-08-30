# Product notes, ideas, and questions

This project was improved without a live Q&A, so defaults were chosen from the existing codebase (6G Workgroup MCI, Sunday-style weekly JSON, Ollama Llama, NotebookLM media). Answer the questions below whenever you want to steer the next iteration.

## Decisions already made

| Topic | Default |
| --- | --- |
| Stack | Keep Flask + Jinja (no React rewrite) |
| Database | SQLite default; PostgreSQL still supported |
| Weekly count | 5 papers |
| Media | 2 papers → NotebookLM (manual) |
| Schedule | Sunday 06:00 local |
| Summaries | Ollama llama3.2, extractive fallback |
| Language | English |
| Extra topics besides 6G | Related 6G building blocks only (THz, ISAC, RIS, AI-native, quantum, edge, URLLC, standards) |

## Ideas for a stronger 6G site

1. **IMT-2030 / 3GPP tracker** — a living page of usage scenarios (immersive comms, ISAC, ubiquitous intelligence) mapped to papers.
2. **Paper → 60-second “why it matters”** — already started via Llama summaries; add a one-line operator takeaway.
3. **Spectrum globe** — simple map of THz / FR3 / FR2 experiments mentioned in the week.
4. **Glossary** — hover definitions for RIS, ISAC, URLLC, UM-MIMO.
5. **Compare two papers** — “this week’s THz paper vs last month’s”.
6. **Author graph** — recurring labs (6G-RIC, Hexa-X, NEXT G Alliance).
7. **Newsletter** — RSS is live at `/feed.xml`; add email later with Buttondown or Listmonk (free self-host).
8. **Persian / bilingual** — useful if the Tehran workgroup wants a local audience.
9. **Standards desk** — 3GPP RAN plenary notes next to academic papers.
10. **Open datasets** — highlight papers that release code or traces.
11. **Dark/light toggle** and a “reading mode” for long briefs.
12. **Guest explainers** — invite one researcher quote per month.

## Questions to answer next

1. Public brand: keep “6G Workgroup MCI” or a shorter name + domain?
2. Audience: researchers, operators, students, or all three?
3. Must every paper mention “6G”, or are strong THz/ISAC papers without the word OK?
4. Include industry news (Light Reading, IEEE Spectrum) or academic only?
5. Preferred domain (`.com` / `.org` / `.ir`) and hosting country?
6. Should the Sunday job auto-post to Telegram / LinkedIn / X?
7. Are IEEE/Elsevier keys available on the new machine?
8. Do you want Persian summaries as a second field?
9. Keep likes/views, or drop them for a calmer editorial look?
10. Who uploads NotebookLM files — you only, or a small team?
11. Any papers/topics that must **never** be shown?
12. Target length for podcasts (10 min vs 20 min) and videos (4 min vs 8 min)?

When you answer these, the next change set can lock brand, language, and posting channels without guessing.
