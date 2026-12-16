# lawbank

Federal law in, cited study concepts out.

`lawbank` downloads the United States Code and the Code of Federal Regulations from their
official publishers, turns every section into a searchable record with its cross-references,
and keeps a **concept bank** on top: plain-words explanations and practice questions, each
tied to the section of law it rests on. The concept bank exports to one JSON file that the
SIE Capital Run game and the study guide can read.

## Status

- **Tested:** 12 Python tests cover both parsers, the database, search, citation links,
  question templating, validation, drafting and export, against small hand-written sample
  files. 8 Node tests cover the learning engine: review scheduling, mastery, mock exams,
  grading and saved progress. The game and Exam Hall were played through in a headless browser.
- **Not yet tested:** a real download. The machine this was written on could not reach
  uscode.house.gov, ecfr.gov or govinfo.gov. Expect to fix parser details on the first real
  run; `lawbank doctor` shows section counts per title so gaps are easy to spot.
- **Seed concepts:** 69 concepts written by hand, spread close to the exam's weights
  (14% / 42% / 32% / 12% against 16 / 44 / 31 / 9). None has been reviewed by a licensed person.
  Their law citations are unverified until `lawbank concepts validate` runs against a built
  database: it checks that each cited section exists and contains an expected keyword.

- **Known risk on the first download:** in December 2026 the US Code site said it was
  running in a temporary format with some features unavailable. `lawbank fetch usc` finds
  its files by reading the download page. If it reports no links, pass a release-point page
  directly, for example
  `--usc-page "https://uscode.house.gov/download/releasepoints/us/pl/119/102not101/usc-rp@119-102not101.htm"`
  (use the newest release point listed on the site).

## Quick start

```bash
pip install -e ".[dev]"
pytest                                  # no network needed
node --test tests/engine.test.js

export LAWBANK_DATA=/Volumes/YourDrive/lawbank   # downloads are large; keep them off the repo

# Start small: the titles the SIE touches
lawbank fetch usc --titles 12,15,26,29,31
lawbank fetch cfr --titles 12,17,31
lawbank fetch agencies
lawbank build
lawbank doctor

# Then everything
lawbank fetch all
lawbank build
```

The whole US Code and CFR are several gigabytes of XML. Measure after the first title
before committing to the full download. Nothing under `data/` is committed to git.

## Using it

```bash
lawbank search "registration statement" --corpus usc
lawbank show /us/usc/t15/s77e
lawbank cites /us/usc/t15/s78j        # what it cites, what cites it, which CFR parts rest on it

lawbank concepts validate             # schema, question collisions, every citation resolves
lawbank concepts coverage             # concepts per exam section against the exam weights
lawbank concepts export --out bank.json
```

Section ids follow one pattern:

| Source | Example |
| --- | --- |
| US Code | `/us/usc/t15/s77e` is 15 U.S.C. 77e |
| CFR | `/us/cfr/t17/s240.10b-5` is 17 CFR 240.10b-5 |
| CFR part | `/us/cfr/t17/pt240` is 17 CFR part 240 |

## The concept bank

Concepts live in `concepts/` as YAML, one list per file. Each concept has:

| Field | Meaning |
| --- | --- |
| `id`, `title` | Stable lower-case id and a one-line title |
| `exam_section` | 1 to 4 for the SIE; omit for off-syllabus material |
| `status` | `draft` (never exported), `seed` (hand-written, unreviewed), `reviewed` |
| `checked` | Date the rule was last checked |
| `changed` | Note on a recent rule change, so old and new values are both known |
| `plain` | The idea in two or three plain sentences |
| `misconception` | The wrong belief the concept is built to break |
| `mechanic` | How the game lets the player do it |
| `sources` | `cite` (a section id) or `url`, each with a `label`. A `cite` should carry `expect`: a word or phrase that must appear in that section, so a wrong section number is caught |
| `items` | Questions: `stem`, `correct`, exactly three `wrong` options each with a `why`, and `explain` |

