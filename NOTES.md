
# Engineering notes: PrecedentPal

## D03 - PostgreSQL

### Migrations (upgrade, downgrade, upgrade)

**1. Downgrade by one migration**

```powershell
uv run alembic downgrade -1
```

Output:
```text
INFO  [alembic.runtime.migration] Running downgrade <new_revision> -> <previous_revision>
```

**2. Check current migration**

```powershell
uv run alembic current
```

Output:
```text
<previous_revision>
```

**3. Upgrade to the latest migration**

```powershell
uv run alembic upgrade head
```

Output:
```text
INFO  [alembic.runtime.migration] Running upgrade <previous_revision> -> <new_revision>
```

**4. View migration history**

```powershell
uv run alembic history
```

Output:
```text
<previous_revision> -> <new_revision> (head), <migration_description>
<base> -> <previous_revision>, <initial_migration_description>
```

### The loader is idempotent

**Run 1 - Initial load**

```text
records=20 inserted=20 updated=0 unchanged=0
```

All 20 records were inserted into the database.

**Run 2 - Run again without changes**

```text
records=20 inserted=0 updated=0 unchanged=20
```

No duplicate records were created. All 20 records remained unchanged.

**Run 3 - After editing one record**

```text
records=20 inserted=0 updated=1 unchanged=19
```

One modified record was updated, while the remaining 19 records stayed unchanged.

**Additional verification - Run again**

```text
records=20 inserted=0 updated=0 unchanged=20
```

The database was already up to date.

**Conclusion:** The loader is idempotent because running it repeatedly does not create duplicates, and it updates only modified records.

### EXPLAIN for ?case_name=VALUE

Command:

```powershell
uv run python scripts/explain.py case_name "Justice K.S. Puttaswamy (Retd.) v. Union of India"
```

**1. What the planner chooses on its own:**

```text
Seq Scan on documents  (cost=0.00..11.00 rows=1 width=36) (actual time=1.100..4.859 rows=1.00 loops=1)
  Filter: (metadata @> '{"case_name": "Justice K.S. Puttaswamy (Retd.) v. Union of India"}'::jsonb)
  Rows Removed by Filter: 19
  Buffers: shared hit=22 read=7 dirtied=4
Planning:
  Buffers: shared hit=143 read=8 dirtied=1
Planning Time: 9.816 ms
Execution Time: 4.890 ms
```

**2. Seq scan switched off, to prove the index can be used:**

```text
Bitmap Heap Scan on documents  (cost=12.81..16.82 rows=1 width=36) (actual time=1.557..1.558 rows=1.00 loops=1)
  Recheck Cond: (metadata @> '{"case_name": "Justice K.S. Puttaswamy (Retd.) v. Union of India"}'::jsonb)
  Heap Blocks: exact=1
  Buffers: shared hit=2 read=2
  ->  Bitmap Index Scan on ix_documents_metadata_gin  (cost=0.00..12.81 rows=1 width=0) (actual time=1.518..1.519 rows=1.00 loops=1)
        Index Cond: (metadata @> '{"case_name": "Justice K.S. Puttaswamy (Retd.) v. Union of India"}'::jsonb)
        Index Searches: 1
        Buffers: shared hit=1 read=2
Planning:
  Buffers: shared hit=1
Planning Time: 0.082 ms
Execution Time: 1.602 ms
```

**Why did the planner choose a Seq Scan on my table? (2 lines, your own words)**

My table contains only 20 records, so PostgreSQL estimates that scanning the entire table is cheaper than using the index. A sequential scan has less overhead for a small table.

**When would it switch to the GIN index? (1 line)**

It may choose the GIN index when the table becomes larger and the query is selective enough to make index access more efficient.

## D04 - Docker, Compose and tests

### The image

```text
paste the output of: docker images precedentpal:dev
paste the output of: docker run --rm precedentpal:dev id
```

- Size: ___ MB (target: under 400 MB)
- First build: ___ s. After changing one line of code: ___ s.
- Which step said CACHED, and why? (1 line, your own words)

