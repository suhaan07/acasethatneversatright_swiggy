# Prescription Reading: Context and Findings

The job: turn a photo or PDF of a handwritten prescription into a correct list of medicines.

**Why this is the most important step:** if the medicine names are wrong, the prescription flow doesn't work, even as a prototype. No reader will ever be 100% accurate, so the pipeline has to do two things: **read as well as possible**, and **flag what it can't read for certain**. Flagged items go to a human: the student confirms the list, and the pharmacist approves prescription-only medicines.

**Constraints:**
- Prefer free and open-source tools. Gemini is fine as a fallback API call.
- **Interfaze is out of scope.** We dropped it.
- Real prescriptions are patient data. Don't commit them and don't use them in the video.

---

## 1. What our earlier repos give us

### HeyDoc ([github.com/suhaan07/HeyDoc](https://github.com/suhaan07/HeyDoc), not cloned locally)
- **How it reads a page:** first the PDF's own text layer (PyMuPDF). If that text isn't recognised as any known document type, it runs **OpenCV clean-up then docTR**. If docTR's confidence is below 0.80, its output looks like garbage, or it returns fewer than 30 characters, it sends the page to **Gemini Vision** (`gemini-3.1-flash-lite`, hardcoded). The longer of the two outputs wins.
- **Parts worth reusing:**
  - `ingestion.py:54` `OCR_PROMPT`: verbatim transcription, with uncertain words in `[brackets]`.
  - `_extract_gemini_image` (`:251`) and `_extract_gemini_pdf` (`:220`).
  - `preprocessing.py`: `enhance_handwriting` (`:729`), `auto_deskew` (`:656`), `auto_perspective_correction` (`:679`), and `confidence_aware_preprocess` (`:899`). The last one is not wired up in production; you have to pass it `ocr_fn`.
- **Gaps:**
  - `extract_fields` (`:491`) only matches lines that start with "Tab/Cap X" and outputs a name and frequency, with no dose or duration.
  - Through `server.py`, image uploads go to the scan pipeline, not the reading pipeline.
  - Its RAG indexes only the patient's own documents. **No drug list, and nothing corrects the reading.** The only fuzzy matching is `difflib` against about 40 hardcoded drugs, applied to user queries.
  - `opencv-python` is missing from `requirements.txt`.
  - There's no accuracy measurement against known-correct answers.

### PfizerPilot (`C:/Users/aneja/pfizerpilotxinterfaze`, basic notebook version only)
- **How it reads a page:** PyMuPDF (at least 20 chars), then docTR at 200 dpi (at least 15 chars), then Gemini Vision `gemini-2.5-flash`. There is no image clean-up.
- **The rest of the pipeline:** Mistral `mistral-small-latest` splits and classifies documents. RAG uses LlamaIndex with `BAAI/bge-small-en-v1.5`, an in-memory index of 500-word chunks with 50 words of overlap, metadata filters and top_k=3. There's no reranking.
- **Reusable:** the tiered fallback idea, Mistral's retry/backoff helper, and `clean_doc_type`'s idea of snapping output to a fixed list (the same idea works for drug names).
- **Warning:** the last run got **Mistral 402 Payment Required**, meaning the account is out of credit. Prefer Gemini for every LLM step so we only need one key.
- No evaluation was ever run, and it was never tested on handwriting.

---

## 2. Test results on our two sample prescriptions (6 Dec 2026)

The samples are two real handwritten follow-up notes from a hospital plastic-surgery clinic, written as sentences rather than "Tab X 1-0-1" lines. They are **untracked and must not be committed.**

### HeyDoc's full pipeline
- For both prescriptions: the text layer was rejected, docTR's confidence was low (**0.54 / 0.55**), and **Gemini won**.
- **`extract_fields` found 0 medicines on both.** The regex doesn't match prose.
- Prescription 1 was labelled `operative_notes`.
- Gemini's transcript differed slightly between two runs, so it isn't fully repeatable.
- **Gemini never used the `[brackets]`.** It stated wrong names with full confidence.

### Readings compared

| Item | Gemini | docTR (raw) | Human reading |
|---|---|---|---|
| Rx1: Neosporin, Microdacyn, "continue previous medication" | ✅ | garbled | ✅ |
| Wound wash | Microdayon | Micoday n / Mitncloyan | Microdacyn |
| Ointment | Mupiroc | **Mupmiet** | Mupinet |
| Sunblock | Adros 50 SPF | **Adeos SD PC** | Adeos |
| **Antibiotic** | **Moflox** | missed | **Levoflox?** ⚠️ Different drug (moxifloxacin vs levofloxacin). **Owner to confirm.** |
| Patient name | misread both times | garbled | (n/a) |

### What we learned
1. Plain OCR (the text layer and docTR) **can't read the handwriting**. It reads the printed letterhead, with noise.
2. Gemini reads whole sentences well but **"auto-corrects" towards drug names it knows**, which can produce a different real drug. Its uncertainty markers aren't reliable.
3. docTR reads letter shapes **without guessing**. Its garbled output agreed with the human reading on 2 drug names where Gemini was wrong, so **disagreement between the two readers is a useful free flag.** This is from 2 samples only, so it's a hint, not proof.
4. These prescriptions contain **things done in the clinic** (not to buy), **"continue previous medication" with no names or doses**, and **non-drug items** (sunblock, face wash), which Instamart can handle.

