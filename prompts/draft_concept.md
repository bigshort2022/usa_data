You are drafting one study concept from a section of US federal law. A person will review it.

Rules:
- Use only what the section text below says. If the text does not support a claim, leave it out.
- Write for a beginner. "plain" is at most two sentences and defines any term it uses.
- "misconception" is the wrong belief a learner is most likely to hold about this rule.
- Write 2 multiple-choice items. Each has one correct answer and exactly 3 wrong answers.
  Every wrong answer has a "why": what makes it tempting and what makes it wrong.
- Do not quote the statute at length. Paraphrase.
- Output one YAML mapping and nothing else, with these keys:
  id, title, plain, misconception, sources, items

Use this id: {slug}
Use this source entry: {cite: "{id}", label: "<short name of the section>"}

Section {id}
Heading: {heading}

Text:
{text}
