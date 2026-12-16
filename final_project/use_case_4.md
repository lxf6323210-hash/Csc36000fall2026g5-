# Individual report: use case 4 — AI document analysis

**Report due: December 16, 2026, at 6:30 p.m.**

- Student name: Diana Lucero
- Group: Group 5
- Repository checkout commit: `288d483034b9897e85aae54a9855254b2939a715`
- Final exam choice: 100-question multiple-choice quiz

## 1. My use case and its required outcomes

The librarian submits 60 documents and needs a short summary for each. The important part of this case is not just returning a successful response: the librarian needs every document accounted for. The request handler admits work and calls an AI worker; the worker returns a fixed example summary. Three simulated storage computers (`n0`, `n1`, `n2`) participate in the storage workflow. The separate local result store saves the result and a completion notice is delivered to the archive and metrics readers. The archive saves completion envelopes; the metrics reader counts valid completions in event-time windows. These are separate operations, and a reader may fail while the rest of the service continues.

I ran the supplied simulator, not an actual LLM or a production cluster. All times and capacities in this report are simulated. A successful caller response is not proof that both views were updated. The case description and requirements are in `final_project/use_cases/use_case_4.md` in the supplied course repository; the shared rules are in `final_project/README.md`.

### Required outcomes and acceptance checklist

The following checks apply to the revised protected matrix, except where the table explicitly identifies the comparison configuration. The normal-service condition applies to the baseline, the failure-service condition to all 15 fault schedules, and data correctness to both. The only allowed data exception is an unsupported-format completion notice, not a missing AI summary or a slow valid notice. I use **Met**, **Not met**, and **Not demonstrated** as separate verdicts.

| Required outcome or condition | Schedule/probe | Verdict | Evidence and explanation |
| --- | --- | --- | --- |
| All 60 documents have fresh results within 60 seconds of original submission. | Revised healthy baseline | Met | [requests.jsonl](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/requests.jsonl) and [summary.json](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/summary.json): 60 completed; maximum 0.658483 s; both views have 60. |
| By 80 seconds, all 60 completion records appear in archive and contribute once to metrics. | Revised healthy baseline | Met | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/state.sqlite3); 60 unique archived IDs, 60 metrics, no duplicates; expected and actual windows match. |
| During failure, all 60 generated summaries meet the original 60-second budget; no pending caller work at 80 seconds. | All 15 revised fault schedules | Met | See per-schedule table below: 60 offered, 60 completed, 60 worker starts, 0 pending; maximum 0.658483 s in each. |
| Enable archive and metrics; each valid unique completion processed by both readers by 80 seconds. | All revised schedules | Met | Per-schedule table and Section 7: receipt sets cover all non-quarantined IDs, unique archive counts and window totals agree. |
| Use non-overlapping 10-second event-time windows. | All revised schedules | Met | [config.json](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/config.json); 16/16 window comparisons matched independently calculated totals from saved archive event times. |
| Unsupported-schema notices preserve identity, reader and reason; at most five deliveries; continue later valid events. | C and all schedules with C | Met | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/state.sqlite3); reason `unsupported schema`, three attempts, 51 successful IDs per reader and nine quarantined IDs in the single fault; remaining C schedules below. |
| For each reader, successful and quarantined ID sets disjoint and union all 60; no missing IDs. | All revised schedules | Met | Section 7 gives the sets and database checks; 32/32 reader checks passed, zero unexpected IDs or receipt/quarantine overlap. |
| Invalid events do not count as successful metrics; count each affected document only once. | All revised C schedules | Met | Both readers quarantined identical ID sets; metrics totals equal successful receipt counts and independently calculated valid archive windows; unique affected counts are below. |
| Reader failure: restore local collection and count, finish outstanding work; show saved input positions. | A | Met | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/state.sqlite3); 60 archive, 60 metrics, one restoration; archive/metrics cursors 60, 57, 59 and zero lag. |
| Broker unavailability: no document disappears; distinguish publication from completed processing. | B | Met | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/state.sqlite3); 60 published, archive 60, metrics 60, peak outbox 46, no reader lag. |
| Invalid completion message: preserve failed notices and allow later valid events. | C | Met | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/state.sqlite3); 51 valid per reader plus nine unique affected, zero lag, no blocked partitions reported. |
| Message replay/recovery: retained history and restored views rather than cursor alone. | A compared with unprotected A | Met for observed state recovery; independent replay-only reconstruction not demonstrated | [config](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/01-consumer-loss/state.sqlite3) vs [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/state.sqlite3); both have zero lag but only revised restores full views. Replay is enabled; changelog restoration observed, not a separate archive replay-only test. |
| No valid documents silently disappear because reader, broker or cursor advanced. | All revised schedules | Met | All 60 IDs covered by receipts or invalid-format quarantine; archive unique counts, saved metrics windows and lag reconciled. See limitation in Section 8 on direct archive-ID set comparison. |
| Original protected design retains all valid metric contributions. | Original protected A and B (5 s lateness) | Not met | [summary.json](submission_evidence/use_case_4/matrix-20261216-150149-49b146/01-consumer-loss/summary.json) and [summary.json](submission_evidence/use_case_4/matrix-20261216-150149-49b146/02-broker-outage/summary.json); 8 and 7 valid contributions dropped, respectively. Revised design fixes these observed losses. |
| Unprotected design preserves all valid completion effects. | Unprotected A, B, C and pairs/triples | Not met | Section 5 documents missing archive/metric records, unpublished events, blocked partitions and lost state. |

### Acceptance by required schedule

A = reader loss; B = broker outage; C = unsupported completion format. Each row below is a separate check of the revised design. All rows use 60 offered, 60 completed, 60 worker starts, 0 pending callers, maximum latency 0.658483 s, and the 80-second observation limit. `Q` counts distinct affected documents, not the number of reader-specific DLQ records. The per-reader receipt/quarantine coverage and window checks are based on the read-only SQLite and JSON verification described in Section 7. For each schedule the saved config contains the exact command and fault schedule.

