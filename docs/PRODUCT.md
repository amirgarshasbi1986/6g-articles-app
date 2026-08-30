# Product notes

Brand default: **6G Newsroom** / اتاق خبر ۶جی. Shorter than “6G Workgroup MCI”, still accurate, and a `.com` is easy to remember.

## Locked in this version

| Topic | Choice |
| --- | --- |
| Brand | 6G Newsroom |
| Audiences | Researchers, operators, students |
| Desks | Academic papers vs industry news (separate routes) |
| Languages | English + Persian (EN / فا switch, RTL) |
| Media | ~12 min podcast, ~5 min video; studio is private |
| Social | Telegram when tokens exist; LinkedIn opt-in (`ENABLE_LINKEDIN`) |
| Extra sections | IMT-2030 tracker, glossary, 60-second operator takeaway |
| Engagement | Article reads, media plays, video/podcast like + dislike |

## Visual defaults (change if you want)

Dark theme, cyan/violet spectrum bar, animated radio mesh, IBM Plex + Syne + Vazirmatn. Still open if you want:

- Keep the current logo vs a new wordmark
- Cyan accent vs another colour
- Photography vs the abstract mesh hero (mesh is live now)
- Persian as the **default** language for a `.ir` audience
- Extra glossary terms you want on day one beyond RIS, ISAC, URLLC, UM-MIMO, THz, NTN, FR3, IMT-2030, O-RAN, JCAS, holographic MIMO, cell-free MIMO

## Add a glossary term later

Append a dict to `TERMS` in `backend/glossary.py` (`slug`, `term`, `term_fa`, `expand`, `en`, `fa`, `topics`). No template change.

## Ideas still on the shelf

Spectrum globe, compare-two-papers, author graph, email newsletter, guest explainers.