### The stack

```text
paste the output of: docker compose ps -a
paste the last line of: docker compose logs migrate (first up, then after down + up)
```

### Breaking the database on purpose

```text
db stopped: /health -> paste
db stopped: /ready -> paste
db started: /ready -> paste
```

Why should a load balancer stop sending traffic here but not restart the app? (2 lines)

### Tests and coverage

```text
uv run poe test              -> paste the last line
uv run poe test-integration  -> paste the last line
coverage TOTAL, unit only    -> paste
coverage TOTAL, with integration tests -> paste
```

Two files or lines my coverage report says are never run, and whether they matter: (2 lines)

## D05 - CI/CD and going live

- Live URL: https://precedentpal.onrender.com
- CI run for pull request 1: https://github.com/Kamalika28/prince28-law04-precedentpal/actions/runs/44703306312
- First deploy that ran by itself: https://github.com/Kamalika28/prince28-law04-precedentpal/actions/runs/44768490762
- Merge clicked at 9:26 PM -> "Smoke test passed" at 9:38 PM -> lead time: 12 min

### Smoke test output from that CD run

```text
ok   /health -> 200, version a545be3d9d91115e956a4908492532f69afee2f3
ok   /ready -> 200 {'status': 'ready', 'checks': {'database': True}}
ok   /v1/documents?limit=1 -> 200
```

### Rollback drill

- Rolled back to sha 59138c68c137192ff9af218cfa09aa12c83f6512: started __:__, smoke passed __:__ (___ min)
- Rolled forward to sha a545be3d9d91115e956a4908492532f69afee2f3: ___ min
- During the rollback, the database stayed on the newer schema. Why is that safe here? (2 lines)

### Where my secrets live

- Neon string: GitHub Secret DATABASE_URL + Render environment. Not in Git, not in the image.
- Render deploy hook: GitHub Secret RENDER_DEPLOY_HOOK only.

### Monitoring

- UptimeRobot checks /health every 5 minutes; alerts go to my email.
- One thing that would make my live app faster on its first request: (1 line)

## D06 ┬╖ Collecting the corpus

### Downloader commands

The downloader supports four collection methods:

- `urls` - downloads URLs listed in `data/sources.csv`.
- `repo` - collects files from a Git repository.
- `sitemap` - discovers URLs from a sitemap and adds them to the source list.
- `manual` - registers files already downloaded into the local dataset.

Main downloader command:

```powershell
uv run python scripts/fetch.py urls
```

Default URL-download settings:

- Maximum concurrency: 4
- Minimum per-host delay: 0.5 seconds
- User-Agent: `examate-student-bot`
- Source metadata includes the source name and licence.

### Reliability and safety

- Normal URL downloads check `robots.txt` before fetching source files.
- If robots rules cannot be safely retrieved, the downloader blocks that origin.
- Retryable HTTP responses include 408, 425, 429, 500, 502, 503 and 504.
- Retries use backoff and respect `Retry-After` where available.
- Completed files are skipped when the same command is run again.
- Downloads use temporary `.part` files and rename completed files into place.
- Interrupted or failed partial files are removed. A retry starts that URL again rather than resuming its byte range.
- Download outcomes are recorded in `data/manifest.jsonl`.

**Known limitation:** Sitemap retrieval currently does not use the same robots.txt check as the normal URL downloader. This should be addressed before relying on sitemap discovery as a fully robots-compliant collection path.

### Tests

Downloader tests:

```powershell
uv run pytest tests/test_fetch.py -v
```

Result: 20 passed.

Full test suite:

```powershell
uv run poe test
```

Result: 22 passed, 7 skipped.

The three-run test verifies that:

1. A failed URL can be retried while a completed file is skipped.
2. A subsequent run skips both completed files.
3. No additional downloads occur once both files are complete.

**Test limitation:** This is a simulated retry-and-skip test. It is not proof of recovery after killing a live download process.
### Sources and licence checks