| Schedule | Response budget / no pending | Archive / metrics | Q | Both readers cover 60 IDs; windows match | Data/recovery verdict | Evidence |
| --- | --- | ---: | ---: | --- | --- | --- |
| Baseline | Met | 60/60 | 0 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/state.sqlite3) |
| A | Met | 60/60 | 0 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/state.sqlite3) |
| B | Met | 60/60 | 0 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/state.sqlite3) |
| C | Met | 51/51 | 9 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/state.sqlite3) |
| A→B | Met | 60/60 | 0 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/04-consumer-loss-then-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/04-consumer-loss-then-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/04-consumer-loss-then-broker-outage/state.sqlite3) |
| A→C | Met | 54/54 | 6 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/05-consumer-loss-then-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/05-consumer-loss-then-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/05-consumer-loss-then-poison-event/state.sqlite3) |
| B→A | Met | 60/60 | 0 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/06-broker-outage-then-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/06-broker-outage-then-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/06-broker-outage-then-consumer-loss/state.sqlite3) |
| B→C | Met | 54/54 | 6 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/07-broker-outage-then-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/07-broker-outage-then-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/07-broker-outage-then-poison-event/state.sqlite3) |
| C→A | Met | 51/51 | 9 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/08-poison-event-then-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/08-poison-event-then-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/08-poison-event-then-consumer-loss/state.sqlite3) |
| C→B | Met | 51/51 | 9 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/09-poison-event-then-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/09-poison-event-then-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/09-poison-event-then-broker-outage/state.sqlite3) |
| A→B→C | Met | 57/57 | 3 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/10-consumer-loss-then-broker-outage-then-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/10-consumer-loss-then-broker-outage-then-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/10-consumer-loss-then-broker-outage-then-poison-event/state.sqlite3) |
| A→C→B | Met | 54/54 | 6 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/11-consumer-loss-then-poison-event-then-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/11-consumer-loss-then-poison-event-then-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/11-consumer-loss-then-poison-event-then-broker-outage/state.sqlite3) |
| B→A→C | Met | 57/57 | 3 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/12-broker-outage-then-consumer-loss-then-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/12-broker-outage-then-consumer-loss-then-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/12-broker-outage-then-consumer-loss-then-poison-event/state.sqlite3) |
| B→C→A | Met | 54/54 | 6 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/13-broker-outage-then-poison-event-then-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/13-broker-outage-then-poison-event-then-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/13-broker-outage-then-poison-event-then-consumer-loss/state.sqlite3) |
| C→A→B | Met | 51/51 | 9 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/14-poison-event-then-consumer-loss-then-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/14-poison-event-then-consumer-loss-then-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/14-poison-event-then-consumer-loss-then-broker-outage/state.sqlite3) |
| C→B→A | Met | 51/51 | 9 | Met | Met (observed checks) | [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/15-poison-event-then-broker-outage-then-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/15-poison-event-then-broker-outage-then-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/15-poison-event-then-broker-outage-then-consumer-loss/state.sqlite3) |

## 2. Storage and coordination decisions

I first varied three storage settings independently while keeping STREAM for events, direct request delivery, archive and metrics, and the same workload. All five main healthy runs completed 60 requests, with 60 archived and 60 counted. I retained the defaults for the final combination based on the results rather than assuming one policy is universally better.

| Topic | My choice | Alternative or relevance | Tradeoff and evidence |
| --- | --- | --- | --- |
| Partitioning | `HASH_MOD` | `KEY_RANGE` | HASH_MOD ownership was 23/14/23 across n0/n1/n2; KEY_RANGE put all 60 on n1. RPCs dropped 586→494 (15.7%), but concentrated ownership. I prefer balanced placement; overload risk is a design inference. [summary.json](submission_evidence/use_case_4/run-20261216-145757-ddce86/summary.json); [summary.json](submission_evidence/use_case_4/run-20261216-145807-be2188/summary.json). |
| Request routing | `CLIENT_AWARE` | `FORWARD`, `DIRECTORY_TIER` | Client-aware routing uses placement information to reach the owner; forwarding can add a hop and directories require a lookup. Kept default; routing alternatives were not independently measured. |
| Leader replication | Default (empty string in config) | `OWNER`, `SINGLE_LEADER`, `LEADERLESS`, `MULTI_LEADER` | Determines who accepts writes. Saved baseline reports n2 as coordinator for all three nodes but does not identify the effective leader-replication mode; no independent override tested. |
| Replication | `LOG_WITH_SNAPSHOT` | `STATE` | Both had 60 keys on each node. STATE used 1,042 RPCs vs 586 (77.8% more), with no measured caller latency benefit. Logs with snapshots can reduce recovery replay work; this workload does not measure storage-node crash durability. [summary.json](submission_evidence/use_case_4/run-20261216-145757-ddce86/summary.json); [summary.json](submission_evidence/use_case_4/run-20261216-145814-0e1177/summary.json). |
| Write completion | `ACK_QUORUM` | `ACK_ONE` | Both showed 586 RPCs and maximum 0.658483 s, 60 archived and counted. Kept quorum for its intended stronger acknowledgment condition; no storage-loss experiment proves its relative fault tolerance here. [summary.json](submission_evidence/use_case_4/run-20261216-145757-ddce86/summary.json); [summary.json](submission_evidence/use_case_4/run-20261216-145820-82af8f/summary.json). |
| Conflict resolution | `APP_RECONCILE` | `OP_CRDT`, `STATE_CRDT` | Documents have independent identifiers; no competing same-key changes demonstrated. Application reconciliation is retained, not a measured CRDT comparison. |
| Processing guarantees and resume | `AT_LEAST_ONCE`, `SNAPSHOT` | `EXACTLY_ONCE`, `LOG` | The one-step storage workflow can repeat or resume; these settings do not control request retries or guarantee exactly-once reader effects. Inbox and local transaction are separate. |
| Session models | `NO_SESSION` | `READ_OWN_WRITES`, `MONOTONIC_READS` | The storage workflow writes and reads; independent documents do not require a cross-request session guarantee. A failed storage operation or mismatched read can be recorded even when caller completes; not independently verified here. |
| Leader election | `BULLY` | `RING`, `RAFT_STYLE` | Elects storage coordinator when needed; reader state loss is not a leader election. No storage connectivity fault in this matrix; no comparative election claim. |
| Atomic commit | `SINGLE_KEY_ONLY` | `TWO_PC`, `SAGA` | Case 4 does not exercise the two-record transaction. Local outbox transaction is a distinct boundary; no two-key atomic commit comparison claimed. |

Default settings for the above decisions are recorded in the [healthy STREAM config](submission_evidence/use_case_4/run-20261216-145757-ddce86/config.json); the [revised config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/config.json) records the same storage choices. Storage key copies are not the same as ownership: each node stored 60 keys in the healthy tests.

