# Explicit world recovery

| Status      | Current progress                                                                           | Last updated |
| ----------- | ------------------------------------------------------------------------------------------ | ------------ |
| In progress | Explicit capture and restricted replacement are implemented. Qualification is in progress. | 2026-12-14   |

A player should be able to walk away and return to the same world without managing files. The server should copy a whole world when someone needs that copy. This design retires the periodic export timer and general live rewind in the persistent game (Main). It keeps deliberate recovery, repeatable experiments and the reviewed local fresh start.

## What changes

Rust accepts ordinary play in memory and saves changed records in order to PostgreSQL. Reopening after a crash reads the last committed state. The former policy also copied a running world every five minutes and aimed to keep three files, even without connected players.

Neither Main nor a Cognition Lab world makes periodic files. A bad change that has already committed may have no recent earlier copy. An operator who needs a way back must wait for a confirmed point before the risky change. This trade removes recurring reads of retained history and file writes. The effect on player latency remains unmeasured.

## Journeys and acceptance

### Play and return

Two players trade. Once Rust accepts settlement, the recipient can use the item immediately. If the server dies, the last committed state contains both sides of the transfer or neither. A later use of the item may still be uncommitted. On reconnect each sees only their permitted state. An NPC can still be thinking while a player defends themselves. Clicks, keyboard steering and Stop stay ordered during an explicit export. An unconfirmed speech or Act can still hold a second submission. No prompt asks a player to save, choose a restore point or repair a missing reply.

An accepted action can be ahead of durable progress. Keep the existing warning and pause when the server falls too far behind. A file failure alone must leave healthy play available. Reopening never guesses which named file to load.

### Preserve and recover Main

An operator with Save access, even without a character, names a point in **Operations**. Keep the label on refusal. Confirm durable publication with the world, point ID, name, revision and real and game times. Identify duplicate names by ID. A catalog listing alone proves neither publication nor restorability. Check a lost reply automatically. While pending or unreachable, keep checking. Show the ID if uncertain. Allow dismissal and a separate point only after [two explicit unknown results](world-recovery-tech-design.md#one-outcome-for-each-request). Permit metadata inspection, acknowledgement of failures and confirmed deletion of a named point. Keep **Before last load** protected.

To replace Main from a point, take the server out of play and use the stopped recovery procedure. Warn affected participants before maintenance. Match the world and point ID from Operations to the stopped command. Replacement affects every participant together. Preserve the world being replaced whenever readable. Reopen and check the result before admitting players. A missing proof of safety blocks replacement. Save access alone grants neither live arbitrary replacement nor access to private file bodies.

For an isolated reproduction, profiling run or move to a prepared empty host, use a stopped operational backup with its required files and artwork. Keep it under the same private custody as the source. A named point alone cannot transfer an environment. To prove recoverability, rehearse restoration on an isolated copy before depending on it.

### Restart a local scenario

Only a permitted operator in a local game with the configured reviewed opening sees **Restart scenario** in Unreal. Confirm that this replaces the whole world for everyone, keeps current spending and permits operator recovery of the previous world while stopped. Cancel returns to the game unchanged. Confirm once, show progress, reconnect to the running opening and discard obsolete world views. Resolve uncertainty using the original operation even if the menu closes. A known pending restart blocks another. After two explicit unknown results, show the uncertainty and require a new confirmation before another attempt. Never offer a list of worlds in Unreal.

### Repeat an experiment

A researcher can still prepare an isolated Lab from an eligible paused world, save or exchange an authorized scenario, restore it independently before each run and compare outcomes in the Library. Retaining a result records evidence. It cannot reconstruct a missing starting point. Keep model choices, private-history restrictions and access withdrawal. Neither load changes Main. A world containing another human’s private history can be ineligible to copy even when its operator can create a protected Main recovery point.

## Boundaries and staging

A recovery point is one coherent world at a captured revision, including retained memories and both sides of exchanges. It cannot restore one item, undo spending or erased data, choose any arbitrary second, combine timelines or transfer a character between worlds. The engine uses each world’s installed definitions. Restore only the knowledge retained at that point, subject to current privacy and erasure. A human can still remember events from the replaced timeline. Private archives remain in trusted custody.

Keep fresh creation, deliberate named captures and stopped backups throughout the transition. Keep one format, one Rust capture path and one installation path. Establish operator access and stopped recovery before retiring the general Main controls. Prove each retained route in its real client. Provider backups address infrastructure loss separately. [ND35 shared live rewind](../maintainers/needs-design.md#nd35--shared-world-restoration-and-private-history) and player-accessible private exports remain outside this design. No open product decision blocks these stages.

## Maintained records

- [Technical design and resync](world-recovery-tech-design.md)
- [Implementation and acceptance · SL11](../maintainers/save-and-load.md#sl11--explicit-world-recovery)
- [Limits and tradeoffs · SV24](../limits/persistence.md#sv24)
- [Current persistence and recovery contract](../save-and-load.md#purpose-and-recovery-promises)