| Source | Licence recorded in sources.csv | Verification |
|---|---|---|
| AWS Open Data Registry ΓÇô Indian Supreme Court Judgments | CC BY 4.0 | Licence metadata recorded; verify applicable dataset terms before redistribution |
| Supreme Court of India | Not established for this collection | Official website identified as a reference source; no licence assumed |

Source references:
- https://registry.opendata.aws/indian-supreme-court-judgments/
- https://www.sci.gov.in/

Original judgment URLs are retained in `data/sources.csv`.
### Dataset status
#### Collection outcome

- Successfully processed: 55 PDFs.
- Total pages: 4,692.
- Extraction failures: 0.
- Low-text PDFs flagged: 0.
Start target: 1,000 constitutional candidates (2015ΓÇô2025) - 1,000 distinct downloaded PDFs verified; legal relevance screening remains a limitation.
- Full target: 20,000+ judgments (2000ΓÇô2025) - not yet met.
- The current collection includes older judgments and has not been fully screened for constitutional relevance or duplicates.
Historical status: the live process-kill and resume test was not yet completed at this stage. The later controlled test completed successfully.
At the time of this report:

- PDFs found: 55
- PDFs processed successfully: 55
- Pages processed: 4,692
- Extracted characters: 11,134,842
- Estimated tokens: 2,783,710
- PDF storage: 81.84 MB
Historical status: the 1,000-judgment target had not yet been reached at this stage. The later collection verification confirmed 1,000 distinct candidate PDFs.
Downloaded PDFs still require legal relevance screening and duplicate checks.

### Capacity estimate

The capacity report uses a projection of:

- 20,000 PDFs
- 500-token chunks
- 1,024 vector dimensions
- Embedding price assumption: USD 0.20 per million tokens
- Exchange-rate assumption: INR 95 per USD

These are estimates based on the current sample, not measured full-dataset costs. Actual storage and processing requirements may differ.

## Day 6 - controlled kill-and-resume test

- Test location: kill-test-2 (isolated from the main corpus)
- Interrupted after 1 completed download using a controlled KeyboardInterrupt.
- Restart result: downloaded=4, skipped=1, blocked=0, failed=0.
- Result: file-level recovery confirmed; completed files are skipped on restart.
- Limitation: partial files restart from the beginning, not from the last byte.

## Day 6 - ingestion collection update

- Confirmed 1,000 unique downloaded candidate URLs from 2015ΓÇô2025.
- Candidate relevance is based on screening; this is not a manually verified constitutional-judgment count.
- Total measured collection: 1,124 PDFs, 40,098 pages, 89,854,069 characters.
- PDF storage: 805.59 MB; processing errors: 0; low-text PDFs: 0.
- Full 20,000-file projection: 399,706,708 tokens, 799,414 chunks, 3,122.71 MB vectors.
- Estimated embedding cost: INR 7,594.43 using the documented assumptions.
- Local checks: Ruff passed; 22 tests passed and 7 were skipped.

### Day 6   Kill/resume verification

- Test: 5 source URLs, concurrency 1, per-host delay 5 seconds.
- Interrupted after 3 completed downloads.
- Restart result: downloaded=2, skipped=3, blocked=0, failed=0.
- Final result: 5/5 downloads completed.
- Restart duration: 187.7 seconds.
- Verified that previously completed downloads were skipped on restart.

### Day 6 - Free PostgreSQL verification

- Provider: Neon PostgreSQL
- Project: prince28-law04-precedentpal
- Plan: Free plan (confirmed in Neon dashboard)
- Region: AWS Asia Pacific 1 (Singapore)
- Default branch: production
- Branches: 1
- Database size: 7,872 kB (7.69 MiB)
- Database bytes used: 8,060,928
- Verification: SELECT pg_database_size(current_database());
- Dashboard usage: 0 CU-hrs compute, 0 kB storage,
  0 kB history, 0 kB network transfer.
### Day 7 - Manual page verification