| Healthy run | Ownership n0/n1/n2 | RPCs | P95 (s) | Max (s) | Evidence |
| --- | --- | ---: | ---: | ---: | --- |
| DIRECT | 23/14/23 | 586 | .670701 | .678483 | [config](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/config.json) / [results](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/state.sqlite3) |
| STREAM | 23/14/23 | 586 | .650701 | .658483 | [config](submission_evidence/use_case_4/run-20261216-145757-ddce86/config.json) / [results](submission_evidence/use_case_4/run-20261216-145757-ddce86/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145757-ddce86/state.sqlite3) |
| KEY_RANGE | 0/60/0 | 494 | .650701 | .658483 | [config](submission_evidence/use_case_4/run-20261216-145807-be2188/config.json) / [results](submission_evidence/use_case_4/run-20261216-145807-be2188/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145807-be2188/state.sqlite3) |
| STATE | 23/14/23 | 1042 | .650701 | .658483 | [config](submission_evidence/use_case_4/run-20261216-145814-0e1177/config.json) / [results](submission_evidence/use_case_4/run-20261216-145814-0e1177/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145814-0e1177/state.sqlite3) |
| ACK_ONE | 23/14/23 | 586 | .650701 | .658483 | [config](submission_evidence/use_case_4/run-20261216-145820-82af8f/config.json) / [results](submission_evidence/use_case_4/run-20261216-145820-82af8f/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145820-82af8f/state.sqlite3) |

## 3. Messaging and streaming

I use `STREAM` for completion events and direct delivery for incoming requests (`--messaging-use events`). The archive and metrics groups have separate input positions, so the same event can update each view independently. A queue carrying result events supports only one activity in this lab, so it is not a suitable replacement for these two readers. Direct event processing keeps the caller coupled to both activities and has no retained broker history.

| Configuration | Purpose and activities | Result and evidence | Benefit/cost |
| --- | --- | --- | --- |
| DIRECT, events | Direct calls to archive and metrics; direct requests | 60/60 completed, 60 archive/metrics, P95 0.670701 s; [config](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/config.json) / [results](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/state.sqlite3) | Simple, no retained stream; caller waits for activities. |
| STREAM, events | Independent archive/metrics groups; direct requests | 60/60 completed; 60 published and retained, 180 deliveries, 120 processed activity effects; P95 0.650701 s; [config](submission_evidence/use_case_4/run-20261216-145757-ddce86/config.json) / [results](submission_evidence/use_case_4/run-20261216-145757-ddce86/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145757-ddce86/state.sqlite3) | Retained history and temporal decoupling; requires broker storage, reader state and recovery. |

The 0.020000 s P95 difference (about 2.98%) is a simulation result, not a production benchmark. The two groups each process 60 completion events; the delivery counter also includes the execution reader, so 180 deliveries is not 180 document completions. Section 7 compares state recovery and late data, two retained-stream investigations.

### Getting requests to the AI worker

I compared STREAM carrying only events with STREAM carrying both requests and events during the same broker outage, with the same original protected settings (including 5 s allowed lateness), workload and capacity. The only intended change was `--messaging-use both` instead of `events`.

| Measure | Direct requests, streamed events | Streamed requests and events |
| --- | ---: | ---: |
| Offered / completed / pending | 60 / 60 / 0 | 60 / 60 / 0 |
| Worker starts | 60 | 60 |
| Maximum caller latency (s) | 0.658483 | 31.74717 |
| Published / deliveries | 60 / 180 | 120 / 360 |
| Archive / metrics | 60 / 53 | 60 / 60 |
| Peak outbox | 46 | 46 |
| Evidence | [config](submission_evidence/use_case_4/matrix-20261216-150149-49b146/02-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150149-49b146/02-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150149-49b146/02-broker-outage/state.sqlite3) | [config](submission_evidence/use_case_4/run-20261216-151832-1ce0a1/config.json) / [results](submission_evidence/use_case_4/run-20261216-151832-1ce0a1/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151832-1ce0a1/state.sqlite3) |

The broker path delays dispatch when unavailable; each consumer handles one request at a time and busy partitions can add waiting. The outbox preserves the handoff intent, but a queued job can still miss its original deadline. Request retry starts only after broker delivery; it is not a replacement for reliable handoff. If an AI response is lost after execution, retry can repeat the work; if a work message is duplicated, request-level idempotency is a separate concern from inbox deduplication of result events. These latter failure mechanisms are design considerations, not additional tested faults. The caller may stop waiting before remote work finishes. With the direct path, the broker outage affects completion notices rather than the AI computation itself.

The streamed request path completed all 60 and met the timing budget but had roughly 48 times the maximum latency. Its metrics happened to reconcile even with 5 s lateness; I do not infer a universal advantage from that result. I recommend direct requests with streamed completion events and the revised 80 s lateness setting, which fixes the direct-path metrics problem in the revised matrix.

### Normal demand versus surge

I reused the original protected healthy run and added the single surge at 5 s, removed at 25 s, retaining all other settings. This is an additional exploration, not a Case 4 assessed matrix fault.

| Measure | Normal | Surge |
| --- | ---: | ---: |
| Offered | 60 | 150 |
| Completed / AI worker starts | 60 / 60 | 135 / 135 |
| Overloaded | 0 | 15 |
| Pending at stop | 0 | 0 |
| Max response time (s) | 0.658483 | 3.75657 |
| Archive / metrics | 60 / 60 | 135 / 135 |
| Evidence | [config](submission_evidence/use_case_4/matrix-20261216-150149-49b146/00-baseline/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150149-49b146/00-baseline/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150149-49b146/00-baseline/state.sqlite3) | [config](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/config.json) / [results](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/state.sqlite3) |

The surge offered 2.5 times the normal workload. Completion rate was 90% (135/150). Thirteen overloaded submissions had zero attempts and two ended overloaded after three attempts. The surge recorded 171 transport attempts, 34 retries, 36 runner rejections, four peak active AI computations and 20 peak waiting requests. The bounded queue reached its limit. The 15 failures were terminal overload outcomes, not timeouts or lost records. See [requests.jsonl](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/requests.jsonl) and [summary.json](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/summary.json). Maximum latency includes failed responses, as the simulator notes.

Queueing can absorb short bursts but does not add processing capacity. Load shedding prevents unlimited waiting; retries add demand, which can worsen a thundering herd. A slow dependency could hold slots and lead to progressive collapse; direct request delivery reduces interconnection with the broker. Bounded retries and jitter are intended to limit amplification. Backpressure or provisioned capacity could be evaluated under overload, while degraded responses would not count as fresh summaries for this case. These are design alternatives, not measured extra runs.

## 4. My three problems and predictions

| Problem | What happens and why it matters | CLI name | Prediction |
| --- | --- | --- | --- |
| A — reader failure/local state loss | Readers stop; local views are lost while the journal and saved input positions remain. Message replay and delivery versus processing are central. | `consumer-loss` | Without restoration, saved views can be incomplete even when offsets advance and lag is zero. |
| B — broker unavailability | Broker cannot accept or deliver messages. Temporal decoupling and transactional outbox matter. | `broker-outage` | Without an outbox, completion notices may be lost even when AI results are saved. |
| C — invalid completion message | Unsupported schema cannot be applied to the archive or metrics. Dead letter queue handling is needed. | `poison-event` | Without bounded quarantine, invalid events may block later valid messages. |

