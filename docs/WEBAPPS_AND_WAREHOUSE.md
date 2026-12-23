# The web apps and the warehouse: who judges the data

A proposal, not a decision. It concerns only how the web apps and the warehouse divide the work.

## The problem

The warehouse was built for sources we own: a bad delivery is refused and fixed where it came from. Today the web apps learn that only after a load, about two minutes after Submit, through machinery that exists only to carry the failures back to the user.

The usual approach is the other way round. A source is checked where it is entered, and the warehouse takes what arrives and checks it again as a safety net. Its rules are written once, in the warehouse.

## The idea

At Submit, the web apps ask the warehouse to judge the draft, using the warehouse's own rules, on its own SQL engine, before anything is sent. Only a draft that passes becomes a load.

The probe of 2026-12-23 showed it is possible: one query on the SQL warehouse read a walk from the web apps' database together with the warehouse's rooms and silver, in about 2 s, or 9 s when the warehouse was stopped.

## Two systems, one set of rules

```mermaid
flowchart LR
    subgraph W["Web apps"]
        D["Drafts"]
        U["The user"]
    end
    subgraph DW["Warehouse"]
        R["The rules<br/>staging and its tests"]
        L["Loads<br/>bronze, silver, gold"]
    end
    U -- "types" --> D
    D -- "1. judge this draft" --> R
    R -- "failures, row by row" --> U
    D -- "2. send, once it passes" --> L
    R -. "judge every load again" .-> L
```

- **The warehouse owns the rules.** They are written once, in the warehouse, and judge both a draft and a load.
- **The web apps own the drafts and the conversation with the user.** They ask for a judgement and show it. They hold no rules of their own.
- **The warehouse does not care who asks.** It treats a web app as one source among others. What it receives has already passed, so a refused load means a bug or a race, not something a user should fix.

## Submit, step by step

```mermaid
sequenceDiagram
    actor User
    participant App as Web app
    participant SQL as Warehouse rules
    participant Load as Load
    User->>App: Submit
    App->>SQL: judge the draft
    alt failures
        SQL-->>App: which rows, which fields, why
        App-->>User: corrected on the spot, nothing sent
    else passes
        App->>Load: send
        Load->>SQL: judge the load again
        Load-->>Load: publish
        App-->>User: done, no waiting
    end
```

## What changes

| | Today | Proposed |
|---|---|---|
| The user learns of a mistake | after a load, about 2 min | at Submit, seconds |
| Who reads failures | the user | the user at Submit, the engineer after a load |
| A refused load means | the user must fix the source | a bug, for the engineer |
| Carrying failures from a load back to the user | needed | no longer needed |
| The rules | in the warehouse | in the warehouse, unchanged |

## Sources we don't own

An API has no app in front of it and nobody to correct it. The same warehouse and the same rules apply, with two differences: a failed rule flags the record instead of refusing the delivery, and a fix to our own code is replayed on what bronze already holds, instead of waiting for a new delivery.

```mermaid
flowchart LR
    A["API"] --> B["Bronze, as it arrived"] --> R["The rules"]
    R -- "passes" --> S["Silver"]
    R -- "fails" --> Q["Flagged, the engineer alerted"]
    Q -. "fix our code, replay from bronze" .-> R
```

Whether a failure refuses or flags becomes a choice per dataset: refuse for the sources we own, flag for the ones we don't.

## Open questions

- Does a load from a web app still refuse when it fails, or only alert? It should rarely fail, since its draft was judged at Submit.
- Elementary existed to carry failures back to the user. Does anything still need it?
- Every Submit wakes the warehouse. A few walks a day fit Free Edition's quota; more would not.
- Do files put in the volume by hand stay as they are (refused, fixed at the source)? They have no app in front of them.