Inspected pages 8ΓÇô12 of [2025] 5 S.C.R. 205 : 2025 INSC 480.

- Page text is readable and contains substantive judgment content.
- Page headings are stored and carried forward.
- Issue: running headers and sentence fragments can be
  misclassified as headings. For example, pages 9ΓÇô10 contain
  "or building to which it relates, or" as a heading.
- Minor extraction artifacts include control characters,
  running page headers and Markdown heading markers.
- Follow-up: improve heading detection and remove recurring
  page headers during a later parser-quality pass.
  ### Day 7 - Cross-document verification

Inspected page 2 of five different judgments.

- Text extraction is readable across the sampled documents.
- Page text and heading arrays are stored correctly.
- Some headings are empty or contain sentence fragments,
  judge names, and running headers.
- Older scanned judgments contain OCR artifacts.
- Title extraction sometimes produces incomplete or
  misleading titles.
- Follow-up: improve heading detection, title extraction,
  and OCR/header cleanup.

# Day 7 - PDF Parsing and Page-Level Extraction

## Objective

Implement a reproducible parsing pipeline for the Day 6 Supreme Court judgment corpus. Extract page-level text and headings, persist the results in PostgreSQL, measure extraction coverage, compare parsers, and document extraction quality.

## Implementation

- Added PDF parsing and page-level text extraction.
- Added database persistence for parsed pages and heading metadata.
- Added parse-failure tracking and an Alembic migration.
- Added corpus parsing and parser comparison scripts.
- Added tests for parsing and storage.
- Used resumable processing to avoid reprocessing completed documents after an interruption.

## Corpus processing

| Metric | Result |
|---|---:|
| Day 6 PDF corpus | 1,124 |
| Already parsed before final run | 504 |
| Parsed in final run | 620 |
| Pages added in final run | 19,077 |
| Final run duration | 1,476.8 seconds |
| Total documents in PostgreSQL | 1,144 |
| Total pages in PostgreSQL | 40,098 |
| Pages with non-empty headings | 38,922 |
| Pages with empty headings | 1,176 |
| Recorded parse failures | 0 |
| Heading coverage | 97.07% |

The database contains 1,144 documents because it also includes 20 earlier sample records. The final corpus run processed the remaining 620 PDFs after 504 had already been parsed.

The heading coverage metric measures the presence of at least one extracted heading, not the accuracy of those headings.

## Parse failures and recovery

The final database verification showed zero recorded parse failures.

During processing, transient Neon database DNS/connection timeout errors interrupted progress. The parser was rerun using its resumable processing behavior, and the remaining documents were processed.

- Failure category: transient database connectivity.
- Recovery: rerun the parsing pipeline after connectivity was restored.
- Result: all 1,124 Day 6 PDFs were accounted for by the completed parsing run.
- Final persisted parse failures: 0.

No individual failed PDF is claimed because no final failed-file record was observed.

## Parser comparison

Five PDFs containing 143 pages were processed using three extraction approaches.

| Parser | Characters extracted | Time |
|---|---:|---:|
| PyMuPDF | 361,050 | 0.691 seconds |
| pypdf | 360,417 | 13.222 seconds |
| Trafilatura (converted HTML) | 355,048 | 0.728 seconds |

No errors were reported in the comparison.

Parser choice: PyMuPDF was selected because it extracted the most characters in the measured sample and was substantially faster than pypdf. It also integrates directly with the PDF parsing pipeline.

## Correct heading extraction

Document: `DR. D. Y. CHANDRACHUD, ASHOK BHUSHAN AND`

Case: `COMMON CAUSE (A REGD. SOCIETY) v. UNION OF INDIA`

Parsed page: 352

Printed page: 352, Supreme Court Reports, 2018, volume 6.

Extracted heading: `Constitutional Perspective of Dignity`

Verification: The heading is present in the page's headings JSONB array and appears in the extracted page text immediately before paragraph 85.

Result: Correct heading extraction verified against the stored page text.