These are the permitted faults and all three essential single-problem checks for Case 4. The predictions are qualitative expectations; the observed results below are separate evidence.

## 5. Experiments and evidence

### Workload and resource settings

The same 60 base requests, 3 arrivals/s, 80 s stop, 5/10/15 s fault starts, and 25 s recovery are used in all matrices. The first problem remains active when the next begins. Base arrivals finish near 20 s. The surge is the exception to the offered count, not the base workload. The saved configs use four application workers, two AI runners with two active computations each (four total), 20 waiting slots, 200 pending outbox limit, three partitions, two consumers per group, three maximum attempts and producer acknowledgments `all` with `min_in_sync=2`. Retention is 120 s; event key is `conversation`; compaction is off. Seed is 7. These are within the assigned resource budget (at most 8 app workers, 4 runners, 2 active each, 60 waiting, 200 pending outbox, 6 partitions, 6 consumers/group and 5 attempts). More capacity costs resources and does not cure invalid schemas or lost state.

I retained all 59 saved runs: 11 standalone runs and three matrices of 16. The second healthy STREAM run duplicates the measured configuration of the first; I retain both rather than delete evidence. The two required matrices are the initial unprotected and initial protected comparisons. The third is a controlled refinement of the protected design, changing allowed lateness only.

| Matrix | Configuration | Complete evidence |
| --- | --- | --- |
| M0 | No request chain; outbox/inbox/DLQ/replay off, local state without recovery, default 5 s lateness | [matrix-20261216-150138-ee5cfd](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/) / [matrix.json](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/matrix.json) |
| M1 | Protected chain and messaging protections, 5 s lateness | [matrix-20261216-150149-49b146](submission_evidence/use_case_4/matrix-20261216-150149-49b146/) / [matrix.json](submission_evidence/use_case_4/matrix-20261216-150149-49b146/matrix.json) |
| M2 | Same protected configuration, 80 s lateness | [matrix-20261216-152116-f1fa63](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/) / [matrix.json](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/matrix.json) |

### All 16 matched schedules

Each cell shows archive/metrics totals followed by evidence. All 48 matrix children report 60 completed, 60 offered, 60 AI worker starts, zero pending callers and maximum 0.658483 simulated seconds. M0 fails data correctness in every fault schedule. M1 improves publication and state recovery but loses valid metric updates in several schedules. M2 eliminates the observed late-window losses. For M2 the shortfall from 60 in C schedules represents invalid-format quarantine, not missing caller results. See the acceptance and identity tables for the exact checks.

| Schedule | Prediction without protections | M0: archive/metrics | M1: archive/metrics | M2: archive/metrics; unique Q |
| --- | --- | --- | --- | --- |
| Baseline | All requests and both views complete. | 60/60 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/00-baseline/summary.json) | 60/60 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/00-baseline/summary.json) | 60/60; Q=0 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/summary.json) |
| A | Local views may disappear despite saved cursors. | 46/39 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/01-consumer-loss/summary.json) | 60/52 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/01-consumer-loss/summary.json) | 60/60; Q=0 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/summary.json) |
| B | Completion notices may be lost without an outbox. | 14/14 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/02-broker-outage/summary.json) | 60/53 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/02-broker-outage/summary.json) | 60/60; Q=0 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/summary.json) |
| C | Invalid events may block later valid messages. | 20/20 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/03-poison-event/summary.json) | 51/51 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/03-poison-event/summary.json) | 51/51; Q=9 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/summary.json) |
| A→B | State loss followed by publication loss. | 15/15 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/04-consumer-loss-then-broker-outage/summary.json) | 60/52 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/04-consumer-loss-then-broker-outage/summary.json) | 60/60; Q=0 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/04-consumer-loss-then-broker-outage/summary.json) |
| A→C | State loss plus blocked invalid messages. | 19/19 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/05-consumer-loss-then-poison-event/summary.json) | 54/46 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/05-consumer-loss-then-poison-event/summary.json) | 54/54; Q=6 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/05-consumer-loss-then-poison-event/summary.json) |
| B→A | Publication loss followed by loss of existing views. | 0/0 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/06-broker-outage-then-consumer-loss/summary.json) | 60/53 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/06-broker-outage-then-consumer-loss/summary.json) | 60/60; Q=0 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/06-broker-outage-then-consumer-loss/summary.json) |
| B→C | Publication loss; invalid notices may block remaining work. | 14/14 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/07-broker-outage-then-poison-event/summary.json) | 54/47 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/07-broker-outage-then-poison-event/summary.json) | 54/54; Q=6 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/07-broker-outage-then-poison-event/summary.json) |
| C→A | Blocked partitions followed by state loss. | 0/0 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/08-poison-event-then-consumer-loss/summary.json) | 51/51 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/08-poison-event-then-consumer-loss/summary.json) | 51/51; Q=9 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/08-poison-event-then-consumer-loss/summary.json) |
| C→B | Invalid events block progress; later publication fails. | 20/20 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/09-poison-event-then-broker-outage/summary.json) | 51/51 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/09-poison-event-then-broker-outage/summary.json) | 51/51; Q=9 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/09-poison-event-then-broker-outage/summary.json) |
| A→B→C | State loss, publication loss, and invalid events can interact. | 15/15 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/10-consumer-loss-then-broker-outage-then-poison-event/summary.json) | 57/49 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/10-consumer-loss-then-broker-outage-then-poison-event/summary.json) | 57/57; Q=3 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/10-consumer-loss-then-broker-outage-then-poison-event/summary.json) |
| A→C→B | State loss and invalid messages precede publication loss. | 19/19 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/11-consumer-loss-then-poison-event-then-broker-outage/summary.json) | 54/46 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/11-consumer-loss-then-poison-event-then-broker-outage/summary.json) | 54/54; Q=6 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/11-consumer-loss-then-poison-event-then-broker-outage/summary.json) |
| B→A→C | Publication loss precedes state loss and invalid events. | 0/0 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/12-broker-outage-then-consumer-loss-then-poison-event/summary.json) | 57/50 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/12-broker-outage-then-consumer-loss-then-poison-event/summary.json) | 57/57; Q=3 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/12-broker-outage-then-consumer-loss-then-poison-event/summary.json) |
| B→C→A | Publication loss and invalid messages precede state loss. | 0/0 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/13-broker-outage-then-poison-event-then-consumer-loss/summary.json) | 54/47 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/13-broker-outage-then-poison-event-then-consumer-loss/summary.json) | 54/54; Q=6 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/13-broker-outage-then-poison-event-then-consumer-loss/summary.json) |
| C→A→B | Blocked readers lose local views before broker outage. | 0/0 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/14-poison-event-then-consumer-loss-then-broker-outage/summary.json) | 51/51 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/14-poison-event-then-consumer-loss-then-broker-outage/summary.json) | 51/51; Q=9 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/14-poison-event-then-consumer-loss-then-broker-outage/summary.json) |
| C→B→A | Blocked readers and publication loss precede state loss. | 0/0 — [result](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/15-poison-event-then-broker-outage-then-consumer-loss/summary.json) | 51/51 — [result](submission_evidence/use_case_4/matrix-20261216-150149-49b146/15-poison-event-then-broker-outage-then-consumer-loss/summary.json) | 51/51; Q=9 — [result](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/15-poison-event-then-broker-outage-then-consumer-loss/summary.json) |

