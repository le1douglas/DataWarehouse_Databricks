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
This gives two loops that share only the rules. The feedback loop advises the user before anything is sent. The load loop decides what reaches silver. They run separately, so neither waits for the other, but they judge with the same rules, so a draft that passes at Submit passes its load.

```mermaid
flowchart LR
    subgraph F["Feedback loop: advises"]
        D["Draft"] --> J1["judge"] --> U["failures to the user"]
    end
    subgraph L["Load loop: decides"]
        S["Sent delivery"] --> J2["judge"] --> P["publish or refuse"]
    end
    R["The rules<br/>staging + tests"] -.-> J1
    R -.-> J2
```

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

An API has no app in front of it and nobody to correct it, and it never sends a corrected delivery. The same warehouse and the same rules apply. What changes is what happens when a rule fails. There are three options, chosen per dataset.

| On a failed rule | Silver is | The cost |
|---|---|---|
| **Refuse** the delivery | clean and complete, but late | nothing new arrives until our code is fixed; a bad record sent again in every delivery stops the dataset |
| **Quarantine** the record | clean but incomplete | totals in gold silently miss the records set aside |
| **Keep and flag** the record | complete, holding bad records | protects only readers who respect the flag, so gold must use it; a warning reaches us, not them |

**Probable choice: refuse, as for the sources we own.** It keeps our principle that bad data never reaches silver. Nothing is lost, because bronze keeps the delivery as it arrived. The one difference from a source we own is who fixes it: we do, in our own code, and then judge again what bronze already holds, instead of waiting for a new delivery that will never come.

```mermaid
flowchart LR
    A["API"] --> B["Bronze, as it arrived"] --> R["The rules"]
    R -- "passes" --> S["Silver"]
    R -- "fails" --> X["Refused, the engineer alerted"]
    X -. "fix our code, judge bronze again" .-> R
```

Quarantine or flagging pays off only for a dataset where being late costs more than being incomplete or unreliable.

## Settled (owner, 2026-12-23)

- **A web app's load still refuses when it fails.** After the check at Submit a failure is rare, and it means a structural mistake for the engineer to address. Refusing keeps it out of silver and gold. The user is told only that the load did not go through.
- **Elementary has no use left.** It stays installed but idle, its models and uploads off, in case a dataset ever chooses to flag and needs warnings and monitoring, its intended use.
- **Every Submit wakes the warehouse.** A few walks a day fit Free Edition's quota.
- **Files put in the volume by hand get no check before the load.** Only the engineer puts them there, while debugging or experimenting. A refused file is diagnosed from the load's log, which names the failing tests and how many rows failed each. Nothing extra is kept in the warehouse for it, as it is rarely needed. The file is fixed and put there again.