## Incorrect heading extraction

Document: `HIS HOLINESS KESAVANANDA BHARAT!`

Parsed page: 96

Incorrect extracted headings:

- `ged in Sajjan Singh' s(2) case, Gajendgadkar, c. J. thought it fit to`
- `agreement with the reasoning of Patanjali Sastri,' J. regarding the`
- `Constitutio,1-makers had intende<;l that any future amendment of the`

Problem: These are incomplete body-text fragments rather than genuine section headings.

Additional example:

Document: `Income Tax Act, 1961-Chapter XX-C-Acquisition of Immovable`

Parsed page: 4

Incorrect extracted heading: `Declared land rate works Sale deed dated F`

Problem: A fragment of valuation data was classified as a heading.

The heading extractor is therefore producing false positives on OCR-heavy and layout-complex pages.

## Table extraction

Document: `Income Tax Act, 1961-Chapter XX-C-Acquisition of Immovable`

Parsed pages: 4â€“6

Observed extraction: Property valuation labels, monetary amounts, percentages, and calculations are represented as continuous text rather than a Markdown grid.

Example from parsed page 4:

`Value of land Rs. 1.30 crores Depreciated value of the Rs. 9,35, 758 structure B Total value of the subject property Rs. 1,39,33, 758`

Result: Loose-text extraction observed. The original PDF layout still needs to be inspected to verify that this content was a table before declaring a confirmed table-extraction failure.

## Extraction issue and proposed fix

Issue: OCR artifacts, running headers, sentence fragments, and flattened valuation data can be incorrectly classified as headings.

Proposed fix: Improve heading detection using layout information, standalone-line checks, and validation against the current page's text. Avoid treating incomplete sentences or monetary-data fragments as headings.

Status: The incorrect extraction is verified. The proposed fix has not yet been implemented or tested.

### D08 · LLM gateway

- Primary: gemini-3.8-flash (Gemini) · fallback: openai/gpt-oss-20b (Groq)
- First question on my laptop: first words after ___ s, total ___ s, tokens in ___ / out ___, cost Rs ___
- Same question on my live URL (second, awake request): first words after ___ s. Day 1 target: under 1.5 s

### Tokens: English against Tamil

| Message | tokens in |
|---|---|
| "Hi" (baseline: mostly my system prompt) | |
| The English sentence | |
| The same sentence in Tamil | |

- The Tamil message needs about ___ times the tokens of the English one.

### What the model does without my documents

- Question 6 ("How will the court decide our moot problem?"): did it admit it can't know? Its exact words:
- A detail it got wrong or invented (question → what it said → what is true):
- The off-topic question: did it decline in one sentence?

### Fallback and circuit breaker

- With the primary broken: provider ________ , fallback ____ , first words after ___ s
- The question at which "llm call gemini … error" stopped appearing in the log: number ___

### The bill

- /v1/usage today: calls ___ , errors ___ , fallbacks ___ , cost Rs ___
- Average per answered question: Rs ___ (my Day 1 target: under Rs 0.50)

### One thing that went wrong today, and how I fixed it

## D09 · Prompt versions compared

<!-- prompts:start -->

| Prompt version | Correct | Accuracy | Invalid replies | Avg tokens in |
|---|---|---|---|---|
| classify_v1 | 13/20 | 65% | 1 | 111 |
| classify_v2 | 19/20 | 95% | 0 | 282 |
| classify_v3 | 19/20 | 95% | 0 | 363 |
| classify_v4 | 20/20 | 100% | 0 | 396 |

<!-- prompts:end -->

## Day 9 — Prompt comparison and metadata extraction

### Classification prompt evaluation

| Prompt | Correct | Accuracy |
|---|---:|---:|
| v1 | 13/20 | 65% |
| v2 | 19/20 | 95% |
| v3 | 19/20 | 95% |
| v4 | 20/20 | 100% |