For example, M0 A finishes with 46 archived and 39 counted even though reader lag is zero; M0 B publishes 14 of 60, leaving 46 unpublished; M0 C blocks six reader partitions and leaves 40 pending records per required reader. M0 B→A loses all archive and metrics records. Fault order matters because the state at the start of the next fault depends on the previous fault. In M1, all 60 notices publish, but the metrics view drops 8 valid updates in A and 7 in B because of the lateness threshold. The revised M2 corrects these counts without changing the required workload or window size.

### Reproduction commands and exact evidence

Run from the instructor checkout. The following shell helpers expand to the commands used, with the same options; exact executable paths, expanded arguments, defaults and fault schedules are recorded in each run's `config.json`. No `--no-evidence` or `--exploratory` flag was used. The additional surge is an exploration in the assignment's sense, within the same resource budget.

```bash
lab() { python final_project/distributed_ai_lab.py "$@"; }
base() {
  local sub="$1"; shift
  lab "$sub" --use-case 4 --requests 60 --rate 3 --duration 80s \
    --event-use archive --event-use metrics --window-size 10s \
    --window-advance 10s --time-basis event "$@"
}
stream() {
  local sub="$1"; shift
  base "$sub" --messaging-streaming STREAM --messaging-use events "$@"
}
# Healthy runs: E01, E02, E03, E04, E05 (E02 was run twice)
base run
stream run
stream run --partitioning KEY_RANGE
stream run --replication STATE
stream run --write-completion ACK_ONE
# M0: unprotected
stream matrix --problems consumer-loss broker-outage poison-event \
  --fault-spacing 5s --recover-at 25s --outbox off --inbox off \
  --dead-letter off --replay off --state-location local --state-recovery none
protected() {
  local sub="$1"; shift
  stream "$sub" --recover-at 25s --outbox on --inbox on \
    --dead-letter on --replay on --state-location local \
    --state-recovery changelog --mitigation deadline --mitigation queue \
    --mitigation retry --mitigation attempt-timeout --deadline 60s \
    --attempt-timeout 5s --max-attempts 3 --backoff exponential --jitter on "$@"
}
# M1: original protected matrix
protected matrix --problems consumer-loss broker-outage poison-event --fault-spacing 5s
# M2: revised protected matrix (one additional parameter)
protected matrix --problems consumer-loss broker-outage poison-event \
  --fault-spacing 5s --allowed-lateness 80s --late-policy revise
# Request-path comparison: equivalent to the standalone run with BOTH path
base run --messaging-streaming STREAM --messaging-use both --recover-at 25s \
  --outbox on --inbox on --dead-letter on --replay on --state-location local \
  --state-recovery changelog --mitigation deadline --mitigation queue \
  --mitigation retry --mitigation attempt-timeout --deadline 60s \
  --attempt-timeout 5s --max-attempts 3 --backoff exponential --jitter on \
  --fault broker-outage@5s
# Surge probe
protected run --fault surge@5s
```

The following index links all standalone evidence folders, including their full configurations and data. The matrix index above links all 16 child folders in each matrix; the schedule table and acceptance table identify specific results. These are relative links from this report in `final_project/`.

| Experiment | Complete folder and evidence |
| --- | --- |
| E01 DIRECT baseline | [run-20261216-145403-f8c6c2](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/) — [config](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/config.json) / [results](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145403-f8c6c2/state.sqlite3) |
| E02 additional STREAM baseline | [run-20261216-145750-b69469](submission_evidence/use_case_4/run-20261216-145750-b69469/) — [config](submission_evidence/use_case_4/run-20261216-145750-b69469/config.json) / [results](submission_evidence/use_case_4/run-20261216-145750-b69469/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145750-b69469/state.sqlite3) |
| E02 STREAM baseline | [run-20261216-145757-ddce86](submission_evidence/use_case_4/run-20261216-145757-ddce86/) — [config](submission_evidence/use_case_4/run-20261216-145757-ddce86/config.json) / [results](submission_evidence/use_case_4/run-20261216-145757-ddce86/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145757-ddce86/state.sqlite3) |
| E03 KEY_RANGE | [run-20261216-145807-be2188](submission_evidence/use_case_4/run-20261216-145807-be2188/) — [config](submission_evidence/use_case_4/run-20261216-145807-be2188/config.json) / [results](submission_evidence/use_case_4/run-20261216-145807-be2188/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145807-be2188/state.sqlite3) |
| E04 STATE | [run-20261216-145814-0e1177](submission_evidence/use_case_4/run-20261216-145814-0e1177/) — [config](submission_evidence/use_case_4/run-20261216-145814-0e1177/config.json) / [results](submission_evidence/use_case_4/run-20261216-145814-0e1177/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145814-0e1177/state.sqlite3) |
| E05 ACK_ONE | [run-20261216-145820-82af8f](submission_evidence/use_case_4/run-20261216-145820-82af8f/) — [config](submission_evidence/use_case_4/run-20261216-145820-82af8f/config.json) / [results](submission_evidence/use_case_4/run-20261216-145820-82af8f/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-145820-82af8f/state.sqlite3) |
| E08 changed order A→B | [run-20261216-151825-cad681](submission_evidence/use_case_4/run-20261216-151825-cad681/) — [config](submission_evidence/use_case_4/run-20261216-151825-cad681/config.json) / [results](submission_evidence/use_case_4/run-20261216-151825-cad681/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151825-cad681/state.sqlite3) |
| E09 changed order A→B→C | [run-20261216-151826-e12567](submission_evidence/use_case_4/run-20261216-151826-e12567/) — [config](submission_evidence/use_case_4/run-20261216-151826-e12567/config.json) / [results](submission_evidence/use_case_4/run-20261216-151826-e12567/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151826-e12567/state.sqlite3) |
| E10 changed order B→C→A | [run-20261216-151827-c6c2a5](submission_evidence/use_case_4/run-20261216-151827-c6c2a5/) — [config](submission_evidence/use_case_4/run-20261216-151827-c6c2a5/config.json) / [results](submission_evidence/use_case_4/run-20261216-151827-c6c2a5/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151827-c6c2a5/state.sqlite3) |
| E11 STREAM requests and events | [run-20261216-151832-1ce0a1](submission_evidence/use_case_4/run-20261216-151832-1ce0a1/) — [config](submission_evidence/use_case_4/run-20261216-151832-1ce0a1/config.json) / [results](submission_evidence/use_case_4/run-20261216-151832-1ce0a1/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151832-1ce0a1/state.sqlite3) |
| E12 surge | [run-20261216-151846-4cb4b2](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/) — [config](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/config.json) / [results](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151846-4cb4b2/state.sqlite3) |

