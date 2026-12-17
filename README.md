# Anubhav (अनुभव): your experience still counts

Anubhav helps India's senior citizens find part-time work that respects what they already know. You describe your working life in your own words, in your own language, and Anubhav finds jobs that fit, even when they are posted in a different language. It shows you why each job fits, and it warns you about fake jobs and employers who only want young people. The only AI model inside it is Param 2 Embedding.

Built for the BharatGen and IIT Bombay Techfest **Embeddathon 2026**.

**Live demo:** https://anubhav-iota.vercel.app (no login needed)<br>
**Results:** [evaluation/RESULTS.md](evaluation/RESULTS.md), 100 test questions in 13 languages<br>
**Slides:** [extra/Anubhav_Embeddathon_2026.pptx](extra/Anubhav_Embeddathon_2026.pptx)

| Right job in the top 5 results | Keyword search | Anubhav |
|---|---|---|
| All 100 test questions | 38% | **96%** |
| The job is posted in a different language from the question | 8% | **97%** |

## The problem

India has about **14.9 crore people aged 60 or over**, and that number is expected to reach 22.7 crore by 2036 ([UNFPA India Ageing Report 2023](https://india.unfpa.org/en/publications/india-ageing-report-2023)). Many of them want or need to keep working a few hours a day. They have decades of experience, but the job market is built in a way that hides them.

**Retirement can be lonely.** When the job ends, the daily routine, the colleagues and the feeling of being useful often end with it. Children move to other cities, friends grow fewer, and the days get long. Many seniors start to feel left out of the community they spent their working lives serving, with nothing to do and no one who needs what they know. Boredom turns into isolation, and isolation is hard on both the mind and the body. A few hours of work a week gives them a reason to get up in the morning, people to talk to, and proof that their experience still matters. That is what the name Anubhav, "experience", stands for.

### Why I built this

My dadi has a PhD in Hindi and spent her career teaching Hindi literature. She also taught me Hindi when I was a child, so I grew up seeing how much she knows and how much she loves sharing it. Since she retired, and especially since my grandfather passed away, she has found it hard to stay involved in the community. She still has everything she knew as a teacher, but no one to teach and nowhere to use it. I have watched that happen up close, and I know she is not the only one. The first example story in the app is inspired by her.

### What stands in the way

Three things make it hard for people like her to find work.

**Job portals are English first and match keywords.** A retired station master might write *"मैंने 30 साल स्टेशन पर स्टाफ और टिकट का हिसाब संभाला"* ("for 30 years I managed the staff and the ticket accounts at the station"). An English posting for a *"Part-time operations supervisor"* is exactly the job for him, but the two texts share no words, so a keyword search never connects them.

**Some employers quietly prefer younger people.** An older applicant often only finds this out after applying, which is discouraging and wastes their time.

**Seniors are easy targets for job scams.** "Pay ₹1,500 registration and earn ₹40,000 a month from home", Telegram "like videos" tasks and "buy our packing kit" schemes all aim at people who are new to finding work online.

The government's [SACRED portal](https://sacred.dosje.gov.in/) (Ministry of Social Justice and Empowerment, 2021) shows that the need is real. It matches people through forms. Anubhav matches them through what they actually say.

## What it does

<img src="extra/screenshots/phone_match.png" align="right" width="270" alt="A Hindi job matched to a retired station master, with his own sentence shown as the reason">

**Tell it about yourself in your own words.** There is one large text box and no forms. You don't need to know job titles. The app itself is available in English, Hindi, Kannada, Tamil, Marathi and Bengali, and you can write in any language the model understands.

**It finds jobs in every language.** Your story is compared with jobs posted in 9 languages, so a Kannada story can find a Hindi or English job.

**It shows you why each job fits.** Under every job, Anubhav quotes a sentence you wrote next to the requirement it matches, like the example on the right. No AI writes these reasons. They are your own words, paired by similarity.

**It tags what matters at this age.** Part-time, flexible hours, work from home, mostly sitting, light work, no smartphone needed and near home.

**It warns you about scams.** Jobs that look like scams are moved to a separate red section at the bottom, with the reason shown. They are never hidden, so people learn to recognise them.

<img src="extra/screenshots/phone_scam.png" align="right" width="270" alt="The red warning section listing a Telegram review job as a likely scam">

**It flags age bias.** If a posting sets an age limit or asks only for young applicants, it is moved down and carries a note saying so, before anyone applies.

**Employers get help too.** As an employer types a posting, Anubhav shows the tags it detects, points out age-biased wording with a neutral alternative, and lists the five sample seniors who fit best. A signed-in employer can publish the job, and it appears in seniors' searches right away.

**Accounts are optional.** You can sign up with a name, a mobile number and a 4-digit PIN to save jobs and your story. Everything else works without signing in.

<br clear="right">

## How it works

### For the person looking for work

```mermaid
flowchart LR
  A["Writes about their working life<br/>in any language"] --> B["Picks what suits them now<br/>part-time, sitting, a city"]
  B --> C["Sees matching jobs<br/>with the reasons"]
  C --> D["Calls the employer<br/>or saves the job"]
  C --> E["Sees likely scams<br/>in a separate red list"]
```

### For the employer

```mermaid
flowchart LR
  A["Types a job posting"] --> B["Sees the tags Anubhav detects"]
  A --> C["Sees any age-biased wording<br/>and a neutral alternative"]
  A --> D["Sees the five seniors<br/>who fit best"]
  B & C & D --> E["Publishes the job"]
  E --> F["It shows up in<br/>seniors' searches"]
```

### What happens during one search

```mermaid
flowchart TD
  S["The person's story"] -->|"Param 2, with a search instruction"| Q["A vector for the story"]
  S -->|"split into sentences, Param 2"| SV["A vector for each sentence"]
  J["226 job postings, embedded in advance"] --> M
  Q --> M["Compare with every job"]
  M --> H["Lower the score of jobs that<br/>match everyone a little"]
  H --> P["Add their preferences<br/>part-time, sitting, city"]
  P --> X["Move scams and age-biased<br/>jobs down, with a warning"]
  SV --> R["Pair each sentence with the<br/>job requirement it matches best"]
  X --> OUT["Results with reasons"]
  R --> OUT
```

A search makes two calls to Param 2: one for the whole story and one batched call for its sentences. Everything after that is plain arithmetic and takes well under a millisecond.

### How the scam check works

Job scams aimed at seniors follow a handful of patterns: pay a registration fee, buy a starter kit, share an OTP, earn money by liking videos, talk only on Telegram or WhatsApp. The wording changes from post to post and from language to language, but the meaning stays the same. That makes it a good fit for an embedding model.

```mermaid
flowchart LR
  J["A job posting"] --> U["Split into sentences"]
  U -->|"Param 2"| V["A vector for each sentence"]
  E["10 example scam sentences<br/>in English, Hindi and Kannada"] -->|"Param 2"| EV["Example vectors"]
  V --> C["How close is the closest sentence<br/>to any scam example?"]
  EV --> C
  C -->|"above the threshold"| F["Flag as a likely scam"]
  K["Keyword rules, e.g. 'registration fee',<br/>ignored when negated ('no fee')"] --> F
  F --> R["Moved to the red section,<br/>with the reason shown"]
```

1. **We wrote 10 short examples of scam sentences**, such as *"Pay ₹1,500 registration fee to confirm your job"* and *"Earn daily by liking YouTube videos, join our Telegram group"*, and embedded them once with Param 2.
2. **Every sentence of every job is embedded too.** A scam usually hides in one line of an otherwise normal posting, so we compare sentence by sentence instead of the whole post at once. The job's scam score is how close its most suspicious sentence is to any of the examples.
3. **If that score is above a threshold, the job is flagged.** The threshold was fitted on the labelled sample jobs. Because Param 2 places sentences with the same meaning close together across languages, examples written in three languages also catch scams written in Tamil, Bengali or Marathi.
4. **A few keyword rules run alongside it**, for phrases like "registration fee" or "security deposit". They are skipped when the phrase is negated, so "no registration fee" does not trigger them.
5. **A flagged job is never hidden.** It drops down the ranking and appears in a separate red section with the reason, so seniors learn what a scam looks like.

| Scam check on the 226 sample jobs (cross-validated) | Scams caught | False alarms |
|---|---|---|
| Param 2 examples alone | 17 of 20 | 0 |
| Keyword rules alone | 17 of 20 | 0 |
| Both together (what Anubhav uses) | **18 of 20** | **0** |

The same idea, comparing with example sentences, also detects age-biased wording and the senior-friendly tags such as mostly sitting or work from home.

### How a request travels

```mermaid
sequenceDiagram
  participant B as Browser
  participant S as FastAPI server
  participant C as Embedding cache (SQLite)
  participant P as Param 2 Embedding
  B->>S: POST /api/search with the story
  S->>C: Have we embedded this text before?
  alt not in the cache
    C-->>S: no
    S->>P: embed the story and its sentences
    P-->>S: 2048 numbers per text
    S->>C: save them
  else already cached
    C-->>S: the saved vectors
  end
  S->>S: rank the jobs, check for scams, pair the reasons
  S-->>B: jobs, reasons and warnings
```

## Results

The full write-up, with every chart and the three questions it got wrong, is in [evaluation/RESULTS.md](evaluation/RESULTS.md).

We wrote 100 test questions the way retired people describe themselves, in 13 languages, and decided in advance which jobs would be a good fit for each. We wrote them after Anubhav was finished and changed nothing after seeing the scores. Then we checked how often each system put a right job in its top five, and compared Anubhav with keyword search (BM25).

![How often the right job is in the top 5](evaluation/charts/recall.png)

Keyword search can only match words that appear in both texts, so when the job is in another language it almost never finds it. Anubhav compares meaning, so the language barely matters. Four of the languages we tested (Punjabi, Odia, Urdu and Assamese) have no jobs written in them at all, and Anubhav still found a right job for all 14 of those questions.

![By language](evaluation/charts/by_language.png)

The design choices each earn their place. Without the fix for jobs that match everyone a little, the score falls from 96% to 74%. Without the search instruction it falls to 91%.

![What each part of the design adds](evaluation/charts/design_choices.png)

Scams matter as much as matches for this audience. Over the 100 searches, keyword search showed 118 scam postings in the top ten results. Anubhav showed 7, and each of those carried a red warning.

![Scam postings in the top ten](evaluation/charts/scams.png)

| Check, on all 226 jobs (cross-validated) | Precision | Recall |
|---|---|---|
| Scam warning | 1.00 | 0.90 |
| Age-bias warning | 0.92 | 1.00 |
| Light work | 0.81 | 0.96 |
| Work from home | 0.82 | 0.76 |

**Languages tested:** English, Hindi, Marathi, Kannada, Tamil, Telugu, Malayalam, Bengali, Gujarati, Punjabi, Odia, Urdu and Assamese. Jobs are posted in the first nine. We make no claims about other languages because we did not test them.

## How Param 2 Embedding is used

Param 2 Embedding turns a piece of text into 2048 numbers that capture its meaning, so texts that mean similar things get similar numbers whatever language they are in. Anubhav uses it for everything: matching, the reasons, the tags, the scam and age-bias checks and the employer's view of matching seniors.

```mermaid
flowchart LR
  P2(("Param 2<br/>Embedding"))
  P2 --> A["Matching stories to jobs"]
  P2 --> B["Reasons: your sentence<br/>and the job requirement"]
  P2 --> C["Tags such as part-time<br/>or mostly sitting"]
  P2 --> D["Scam and age-bias checks"]
  P2 --> E["Employer view:<br/>seniors who fit a posting"]
```

**Param 2 Embedding is the only AI model in this product.** No LLM, speech recognition, text to speech, translation, OCR or other model is called anywhere. Every call goes through one file, [`src/backend/embedder.py`](src/backend/embedder.py), using `Embedder.embed_queries` or `Embedder.embed_docs`. A SQLite cache sits in front of it so the same text is never embedded twice, and `GET /api/stats` reports the live count of model calls and cache hits.

The model is `bharatgenai/Param2-Embedding-1.4B`. We call it through the event API (`POST /v1/embeddings`, model `param2-embedding`) or run it locally with Hugging Face `transformers`. It returns 2048 numbers per text. We store all of them and use the first 1024 (Matryoshka truncation), which keeps nearly all of the accuracy at half the memory. Texts are sent in batches of up to 32.

### Every model call the product makes

| # | When it runs | Function | Instruction | Input | Typical count |
|---|---|---|---|---|---|
| 1 | Every search | `embed_queries` | `Given a senior citizen's description of their work experience and preferences, retrieve job postings that suit them.` | The user's story | 1 text |
| 2 | Every search | `embed_queries` | `Retrieve the job requirement that this experience satisfies.` | The story split into sentences (up to 12) | 1 batched call |
| 3 | Employer screen, each analysis | `embed_queries` | `Given a job posting, retrieve profiles of senior citizens who could do this job.` | The posting | 1 text |
| 4 | Employer screen, each analysis | `embed_docs` | none (document) | The posting and its sentences, for tags, scam and age bias | 1 or 2 batched calls |
| 5 | Start-up (cached) | `embed_docs` | none | Each job: title, employer, description, requirements, hours, pay | 226 texts |
| 6 | Start-up (cached) | `embed_docs` | none | Each requirement line, for the reasons | 921 texts |
| 7 | Start-up (cached) | `embed_docs` | none | Each sentence of each job, for the sentence-level checks | 2,095 texts |
| 8 | Start-up (cached) | `embed_queries` | `Classify this job posting.` | Each job (one of the compared check variants) | 226 texts |
| 9 | Start-up (cached) | `embed_docs` | none | Example sentences for 8 tags and checks ([`src/data/prototypes.json`](src/data/prototypes.json)) | 126 texts |
| 10 | Start-up (cached) | `embed_docs` | none | 40 sample senior profiles, for the employer view | 40 texts |
| 11 | Start-up (cached) | `embed_queries` | instruction #1 | The same 40 profiles, to find jobs that match everyone a little | 40 texts |
| 12 | An employer publishes a job (signed in) | `embed_docs` | none | The new posting, its requirement lines and its sentences | 3 batched calls |
| 13 | Evaluation only | `embed_queries` / `embed_docs` | instruction #1, and none for the comparison | The 100 test questions and the 50 tuning questions | 300 texts |

All the instructions live in one dictionary, `INSTRUCTIONS` in `embedder.py`. Everything else is ordinary code: cosine similarity with NumPy, BM25 for the comparison only, regular expressions, thresholds fitted on labelled jobs, and a sentence splitter.

## Built for older eyes and hands

Anubhav is designed for people aged 55 to 75 using Android phones.

- Text starts at 20 px, follows the phone's own text size setting, and has A− and A+ buttons in the header.
- All text has a contrast ratio of at least 7:1 (WCAG AAA).
- Every status has an icon and a word, so colour is never the only signal.
- Buttons are at least 56 px tall. Each screen has one main action and a visible Back button. There are no gestures, hamburger menus, carousels or messages that disappear on their own.
- Every block of text carries its language, so screen readers use the right voice for Hindi, Kannada and the rest.
- Noto Sans covers every script: Devanagari, Kannada, Tamil, Bengali, Telugu, Malayalam and Gujarati.
- The wording is plain and warm. It says "you" and "your experience", never "elderly".

## How to run

You need Python 3.11.

```bash
git clone <this repo> && cd anubhav
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then fill in the values below
uvicorn backend.main:app --app-dir src --port 8000
# open http://localhost:8000
```

`EMBED_BACKEND` in `.env` picks one of three modes.

| Mode | What to set in `.env` | What works |
|---|---|---|
| `api` | `BHARATGEN_API_URL` and `BHARATGEN_API_KEY` | Everything, using the event API |
| `local` | `HF_TOKEN` with access to the gated model, then `pip install -r requirements-local.txt` | Everything, running the model on your own machine (Apple `mps` or CPU) |
| `cache` | nothing | The example stories, Browse jobs, the employer example and the evaluation, using the precomputed Param 2 vectors in `src/data/cache/embeddings.sqlite` |

Other commands:

```bash
python src/scripts/smoke_test.py               # one Hindi query against Hindi, English and scam jobs
python src/scripts/merge_data.py               # check the data (unique ids, labels exist, counts)
python src/scripts/build_index.py              # embed everything into the cache
python evaluation/run_eval.py                  # the 100-question evaluation and its charts
python evaluation/tuning/run_tuning.py --tune  # re-fit the check thresholds on the labelled jobs
```

**The live demo** runs on Vercel through `api/index.py` and `vercel.json`. It comes with Param 2 vectors for every job and every example story already computed, so it opens instantly and needs no GPU. To try your own story, run Anubhav on your machine in `api` or `local` mode as shown above.

**Docker** is optional. The `Dockerfile` runs `local` mode with the saved cache, so examples are instant and only new text runs the model. If the model cannot load, the server falls back to cache mode.

**Accounts** are stored in `src/data/app.sqlite`, which is not committed. PINs are hashed with PBKDF2-SHA256 (200,000 rounds with a salt per user), sessions use a random token in an httpOnly cookie, and five wrong PINs lock a number for ten minutes.

## Data

No open dataset of jobs for Indian seniors exists, and real profiles of seniors would raise privacy concerns, so **all jobs, profiles and test questions are made up**. They are modelled on the real kinds of roles listed on the SACRED and NCS portals. See [`src/data/README.md`](src/data/README.md).

```mermaid
pie showData title Languages of the 226 job postings
  "English" : 102
  "Hindi" : 46
  "Kannada" : 22
  "Tamil" : 15
  "Marathi" : 14
  "Bengali" : 11
  "Telugu" : 6
  "Malayalam" : 5
  "Gujarati" : 5
```

The jobs include 20 scams, 12 age-biased postings and 15 physically heavy jobs on purpose, so the checks have something to catch. Four of them are sample BharatGen postings for language experts, translators and voice contributors, added as a nod to the hosts and clearly marked as samples. There are also 40 sample senior profiles in 9 languages. The correct labels for every job are in [`evaluation/job_labels.json`](evaluation/job_labels.json), and the app never reads them.

## Limitations and what's next

The data is made up and we wrote the labels ourselves, with help from AI tools, so real users will be messier. We used a separate set of 50 questions (in `evaluation/tuning/`) to choose settings while building. The 100 test questions were never used for any decision. The tuning questions were harder and scored 80%, so the fair range is 80% to 96%.

Two tags, part-time and no smartphone needed, are not reliable yet. The scam and age-bias checks are.

There is no voice input, because speech recognition would be a second AI model. A phone line where seniors speak to a person who types for them would reach people without smartphones without adding any AI.

Next, we want real job listings through the SACRED and National Career Service portals, pilots with senior citizen associations, Rotary clubs and NGOs such as HelpAge India, and a vector database such as FAISS or pgvector once there are hundreds of thousands of jobs.

## Project layout

```
src/backend/       main.py (FastAPI), embedder.py (the only model calls), index.py, scoring.py,
                   classify.py, evidence.py, accounts.py
src/frontend/      landing.html (the page at /), index.html, app.js, styles.css and i18n.js (the app at /app)
src/data/          jobs.json, profiles.json, prototypes.json, thresholds.json, cache/embeddings.sqlite
src/scripts/       smoke_test.py, merge_data.py, build_index.py
evaluation/        queries.json, job_labels.json, run_eval.py, RESULTS.md, summary.json, outputs/, charts/
evaluation/tuning/ the 50 tuning questions and their results
api/               the Vercel entry point
extra/             screenshots/
```

## Credits

- **Model:** [Param 2 Embedding](https://huggingface.co/bharatgenai/Param2-Embedding-1.4B) by BharatGen (Apache 2.0).
- **Libraries:** FastAPI, Uvicorn, NumPy, Pydantic, python-dotenv, Requests, rank-bm25 (for the comparison only), Matplotlib (charts), and PyTorch with Hugging Face Transformers (local mode).
- **Fonts:** Manrope and Noto Sans (Google Fonts, SIL Open Font License).
- **Population figures:** UNFPA and IIPS, *India Ageing Report 2023*.
- AI coding tools helped write the code and the sample data. Inside the product, the only model is Param 2 Embedding.
