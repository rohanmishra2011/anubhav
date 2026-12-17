# Data

**Everything in this folder is synthetic**, written for the Anubhav hackathon project. No real person, employer or posting is represented.

Why synthetic:
- There is no open dataset of job postings suited to senior citizens in India, and no public API we could use within the hackathon.
- Real profiles of seniors would be personal data.

The postings were written to reflect real role types listed on the Government of India's SACRED portal (Senior Able Citizens for Re-Employment in Dignity) and the National Career Service (NCS) portal: tuition, bookkeeping and GST, office administration, society management, security supervision, pharmacy, temple and trust administration, NGO field work, mentoring, translation, tiffin services, caregiving, clinic shifts, agricultural advisory and others. They are in natural text in each language's own script.

| File | Contents |
|---|---|
| `jobs.json` | 226 postings (en 102, hi 46, kn 22, ta 15, mr 14, bn 11, te 6, ml 5, gu 5). Includes 20 deliberate scams, 12 age-biased and 15 physically heavy postings. No labels; the app never sees gold labels. |
| `parts/` | The same postings as written, with gold labels (`gold`), split by language. `src/scripts/merge_data.py` builds `jobs.json` and `evaluation/job_labels.json` from these. |
| `profiles.json` | 40 senior profiles in 9 languages (first-person stories plus preferences), used for reverse search, example stories and the hubness prior. |
| `prototypes.json` | Example sentences (positive and negative) in English, Hindi and Kannada for 6 senior-friendly tags, scams and age bias. These are classifier "prompts" for zero-shot comparison, not training data. |
| `thresholds.json` | Classifier method and threshold per class, fitted by `evaluation/tuning/run_tuning.py --tune`. |
| `cache/embeddings.sqlite` | Param 2 Embedding vectors (2048-d, float32) of all the texts above plus the example stories and evaluation queries, keyed by sha256(model, dimension, instruction, text). Lets the app and the evaluation run with no API and no GPU. |

Phone numbers shown in the app are generated placeholders.