## 6. Protection order

Original order: `--mitigation deadline --mitigation queue --mitigation retry --mitigation attempt-timeout`.

Alternative: `--mitigation deadline --mitigation queue --mitigation attempt-timeout --mitigation retry`.

The first protection is outermost. The 60 s deadline covers original arrival, waiting and retries. The bounded queue holds an admission slot while retries wait. In the original chain, the 5 s attempt timeout is entered for each retry; in the changed chain, the timeout surrounds the whole inner retry operation, so the 5 s budget can expire before all retries finish. A connection timeout would be separate in a real service. Exponential backoff and jitter reduce synchronized retries; retry policy is transient. Outbox, inbox and DLQ protect separate messaging boundaries; moving their flags does not change the middleware order.

The three changed-order runs use 5 s allowed lateness, matching M1. I did not change the lateness setting during this comparison.

| Fault schedule | Original vs changed archive/metrics | Completed / max latency (both) | Other measured effects | Evidence |
| --- | --- | --- | --- | --- |
| A→B | 60/52 vs 60/52 | 60 / 0.658483 s | Both: 60 worker starts, 0 pending, peak outbox 31, 8 late updates dropped | [config](submission_evidence/use_case_4/matrix-20261216-150149-49b146/04-consumer-loss-then-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150149-49b146/04-consumer-loss-then-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150149-49b146/04-consumer-loss-then-broker-outage/state.sqlite3); [config](submission_evidence/use_case_4/run-20261216-151825-cad681/config.json) / [results](submission_evidence/use_case_4/run-20261216-151825-cad681/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151825-cad681/state.sqlite3) |
| A→B→C | 57/49 vs 57/49 | 60 / 0.658483 s | Both: 60 worker starts, 0 pending, peak outbox 31, 8 late updates dropped | [config](submission_evidence/use_case_4/matrix-20261216-150149-49b146/10-consumer-loss-then-broker-outage-then-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150149-49b146/10-consumer-loss-then-broker-outage-then-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150149-49b146/10-consumer-loss-then-broker-outage-then-poison-event/state.sqlite3); [config](submission_evidence/use_case_4/run-20261216-151826-e12567/config.json) / [results](submission_evidence/use_case_4/run-20261216-151826-e12567/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151826-e12567/state.sqlite3) |
| B→C→A | 54/47 vs 54/47 | 60 / 0.658483 s | Both: 60 worker starts, 0 pending, peak outbox 46, 7 late updates dropped | [config](submission_evidence/use_case_4/matrix-20261216-150149-49b146/13-broker-outage-then-poison-event-then-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150149-49b146/13-broker-outage-then-poison-event-then-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150149-49b146/13-broker-outage-then-poison-event-then-consumer-loss/state.sqlite3); [config](submission_evidence/use_case_4/run-20261216-151827-c6c2a5/config.json) / [results](submission_evidence/use_case_4/run-20261216-151827-c6c2a5/summary.json) / [state DB](submission_evidence/use_case_4/run-20261216-151827-c6c2a5/state.sqlite3) |

The measured outcomes did not change for these schedules, because the selected faults affect messaging rather than slowing the AI worker. The reported 60 worker starts for 60 completed requests show no extra actual computations. The detailed queue-wait and retry counters for these particular matching runs were not extracted in my comparison; I cannot claim their equality from caller latency alone. The saved configs/results allow inspection. In a different workload, the outer attempt timeout could cut off a retry sequence, and holding an admission slot during backoff can limit throughput. I retain the original order because it expresses separate per-attempt and whole-request budgets. This is not evidence that it is universally better.

```bash
changed_order() {
  stream run --recover-at 25s --outbox on --inbox on --dead-letter on \
    --replay on --state-location local --state-recovery changelog \
    --mitigation deadline --mitigation queue --mitigation attempt-timeout \
    --mitigation retry --deadline 60s --attempt-timeout 5s --max-attempts 3 \
    --backoff exponential --jitter on "$@"
}
changed_order --fault consumer-loss@5s --fault broker-outage@10s
changed_order --fault consumer-loss@5s --fault broker-outage@10s --fault poison-event@15s
changed_order --fault broker-outage@5s --fault poison-event@10s --fault consumer-loss@15s
```

## 7. Recovery and streaming investigation

### Investigation 1 — State and recovery, delivery versus processing

The retained stream keeps a journal, while each reader has its own saved input position and view. In the unprotected A run, all 60 notices published, but the final archive had 46 and metrics 39. The original protected A had archive 60 and metrics 52, with one state restoration. The revised protected A had archive 60 and metrics 60. All three reported zero lag at the end, and archive/metrics positions were 60, 57, 59 for partitions 0, 1, 2. Therefore positions alone are not proof of restored state. These positions are offsets, not counts to add together. The protected comparison changes several boundary options together; it establishes the improvement of the combined design, not the isolated causal effect of changelog alone.

Compare [config](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/01-consumer-loss/state.sqlite3), [config](submission_evidence/use_case_4/matrix-20261216-150149-49b146/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150149-49b146/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150149-49b146/01-consumer-loss/state.sqlite3), and [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/state.sqlite3). The restored-state counter is 1 in the protected runs. Replay is enabled and retention is 120 s, longer than the observation horizon. The lab reference describes its independent replay feature as rebuilding a memory view from retained non-work events; I did not enable or separately measure a replay-only memory view. The observed required archive/metrics recovery uses the supplied state/changelog mechanism. In a real broker, retained segments, partition leaders, replication, and saved offsets would be needed; a real state store also needs durable checkpoints and consistent recovery of effects and receipts.

### Investigation 2 — Late data and event-time windows

