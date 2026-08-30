# NotebookLM — weekly video and podcast (manual)

NotebookLM does not offer a stable public API for Audio/Video Overviews, so this step stays manual. The site prepares everything on **`/studio`**.

## Each Sunday, after the job

1. Open https://yoursite/studio
2. For each of the two papers:
   - Open [NotebookLM](https://notebooklm.google.com) → **New notebook**
   - **Add source**: paper URL or PDF (arXiv PDF is best)
   - Generate **Audio Overview** with the podcast prompt
   - Generate **Video Overview** with the video prompt
3. Download mp3 + mp4
4. Follow the upload checklist on the studio card

## How to steer NotebookLM

Paste the prompt as a **custom instruction** / chat message **before** you click generate. If the UI only has “longer/shorter”, paste the prompt in chat: “Use these instructions for the next Audio Overview: …”

## What a good episode sounds like

- Define one jargon term (ISAC, RIS, THz) the first time
- No invented numbers
- One analogy, one limitation, one takeaway
- Close with the site name

The exact prompts are generated in `backend/media.py` and stored in `backend/media_briefs_YYYY-WW.json`.