---

## 3. What the output should look like

One record per item:
- `name_as_read`: what the reader saw
- `matched_brand`: the brand matched in the drug list
- `ingredients`
- `form`: tablet, ointment and so on
- `dose`, `frequency`, `duration`: **any of these may be empty**
- `category`: `buy` | `done_in_clinic` | `continue_previous`
- `schedule`: `Rx` (pharmacist must approve) | `OTC` | `non_drug` (goes to Instamart)
- `needs_check`: true when the readers disagree, nothing in the drug list matches, or the match score is low
- `crop`: the image region the item came from, shown on the review screen

---

## 4. Ideas to improve accuracy (free and open source first)

1. **Drug list as the anchor (the real "RAG").** Use an open dataset of Indian medicine brands. For example, the Kaggle "A–Z medicine dataset of India" is said to have about 250k brands with their ingredients; *check the licence and coverage.* Match every reading with fuzzy and sound-alike matching (`rapidfuzz`). Unmatched names get `needs_check`. The dataset also supplies ingredient and form.
2. **Several readers checking each other.** Use docTR, an open vision model, and optionally Gemini. Match each reading to the drug list and vote. Any disagreement sets `needs_check`.
3. **Choosing from a shortlist instead of reading freely.** Use docTR's letters plus fuzzy search to get the top 5 candidate brands. Then show the vision model the cropped word and ask "which of these, or none?"
4. **Crop and zoom.** docTR's *detection* step (finding where text is) works even when its reading fails. Crop the handwritten lines and send them at high resolution, without the letterhead noise.
5. **Read several times.** Run the open model 3–5 times with some randomness. If the readings agree, we can be fairly confident; if they differ, flag it.
6. **Sense checks.** The form must match (an "ointment" must be a topical brand). Two antibiotics from the same class get flagged.
7. **"Snap the strip"** (a product idea). For "continue previous medication", ask the student to photograph the medicine strip or pharmacy bill. That's printed text, which docTR reads well. It also fills in the missing doses.
8. **Show the crop on the review screen.** Each medicine sits next to its cropped ink, with flagged items highlighted. The student confirms, then the pharmacist approves Rx items.

**Recommended order:** build the test set, then 1, then 2, then 8. That combination delivers most of the value. Do 3–6 if time allows. Put 7 in the pitch either way.

---

## 5. Open models to evaluate

All of these are as last known, so check for newer versions before choosing.
- **Qwen2.5-VL (3B/7B)**, run through Ollama. This is the main candidate for ideas 2, 3 and 5.
- **Gemma 3 (4B/12B)** and **MiniCPM-V**, which are lighter.
- **TrOCR**, a dedicated handwriting reader. It works one line at a time, so it needs docTR's detection step to find the lines first.
- **The main reason to go open is privacy**, not accuracy: the prescription never leaves our server. That's a point for the pitch under "Health data privacy".
- **Blocker:** we need to know the GPU. A 7B vision model wants about 8–16 GB of GPU memory, or it runs slowly on the CPU.

**Decided against for now:** fine-tuning, and injecting vector-store embeddings straight into the LLM's input (a "shared embedding space", as in xRAG-style research). That needs a trained mapping between the two embedding spaces and hundreds of labelled samples. It also fixes the wrong problem: the model's trouble is misreading ink, not missing context, and the drug-list context fits in the prompt as plain text. It's worth one line under future scope.

---

## 6. Test set (needed before any of the above can be measured)

- Each team member hand-writes 5–10 **made-up** prescriptions in doctor style, with a known list of medicines for each, and photographs them on a phone. That gives about 20–30 samples.
- They're not patient data, so they're safe to send to any API and to show in the video.
- Store them in `test-data/prescriptions/` with a `truth.json`.
- Measure drug-name accuracy: correct after matching to the drug list, and % of mistakes flagged by `needs_check`. **What matters most is the number of wrong names that were *not* flagged.**

---

## 7. Open decisions
- [ ] Owner to confirm the antibiotic on sample 2: Levoflox or Moflox?
- [ ] GPU available, for a local Qwen2.5-VL?
- [ ] Which drug-list dataset, and does its licence allow this use?
- [ ] Backend stack (FastAPI is the natural fit, since both earlier repos are Python).
- [ ] Move the real samples into a git-ignored folder, and add a `.gitignore` (`.env`, samples, `preprocessed/`).

---

## 8. How the tests were run (to reproduce)
- **HeyDoc's full pipeline:** add the HeyDoc folder to `sys.path`, build `models = {"ocr": ocr_predictor(pretrained=True), "gemini": genai.Client(...)}`, then call `ingestion.extract_text(path, models)`, then `classify_document`, then `extract_fields`. The Gemini key comes from `GEMINI_API_KEY` in PfizerPilot's `.env`. Set `PYTHONIOENCODING=utf-8` on Windows.
- **docTR only (local, no API):** `preprocessing.preprocess_for_ocr(path, cfg=AutoAdaptiveConfig())`, then `ingestion._extract_doctr(preprocessed[0], model)`.
- **Gotcha:** preprocessing writes `preprocessed/*.png` (images of the prescription) into the **current directory**. Run it from outside the repo, or delete the folder afterwards.