Recovery can change delivery order across partitions even though each event has an original occurrence timestamp. With 5 s allowed lateness and `revise`, M1 A dropped 8 updates and M1 B dropped 7. The outbox delivered the previously unavailable notices, but their metric contributions could be too late. I increased `--allowed-lateness` to `80s`, leaving the 10 s event-time windows and all other protected settings unchanged. M2 A recorded 24 window revisions rather than 16; M2 B recorded 23 rather than 16. Both now have 60 metrics, and no late-window drops were reported in any M2 schedule. The change trades longer acceptance of corrections for correctness over the fixed simulation horizon; a production service must bound retained state and choose lateness according to its actual delay distribution and reporting needs.

Evidence: [config](submission_evidence/use_case_4/matrix-20261216-150149-49b146/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150149-49b146/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150149-49b146/01-consumer-loss/state.sqlite3) vs [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/state.sqlite3); [config](submission_evidence/use_case_4/matrix-20261216-150149-49b146/02-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150149-49b146/02-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150149-49b146/02-broker-outage/state.sqlite3) vs [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/state.sqlite3). The timing policy is distinct from the window length. For a valid event with occurrence time t, the window is `[floor(t/10)*10, floor(t/10)*10+10)`; the key also includes tenant. The final healthy baseline counts are:

| Window | Alpha | Beta | Total |
| --- | ---: | ---: | ---: |
| 0–10 s | 25 | 4 | 29 |
| 10–20 s | 24 | 6 | 30 |
| 20–30 s | 1 | 0 | 1 |
| Total | 50 | 10 | 60 |

After poison-only fault, the corresponding windows contain 22/4, 19/5, and 1/0, totaling 51. This reconciles valid archived notices, not all generated summaries. Across all M2 schedules, I recalculated expected windows from each archived envelope's `tenant` and `occurred` fields and compared them with the saved metrics map: all 16 matched, with zero duplicate archived event IDs. The archive record count is not the number of broker deliveries.

### Publication recovery and invalid-format exception

During B without outbox, 46 completion events were unpublished; only 14 reached either required view. In M2 B the peak outbox reached 46, all 60 notices published, 120 required effects processed and both views contain 60. The outbox saves publication intent with the local result; the inbox records reader effects and their input positions transactionally within the lab. This separates accepted messages from successfully applied effects. In C without DLQ, 20 archive/metric entries survive and six reader partitions block. In M2 C, 51 valid events succeed and the nine invalid completion IDs are quarantined for each reader after three deliveries with reason `unsupported schema`; 18 DLQ records are nine affected documents. Later valid events proceed and reader lag is zero. Evidence: [config](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/02-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/02-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/02-broker-outage/state.sqlite3), [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/state.sqlite3), [config](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/03-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/03-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-150138-ee5cfd/03-poison-event/state.sqlite3), [config](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/config.json) / [results](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/summary.json) / [state DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/state.sqlite3).

### Per-reader disjoint sets and reproducible identity checks

For each schedule let U be the set of 60 expected completion IDs obtained by adding `:completed` to every `request_id` saved in the `requests` table. Let Q be the set of `event_id` values in `dead_letters` for that reader. The successful receipt set P is the set of `inbox.event_id` values for that reader excluding Q. The database inspection found no receipt/quarantine overlap, no unexpected IDs and no missing IDs in any of the 32 reader checks. Thus P = U minus Q, and P and Q partition U for each reader. The quarantine sets were identical across the two required readers within every schedule. For compactness, the following table specifies both sets using the actual ID suffixes: a number `0015` means `case-4-0015-0:completed`. The complement notation specifies the complete successful set without duplicating 51–60 IDs per reader. Each row links the database containing the full actual ID lists.

| Schedule | Q archive = Q metrics (submission IDs) | P archive = P metrics | Unique affected | Evidence |
| --- | --- | --- | ---: | --- |
| Baseline | ∅ | U minus Q (60 IDs) | 0 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/00-baseline/summary.json) |
| A | ∅ | U minus Q (60 IDs) | 0 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/01-consumer-loss/summary.json) |
| B | ∅ | U minus Q (60 IDs) | 0 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/02-broker-outage/summary.json) |
| C | 0015, 0020, 0025, 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (51 IDs) | 9 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/03-poison-event/summary.json) |
| A→B | ∅ | U minus Q (60 IDs) | 0 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/04-consumer-loss-then-broker-outage/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/04-consumer-loss-then-broker-outage/summary.json) |
| A→C | 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (54 IDs) | 6 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/05-consumer-loss-then-poison-event/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/05-consumer-loss-then-poison-event/summary.json) |
| B→A | ∅ | U minus Q (60 IDs) | 0 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/06-broker-outage-then-consumer-loss/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/06-broker-outage-then-consumer-loss/summary.json) |
| B→C | 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (54 IDs) | 6 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/07-broker-outage-then-poison-event/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/07-broker-outage-then-poison-event/summary.json) |
| C→A | 0015, 0020, 0025, 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (51 IDs) | 9 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/08-poison-event-then-consumer-loss/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/08-poison-event-then-consumer-loss/summary.json) |
| C→B | 0015, 0020, 0025, 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (51 IDs) | 9 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/09-poison-event-then-broker-outage/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/09-poison-event-then-broker-outage/summary.json) |
| A→B→C | 0045, 0050, 0055 | U minus Q (57 IDs) | 3 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/10-consumer-loss-then-broker-outage-then-poison-event/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/10-consumer-loss-then-broker-outage-then-poison-event/summary.json) |
| A→C→B | 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (54 IDs) | 6 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/11-consumer-loss-then-poison-event-then-broker-outage/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/11-consumer-loss-then-poison-event-then-broker-outage/summary.json) |
| B→A→C | 0045, 0050, 0055 | U minus Q (57 IDs) | 3 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/12-broker-outage-then-consumer-loss-then-poison-event/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/12-broker-outage-then-consumer-loss-then-poison-event/summary.json) |
| B→C→A | 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (54 IDs) | 6 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/13-broker-outage-then-poison-event-then-consumer-loss/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/13-broker-outage-then-poison-event-then-consumer-loss/summary.json) |
| C→A→B | 0015, 0020, 0025, 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (51 IDs) | 9 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/14-poison-event-then-consumer-loss-then-broker-outage/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/14-poison-event-then-consumer-loss-then-broker-outage/summary.json) |
| C→B→A | 0015, 0020, 0025, 0030, 0035, 0040, 0045, 0050, 0055 | U minus Q (51 IDs) | 9 | [DB](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/15-poison-event-then-broker-outage-then-consumer-loss/state.sqlite3) / [views](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/15-poison-event-then-broker-outage-then-consumer-loss/summary.json) |

The following read-only checks reproduce the identity and window inspection from the saved databases and summaries. They are evidence analysis, not changes to application code. They also check exact equality between archived IDs and the successful receipt set, a stronger direct check than the count comparison in my original terminal output; that additional assertion should be verified against the saved files before claiming it separately.

