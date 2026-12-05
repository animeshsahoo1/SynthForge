# SynthForge build plan: diagrams

Visual version of [BUILD_PLAN.md](BUILD_PLAN.md). Renders on GitHub. In VS Code, install the
"Markdown Preview Mermaid Support" extension, then open the preview (Ctrl+Shift+V).

Colours: **1** Schema and data (blue) · **2** Defect engine (amber) · **3** Output and runner (green) ·
**4** Rules and validator (purple) · **5** UX and app (red).

---

## 1. Three stages

```mermaid
flowchart LR
    S1["Stage 1 · Baseline<br/>4 PM to 12 midnight<br/>13 core requirements"]
    S2["Stage 2 · Good-to-have<br/>12 to 3 AM<br/>req 10 rules · 12 API · 13 pipeline · 16 configs"]
    S3["Stage 3 · Optional extras<br/>only if ahead<br/>unique features, LLM, speed-ups"]
    SH["Ship<br/>3 to 5:45 AM<br/>docs, deck, video"]
    S1 --> S2 --> SH
    S2 -.-> S3 -.-> SH

    classDef base fill:#dcfce7,stroke:#15803d,color:#000
    classDef good fill:#fef3c7,stroke:#b45309,color:#000
    classDef opt fill:#e5e7eb,stroke:#374151,color:#000,stroke-dasharray:4 3
    classDef ship fill:#dbeafe,stroke:#1d4ed8,color:#000
    class S1 base
    class S2 good
    class S3 opt
    class SH ship
```

## 2. The 17 requirements by stage

```mermaid
flowchart TB
    subgraph B["Stage 1 · Baseline (core)"]
        direction LR
        r1["1 Schema designer"] ~~~ r2["2 Two importers"] ~~~ r3["3 Field types"] ~~~ r4["4 Keys, relationships"] ~~~ r5["5 Volume, seed, distributions"]
        r6["6 Profiles"] ~~~ r7["7 Quality mix"] ~~~ r8["8 17 defects"] ~~~ r9["9 Targeting, ledger"] ~~~ r11["11 Four formats"]
        r14["14 Manifest"] ~~~ r15["15 Checks"] ~~~ r17["17 No production data"]
    end
    subgraph G["Stage 2 · Good-to-have (PDF label)"]
        direction LR
        r10["10 Cross-field rules"] ~~~ r12["12 API mode"] ~~~ r13["13 Pipeline mode"] ~~~ r16["16 Config management"]
    end
    B --> G

    classDef base fill:#dcfce7,stroke:#15803d,color:#000
    classDef good fill:#fef3c7,stroke:#b45309,color:#000
    class r1,r2,r3,r4,r5,r6,r7,r8,r9,r11,r14,r15,r17 base
    class r10,r12,r13,r16 good
```

## 3. Five modules and the data flow

```mermaid
flowchart LR
    IN[/"Schema file<br/>canonical JSON · SQL DDL"/]
    M1["1 · Importers + generator<br/>valid rows"]
    M2["2 · Defect engine<br/>defects + ledger"]
    M3["3 · Runner + writers<br/>files + manifest"]
    PACK[("Output pack<br/>organisers' layout")]
    M4["4 · Validator<br/>findings + report"]
    MV["Mentor's own validator"]
    M5["5 · UI + API server"]

    IN --> M3
    M3 -- "privacy gate, then import" --> M1
    M1 -- "valid rows" --> M2
    M2 -- "rows + ledger" --> M3
    M3 --> PACK
    PACK -- "files only" --> M4
    PACK --> MV
    M5 -. "Generate" .-> M3
    M5 -. "Validate (separate)" .-> M4

    classDef m1 fill:#dbeafe,stroke:#1d4ed8,color:#000
    classDef m2 fill:#fef3c7,stroke:#b45309,color:#000
    classDef m3 fill:#dcfce7,stroke:#15803d,color:#000
    classDef m4 fill:#f3e8ff,stroke:#7e22ce,color:#000
    classDef m5 fill:#fee2e2,stroke:#b91c1c,color:#000
    classDef x fill:#e5e7eb,stroke:#374151,color:#000
    class M1 m1
    class M2 m2
    class M3 m3
    class M4 m4
    class M5 m5
    class IN,PACK,MV x
```

## 4. Baseline: what each person builds by midnight

