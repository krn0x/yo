---
id: 2026-12-09-tell-me-why-i-see
type: thread
status: closed
date: 2026-12-09
title: tell me why i see some nodes like 2026-12-09-are-we-done-have-we and the rest al
outcome: "spec changed [[C-017]]"
---
# tell me why i see some nodes like 2026-12-09-are-we-done-have-we and the rest al

## Human
> tell me why i see some nodes like 2026-12-09-are-we-done-have-we and the rest all with letters and numbers?

## Claude
Two naming schemes live side by side because the scheme changed in the middle of the project ([[V-008]] was the last release under the old one, [[C-009]] onward the new one). Nothing is wrong; it is history.

- **New (what you will see from now on):** threads (and experiments, parked items) are named by date and title, such as `2026-12-09-are-we-done-have-we`. Changes are `C-009` to `C-015`.
- **Old (letters and numbers):** records made before the change keep their names: threads `T-001` to `T-007`, proposals `P-001` to `P-007`, builds `B-001` to `B-009`, versions `V-001` to `V-008`, and the six old questions, now `QNA-001` to `QNA-006`. That is 37 of the roughly 60 nodes.

I left the old ones as they were because renaming rewrites history and every link to it. They are the "too busy" part of your graph. Options, if you want it quieter: (1) merge each old `P`, `B` and `V` into the one `C-n` change it became (about 24 nodes fewer), with links rewritten, the way the questions were merged; (2) leave them. Option 1 would need `/yo-propose`.

## Human
> i'm conused. what are all the types of nodes in the tree

## Human
> I'm confused. What are all the types of nodes in the tree?

## Claude
Seven kinds of node, in two groups. A node is any Markdown file that something links to.

**The one that matters**
- `SPEC` (`SPEC.md`): the product spec. The only source of intent.

**New scheme (what you create now)**
| Looks like | What it is | Made by |
|---|---|---|
| `C-009` to `C-015` | A change: its intent, spec diff, build record and ship record in one file. One number from idea to release | `/yo-propose`, `/yo-build fix:` |
| `2026-12-09-are-we-done-have-we` | A thread: a conversation | `/yo` |
| `2026-12-09-...` (none yet) | An experiment, or a parked item | `/yo-try`, `/yo-park-it` |

**Old scheme (history from before, letters and numbers)**
| Looks like | What it was |
|---|---|
| `T-001` to `T-007` | Threads |
| `P-001` to `P-007` | Proposals (now part of a `C-n`) |
| `B-001` to `B-009` | Builds (now part of a `C-n`) |
| `V-001` to `V-008` | Released versions (now the `C-n` tag) |
| `QNA-001` to `QNA-006` | Questions with their answers, from the retired `/yo-tell-me` |

So in practice there are only three things to care about going forward: **SPEC**, **changes (`C-n`)**, **threads (date-title)**. Everything with `P-`, `B-`, `V-`, `T-`, `QNA-` is the old record of the same flow.

Not nodes: `INDEX.txt`, scratch `-SPEC.txt` copies, `state.json`, `log.tsv` (plain files).

## Human (notes for the proposal)
> merge the old P, B and V into their C-n

## Proposal
[[C-016]]: `yo init --update` merges each old release chain into one change file, numbered like the version: `V-001`+`B-002`+`P-001` become `C-001`, up to `V-008`+`B-009`+`P-007` become `C-008` (`V-007` was a fix with no proposal, so `C-007` has no `P`). The superseded `B-001` joins `C-001`. Old threads `T-n` and `QNA-n` stay. About 24 nodes disappear.

Things it does that you should know before approving:
- It also adds a `C-n` git tag beside each `V-n` tag (the old tags stay), so a later rollback still finds its tag.
- It rewrites every old `[[P-n]]`, `[[B-n]]`, `[[V-n]]` link in `work/` and in the Approvals list of `SPEC.md` (links only). The first seven Approvals lines in this proposal's diff are already changed to the new numbers, so you see that edit before approving. `P-007` becomes `C-008`, not `C-007`, because `V-007` was the fix.
- A proposal or build that never shipped stays as it is.

## Human
> tell me, are we messing things up?

## Human
> Tell me, are we messing things up?

## Claude
Straight answer: the product is sound, the churn is the risk.

**Fine:** 15 changes shipped through the loop, 37 tests pass, the tree is clean, `scripts/yo check` is ok, every release has a record and a tag, nothing was lost. The two real mistakes (the first release [[C-009]]'s predecessor `V-006` shipping an empty branch, and a broken link I wrote in this thread) were caught and fixed, and the ship guard now prevents the first.

**Not fine, in proportion:**
1. **Churn.** The naming scheme changed four times in one day (`T/P/B/V` numbers, then `C-n`, `INDEX.txt`, `QNA`, then date-titles). Each step was asked for and tested, but a project that keeps renaming its own records is spending effort on the filing system, not the product.
2. **[[C-016]] is the riskiest one so far.** It rewrites history (merges 24 files, adds git tags, rewrites links, edits the Approvals list in `SPEC.md`). It is rehearsed only on a scratch copy, and the gain is about 24 fewer graph nodes. Git keeps the old state, so it is recoverable, but it is the first change that edits records rather than adding to them.
3. **Size.** `bin/yo` is about 1300 lines of one file; the more migrations it carries, the more each update can surprise.

My recommendation: reject [[C-016]] (or leave it live and not approve), stop restructuring, and spend the next stretch using Yo on a real feature. If the old nodes still bother you after that, hide them by moving `P`, `B`, `V` into `archive/` once, which is smaller and reversible.

## Human
> drop the date from the thread names, it's okay for them to be inside the md files

## Human
> Drop the date from the thread names; it is okay for them to be inside the md files.

## Claude
Makes sense: the date is already in each file's header (`date:`), so the name only repeats it. A thread would be `are-we-done-have-we` instead of `2026-12-09-are-we-done-have-we`, shorter in the graph and in links.

What it touches, so you can decide with eyes open:
- **Clashes:** names must stay unique across all kinds, and without a date two threads on the same words collide more often; the second gets `-2` (as `...-2`, `...-3` already do).
- **Sorting:** the index sorts by name today, which only worked because of the date prefix; it would sort by the `date` header instead (a small change).
- **Old threads:** the 8 existing dated threads (and any experiment or parked item). Either (a) leave them dated, so there are two thread styles, or (b) have `yo init --update` rename them and rewrite their links (the same kind of migration as `QNA`). I would pick (b); (a) brings back the mixed-names confusion you just complained about.
- It also applies to experiments and parked items, which use the same naming.

This changes the spec (section 5 names), so it needs `/yo-propose`; say whether you want (a) or (b), or I will draft (b).

## Proposal
[[C-017]]: names of threads, experiments and parked items are just the title (`are-we-done-have-we`), the date lives in the header, and the index sorts by it. A name that Obsidian would treat as the same note as `SPEC`, `RUNBOOK`, `README` or `index` gets `-2`, and so does any clash. `yo init --update` renames the existing dated ones (folders, their own files and every link).

A slip to own up to: while drafting I ran `scripts/yo diff` against the old rejected proposal [[C-016]] by mistake and overwrote its diff. It was rejected and never applied; I noted that in its file, and [[C-017]] has the right diff.

## Human
> what next

## Human
> what next

## Claude
[[C-017]] (names without dates) is the live proposal and waits for you: `/yo-approved` to accept, `/yo-rejected` to drop it. Then `/yo-build`, `/yo-ship`, and `python3 bin/yo init . --update` (clean tree, it commits itself).

Reminder from my earlier note: this is one more rename. If you would rather stop restructuring, `/yo-rejected` is a fair answer.