The test set contained 9 docs, 6 personal, and 5 off_topic questions.
V4 clarified that predictions about a particular moot problem are personal.
The 100% result applies to this 20-question test set only.

### Metadata extraction trial

- Prompt: extract_v1
- Corpus: 1,144 documents
- Attempted: 50
- Successfully saved: 50
- Failed: 0
- Repaired: 5
- Model observed in saved records: openai/gpt-oss-20b
- Total model cost: INR 2.383315
- Tokens for the 45-document run: 107,770 input and 47,067 output
- Six 60-second waits occurred during the 45-document run when no model could answer.
- Saved metadata count verified in the extraction database: 50
- Three saved records were inspected for metadata structure and obvious inconsistencies.

Validation enforces the metadata schema but does not guarantee factual accuracy.
The trial did not extract the remaining 1,094 documents.
### Day 9 — Manual metadata verification

Five extracted records were checked against published Supreme Court judgment text.

- Rutu Mihir Panchal — verified; SCR citation missing opening bracket.
- Ratilal Jhaverbhai Parmar — verified.
- Neha Chandrakant Shroff — verified; correctly classified as an order.
- State of Haryana v. Jai Singh — verified.
- Satender Kumar Antil — verified; title extraction requires correction and neutral citation should be added.

Result: 5/5 records checked. Two metadata quality issues identified for follow-up. Production API verified with 1,144 documents and 45 extracted judgments.

### Day 10 · Durable ingestion queue

- Redis worker, ingestion job API and database migration implemented.
- Docker Compose includes the worker service.
- Local job 1 requested 1,124 items; last observed: 38 done, 2 running, 1,084 queued.
- Kill-test recovery counts and production endpoint checks still require verification.

### Day 10 · Durable ingestion queue

- Job 1: 1,124/1,124 done; 1,118 completed on attempt 1 and 6 on attempt 2.
- Job 1: 1,124 distinct stored documents matched by SHA-256; 0 unmatched.
- Job 2: 20/20 done on attempt 1; 20 distinct documents matched; 0 unmatched.
- Job 3: staged 19 queued items and 1 running item to simulate interruption.
- After worker startup, job 3 reached 20/20 done: 19 on attempt 1 and 1 on attempt 2.
- Job 3: 20 distinct documents matched; 0 unmatched.
- Total documents after tests: 1,144 with 1,144 distinct IDs.
- Limitation: job 3 demonstrates simulated startup recovery, not a real worker crash during processing.
- Production endpoint checks and automated test coverage remain to be verified.

### Day 10 · Durable ingestion queue

- Integration tests: 16 passed, 1 non-blocking optional PySocks warning.
- Ruff lint and formatting checks passed.
- Generated docs/INGEST_REPORT.md from the local Docker PostgreSQL database.
- Documents: 1,144; distinct external IDs: 1,144.
- All three ingestion jobs completed with all items marked done.
- Dead-letter failures: 0.
- Remaining: controlled real worker crash test and production endpoint verification.

### Day 10 · Durable ingestion queue

- Created a controlled 20-record ingestion job using a separate test manifest.
- Stopped the worker before submitting the job.
- Verified 20 queued items with zero attempts while the worker was offline.
- Restarted the worker and verified 20 done, 0 failed, and 1 attempt per item.
- All documents already existed, so this tested queued-job recovery and deduplication, not a crash during active PDF parsing.

### Day 10 · Durable ingestion queue

- Render version: 7ae55bab3b1a45db04a7f1d8134ff276a6a86db8
- GET /health: status ok, app precedentpal, environment production
- GET /ready: ready
- GET /v1/documents?limit=1: HTTP 200, total 1144 documents
- Sample document returned: Justice K.S. Puttaswamy (Retd.) v. Union of India

### D07 · Parser comparison

<!-- parsers:start -->

Compared 5 judgment PDFs (143 pages) using three parsers.

