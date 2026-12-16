# First run on the Mac mini

Run all of this on the **M4 Mac mini**, with the external drive plugged into it.
Nothing here needs the other machines.

## 1. One-time setup

```bash
# Tools (skip any you already have)
brew install python@3.12 node gh

# Sign in to GitHub so the clone works if the repo is private
gh auth login

# Get the code
cd ~
gh repo clone bigshort2022/usa_data
cd usa_data

# Isolated Python environment
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Confirm it works before downloading anything
pytest -q
node --test tests/engine.test.js
```

Expected: 12 Python tests pass and 8 Node tests pass.

## 2. Point it at the external drive

```bash
ls /Volumes                      # find your drive's name
export LAWBANK_DATA="/Volumes/YOUR_DRIVE_NAME/lawbank"
mkdir -p "$LAWBANK_DATA"
```

Replace `YOUR_DRIVE_NAME` with what `ls` shows. This setting lasts only for the current
Terminal window. In a new window, rerun the `export` line and `source .venv/bin/activate`.

## 3. Small download first (the titles the SIE touches)

```bash
lawbank fetch usc --titles 11,12,15,26,29,31
lawbank fetch cfr --titles 12,17,31
lawbank fetch agencies
lawbank build
```

If `fetch usc` says it found no links, rerun it with the fallback flag described under
"Known risk on the first download" in the README.

## 4. The two checks to send back

```bash
lawbank doctor 2>&1 | tee ~/lawbank-report.txt
lawbank concepts validate 2>&1 | tee -a ~/lawbank-report.txt
du -sh "$LAWBANK_DATA" | tee -a ~/lawbank-report.txt
```

Send `~/lawbank-report.txt` to Claude, or paste its contents. If any earlier command
fails, paste the error instead and stop there.

## 5. Later, once step 4 is clean

```bash
# Everything: the whole US Code and CFR
lawbank fetch all
lawbank build
lawbank doctor

# Play the game and Exam Hall from this machine
python3 -m http.server --directory web
# then open http://localhost:8000
```

Hold off on step 5 until the parser fixes from step 4 are in. The parsers have not yet
seen a real file, and the size and duration of the full download are not known; the
`du` line in step 4 gives a basis for estimating.
