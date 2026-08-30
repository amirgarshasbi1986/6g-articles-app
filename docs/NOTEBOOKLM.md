# NotebookLM — weekly video and podcast (editors only)

NotebookLM does not offer a stable public API for Audio/Video Overviews, so this step stays manual. Prompts live on **`/studio`**, which is **not linked in the public nav**. Sign in at `/admin` with `ADMIN_PASSWORD`. The JSON API `/api/studio` also requires `TRIGGER_TOKEN`.

Target length: **podcast ~12 minutes**, **video ~5 minutes**.

## Each Sunday, after the job

1. Open https://yoursite/admin → studio
2. For each of the two papers:
   - Open [NotebookLM](https://notebooklm.google.com) → **New notebook**
   - **Add source**: paper URL or PDF (arXiv PDF is best)
   - Generate **Audio Overview** with the podcast prompt (~12 min dialogue)
   - Generate **Video Overview** with the video prompt (~5 min)
3. Download mp3 + mp4
4. Follow the upload checklist on the studio card

## How to steer NotebookLM

Paste the prompt as a **custom instruction** / chat message **before** you click generate. If the UI only has “longer/shorter”, paste the prompt in chat: “Use these instructions for the next Audio Overview: …”

## What a good episode sounds like

- About 12 minutes audio / 5 minutes video
- Define RIS, ISAC, THz, URLLC, UM-MIMO the first time they appear
- Include a **60-second operator desk**
- No invented numbers
- Close with the site name (6G Newsroom)

The exact prompts are generated in `backend/media.py` and stored in `backend/media_briefs_YYYY-WW.json`. Do not publish that file on a public route.
