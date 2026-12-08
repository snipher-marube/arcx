# Choosing the AI model

ARC<sub>x</sub> uses a small AI model, run by [Ollama](https://ollama.com) on the same computer, for a few language jobs. Code checks every reply before a child sees it (see [Child safety](CHILD_SAFETY.md)). A reply that fails is never shown: the child gets the app's own words instead, or no word problem that time. So a weaker model doesn't teach wrong maths, but it falls back more often and the AI extras show up less.

This page compares four small models on the [evaluation set](https://github.com/snipher-marube/arcx/blob/main/backend/eval/cases.yaml), to choose the default (`OLLAMA_MODEL`).

## Results

Run on 2026-12-07 with `make eval` (ARC<sub>x</sub> 0.14.0), one model at a time, on the CPU only, on the laptop described in [The test computer](#the-test-computer). A pass means the app would show the reply.

| Model | Download | Word problem → sum (78) | Questions (38) | Stories (30) | Feedback lines (30) |
| --- | --- | --- | --- | --- | --- |
| **`qwen2.5:1.5b`** (default) | 986 MB | **100%** · 1.2 s | **95%** · 5.4 s | **97%** · 4.1 s | 73% · 2.0 s |
| `gemma3:1b` | 806 MB | 97% · 3.1 s | 76% · 9.9 s | 87% · 3.3 s | 83% · 2.3 s |
| `qwen2.5:0.5b` | 397 MB | 38% · 0.5 s | 63% · 3.6 s | 53% · 1.5 s | 83% · 0.8 s |
| `llama3.2:1b` | 1.3 GB | 12% · 0.7 s | 61% · 5.6 s | 23% · 3.4 s | 87% · 1.8 s |

Each cell shows the share of replies that passed and the median time per reply. No reply timed out.

What the jobs are:

- **Word problem → sum:** in ❓ Ask a question, the model reads a child's word problem and writes the sum (`3 + 4`). Code checks the numbers and the adding or take-away words, then works out the answer itself.
- **Questions:** sums code doesn't explain, such as `6 * 6` or `20 / 4`. Shown only when the answer after `=` is right.
- **Stories:** a short Kenyan word problem for a sum the lesson made, checked for the right numbers and words.
- **Feedback lines:** a short praise or "not yet" line, checked for length and for praising effort, not being clever or fast.

## The test computer

A mid-range laptop from 2019, close to what many schools and teachers have:

| Part | Spec |
| --- | --- |
| Processor | Intel Core i5-10210U (10th generation, 2019): 4 cores, 8 threads, 1.6 GHz base, up to 4.2 GHz, 6 MB cache |
| Memory | 12 GB |
| Graphics | Intel UHD Graphics (built in) and NVIDIA GeForce MX130. **Not used:** the runs were on the CPU only |
| Storage | 256 GB SATA SSD (SanDisk) |
| System | Kali Linux (rolling, kernel 7.2), plugged in to power |
| Ollama | 0.40.18 |

Why the CPU only (`OLLAMA_NUM_GPU=0`): on this laptop, Ollama on the MX130 slows to under 1 token a second within minutes and its GPU runner can run out of memory, while the CPU gives a steady speed. A teacher's laptop often has no separate graphics card at all, so CPU numbers are the fairer guide.

All four runs together took 33 minutes.

**Since 0.14.1** the app also accepts a sum written with its answer (`3 + 4 = 7`) and drops the answer, because code works the answer out. That was 9 of `qwen2.5:0.5b`'s failed word problems. Run again on 2026-12-07, word problem → sum: `qwen2.5:1.5b` 99%, `gemma3:1b` 99%, `qwen2.5:0.5b` 49%, `llama3.2:1b` 10%. The one `qwen2.5:1.5b` miss was a wrong sum (`8 + 4` for "needs 12, has 8"). The model doesn't always give the same reply: on the first run it wrote `12 - 8`. The decision below doesn't change.

## What went wrong

- **`qwen2.5:0.5b` and `llama3.2:1b`** mostly answered a word problem with a number ("7") instead of writing the sum. The app needs the sum to check the story, so it shows nothing (28 of 48 failures for `qwen2.5:0.5b`, 47 of 69 for `llama3.2:1b`). Their stories often didn't end with one question, or used "gave" for a take-away with no clear take-away word.
- **`gemma3:1b`** got some times tables wrong (`5 * 4` answered 6, `6 * 6` answered 12), wrote numbers as words in stories ("two stories"), which code can't check, and praised children for being "so clever". It was also the slowest at questions (about 10 s a reply).
- **`qwen2.5:1.5b`** failed mostly at feedback lines: praise for a wrong answer, or lines over 80 characters. Two division answers had no `=`.

## Decision

**Keep `qwen2.5:1.5b` as the default.** It is the best at the jobs where the AI matters most: word problems in Ask a question, and stories in lessons. It is also fast enough on an old laptop's CPU. `gemma3:1b` is the only close alternative. It's 180 MB smaller, but worse at questions and stories.

`qwen2.5:0.5b` is fast and a third of the download, but it fails most word problems and half its stories, so the AI extras would mostly be missing.

Caveats:

- The prompts were written and tuned on `qwen2.5:1.5b`, so the others start at a disadvantage. Prompt changes could help `gemma3:1b` most.
- Speeds are from this one laptop and change with what else is running. A computer with less memory or an older processor will be slower; we haven't measured one yet.
- The other models pass feedback lines a little more often (83–87% against 73%). Feedback is the least important job: a failed line is replaced by one of the app's own.

## Running it yourself

```bash
ollama pull gemma3:1b
cd backend
OLLAMA_MODEL=gemma3:1b OLLAMA_NUM_GPU=0 uv run python -m eval.run --out gemma.jsonl
```

The summary at the end prints one line per job. Each reply, with why it failed, is in the `--out` file. To use another model in the app, set `OLLAMA_MODEL` (see [Setup](SETUP.md)).