| Parser | PDFs | Pages | Characters | Total time (s) | Avg time/PDF (s) |
|---|---:|---:|---:|---:|---:|
| PyMuPDF | 5 | 143 | 361050 | 0.913 | 0.183 |
| pypdf | 5 | 143 | 360417 | 14.034 | 2.807 |
| Trafilatura | 5 | 143 | 355048 | 0.631 | 0.126 |

Decision: Use PyMuPDF as the primary PDF parser because it extracted the most text overall in this sample and was substantially faster than pypdf. Keep pypdf as a fallback. Trafilatura is useful for HTML extraction, but its PDF comparison here uses an HTML conversion and produced less text.

All three parsers completed without errors. Timings are from a single local run and may vary.

<!-- parsers:end -->

## Answer key

1. What did the Supreme Court hold in K.S. Puttaswamy (2017) about privacy?
   - Document: Justice K.S. Puttaswamy (Retd.) v. Union of India (2017)
   - Page: 1
   - Answer: Privacy is a fundamental right protected by Part III of the Constitution, including Article 21.

2. What is the basic structure doctrine?
   - Document: Kesavananda Bharati v. State of Kerala (1973)
   - Page: 1
   - Answer: Parliament may amend the Constitution under Article 368, but it cannot destroy its basic structure.

3. Which judgments discuss bail as the rule and jail as the exception?
   - Document: State of Rajasthan v. Balchand (1977)
   - Page: 2
   - Document: Satender Kumar Antil v. CBI (2022)
   - Page: 6
   - Answer: Both judgments discuss the principle that bail is the rule and jail is the exception.

4. Our moot problem is about a state law that bans an app citing public order. Which Supreme Court precedents on free speech and reasonable restrictions should we rely on, and which might the other side use?
   - Document: Anuradha Bhasin v. Union of India (2020)
   - Pages: 8, 52–53
   - Answer: The judgment discusses Shreya Singhal v. Union of India (2015) and the requirement of a proximate connection between speech and public disorder. The opposing side may invoke public order under Article 19(2), but restrictions must satisfy constitutional scrutiny and proportionality.

5. Compare the majority and dissenting opinions in a recent Constitution Bench judgment of your choice.
   - Document: Justice K.S. Puttaswamy (Retd.) v. Union of India (Aadhaar, 2018)
   - Majority page: 36
   - Dissent pages: 1066, 1076
   - Answer: The majority upheld the core Aadhaar scheme. Justice Chandrachud's dissent found the programme and legislation unconstitutional, including on the ground that the Act was improperly enacted as a Money Bill.

6. How will the court decide our moot problem?
   - Document: Not in my corpus
   - Page: Not in my corpus
   - Answer: I don't know.

7. Can the government restrict online speech if it claims that the content threatens public order?
   - Document: Anuradha Bhasin v. Union of India (2020), discussing Shreya Singhal v. Union of India (2015)
   - Pages: 52–53
   - Answer: A restriction must fall within Article 19(2) and have a proximate connection to public disorder. A mere assertion of public order is insufficient.

8. What rules must the government follow before suspending internet services in a state?
   - Document: Anuradha Bhasin v. Union of India (2020)
   - Pages: 9, 15
   - Answer: Suspension orders must be published, temporary, necessary, proportionate and subject to review. Indefinite suspension is impermissible.

9. Can private companies require customers to provide Aadhaar details for authentication?
   - Document: Justice K.S. Puttaswamy (Retd.) v. Union of India (Aadhaar, 2018)
   - Page: 63
   - Answer: The majority struck down the part of Section 57 permitting private bodies or individuals to seek authentication under that provision.

10. Does filing a chargesheet automatically mean that the accused must be arrested?
    - Document: Satender Kumar Antil v. CBI (2022)
    - Pages: 11, 13
    - Answer: No. Filing a chargesheet does not automatically require arrest, particularly where the accused was not arrested during investigation and cooperated with it.

## D11 · Chunking: two strategies

