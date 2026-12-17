# How well Anubhav works

We tested Anubhav on 100 questions written the way a retired person in India would describe themselves, in 13 languages. For each one we had already decided which jobs a fair recruiter would call a good fit, and we checked whether Anubhav put one of them in its top five results. We ran the same test on keyword search (BM25), which is how most job portals work today.

We wrote these questions after Anubhav was finished and changed nothing after seeing the scores. The right answers were chosen by reading the job list, never by looking at what the system returned.

## The headline

![Recall at 5](charts/recall.png)

| Right job in the top 5 | Keyword search | Anubhav |
|---|---|---|
| All 100 questions | 38% | **96%** |
| The job is written in a different language (63 questions) | 8% | **97%** |
| The question shares no words with the job (52 questions) | 0% | **96%** |

Keyword search can only match words that appear in both texts. A retired station master writing in Hindi and a job posted in English share almost none, so keyword search finds the right job for 8% of these questions. Anubhav compares meaning instead of words, so the language a job is written in makes little difference to it.

## Every language we tested

![By language](charts/by_language.png)

The questions came in 13 languages. Four of them (Punjabi, Odia, Urdu and Assamese) have no jobs written in them at all, so every answer has to come from another language. Anubhav found a right job in the top five for 14 of those 14 questions.

| Language of the question | Questions | Keyword search | Anubhav |
|---|---|---|---|
| English | 25 | 56% | 96% |
| Hindi | 15 | 27% | 100% |
| Marathi | 10 | 40% | 100% |
| Kannada | 8 | 25% | 100% |
| Tamil | 7 | 57% | 100% |
| Bengali | 6 | 67% | 83% |
| Telugu | 5 | 40% | 80% |
| Malayalam | 5 | 20% | 100% |
| Gujarati | 5 | 60% | 100% |
| Punjabi | 5 | 20% | 100% |
| Odia | 4 | 25% | 100% |
| Urdu | 3 | 0% | 100% |
| Assamese | 2 | 0% | 100% |

## What each part of the design adds

![Design choices](charts/design_choices.png)

This chart uses mean reciprocal rank, which rewards putting the right job first rather than anywhere in the top five.

Some jobs, like "companion for an elderly person", sound close to almost every senior's story and kept appearing at the top of every list. We correct for this by lowering each job's score by how similar it is to 40 sample profiles. Without that fix, the right job is in the top five for only 74% of questions instead of 96%.

Param 2 lets us tell it what the text is for. Giving the question a short instruction ("retrieve job postings that suit this senior citizen") lifts the score from 91% to 96%.

We use the first 1024 of the 2048 numbers Param 2 returns for each text. That keeps almost all of the accuracy at half the memory.

## Keeping scams away from seniors

![Scams](charts/scams.png)

Across the 100 searches, keyword search put 118 scam postings into the top ten results. Matching by meaning alone cuts that to 42, because scam postings rarely describe real work. Anubhav's scam check then moves flagged jobs down and marks them in red, which leaves 7. Those 7 still carry the red warning, and we never hide a job without saying so.

We also measured the checks themselves on all 226 job postings. The numbers are cross-validated, so no job was scored by a threshold that was fitted on it.

| Check | Precision | Recall | What it means |
|---|---|---|---|
| Scam warning | 1.00 | 0.90 | Caught 18 of 20 scams with 0 false alarms |
| Age-bias warning | 0.92 | 1.00 | Caught all 12 age-biased postings with 1 false alarm |
| Light work | 0.81 | 0.96 | |
| Work from home | 0.82 | 0.76 | |

## Where it went wrong

Anubhav missed 3 of the 100 questions. For each one, here is the job we expected and the job Anubhav put first:

- I checked cloth for defects at a silk mill in Mysuru for 30 years, so I have a sharp eye for faults. My knees...  
  Expected "Food quality checker, packaged snacks". Anubhav put "Quality inspector, garment export unit" first.
- ప్రభుత్వ ప్రాథమిక పాఠశాలలో 30 ఏళ్లు టీచర్‌గా పనిచేశాను, చిన్న పిల్లలంటే చాలా ఇష్టం. హైదరాబాద్‌లో మధ్యాహ్నం తర్...  
  Expected "After-school care companion". Anubhav put "Primary school activity assistant" first.
- আমি উত্তর ২৪ পরগনার একটা সরকারি স্কুলের প্রধান শিক্ষক ছিলাম, মিড-ডে মিলের খাতা আর রান্নার তদারকিও দেখতাম। অবসর...  
  Expected "Field coordinator, school nutrition programme". Anubhav put "Daytime school van driver" first.

## Limits of this test

The jobs and the questions are made up. No open dataset of jobs for Indian seniors exists, and real profiles would raise privacy problems. We wrote the questions ourselves with help from AI tools, so they are cleaner than what real users would type. These questions are probably also easier than the 50 we used while building Anubhav, which were written to be hard and scored 80%. The fair summary is that Anubhav finds a right job in the top five between 80% and 96% of the time, depending on how hard the question is.

Each question has only one to three expected jobs. If Anubhav puts a different but reasonable job first, that still counts against it here, so these numbers are if anything a little low.

## Checking our work

Every number on this page comes from a file in this folder. `queries.json` has all 100 questions and their expected jobs, and `outputs/` has the actual top ten that each system returned for each question. Run `python evaluation/run_eval.py` to reproduce everything. It makes no model calls if the cache is warm.
