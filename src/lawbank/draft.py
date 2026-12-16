"""Turn a section of law into a draft concept for a person to review.

The drafting model is whatever command you point at: the prompt goes to its standard
input and it must print one YAML concept. With no command, a stub is written instead.
Drafts always land in concepts/drafts with status "draft" and are never exported until
someone changes the status.
"""
from __future__ import annotations

import datetime as dt
import re
import shlex
import subprocess
from pathlib import Path

import yaml

PROMPT = Path(__file__).resolve().parents[2] / "prompts" / "draft_concept.md"


def slug(ident: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", ident.lower().replace("/us/", "")).strip("-")


def build_prompt(row, template: str | None = None) -> str:
    template = template or (PROMPT.read_text() if PROMPT.exists() else "{id}\n{heading}\n{text}")
    return (template.replace("{id}", row["id"]).replace("{heading}", row["heading"])
            .replace("{text}", row["text"][:12000]).replace("{slug}", slug(row["id"])))


def stub(row) -> dict:
    return {
        "id": slug(row["id"]), "title": row["heading"] or row["id"], "status": "draft",
        "checked": dt.date.today().isoformat(),
        "plain": "TODO: two plain sentences on what this section requires and why.",
        "misconception": "TODO",
        "sources": [{"cite": row["id"], "label": row["heading"]}],
        "items": [{"stem": "TODO", "correct": "TODO",
                   "wrong": [{"text": "TODO 1", "why": "TODO"}, {"text": "TODO 2", "why": "TODO"},
                             {"text": "TODO 3", "why": "TODO"}],
                   "explain": "TODO"}],
    }


def draft(row, out_dir, drafter_cmd: str | None = None, timeout: int = 600) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    concept = stub(row)
    if drafter_cmd:
        res = subprocess.run(shlex.split(drafter_cmd), input=build_prompt(row), text=True,
                             capture_output=True, timeout=timeout)
        if res.returncode != 0:
            raise RuntimeError(f"drafter failed: {res.stderr.strip()[:400]}")
        body = re.sub(r"^```(?:yaml)?\s*|\s*```\s*$", "", res.stdout.strip())
        parsed = yaml.safe_load(body)
        if isinstance(parsed, list):
            parsed = parsed[0]
        if not isinstance(parsed, dict):
            raise RuntimeError("drafter did not return a YAML mapping")
        concept.update(parsed)
        concept["status"] = "draft"  # a model's output is never trusted until reviewed
        concept.setdefault("sources", [{"cite": row["id"], "label": row["heading"]}])
    path = out_dir / f"{concept['id']}.yaml"
    path.write_text(yaml.safe_dump([concept], sort_keys=False, allow_unicode=True, width=100))
    return path
