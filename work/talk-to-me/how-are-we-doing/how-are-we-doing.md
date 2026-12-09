---
id: how-are-we-doing
type: thread
status: closed
date: 2026-12-09
title: how are we doing?
outcome: "spec changed [[C-023]]"
---
# how are we doing?

## Human
> how are we doing?

## Human (notes for the proposal)
> a change to the SPEC where you add a decent minimal mermaid diagram showing how yo works.

## Proposal
[[C-022]]: a minimal mermaid flow diagram at the top of section 7 of the spec. No code change.

## Human
> show me the actual mermaid chart in C-022

## Human
> i need to see it visually

## Human
> i need to see it inside obsidian not in any html

## Chart preview
The diagram from [[C-022]], without the diff `+` marks:

```mermaid
flowchart TB
    H([Human message]) --> K{Hook:<br/>starts with a<br/>legal command?}
    K -- no --> X[Blocked with a<br/>plain-language reply]
    K -- yes --> T["/yo<br/>thread"]
    T -- /yo-propose --> P["Proposal<br/>C-n"]
    P -- /yo-approved --> S[("SPEC.md<br/>updated")]
    P -- /yo-rejected --> T
    S -- /yo-build --> C["Candidate<br/>C-n, tests pass"]
    C -- /yo-ship --> L(["Live<br/>C-n = version"])
```

## Human
> make it vertical

## Human (notes for the proposal)
> the above. also, the footer line above "auto mode on" shows "yo | yo |..." when a talk-to-me session runs. fix it with maybe "yo | talking |...".

## Proposal
[[C-023]] replaces [[C-022]]: vertical flow diagram, plus the status line says `talking` while /yo runs.