```mermaid
flowchart TB
    subgraph P1["1 · Schema and data"]
        a1["model/, rng.py"] ~~~ a2["Canonical + SQL DDL importers"]
        a2 ~~~ a3["All field types, country codes"]
        a3 ~~~ a4["Distributions, patterns, seeds"]
        a4 ~~~ a5["Keys and relationships"]
    end
    subgraph P2["2 · Defect engine"]
        b1["9 profiles"] ~~~ b2["Planner: precedence, rounding"]
        b2 ~~~ b3["17 defect types"]
        b3 ~~~ b4["Targeting, one defect per row"]
        b4 ~~~ b5["Ledger"]
    end
    subgraph P3["3 · Output and runner"]
        c1["Runner, streaming"] ~~~ c2["CSV, JSON, JSONL, SQL INSERT"]
        c2 ~~~ c3["Output pack, manifest, hashes"]
        c3 ~~~ c4["Privacy gate"]
        c4 ~~~ c5["ZIP, 100k rows under 30 s"]
    end
    subgraph P4["4 · Rules and validator"]
        d1["compare rule (by 6 PM)"] ~~~ d2["Validator on written files"]
        d2 ~~~ d3["Reconciler"]
        d3 ~~~ d4["Quality report"]
        d4 ~~~ d5["Rerun hash check"]
    end
    subgraph P5["5 · UX and app"]
        e1["Repo, Docker, CI, fixtures"] ~~~ e2["API server"]
        e2 ~~~ e3["Wizard, schema designer"]
        e3 ~~~ e4["Scenario builder, preview"]
        e4 ~~~ e5["Results page"]
    end

    classDef m1 fill:#dbeafe,stroke:#1d4ed8,color:#000
    classDef m2 fill:#fef3c7,stroke:#b45309,color:#000
    classDef m3 fill:#dcfce7,stroke:#15803d,color:#000
    classDef m4 fill:#f3e8ff,stroke:#7e22ce,color:#000
    classDef m5 fill:#fee2e2,stroke:#b91c1c,color:#000
    class a1,a2,a3,a4,a5 m1
    class b1,b2,b3,b4,b5 m2
    class c1,c2,c3,c4,c5 m3
    class d1,d2,d3,d4,d5 m4
    class e1,e2,e3,e4,e5 m5
```

## 5. Stage 2: each person adds their layer

```mermaid
flowchart LR
    subgraph R10["10 · Rules"]
        direction TB
        x4["4 · six more rule types"] ~~~ x2["2 · inject for each rule"] ~~~ x5["5 · rules panel"]
    end
    subgraph R12["12 · API mode"]
        direction TB
        y1["1 · request and response bodies"] ~~~ y2["2 · invalid cases, batch"] ~~~ y3["3 · requests, responses, outcomes files"] ~~~ y4["4 · expected status checks"]
    end
    subgraph R13["13 · Pipeline mode"]
        direction TB
        z1["1 · event rows v1 and v2"] ~~~ z2["2 · batches, late, missing, drift"] ~~~ z3["3 · partitions, checkpoints"] ~~~ z4["4 · stream checks"]
    end
    subgraph R16["16 · Config management"]
        direction TB
        w5["5 · save, version, clone, rerun"]
    end
```

## 6. Timeline

```mermaid
gantt
    title Build night (Sat 5 Dec 4 PM to Sun 6 Dec 6 AM)
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M

    section Stage 1 Baseline
    Agree                       :2026-12-05 16:00, 45m
    Build alone                 :2026-12-05 16:45, 2026-12-05 22:30
    Connect (3 leads)           :2026-12-05 22:30, 2026-12-06 00:00
    section Stage 2 Good-to-have
    Build layers                :2026-12-06 00:00, 2026-12-06 02:30
    Connect                     :2026-12-06 02:30, 2026-12-06 03:00
    section Ship
    Docs, deck, video           :2026-12-06 03:00, 2026-12-06 05:45
    section Milestones
    compare rule ready          :milestone, 2026-12-05 18:00, 0d
    Baseline done               :milestone, 2026-12-06 00:00, 0d
    Four demos work             :milestone, 2026-12-06 03:00, 0d
    Final push                  :milestone, 2026-12-06 05:45, 0d
```

## 7. Stage 3: optional extras (later)

```mermaid
flowchart TB
    O1["1 · More importers, auto-detect, period seeding"]
    O2["2 · Clean twin, pre-flight, row maths, extra defects"]
    O3["3 · XLSX, XML, Parquet, parallel runner,<br/>benchmark, real tables, SQL pack, privacy scans"]
    O4["4 · Constraint coverage, check scorer, evaluation script"]
    O5["5 · Relationship graph, explained red cells,<br/>config diff, copy as curl"]
    OA["Anyone · Schema assistant (rules, then optional LLM)"]

    classDef opt fill:#e5e7eb,stroke:#374151,color:#000,stroke-dasharray:4 3
    class O1,O2,O3,O4,O5,OA opt
```