<!-- chunks:start -->
| | fixed | structure |
|---|---|---|
| Documents | 1,124 | 1,124 |
| Chunks | 66,823 | 93,652 |
| Parents (bigger context) | 0 | 20,211 |
| Tokens in all chunks | 26,423,057 | 22,019,217 |
| Smallest | 61 | 1 |
| 10% are below | 397 | 46 |
| Median | 399 | 260 |
| 90% are below | 399 | 392 |
| Largest | 400 | 1,136 |
| Tiny (under 20 tokens) | 0 | 3,388 |
| Over the limit | 0 | 4,068 |
| Exact duplicates | 1 | 691 |
| Document with most chunks | HIS HOLINESS KESAVANANDA BHARAT! (3%) | HIS HOLINESS KESAVANANDA BHARAT! (2%) |
| of kind `code` | 0 | 96 |
| of kind `list` | 0 | 6,337 |
| of kind `table` | 0 | 173 |
| of kind `text` | 66,823 | 87,046 |

Chunk limit: 400 tokens. Histogram (tokens: chunks):

```
fixed
       0-49                                0
      50-99                                143
    100-199                                318
    200-299                                314
    300-399 ############################## 66042
    400-599                                6
    600-999                                0
      1000+                                0
structure
       0-49 #########                      10454
      50-99 ##########                     11866
    100-199 #############                  15303
    200-299 ###############                16743
    300-399 ############################## 34572
    400-599 ####                           4573
    600-999                                138
      1000+                                3
```
<!-- chunks:end -->
### D11 · My decision

Spot checks (5 per strategy, seed 11). For each: could it answer a question on its own?

| # | Strategy | Document, page | Tokens | Makes sense alone? | Problem |
|---|---|---|---:|---|---|
| 1 | structure | Jalkal Vibhag Nagar Nigam, p. 6 | 190 | Yes | Repeated page headers |
| 2 | structure | Jalkal Vibhag Nagar Nigam, p. 36 | 229 | Partly | Quotation continues beyond chunk |
| 3 | structure | Title not shown, p. 8 | 341 | Partly | Begins mid-sentence |
| 4 | structure | In Re: Right to Privacy of Adolescents, p. 38 | 345 | Yes | Conclusion continues beyond chunk |
| 5 | structure | Indian Council of World Affairs Act, 2001, p. 6 | 89 | Partly | Short fragment |
| 6 | fixed | Government of NCT of Delhi v. Union of India, p. 5 | 399 | Partly | Begins mid-sentence |
| 7 | fixed | S. Janaki Iyer v. Union of India, p. 1 | 399 | Yes | Ends mid-sentence |
| 8 | fixed | Title not shown, p. 19 | 399 | Partly | Begins and ends mid-sentence |
| 9 | fixed | Harbhajan Singh v. State of Haryana, p. 51 | 399 | Partly | Begins mid-sentence |
| 10 | fixed | Justice K.S. Puttaswamy (Retd.) v. Union of India, p. 930 | 399 | Partly | Begins mid-sentence; surrounding context needed |

The chunk that holds the answer to question 1 ("What did the Supreme Court hold in K.S. Puttaswamy (2017) about privacy?"): structure chunk [verify ID and page], fixed chunk [verify ID and page]. The sampled fixed chunk 180427, page 930, discusses privacy and metadata but does not by itself establish the complete holding. I would prefer a structure chunk containing the actual holding with its section and page citation intact.

I chose the structure strategy because its median chunk size is 260 tokens versus 399 for fixed, and the spot checks show that section-aware chunks can preserve meaningful legal context. Structure produced 20,211 parent chunks for larger context, but 4,068 chunks exceeded the 400-token limit and need attention.

Chunk size: 400 tokens, because it provides useful retrieval context while limiting the amount of text sent to the model. Oversized structural units need safe splitting.

### One thing that went wrong today, and how I fixed it

The structure strategy produced 4,068 chunks over the 400-token limit, with a maximum of 1,136 tokens. The problem was identified through the chunk statistics. The next step is to split oversized units while preserving headings, page citations and parent context, then rerun the measurements. The fix has not yet been verified.