Questions can draw fresh numbers. Give `params` and write expressions in braces:

```yaml
- stem: "A {coupon}% bond trades at ${price}. Its current yield is closest to"
  params: {coupon: [4, 5, 6, 8], price: [800, 900, 1100, 1250]}
  correct: "{coupon * 10 / price * 100:.2f}%"
```

Expressions allow arithmetic and `round`, `min`, `max`, `abs`, and nothing else.
Validation renders every combination and fails if two options ever come out the same.

## The game and Exam Hall

`web/` holds the study front end. It reads `web/bank.json`, which is generated:

```bash
lawbank concepts export --out web/bank.json    # a test fails if this is out of date
python3 -m http.server --directory web         # then open http://localhost:8000
```

| File | What it is |
| --- | --- |
| `engine.js` | The learning engine, with no dependencies. Five review boxes with gaps of 0, 1, 3, 7 and 16 days; a miss returns a concept to the first box. Mastery is three correct answers on three different days, each inside a minute. Builds mock exams by exam weight and grades them. Progress is saved in the browser's local storage |
| `hall.js` | Exam Hall: review of due concepts, timed mock exams (25 or 80 questions), a progress table and the weakest concepts with the wrong answer picked most often |
| `index.html` | SIE Capital Run, the first-person game. Each district deals a short shift of due and new concepts from the bank and shows why a wrong answer is wrong |
| `exam.html` | Exam Hall on its own page, for phones or machines without WebGL |
| `build.py` | Writes `dist/` with the scripts inlined into one page, for hosts that prefer a single file |

The "ready" signal is two full-length mock exams at 80% or better with no section under 70%.
It is a signal, not a guarantee, and with 69 concepts a long exam repeats concepts.

## Drafting concepts from the law

```bash
lawbank concepts draft /us/usc/t15/s77w
lawbank concepts draft /us/usc/t15/s77w --drafter-cmd "your-model-cli"
```

Without a command this writes a stub to fill in. With one, the prompt in
`prompts/draft_concept.md` plus the section text goes to the command's standard input,
and it must print one YAML concept. Any local or hosted model that reads stdin works.

Drafts always land in `concepts/drafts/` with `status: draft`, whatever the model says,
and are left out of exports until a person changes the status. A model's summary of a
statute can be wrong in ways that read smoothly, so review is not optional.

## What "the entire US Code and CFR" means here

The database holds all of it. The concept bank does not, and should not: most federal law
has nothing to do with the exam. Concepts are written or drafted section by section, on
demand, starting from what the SIE tests.

## Limits

- **FINRA and MSRB rules are not included.** They are written by private self-regulatory
  organizations, not the federal government, and are their own copyrighted text. Concepts
  link to those rules and paraphrase them. Federal statutes and regulations are public domain.
- **The US Code is not the same as the acts by section number.** "Section 5 of the
  Securities Act" is 15 U.S.C. 77e. Concept labels give both.
- **CFR cross-references are found by pattern.** Citations written in unusual forms are missed.
- **Appendices and notes are skipped.** Only numbered sections are stored.
- **`gov/bodies.yaml` is a small hand-written map** of the regulators the SIE covers. The
  eCFR agency list, loaded by `fetch agencies`, covers every federal agency and its CFR chapters.

## Layout

```
src/lawbank/   fetch.py  uslm.py  ecfr.py  db.py  concepts.py  template.py  draft.py  cli.py
concepts/      section1..4/*.yaml, drafts/
gov/           bodies.yaml
prompts/       draft_concept.md
web/           engine.js  hall.js  index.html  exam.html  bank.json  build.py
tests/         fixtures, Python tests, engine.test.js
```

## Sources

- US Code XML: https://uscode.house.gov/download/download.shtml
- eCFR API: https://www.ecfr.gov/developers/documentation/api/v1
- GovInfo bulk eCFR: https://www.govinfo.gov/bulkdata/ECFR