```python
import sqlite3, json
from pathlib import Path
from collections import Counter
root = Path("final_project/submission_evidence/use_case_4/matrix-20261216-152116-f1fa63")
for f in sorted(root.glob("*/summary.json")):
    m = json.loads(f.read_text())["messaging"]
    with sqlite3.connect((f.parent / "state.sqlite3").resolve().as_uri()+"?mode=ro", uri=True) as db:
        U = {r[0]+":completed" for r in db.execute("SELECT request_id FROM requests")}
        for reader in ("archive", "metrics"):
            R = {r[0] for r in db.execute("SELECT event_id FROM inbox WHERE reader=?", (reader,))}
            dl = list(db.execute("SELECT event_id,reason,attempts FROM dead_letters WHERE reader=?", (reader,)))
            Q = {r[0] for r in dl}
            P = R-Q
            print(f.parent.name, reader, "successful", sorted(P), "quarantined", sorted(Q))
            print("coverage", len(U)==60 and P|Q==U, "overlap", R&Q,
                  "reasons/attempts", Counter((r[1],r[2]) for r in dl))
        archive = [json.loads(v) for v in m["state"].get("archive",{}).values()]
        ids = [e["event_id"] for e in archive]
        expected = Counter()
        for e in archive:
            start = int(e["occurred"]//10)*10
            expected[f'{e["tenant"]}:{start:.3f}:{start+10:.3f}'] += 1
        actual = {k:int(v) for k,v in m["state"].get("metrics",{}).items()}
        print("duplicate archive IDs", len(ids)-len(set(ids)), "windows match", dict(expected)==actual)
        ar = {r[0] for r in db.execute("SELECT event_id FROM inbox WHERE reader='archive'")}
        print("archive IDs equal successful archive receipts", set(ids)==ar)
```

The original verification printed the receipt/quarantine partition checks and matching windows, but did not print the last equality directly. All quoted results in this report come from the executed checks, not from the additional equality line. A real production system would require independent durable audit and processing records, stable event identities, safe external effects, and recovery across process and machine failures. The lab's local SQLite transaction and simulated broker do not establish end-to-end exactly-once behavior for arbitrary external services.

## 8. Recommendation and limitations

I recommend direct request delivery and a retained stream for completion events, using the default storage choices, transactional outbox, inbox deduplication, DLQ, local changelog recovery, replay enabled, and 80 s allowed lateness with `revise`. Keep the original mitigation order. The final tested matrix command is:

```bash
python final_project/distributed_ai_lab.py matrix \
  --use-case 4 --requests 60 --rate 3 --duration 80s \
  --messaging-streaming STREAM --messaging-use events \
  --event-use archive --event-use metrics \
  --window-size 10s --window-advance 10s --time-basis event \
  --allowed-lateness 80s --late-policy revise \
  --problems consumer-loss broker-outage poison-event \
  --fault-spacing 5s --recover-at 25s \
  --outbox on --inbox on --dead-letter on --replay on \
  --state-location local --state-recovery changelog \
  --mitigation deadline --mitigation queue --mitigation retry \
  --mitigation attempt-timeout --deadline 60s --attempt-timeout 5s \
  --max-attempts 3 --backoff exponential --jitter on
```

The [final matrix](submission_evidence/use_case_4/matrix-20261216-152116-f1fa63/matrix.json) records all 16 schedules. The observed fixed caller budget, no pending caller work, archive/metrics totals, receipt/quarantine coverage, window reconciliation, restoration and bounded invalid-message handling are met in the revised configuration. In contrast, the earlier configurations have explicit failed data-correctness outcomes in Section 5. The surge has 15 explained overload refusals and is not an assessed Case 4 failure schedule.

Limitations: I did not separately test replay-only rebuilding of archive/metrics or isolate changelog from the other messaging protections; the observed state restoration and retained history are demonstrated, while a separate replay-only recovery claim is not demonstrated. The original archive validation checked unique archive IDs and matching windows but did not explicitly print the equality of the archive-ID set with the inbox set (additional verification in Section 7). I have not independently inspected every storage read-back or storage mismatch counter, so I do not claim every replicated storage operation succeeded merely from caller success. The order and request-path comparisons use 5 s lateness, not the revised 80 s setting. Queue-wait equality was not measured in the order comparison. The lab uses a fixed response and simulated participants, not actual inference, independent machine crashes, production broker replication, network connection setup, or a full distributed watermark algorithm. A real implementation would need to manage broker metadata, partition leaders/in-sync replicas, retained log storage, durable reader state and offsets, and appropriate watermark/state retention policies. Longer allowed lateness increases the period in which window results may be revised. A larger workload might benefit from different capacity or keys; a work queue might be useful where buffering is more important than outage latency. I do not claim these untested alternatives would pass.

## 9. Individual contribution and sources

I executed the supplied commands in the instructor checkout, saved all generated evidence, and inspected the recorded request, storage and messaging results using terminal commands and read-only Python/SQLite queries. I compared storage modes, ran the original and revised matrices, changed the request protection order, compared request delivery paths, and examined a surge. The initial protected matrix revealed late metric loss, so I tested a single allowed-lateness change and verified the resulting receipt/quarantine sets and event-time windows. I used ChatGPT assistance to organize commands, interpret output and draft the report; the experiment results are from my own terminal runs. The configurations and complete generated outputs are linked in Section 5. No application code was added or changed for these experiments.

Sources (course materials):

- Instructor repository, commit `288d483034b9897e85aae54a9855254b2939a715`: `final_project/README.md`, `final_project/use_cases/use_case_4.md`, `final_project/REPORT_TEMPLATE.md`, `final_project/LAB_REFERENCE.md`, and CLI help. These define the workload, required outcomes, configuration choices, and simulated behavior.
- Week 12, *StudyGuide-TopicsInResilience*: Timeouts (Q1, p. 40); Retries and Idempotency (Q2–Q3, pp. 41–44); load shedding, backpressure, queueing and provisioning (Q4, pp. 45–46); delivery versus processing (Q5, p. 47); outbox/inbox (Q6, pp. 48–49); progressive collapse and bulkheads (Q7–Q8, pp. 50–51); recovery and replay/idempotency (Q9, pp. 52–54). The resilience concepts are applied in Sections 3, 4, 6 and 7.
- Course messaging and streaming concepts: temporal decoupling, independent readers, partition ordering, event-time windows, late data, retained history, and state restoration, as identified in the supplied lab reference. Storage/coordination concepts are applied in Section 2.
- [Complete submitted evidence folder](submission_evidence/use_case_4/) and the per-experiment links throughout the report.

