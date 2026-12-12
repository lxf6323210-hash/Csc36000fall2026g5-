# Individual report: use case 3, AI wildlife labeling

**Report due: December 16, 2026, at 6:30 p.m.** Submitted on the main branch of the group repository.

- Student name: Arsenii Chan
- Group: Group 5
- Repository checkout commit: `288d483034b9897e85aae54a9855254b2939a715` (clean supplied checkout; all 331 saved run configurations record this commit and `"exploratory": false`)
- Final exam choice: Individual presentation

Presentations will be recorded for later evaluation.

All times in this report are simulated seconds from the lab, not measurements of a real service. Every link opens a file or folder under `submission_evidence/use_case_3/`. I call a submission **fresh** when its status is `completed`, `write_acknowledged` is true, and it finished within 15 s, counted from `observations.jsonl`.

Every count in the report was computed by scripts in [`analysis/`](submission_evidence/use_case_3/analysis/) that read only the saved run files:

- [`check_requirements.py`](submission_evidence/use_case_3/analysis/check_requirements.py) checks each run against the case requirements.
- [`reconcile.py`](submission_evidence/use_case_3/analysis/reconcile.py) builds the per-photograph tables in [`RECONCILE-DEC12.md`](submission_evidence/use_case_3/analysis/RECONCILE-DEC12.md).
- [`same_results.py`](submission_evidence/use_case_3/analysis/same_results.py) compares two runs request by request.
- [`report_tables.py`](submission_evidence/use_case_3/analysis/report_tables.py) builds the matrix tables in sections 5 and 6 ([`TABLES-DEC12.md`](submission_evidence/use_case_3/analysis/TABLES-DEC12.md)).
- [`results_table.py`](submission_evidence/use_case_3/analysis/results_table.py) writes one row per Dec 12 run to [`RESULTS-DEC12.md`](submission_evidence/use_case_3/analysis/RESULTS-DEC12.md).
- [`run_facts.py`](submission_evidence/use_case_3/analysis/run_facts.py) prints the raw counters for each single run ([`FACTS-DEC12.txt`](submission_evidence/use_case_3/analysis/FACTS-DEC12.txt)).
- [`runlog.txt`](submission_evidence/use_case_3/analysis/runlog.txt) lists every command with its tag and output folder.

I refer to the three final matrices as U, P and O. They use the same storage, messaging, capacity, inbox, outbox and state recovery, and differ only in `--mitigation`:

- **U**, no request protections: [`matrix-20261212-170245-49aff6`](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/matrix.json)
- **P**, my protection chain: [`matrix-20261212-170314-9b88b0`](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/matrix.json)
- **O**, the same chain with retry and queue swapped: [`matrix-20261212-170349-1c025a`](submission_evidence/use_case_3/matrix-20261212-170349-1c025a/matrix.json)

## 1. My use case and its required outcomes

Two university departments label the same wildlife photographs. Department Alpha asks for animals and the AI worker returns `bird`. Department Beta asks for habitats and gets `wetland`. Both labels belong on the photograph, so it shows up in searches for birds and for wetlands. The workload has four shared records, `shared:image:0` to `shared:image:3`. Every group of eight base requests has one request from each department for each photograph, so the 60 submissions are 32 from Alpha and 28 from Beta.

In my design a request goes through these steps:

1. The request handler runs it through my protections: a 14 s deadline, a queue that admits 7 requests at a time, up to 5 attempts with exponential backoff and jitter, and a 5 s limit per attempt.
2. An AI worker produces the fixed label. There are 4 workers with 2 slots each. A chat-style request takes about 0.35 s, and a "summarize" request takes 3 s longer while `slow-documents` is active.
3. The service writes the label to the photograph's record twice, first as a one-step storage run and then as a normal write, and reads it back through `n1` after each. The three storage computers `n0`, `n1` and `n2` each hold a copy. With forwarded routing, Alpha's writes enter at `n0` and Beta's at `n2`. Copies are merged as a grow-only set (`STATE_CRDT`).
4. A completion notice goes onto a retained stream, and the archive reader records each completed request once, skipping any event identity it has already seen.

Reading the lab code at commit 288d483 showed me five things about the simulation that shape how I count results.

First, a failed storage write does not fail the request. The caller still sees `completed`, and only `write_acknowledged: false` shows the failure (`final_project/lab/engine.py` L567-581; `write_acknowledged` comes from the last write, L649). I count these "completed but not acknowledged" submissions separately, because they are neither fresh nor explicit failures.

Second, the network split is milder than a real partition. It cuts every storage link that touches `n2`, but a department's call into its entry computer is never cut (`lab/week06_worker.py`, `transport()`), so each side stays reachable by its own department.

Third, storage messages cost no simulated time. Runs with 738 and 978 storage RPCs have identical latencies (section 2), so the RPC count is the only cost I can compare for storage choices.

Fourth, the AI worker is chosen by fixed turn order (`submission % runners`), and a full worker refuses at once even if another is idle (engine.py L179, L479-482). Most `overloaded` results in this report come from that rule, not from a real lack of capacity.

Fifth, the seed is fixed. `--seed` accepts only the course workload seed (`lab/cli.py` L138), so the same command gives the same result. I confirmed this for my final design (section 5). The one exception I found is the case's default conflict mode, which reads the real clock (section 2). I could not test other arrival patterns.

### Acceptance checklist

Requirements are quoted from `final_project/use_cases/use_case_3.md`. The verdicts for matrix rows come from all 16 schedules of P, the final design. U is the unprotected comparison the README asks for, not my recommendation.

| Required outcome | Schedule or probe | Verdict | Evidence and explanation |
| --- | --- | --- | --- |
| "All 60 submissions must receive fresh, acknowledged labeling results within 15 seconds." | Baseline | **Met** | [P baseline](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/00-baseline/summary.json): 60/60 fresh, slowest 0.42 s. |
| "At least 95% of all offered submissions must receive fresh, acknowledged results within 15 seconds" (57 of 60) | All 15 fault schedules | **Met** (P) | 60/60 fresh in every schedule of P. Without protections (U), 9 of 15 schedules fall to 53 or 55 (section 5). |
| "Every remaining submission must receive an explicit failure within the same limit." | All 15 fault schedules | **Met** | P has no non-fresh submission. In U every failure is an immediate `overloaded` at 0.0 s. No run in U, P or O has a completed-but-unacknowledged or late request. |
| "No submission may remain pending at the end." | All 16, plus every probe below | **Met** | `pending_requests` is 0 in every saved run (all 331). |
| "A temporary communication split ... does not authorize discarding an accepted addition." | Every schedule containing the split | **Met** | Every acknowledged label is on all three nodes at 60 s in all 48 matrix runs, checked by `check_requirements.py` (`acked_labels_kept`). [Per-photograph tables](submission_evidence/use_case_3/analysis/RECONCILE-DEC12.md) for the split, duplicate and triple runs. |
| "At 60 seconds, all three storage computers must contain both `bird` and `wetland` in each of the four photograph records" | Baseline and all 15 schedules | **Met** | 12 of 12 node-record pairs hold `bird,wetland` in every run of U, P and O. |
| "Enable the archive activity: every unique generated completion event must be present once, including when the same event is delivered repeatedly." | All 16 | **Met** | In each P run, archive records = distinct event identities = completed requests, with 0 repeated and 0 missing. The duplicate-delivery single [suppressed 45 repeats](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/03-duplicate-events/summary.json). |
| "Repeated delivery must not create extra logical labels either." | Every schedule containing duplicate delivery | **Met** | No copy holds a label other than `bird` and `wetland`, or one label twice. |
| Essential check: conflict resolution and replication under a network partition | Network split alone, plus 22 single-setting storage runs | **Met** | [P network split](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/01-network-split/summary.json) and its [per-photograph table](submission_evidence/use_case_3/analysis/RECONCILE-DEC12.md). The case's starting conflict mode fails this check ([0/12](submission_evidence/use_case_3/run-20261212-165159-f92630/summary.json)); see section 2. |
| Essential check: delivery guarantees and idempotent operations under duplicate delivery | Duplicate delivery alone, plus three single runs | **Met** | [P duplicate delivery](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/03-duplicate-events/summary.json): 60 records for 60 identities. With the inbox turned off, the same fault gives [105 records for 60 identities](submission_evidence/use_case_3/run-20261212-165323-c8a6df/summary.json), which is **not met**. |
| "Inspect the final values on every node and reconcile accepted additions with archive identities." | Split, duplicates, one triple | **Done** | [RECONCILE-DEC12.md](submission_evidence/use_case_3/analysis/RECONCILE-DEC12.md): per photograph, n0/n1/n2 values, acknowledged and unacknowledged additions per department, archive records and distinct identities. |
| The other two problems on case 3's menu, which I did not put in the matrix: broker outage and reader loss, with the final design | Single runs | All targets met | [Broker outage](submission_evidence/use_case_3/run-20261212-170437-9c2d77/summary.json) and [reader loss](submission_evidence/use_case_3/run-20261212-170443-2da2f2/summary.json): 60/60 fresh, 12/12, archive 60 for 60 identities. |
| Surge (not on case 3's menu; exploration only) | Single runs | 150/150 fresh | [Protected](submission_evidence/use_case_3/run-20261212-170445-849f00/summary.json) and [unprotected](submission_evidence/use_case_3/run-20261212-170450-2ba2f2/summary.json); section 3. |

The read-mismatch counter is not a pass/fail test here, as the case says. The design that loses `wetland` shows fewer mismatches (0 in the baseline) than the designs that keep both labels (56), because a merged read returns `bird,wetland`, which "mismatches" each department's single-label write. Some of the "met" verdicts in P also depend on single requests; section 8 says where.

## 2. Storage and coordination decisions

The data requirement comes down to one question: when both departments add a label to the same record through different computers, does every copy end up with both? To answer it I started from a fixed base and changed one setting at a time. The base was STATE_CRDT, ACK_ONE and LEADERLESS, with the protection chain, 4 workers × 2 slots, and the archive on a stream with the inbox. Each comparison ran with `network-split` from 5 s to 25 s, and some also ran with no fault. These runs used 8 application workers and no outbox. I changed both settings later (sections 6 and 7). Neither touches storage: the split run uses 936 storage RPCs in [both](submission_evidence/use_case_3/run-20261212-165130-319f8b/summary.json) [configurations](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/01-network-split/summary.json).

| Topic | My choice | Alternatives tested | Tradeoff and evidence |
| --- | --- | --- | --- |
| Conflict resolution | `STATE_CRDT` | `APP_RECONCILE` (case default), `OP_CRDT` | **APP_RECONCILE loses `wetland` with no fault at all:** 0/12 in the [baseline](submission_evidence/use_case_3/run-20261212-165157-86b16c/summary.json) and the [split](submission_evidence/use_case_3/run-20261212-165159-f92630/summary.json). In both runs every copy ends with `bird` only, even though all 28 Beta additions were acknowledged. OP_CRDT met everything ([split](submission_evidence/use_case_3/run-20261212-165203-7c0c80/summary.json)) with the same RPC count, so the choice between the two CRDTs rests on code, not runs (below). |
| Write completion | `ACK_ONE` | `ACK_QUORUM`, `ACK_ALL` | Under the split, [QUORUM](submission_evidence/use_case_3/run-20261212-165205-04489a/summary.json) gives 39/60 fresh: 21 Beta requests come back `completed` with the write not acknowledged. [ALL](submission_evidence/use_case_3/run-20261212-165207-48cfe1/summary.json) gives 15/60 (21 Beta, 24 Alpha). Both fail the 95% and explicit-failure targets. Both still end 12/12. Cost of ACK_ONE: the acknowledgment means "stored on one node". |
| Leader replication | `LEADERLESS` | `MULTI_LEADER` (case default), `SINGLE_LEADER`, `OWNER` | Across all 16 schedules, MULTI_LEADER gives request-for-request identical outcomes. The only other difference between these two matrices is the outbox, which does not touch storage. MULTI_LEADER sends more storage messages: 978 vs 738 in the baseline and 1176 vs 936 under the split ([MULTI_LEADER matrix](submission_evidence/use_case_3/matrix-20261212-165033-eb1923/matrix.json), [LEADERLESS matrix](submission_evidence/use_case_3/matrix-20261212-165539-88ca03/matrix.json)). Under the split, [SINGLE_LEADER](submission_evidence/use_case_3/run-20261212-165211-97528b/summary.json) leaves 21 Beta writes unacknowledged and [OWNER](submission_evidence/use_case_3/run-20261212-165213-f47c08/summary.json) leaves 22 (16 Beta, 6 Alpha). |
| Replication | `STATE` (default) | `LOG`, `LOG_WITH_SNAPSHOT` | All met under the split. [LOG](submission_evidence/use_case_3/run-20261212-165226-066149/summary.json) used 936 RPCs. [LOG_WITH_SNAPSHOT](submission_evidence/use_case_3/run-20261212-165228-9038af/summary.json) used 587. Whenever a conflicts mode is set, each incoming copy goes to the conflicts plugin before the replication mode is looked at (`week06/grader/reference/replication.py`, `on_replicate` and `_conflicts`). So the merge result cannot differ. I kept STATE because it is the mode I ran through all 16 schedules. |
| Request routing | `FORWARD` (default) | `CLIENT_AWARE`, `DIRECTORY_TIER` | All met under the split. [CLIENT_AWARE](submission_evidence/use_case_3/run-20261212-165230-52c009/summary.json) sends both departments straight to the record's owner, and the lab never cuts the department-to-node link. So it passes without the departments ever writing on opposite sides, which says nothing about a real partition. It also used more RPCs (1035 vs 936). [DIRECTORY_TIER](submission_evidence/use_case_3/run-20261212-165232-e495de/summary.json) matched FORWARD. |
| Partitioning | `HASH_MOD` (default) | `KEY_RANGE`, `SLOTS` | Not central. Four keys on three nodes; partitioning only picks each record's owner. With LEADERLESS, writes are accepted where they arrive, whoever owns the key. [KEY_RANGE](submission_evidence/use_case_3/run-20261212-165242-6df380/summary.json) and [SLOTS](submission_evidence/use_case_3/run-20261212-165244-33446d/summary.json) met everything. |
| Processing guarantees | `AT_LEAST_ONCE` (default) | `AT_MOST_ONCE`, `EXACTLY_ONCE` | Not exercised. Under ACK_ONE no storage step reports failure, so there is nothing to resume. [AT_MOST_ONCE](submission_evidence/use_case_3/run-20261212-165234-ac2427/summary.json) and [EXACTLY_ONCE](submission_evidence/use_case_3/run-20261212-165236-f5917b/summary.json) gave identical results. AT_LEAST_ONCE is safe here because adding a label that is already in the set changes nothing. AT_MOST_ONCE would silently skip a failed step (`reference/processing_guarantees.py`). |
| Session models | `NO_SESSION` (default) | `READ_OWN_WRITES`, `MONOTONIC_READS` | Not central. All met, all with 56 read mismatches. [READ_OWN_WRITES](submission_evidence/use_case_3/run-20261212-165238-aa0ebc/summary.json) cost more storage messages (1026 vs 936). [MONOTONIC_READS](submission_evidence/use_case_3/run-20261212-165240-c226ce/summary.json) used 884. A merged read returning both labels still contains the department's own label, so read-own-writes is already satisfied. |
| Leader election | `RAFT_STYLE` (default, unused) | `BULLY`, `RING`, with SINGLE_LEADER | Election only matters with a leader-based mode, so it has no effect under LEADERLESS. Under SINGLE_LEADER and the split, each algorithm picks a different leader, and that decides whose department loses: RAFT_STYLE (leader n0) leaves 21 Beta writes unacknowledged; [RING](submission_evidence/use_case_3/run-20261212-165248-9b11c6/summary.json) (leader n2) leaves 24 Alpha writes; [BULLY](submission_evidence/use_case_3/run-20261212-165246-a06cc3/summary.json) loses none. |
| Atomic commit | not used | n/a | The lab runs the two-record transaction only in cases 5 and 6 (engine.py L549). Adding a label is a single-record merge, so it is a conflict and replication question, not a transaction. |

### Why the default conflict mode loses data

APP_RECONCILE replaces the stored value with the incoming one, and when two copies meet it keeps the one with the higher timestamp (`reference/conflicts.py`, `on_write` and `_merge_lww`). That makes it a last-writer-wins register. The [per-photograph table](submission_evidence/use_case_3/analysis/RECONCILE-DEC12.md) shows Beta with 7 of 7 additions acknowledged on every photograph, and no copy holding `wetland`. Each department was told its label was saved, and the merge threw one away afterwards. TDS ch 8 §8.4.5 (p.14) warns that last-writer-wins "can result in unexpected overwrites from a client's perspective", and Petrov ch 11 (p.34) says values that must not be discarded need a multivalue register or application merge logic.

The timestamp comes from the computer's real clock (`time.time()`), not from simulated time, so which label survives could change between runs. In both of my runs `bird` survived. Which one survives does not matter; one department always loses its label.

Labels on a photograph are only ever added, so they form a grow-only set. Merging by union is associative, commutative and idempotent, which TDS ch 9 §9.3.3 (p.12) gives as the condition for state-based copies to converge.

### STATE_CRDT or OP_CRDT

Both met every requirement with the same RPC counts, so my runs cannot separate them. The code can. STATE_CRDT keeps a version vector with at most one entry per node. OP_CRDT sends the key's whole operation list with every copy and never trims it (`reference/conflicts.py`, `_apply_op` and `export_meta`), so its metadata grows with every write. A 60-request run does not show that growth, but a photograph archive used for years would. This is a prediction from the code, not a measurement.

### Why ACK_ONE

During the split, `n2` can only acknowledge itself, so a majority rule (2 of 3) cannot complete any Beta write until the split heals (Petrov ch 11, pp.27-29). The case says both departments keep adding labels during the split, so both sides have to keep accepting writes. That is the available choice in CAP (TDS ch 9 §9.4, p.14). QUORUM still stores the label locally first and keeps a hint for each peer it cannot reach, then resends when the split heals (`reference/write_completion.py`, `spread` and `repair`). That is why its data still ends 12/12 even though 21 callers got `completed` with an unacknowledged write (Beta has 1 or 2 acknowledged and 5 or 6 not on each photograph, in the [per-photograph table](submission_evidence/use_case_3/analysis/RECONCILE-DEC12.md)). The stricter setting made the responses worse without stopping the label from spreading. With ACK_ONE each side keeps accepting, and the CRDT merges the copies afterwards.

The cost is durability. An acknowledged label that sits on one node would be lost if that node failed before copying it. The lab's split never deletes data, so I could not measure this.

ACK_ALL was worse than I predicted. I expected about 20 unacknowledged writes, all from Beta. It left 45, because `n0` cannot reach `n2` either, so Alpha's writes during the split also fail to reach all three nodes.

### The election result I did not trust

Under SINGLE_LEADER and the split, RAFT_STYLE and RING both failed, but BULLY passed. At 5 s the election started from `n0` chose `n1` ([events](submission_evidence/use_case_3/run-20261212-165246-a06cc3/events.jsonl), `week06_election`). At 60 s every node names `n2` as leader. Under a single-leader mode, both departments' writes were acknowledged during the split, so I infer that each side had its own leader, which is split brain (Petrov ch 10; Kafka p.97 on controller epochs). It met the requirements by breaking the single-leader guarantee. I would not recommend it, and it is the reason I compared the election algorithms instead of accepting the pass.

## 3. Messaging and streaming

The only messages in my design are completion notices. Each one says that a request finished and carries its identity, `request_id:completed`. That identity is created once per request, in `_complete` (engine.py L578). An attempt that was cancelled returns before that point, so retries cannot create a second identity. The reader is the required archive, a history of completed labeling work. Requests go to the AI workers directly.

Settings: `--messaging-streaming STREAM --messaging-use events --event-use archive --inbox on --outbox on --state-recovery changelog`.

I put the archive on a retained stream because it is a history. A stream keeps records after delivery, so a reader can rebuild from them, and each reader group keeps its own position (Kafka pp.63-66, p.263; study guide p.34). The inbox records each event identity it has processed and skips repeats (study guide pp.37-38; TDS ch 4 §4.5, Listing 4.1). The outbox holds notices that could not be published and sends them when the broker is back (study guide pp.35-37). The costs are a broker to run, storage for retained records, and a reader that can fall behind. With notices on a stream, a caller can finish before the archive does (`use_case_3.md`, step 7), so I check the archive at the end of each run rather than assume that published means archived.

| Configuration | Purpose and activities | Result and evidence | Benefit / cost |
| --- | --- | --- | --- |
| DIRECT archive, inbox off, duplicate delivery | Archive called directly | [60 records for 60 identities](submission_evidence/use_case_3/run-20261212-165331-a533bd/summary.json) | Looks fine, but `duplicate-events` has no effect under DIRECT (`week06/messaging_streaming.py` L220-221, L303). This run **cannot demonstrate** the duplicate-delivery check, so DIRECT is not a way to meet it. No replay source. |
| QUEUE archive, inbox off, duplicate delivery | Queue hands each notice to one consumer | [105 records for 60 identities](submission_evidence/use_case_3/run-20261212-165335-4f26ae/summary.json) (45 repeated) | The queue keeps at most 2 records at a time, so there is nothing to replay. |
| QUEUE archive, inbox on | Same | [60 for 60, 45 suppressed](submission_evidence/use_case_3/run-20261212-165333-973557/summary.json) | Meets the archive rule, but still no history. |
| **STREAM archive, inbox on (chosen)** | Retained stream, archive reader deduplicates by identity | [60 for 60, 45 suppressed](submission_evidence/use_case_3/run-20261212-165325-d6f2cf/summary.json) | Meets the archive rule and keeps the history (105 retained records) for replay and reader recovery. |
| STREAM archive, inbox off | Same, no deduplication | [105 for 60](submission_evidence/use_case_3/run-20261212-165323-c8a6df/summary.json) | Not met: 45 identities archived twice (26 or 27 records for 15 identities per photograph). |
| STREAM archive, idempotent consumer instead of inbox | Same | [60 for 60, 45 suppressed](submission_evidence/use_case_3/run-20261212-165327-0e1c82/summary.json) | Also meets the rule. In this lab the two flags run the same code: both record the event identity in an inbox table in the same transaction as the archive write (`week06/messaging_streaming.py` L487-498). That is the pattern in TDS Listing 4.1. I use `--inbox` because it is the study guide's name for it. |

The duplicate runs show the difference between delivery and processing (TDS ch 4 §4.1, pp.3-5). In every queue and stream run with duplicate delivery, the broker published 105 notices for 60 completions. What decided the result was whether the reader processed a notice it had already seen. The broker does not give exactly-once processing. It comes from at-least-once delivery plus an idempotent step (TDS §4.4, p.11; Kafka pp.128-129).

### Getting requests to the AI worker

I compared direct delivery with requests carried through a queue and through a stream. Within each column the workload, protections, archive and fault are the same, and only the request path changes (`--messaging-use` and `--messaging-streaming`). The 6-partition row also changes `--partitions` and `--consumers`, and the outbox row adds `--outbox on`.

| Request path | No fault | Slow documents | Broker outage |
| --- | --- | --- | --- |
| Direct | [60/60, p95 0.41 s](submission_evidence/use_case_3/run-20261212-165128-d409c7/summary.json) | [59/60](submission_evidence/use_case_3/run-20261212-165132-36d040/summary.json) (1 `overloaded` after 5 attempts) | [60/60](submission_evidence/use_case_3/run-20261212-165357-dd3221/summary.json) (requests never touch the broker) |
| STREAM, 3 partitions, 2 consumers | [60/60, p95 4.32 s](submission_evidence/use_case_3/run-20261212-165355-46ac9d/summary.json) | [39/60](submission_evidence/use_case_3/run-20261212-165351-b036fa/summary.json) (21 `timed-out` at 14.0 s) | [14/60](submission_evidence/use_case_3/run-20261212-165405-7a9c74/summary.json) (45 `dependency-error` at 0.0 s, 1 `timed-out`) |
| QUEUE, same sizes | not run | [48/60](submission_evidence/use_case_3/run-20261212-165353-85d078/summary.json) (12 `timed-out`) | not run |
| STREAM, 6 partitions, 6 consumers | [60/60, p95 0.52 s](submission_evidence/use_case_3/run-20261212-165453-c0c921/summary.json) | [58/60](submission_evidence/use_case_3/run-20261212-165450-616fcf/summary.json) (2 `timed-out`, p95 13.26 s) | not run |
| STREAM + outbox | not run | not run | [28/60](submission_evidence/use_case_3/run-20261212-165406-9ee927/summary.json) (32 `timed-out`) |

A streamed request holds one consumer until its work finishes. With 2 consumers and 3.35 s document jobs, requests queue up behind each other and run into the 14 s deadline. In the 39/60 run the consumer still handled all 60 messages, but only 39 reached an AI worker (`handled_execution` 60, `ai_worker_starts` 39); the other 21 callers had already given up and their work never started. Even with no fault, the stream raised the 95th percentile from 0.41 s to 4.32 s. A queue does not make the AI worker faster. It only adds a place to wait, which is the "queue up the work" tradeoff in the study guide (p.12). Six partitions and six consumers brought slow documents back to 58/60, which clears 57, but with the 95th percentile at 13.26 s, just under the deadline.

When the broker is down, a request that cannot be handed off fails at once: 45 requests ended with `dependency-error`. With the outbox, requests were held and sent when the broker returned at 25 s, and the run ended with 28 fresh and 32 `timed-out`, 30 of which had arrived during the outage. Holding requests turned fast failures into slow ones. Direct requests do not depend on the broker at all.

I did not inject duplicate requests, because `duplicate-events` duplicates completion notices. From the code, I expect a repeated request to run the AI worker again and add the same label again. The union makes the second write harmless, but it still uses a worker slot. It would carry the same `request_id:completed` identity, so the archive inbox would drop its notice.

I recommend sending requests directly. For this case a queue or stream on the request path only adds waiting and a second dependency on the broker inside a 15 s budget, while the part the case is about, keeping both labels, happens after the AI worker.

### Demand surge (exploration; surge is not on case 3's menu)

`--fault surge@5s --recover-at 25s` adds two extra submissions at each scheduled arrival while it is active, so 150 submissions are offered and 95% is 143.

| Capacity | Without protections | With my chain |
| --- | --- | --- |
| 4 workers × 2 (final) | [150/150](submission_evidence/use_case_3/run-20261212-170450-2ba2f2/summary.json), peak 6 computations at once, no refusals | [150/150](submission_evidence/use_case_3/run-20261212-170445-849f00/summary.json), 150 queue entries, nobody waited |
| 2 workers × 2 | [118/150](submission_evidence/use_case_3/run-20261212-165455-b79054/summary.json): 32 `overloaded` at 0.0 s, below 143 | [150/150](submission_evidence/use_case_3/run-20261212-165458-a1e55e/summary.json), peak 2 waiting |

With chat-length work, 4 × 2 has enough slots that the surge never fills them, and the protections change nothing. At 2 × 2 the fixed turn order turns busy workers into immediate refusals, and the queue and retries turn those into short waits: the 95th percentile was 0.47 s, against 0.41 s at 4 × 2. In none of these runs did the extra work cause storage problems. All end 12/12, with the archive equal to the completed count.

## 4. My three problems and predictions

Two of my problems are the case's essential checks. I chose the third, slow documents, because it is the only problem on case 3's menu that slows the AI work itself, and that is what puts pressure on the 15 s budget. Without it, the protection chain and its order would have nothing to act on. I ran the other two menu problems, broker outage and reader loss, as single investigations (sections 3 and 7).

I wrote these predictions before the Dec 12 experiments and did not edit them afterwards. The "about 45" for duplicate delivery came from a Dec 7 trial run.

| Problem | What happens and why it matters | CLI name | My prediction |
| --- | --- | --- | --- |
| A | **Network partition.** The storage computers split into `n0`/`n1` and `n2`. Both departments keep adding labels, each on its own side. When the link returns at 25 s, the copies must merge. This tests conflict resolution and replication: a design can keep answering and lose data, or keep data and stop answering. | `network-split` | With ACK_ONE and a CRDT merge, every request is fresh and every copy ends with both labels. With QUORUM or ALL, about 20 Beta writes come back completed but unacknowledged, while the data still ends 12/12. |
| B | **Slow document preparation.** "Summarize" requests, 40 of the 60, take 3 s longer (engine.py L490-491) from 5 s to 25 s. Each one holds an AI worker slot about ten times longer. This is overload: work arrives faster than slots free up, and with fixed turn order a busy worker refuses even when another is idle. | `slow-documents` | Without protections, refusals drop fresh results below 57 in every schedule that contains B. The refusals happen at once, so they still count as explicit failures within 15 s. With the chain, retries land on free workers and every schedule meets 57. |
| C | **Duplicate delivery.** The broker delivers the same completion notice twice. This tests delivery guarantees and idempotent processing: delivery happened twice, and processing must happen once. | `duplicate-events` | With the inbox, archive records equal identities in every schedule. Without it, about 45 identities are archived twice. Labels are unaffected either way, because adding a label that is already there changes nothing. |

In the matrix, an arrow means "starts first, then". A→B starts the split at 5 s and slow documents at 10 s, and both stay active until 25 s.

## 5. Experiments and evidence

Besides the settings below, every matrix used `--use-case 3 --requests 60 --duration 60s --recover-at 25s`, with faults starting at 5, 10 and 15 s. Every run stays within the resource budget, and none uses `--exploratory` or `--no-evidence`.

```bash
# Shared by U, P and O
BASE="--workers 7 --runners 4 --runner-capacity 2 --conflicts STATE_CRDT \
  --write-completion ACK_ONE --leader-replication LEADERLESS \
  --messaging-streaming STREAM --messaging-use events --event-use archive \
  --inbox on --outbox on --state-recovery changelog"
PROBLEMS="--problems network-split slow-documents duplicate-events"

# U: no request protections
python final_project/distributed_ai_lab.py matrix --use-case 3 --requests 60 \
  --duration 60s --recover-at 25s $BASE $PROBLEMS

# P: my protection chain
python final_project/distributed_ai_lab.py matrix --use-case 3 --requests 60 \
  --duration 60s --recover-at 25s $BASE $PROBLEMS \
  --mitigation deadline --mitigation queue --mitigation retry \
  --mitigation attempt-timeout --deadline 14s --queue-limit 60 \
  --max-attempts 5 --backoff exponential --jitter on --attempt-timeout 5s
```

Each run's `config.json` records the full command and every setting, including defaults I did not type: `HASH_MOD`, `STATE` replication, `FORWARD`, `AT_LEAST_ONCE` with resume `LOG`, `NO_SESSION`, `RAFT_STYLE`, `SINGLE_KEY_ONLY`, producer acks `all`, 3 partitions, 2 consumers, retention 120 s.

A is the network split, B is slow documents and C is duplicate delivery. In U, every failure is an `overloaded` refusal at 0.0 s. Each cell links the run's `summary.json`.

| Schedule | Prediction (U / P) | Without protections (U) | With protections (P) |
| --- | --- | --- | --- |
| No problem | 60/60 / 60/60 | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/00-baseline/summary.json); labels 12/12; archive 60 for 60 ids; **met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/00-baseline/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| A | all met / all met | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/01-network-split/summary.json); labels 12/12; archive 60 for 60 ids; **met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/01-network-split/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| B | fresh below 57 / all met | [53/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/02-slow-documents/summary.json) (7 overloaded); labels 12/12; archive 53 for 53 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/02-slow-documents/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| C | all met / all met | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/03-duplicate-events/summary.json); labels 12/12; archive 60 for 60 ids; **met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/03-duplicate-events/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| A→B | fresh below 57 / all met | [55/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/04-network-split-then-slow-documents/summary.json) (5 overloaded); labels 12/12; archive 55 for 55 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/04-network-split-then-slow-documents/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| B→A | fresh below 57 / all met | [53/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/06-slow-documents-then-network-split/summary.json) (7 overloaded); labels 12/12; archive 53 for 53 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/06-slow-documents-then-network-split/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| A→C | all met / all met | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/05-network-split-then-duplicate-events/summary.json); labels 12/12; archive 60 for 60 ids; **met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/05-network-split-then-duplicate-events/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| C→A | all met / all met | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/08-duplicate-events-then-network-split/summary.json); labels 12/12; archive 60 for 60 ids; **met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/08-duplicate-events-then-network-split/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| B→C | fresh below 57 / all met | [53/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/07-slow-documents-then-duplicate-events/summary.json) (7 overloaded); labels 12/12; archive 53 for 53 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/07-slow-documents-then-duplicate-events/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| C→B | fresh below 57 / all met | [55/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/09-duplicate-events-then-slow-documents/summary.json) (5 overloaded); labels 12/12; archive 55 for 55 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/09-duplicate-events-then-slow-documents/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| A→B→C | fresh below 57 / all met | [55/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/10-network-split-then-slow-documents-then-duplicate-events/summary.json) (5 overloaded); labels 12/12; archive 55 for 55 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/10-network-split-then-slow-documents-then-duplicate-events/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| A→C→B | fresh below 57 / all met | [59/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/11-network-split-then-duplicate-events-then-slow-documents/summary.json) (1 overloaded); labels 12/12; archive 59 for 59 ids; **met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/11-network-split-then-duplicate-events-then-slow-documents/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| B→A→C | fresh below 57 / all met | [53/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/12-slow-documents-then-network-split-then-duplicate-events/summary.json) (7 overloaded); labels 12/12; archive 53 for 53 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/12-slow-documents-then-network-split-then-duplicate-events/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| B→C→A | fresh below 57 / all met | [53/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/13-slow-documents-then-duplicate-events-then-network-split/summary.json) (7 overloaded); labels 12/12; archive 53 for 53 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/13-slow-documents-then-duplicate-events-then-network-split/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| C→A→B | fresh below 57 / all met | [59/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/14-duplicate-events-then-network-split-then-slow-documents/summary.json) (1 overloaded); labels 12/12; archive 59 for 59 ids; **met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/14-duplicate-events-then-network-split-then-slow-documents/summary.json); labels 12/12; archive 60 for 60 ids; **met** |
| C→B→A | fresh below 57 / all met | [55/60 fresh](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/15-duplicate-events-then-slow-documents-then-network-split/summary.json) (5 overloaded); labels 12/12; archive 55 for 55 ids; **not met** | [60/60 fresh](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/15-duplicate-events-then-slow-documents-then-network-split/summary.json); labels 12/12; archive 60 for 60 ids; **met** |

Across U, 9 of 16 schedules are not met. The worst is 53/60, and the 57 non-fresh submissions are all immediate refusals. P meets all 16 schedules with no non-fresh submission, and its slowest request took 5.07 s. Both matrices have no pending, completed-but-unacknowledged or late request, all 32 runs end 12/12, and the archive never repeats or misses an identity ([`TABLES-DEC12.md`](submission_evidence/use_case_3/analysis/TABLES-DEC12.md)).

Only one of the three problems needed request protections. The split and duplicate delivery pass without them, alone and together, because the storage choices and the inbox handle them. The chain is there for slow documents.

In the unprotected [slow-documents single](submission_evidence/use_case_3/matrix-20261212-170245-49aff6/02-slow-documents/summary.json), 8 computations ran at the peak and 7 submissions were refused. Each refused submission's assigned worker had both of its slots busy, and the lab refuses instead of trying another worker (engine.py L479-482). In P the retry sends a refused attempt to the next worker. The same schedule had 33 refusals, 33 retries and no failures. REAL_AI_SERVICES.md (section 1) points out that a real load balancer would usually send the work to a free worker without a retry, so part of what the retry fixes here is the lab's turn order rather than a real shortage.

My prediction for U was wrong in two schedules. I expected every schedule containing B to fail, and 9 of 11 did. The exceptions, A→C→B and C→A→B, reached 59/60. In both, slow documents start last, at 15 s. Base arrivals end at about 20 s, so only about 5 s of arrivals meet slow workers, against 15 s when B starts first. That matches the counts: schedules where B starts first lose 7, schedules where it starts second lose 5, and the two where it starts last lose 1.

### Reproducibility

The same command gives the same result, request for request. I checked this three ways with [`same_results.py`](submission_evidence/use_case_3/analysis/same_results.py), which compares each request's status, time, attempts, acknowledgment and key, plus the whole summary:

1. I reran the P baseline and the P triple B→A→C as separate `run` commands ([rerun baseline](submission_evidence/use_case_3/run-20261212-170454-40614c/summary.json), [rerun triple](submission_evidence/use_case_3/run-20261212-170456-d42a8e/summary.json)). Both are identical to the matrix children.
2. A protected matrix first run on macOS on Dec 11 ([original](submission_evidence/use_case_3/matrix-20261212-015255-18776f/matrix.json)) was rerun on Linux with Python 3.12.16 ([rerun](submission_evidence/use_case_3/matrix-20261212-165033-eb1923/matrix.json)). All 16 children are identical.
3. As a control, the same script reports differences when two matrices really differ.

This shows the evidence can be reproduced. Because the lab is deterministic for a fixed seed, it does not show how the design would do with other arrival patterns (section 8).

### Other evidence

| Experiment | What it supports | Folder |
| --- | --- | --- |
| 22 single-setting storage runs | Section 2 table | Linked in section 2; all listed in `runlog.txt` under tags S1 to S9 |
| Gate runs before the matrices: no fault, split, slow documents | LEADERLESS with this chain leaves no completed-but-unacknowledged writes, before I committed to it | [no fault](submission_evidence/use_case_3/run-20261212-165128-d409c7/summary.json), [split](submission_evidence/use_case_3/run-20261212-165130-319f8b/summary.json), [slow documents](submission_evidence/use_case_3/run-20261212-165132-36d040/summary.json) |
| Duplicate delivery: inbox off, inbox on, idempotent consumer | Section 3 | linked in section 3 |
| Request path, surge, broker outage | Section 3 | linked in section 3 |
| Capacity and chain variations | Sections 6 and 8 | linked there |
| Protected matrices at 8 workers and at 3 × 2 | Choosing 7 workers and 4 × 2 | [8 workers](submission_evidence/use_case_3/matrix-20261212-165539-88ca03/matrix.json), [3 × 2](submission_evidence/use_case_3/matrix-20261212-165857-00deb9/matrix.json) |
| Reader loss, replay, retention, compaction, producer acks | Section 7 | linked there |

## 6. Protection order

My chain, outermost first:

```text
--mitigation deadline --mitigation queue --mitigation retry --mitigation attempt-timeout
--deadline 14s --queue-limit 60 --max-attempts 5 --backoff exponential --jitter on --attempt-timeout 5s
```

```text
deadline (14 s) → queue (7 admitted, up to 60 waiting) → retry (5 attempts) → attempt-timeout (5 s) → AI worker
```

The deadline is outermost, so it covers everything: waiting in the queue, every attempt and every backoff. That gives one budget, counted from arrival, that matches the user's 15 s limit. This is timeout propagation (study guide pp.4-5): the request ends when the caller's budget ends, whichever layer it is waiting in. I set 14 s rather than 15 s so that a request that runs out of time ends as an explicit `timed-out` inside the limit. Nothing in P came close; the slowest request took 5.07 s. A [15 s deadline](submission_evidence/use_case_3/run-20261212-165724-19f0a5/summary.json) gave the same result as the [14 s deadline](submission_evidence/use_case_3/matrix-20261212-165539-88ca03/02-slow-documents/summary.json) on slow documents.

The queue comes second. It lets at most `--workers` requests into the retry and compute layers at once and makes the rest wait instead of being refused. That is the study guide's "queue up the work" option (p.12), which trades latency for stability. A request keeps its queue slot through every retry and backoff inside it (engine.py L303-307 and the note at the top of engine.py, L3-5).

The retry comes third. Each retry moves to the next AI worker (engine.py L350-351), which is what clears the turn-order refusals. Backoff is `min(2 s, 0.2 × 2^(n-1))`, and jitter picks a random wait below that, so retries spread out instead of arriving together (study guide pp.8-9). Retrying is safe because adding a label twice changes nothing and the completion identity is created only once.

The attempt timeout is innermost and caps one attempt at 5 s. The longest real computation is about 3.42 s, so it never cuts off work that would have succeeded. It is there so that one stuck attempt cannot use up the whole budget.

To test the order, I swapped retry and queue, `deadline → retry → queue → attempt-timeout`, and kept every other setting. I ran it as a full matrix (O), which covers the required pair and triples. My locked prediction was the same verdicts, more queue entries, and a similar or higher 95th percentile.

| Schedule | Order | Fresh | Failures | Queue entries | Retries | Runner refusals | Peak waiting | p95 (s) | Slowest (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | original | [60/60](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/02-slow-documents/summary.json) | none | 60 | 33 | 33 | 5 | 4.14 | 5.07 |
| B | changed | [59/60](submission_evidence/use_case_3/matrix-20261212-170349-1c025a/02-slow-documents/summary.json) | 1 overloaded | 87 | 27 | 28 | 3 | 3.99 | 5.07 |
| A→B | original | [60/60](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/04-network-split-then-slow-documents/summary.json) | none | 60 | 15 | 15 | 3 | 3.55 | 4.14 |
| A→B | changed | [59/60](submission_evidence/use_case_3/matrix-20261212-170349-1c025a/04-network-split-then-slow-documents/summary.json) | 1 overloaded | 89 | 29 | 30 | 3 | 3.55 | 4.93 |
| B→A→C | original | [60/60](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/12-slow-documents-then-network-split-then-duplicate-events/summary.json) | none | 60 | 33 | 33 | 5 | 4.14 | 5.07 |
| B→A→C | changed | [59/60](submission_evidence/use_case_3/matrix-20261212-170349-1c025a/12-slow-documents-then-network-split-then-duplicate-events/summary.json) | 1 overloaded | 87 | 27 | 28 | 3 | 3.99 | 5.07 |
| C→A→B | original | [60/60](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/14-duplicate-events-then-network-split-then-slow-documents/summary.json) | none | 60 | 3 | 3 | 0 | 3.33 | 3.45 |
| C→A→B | changed | [60/60](submission_evidence/use_case_3/matrix-20261212-170349-1c025a/14-duplicate-events-then-network-split-then-slow-documents/summary.json) | none | 63 | 3 | 3 | 0 | 3.33 | 3.45 |
| A→B→C | original | [60/60](submission_evidence/use_case_3/matrix-20261212-170314-9b88b0/10-network-split-then-slow-documents-then-duplicate-events/summary.json) | none | 60 | 15 | 15 | 3 | 3.55 | 4.14 |
| A→B→C | changed | [59/60](submission_evidence/use_case_3/matrix-20261212-170349-1c025a/10-network-split-then-slow-documents-then-duplicate-events/summary.json) | 1 overloaded | 89 | 29 | 30 | 3 | 3.55 | 4.93 |

O still met every requirement in all 16 schedules. It had 9 non-fresh submissions, one in each schedule where slow documents start first or second, against none in P ([O matrix](submission_evidence/use_case_3/matrix-20261212-170349-1c025a/matrix.json)).

The difference is what the queue holds. In P the queue is outside the retry, so a request keeps its slot while it backs off and retries, and at most 7 requests are attempting or backing off at once against 8 worker slots. The cost is that a slot sits idle during a backoff, which is the point the README makes about its example chain. In O each retry goes back through the queue, which is why the slow-document schedules above show 87 to 89 queue entries for 60 submissions. During a backoff the request gives up its slot, another request can take it and start computing, and when the retry comes back it waits its turn again and may be sent to a worker that is now full. The request that failed in [O slow documents](submission_evidence/use_case_3/matrix-20261212-170349-1c025a/02-slow-documents/observations.jsonl) had all 5 attempts refused within 1.71 s. This mechanism is my reading of the code, and the queue-entry counts agree with it.

Where a request did fail, the attempt limit ended it, not the deadline. The only failures in O used up their 5 attempts, and no request in P or O got near the 14 s deadline. Without an attempt limit, the deadline would be what ends a request.

The 95th percentile was slightly better in O (3.99 s against 4.14 s on slow documents). What the changed order cost was completeness: one more refused request in each affected schedule. I predicted the verdicts and the extra queue entries correctly, and the direction of the 95th percentile wrong.

Other chain variations, all on slow documents with 8 application workers:

| Variation | Fresh | Note |
| --- | --- | --- |
| [Chain as chosen](submission_evidence/use_case_3/matrix-20261212-165539-88ca03/02-slow-documents/summary.json) | 59/60 | 1 `overloaded`, 44 refusals, 43 retries |
| [No queue](submission_evidence/use_case_3/run-20261212-165719-77ee1d/summary.json) (deadline → retry → attempt-timeout) | 58/60 | 62 refusals, 60 retries: without the gate, more requests compete for the same slots |
| [`--cancel-remote on`](submission_evidence/use_case_3/run-20261212-165722-93c1a6/summary.json) | 59/60 | identical; no attempt was ever abandoned, because the 5 s attempt limit is above the 3.42 s maximum computation |
| [Fixed backoff](submission_evidence/use_case_3/run-20261212-165732-6ad9d0/summary.json) | 60/60 | 45 retries |
| [Jitter off](submission_evidence/use_case_3/run-20261212-165734-fe5aa7/summary.json) | 60/60 | slower: p95 4.95 s against 3.79 s with jitter |

Fixed backoff and jitter-off both reached 60/60 where the chosen chain lost one request. I do not read that as a reason to change. At this load a single request's outcome depends on the exact timing of its retries, and one request in one run is not evidence that jitter hurts. The study guide's case for jitter is about many clients retrying at the same moment (a thundering herd, pp.17-19), which 60 requests do not create. Jitter-off also had the worse 95th percentile.

The setting that did change the design was the queue size. With `--workers` equal to the 8 worker slots, 8 requests competed for 8 slots under fixed turn order, and one request ran out of attempts in each schedule where slow documents start first or second ([8-worker matrix](submission_evidence/use_case_3/matrix-20261212-165539-88ca03/matrix.json), worst 59/60, 9 non-fresh in all).

Before running the 7-worker and 3 × 2 matrices, I wrote a decision rule into `runlog.txt`: among configurations that meet everything on all 16 schedules and the surge, pick the one with the largest worst-case margin over 57, then the lower cost.

| Capacity | Worst fault schedule | Non-fresh in 16 | Slowest request | Surge |
| --- | --- | --- | --- | --- |
| [4 × 2, 8 workers](submission_evidence/use_case_3/matrix-20261212-165539-88ca03/matrix.json) | 59/60 (margin 2) | 9 | 4.27 s | [150/150](submission_evidence/use_case_3/run-20261212-165411-fe6ac9/summary.json) |
| **4 × 2, 7 workers (chosen)** | **60/60 (margin 3)** | **0** | **5.07 s** | [150/150](submission_evidence/use_case_3/run-20261212-165853-ab2824/summary.json) |
| 3 × 2, 6 workers | [59/60](submission_evidence/use_case_3/matrix-20261212-165857-00deb9/matrix.json) (margin 2) | 2 | 6.42 s | [150/150](submission_evidence/use_case_3/run-20261212-165932-b908a9/summary.json) |

The rule also tracks time margin, 15 s minus the slowest request. All three keep at least 8.58 s, so the fresh margin decided it. I chose 7 admitted requests, one fewer than the worker slots, so a retry usually finds a free slot.

My capacity prediction was also wrong. I expected 2 × 2 and 3 × 2 to fail slow documents even with protections, but on the slow-documents single both reached 60/60 by queueing. [2 × 2 with 4 admitted](submission_evidence/use_case_3/run-20261212-165714-640bfc/summary.json) had a 95th percentile of 10.82 s, a slowest request of 11.21 s and up to 18 waiting. [3 × 2 with 6 admitted](submission_evidence/use_case_3/run-20261212-165717-bca1ff/summary.json) had a 95th percentile of 6.02 s. The queue traded latency for completeness. I did not run 2 × 2 through a full matrix, because with only 3.79 s of the 15 s budget to spare on one schedule it was the weakest option. 3 × 2 meets every requirement with one AI worker fewer; section 8 says when I would choose it.

## 7. Recovery and streaming investigation

The case requires the archive and names two essential checks. Section 3 covers duplicate delivery. Here I look at what else can break the archive's history and how the retained stream lets it recover. Each run uses the final design plus the one change named. The reader-loss and replay runs also add the `memory` view, because the lab's replay reader rebuilds that view.

### Reader failure with local state loss

`consumer-loss@5s` stops the readers and erases their local state. Their saved positions and the journal survive.

| State setting | Archive at 60 s | Evidence |
| --- | --- | --- |
| Local state, no recovery | 46 records for 46 identities: **14 completed requests missing** | [run](submission_evidence/use_case_3/run-20261212-170157-949d5f/summary.json) |
| Local state, rebuilt from a changelog (final design) | 60 for 60, one restoration | [run](submission_evidence/use_case_3/run-20261212-170201-705783/summary.json), [final design](submission_evidence/use_case_3/run-20261212-170443-2da2f2/summary.json) |
| External state | 60 for 60 | [run](submission_evidence/use_case_3/run-20261212-170203-bc3426/summary.json) |

The reader kept its position but lost the archive it had built. It resumed from the saved position, so everything it had archived before the failure was gone: 14 completed requests are missing. Rebuilding local state from a changelog restores it. Keeping the state outside the reader avoids the loss, at the price of a remote lookup per record. Local state is fast but has to be persisted or rebuilt (Kafka pp.252-253). I added `--state-recovery changelog` to the design because of this run.

### Retention and replay

`--replay on` starts a new reader that rebuilds the memory view from the retained events.

| Retention | Replayed records | Source complete | Evidence |
| --- | --- | --- | --- |
| 120 s (default) | 8, one per conversation (2 departments × 4 photographs) | yes | [run](submission_evidence/use_case_3/run-20261212-170206-7503b4/summary.json) |
| 10 s | 0 (all 60 records removed) | no | [run](submission_evidence/use_case_3/run-20261212-170208-799f90/summary.json) |

A stream is a history and a table is current state, and replaying the history rebuilds the table only while the history is still retained (Kafka pp.253-254, p.263). With 10 s retention nothing was left to replay by 60 s. For an archive that may need rebuilding, retention has to be longer than the longest reader outage you expect.

### Compaction

`--compaction on` keeps only the latest record for each key. In the [compaction run](submission_evidence/use_case_3/run-20261212-170211-2eabfb/summary.json), 52 records were removed and at most 9 were retained. Replay still rebuilt the 8-record latest-value view, but the lab marks the source as incomplete. That matches Kafka pp.110-111: compaction suits a latest-value view and breaks a full history. I do not compact the archive's stream.

### Producer acknowledgments and the outbox (exploration; replica lag is not on case 3's menu)

| Producer acks | Outbox | Archive | Evidence |
| --- | --- | --- | --- |
| `1` | on | 60 for 60, no refusals | [run](submission_evidence/use_case_3/run-20261212-170213-d556e7/summary.json) |
| `all` (default) | on | 60 for 60. 4619 producer refusals; peak 45 notices held in the outbox | [run](submission_evidence/use_case_3/run-20261212-170215-7f1612/summary.json) |
| `all` | off | **15 for 15: 45 notices never published** | [run](submission_evidence/use_case_3/run-20261212-170219-35abe4/summary.json) |

With `acks=all` the broker waits for every in-sync replica (Kafka p.101), so while the replicas lag it refuses the write. Without an outbox a refused notice is lost. With the outbox it is retried until the broker accepts it, and the 4619 refusals are the cost of that retrying, not lost data.

Broker outage, which is on case 3's menu, shows the same thing. Without the outbox the archive got [15 of 60 notices](submission_evidence/use_case_3/run-20261212-165357-dd3221/summary.json), even though every request was fresh, so only the archive check catches the failure. With the outbox it got [60 of 60](submission_evidence/use_case_3/run-20261212-165359-852997/summary.json), with at most 45 held at once. The outbox gives at-least-once publishing, not exactly-once (study guide pp.35-37), and the inbox removes any repeats it causes. I added `--outbox on` because of these runs.

### Partitions and parallelism

For requests carried on a stream (section 3), 6 partitions and 6 consumers instead of 3 and 2 raised slow documents from 39/60 to 58/60. Within a group each partition is handled by one consumer at a time (Kafka pp.63-66), so the number of partitions limits how many requests run in parallel.

### What the lab does not show

The broker here is simulated, with one process standing in for replicas and in-sync acknowledgments. A real deployment would also need partition leaders and failover for the broker itself, durable broker storage, an inbox store that every reader instance can reach and that survives losing a machine (the lab keeps the inbox as a table in the run's local SQLite file, `week06/messaging_streaming.py` L120), and a stream processor with real state stores. I expect the lessons about delivery and processing to carry over. The failure counts will not.

## 8. Recommendation and limitations

Recommended configuration (P):

```bash
python final_project/distributed_ai_lab.py run --use-case 3 --requests 60 \
  --duration 60s --recover-at 25s \
  --workers 7 --runners 4 --runner-capacity 2 \
  --conflicts STATE_CRDT --write-completion ACK_ONE --leader-replication LEADERLESS \
  --messaging-streaming STREAM --messaging-use events --event-use archive \
  --inbox on --outbox on --state-recovery changelog \
  --mitigation deadline --mitigation queue --mitigation retry --mitigation attempt-timeout \
  --deadline 14s --queue-limit 60 --max-attempts 5 --backoff exponential --jitter on \
  --attempt-timeout 5s
```

Every fixed requirement is met in the baseline and in all 15 fault schedules of P, with nothing pending and nothing late. Both essential checks are met, and the broker-outage and reader-loss single runs also meet every target. No requirement is unmet or undemonstrated for this configuration. The settings that failed, including the case's starting conflict mode, are reported in sections 2, 3 and 6.

These are the tradeoffs I am accepting:

- Availability over agreement during a split. Each department gets an acknowledgment from the computer it reached, and the copies disagree until 25 s. That is fine for labels, which only grow. It would be wrong for anything with a limit or a single correct value, such as a credit balance.
- An acknowledgment means the label is stored on one node. If that node were lost before copying, the label would be gone even though the department was told it was saved. The lab's split never destroys data, so this is a prediction, not something I measured. For labels that cannot be recreated I would add a background check that every acknowledged label reached at least two nodes, rather than switch to QUORUM, which under the split gave 21 completed-but-unacknowledged responses and still spread the data.
- No deletes. A grow-only set cannot remove a wrong label. That would need a CRDT that records removals, such as an observed-remove set, with more metadata.
- Twice the default AI capacity (4 × 2), plus a broker with retained storage, an inbox and an outbox.

Some margins are thin:

- The 60/60 in P under slow documents depends on retries moving refused attempts to another worker. With 8 admitted requests, one request ran out of attempts in each schedule where slow documents start first or second; with 7, none did. Fixed backoff and no jitter each saved that request in single runs. These differences are single requests and depend on retry timing.
- The seed is fixed, so I measured exactly one arrival pattern. The margin of 3 requests over 57 is real for this workload, but I have no evidence about how much it varies.
- The partition is mild. Departments never lose contact with their entry computer. In a real partition, some departments could not reach any computer and those requests would fail.
- Storage messages take no simulated time, so the choices that send more of them (MULTI_LEADER, READ_OWN_WRITES, CLIENT_AWARE) cost nothing in latency here. In a real service each would add round trips.

I would choose differently in three situations. If AI workers are the expensive part, 3 × 2 with 6 admitted requests also meets every requirement with one worker fewer, at the cost of a thinner margin (59/60 worst) and a slowest request of 6.42 s against 5.07 s. If departments needed to see each other's labels during a split, no setting can do that while the split lasts; I would show the record as "still merging" rather than accept QUORUM's unacknowledged writes. If storage message count mattered, I would run `LOG_WITH_SNAPSHOT` through the full matrix. It used 587 storage messages under the split against 936, but I ran it only once and did not look into why it sends fewer.

These points about a real service are predictions, not measurements (REAL_AI_SERVICES.md):

- A real load balancer would route away from busy workers, so many of the refusals my retries fixed would not happen, and retries would matter more for real errors than for turn order.
- Real labeling time grows with image size, so document-like work would vary more than the lab's fixed 3 s.
- A real labeling model asked twice can return a different label, so a retried or duplicated request could add a third label, and the union would keep it. A real design would need the AI call itself to be idempotent: return the first saved label for a repeated request.

## 9. Individual contribution and sources

What I ran and analyzed:

- Every experiment in this report, from the clean checkout at 288d483. Each command, its tag and its output folder are in [`runlog.txt`](submission_evidence/use_case_3/analysis/runlog.txt).
- I read the plugin code that case 3 exercises. File and line references are given wherever a claim depends on the code.
- I wrote the checking scripts in [`analysis/`](submission_evidence/use_case_3/analysis/). They judge each run from `observations.jsonl`, `summary.json` and `config.json` only.
- Before trusting `check_requirements.py`, I tested it against runs with known outcomes, against copies of run files with violations planted in them, and against my earlier, simpler checker ([`check3b_dec11.py`](submission_evidence/use_case_3/analysis/check3b_dec11.py)) on both Dec 11 matrices, where all 32 runs give the same counts and verdicts.
- I wrote predictions before each round of runs, and sections 2, 5 and 6 say where they were wrong.

Sources (page numbers are pages of the chapter PDFs posted for the course, or the printed page for the Kafka book):

- *Think Distributed Systems* (TDS): ch 4, delivery versus processing (§4.1, pp.3-5), exactly-once semantics (§4.4, p.11), idempotence keys (§4.5, Listing 4.1, pp.13-14); ch 8, replication, leaders and last-writer-wins (§8.4.5, p.14); ch 9, eventual consistency and CRDTs (§9.3, pp.10-12), CAP (§9.4, p.14).
- Alex Petrov, *Database Internals*: ch 11, CAP (pp.3-5), session models (pp.24-26), N/W/R and quorums (pp.27-29), CRDTs and the LWW register (pp.31-34); ch 10, leader election.
- Neha Narkhede, Gwen Shapira and Todd Palino, *Kafka: The Definitive Guide*, 1st ed.: consumer groups (pp.63-66), controller epochs (p.97), producer acks (p.101), compaction (pp.110-111), duplicates and idempotent writes (pp.124, 128-129), state and stream-table duality (pp.252-254), reprocessing (p.263). The messaging and streaming outline was not available to me; its chapter titles match this edition, so I cite the book.
- *Topics in Resilience* study guide: timeout propagation (pp.4-5), retries, backoff and jitter (pp.8-9), handling too much work (p.12), thundering herds (pp.17-19), replay (p.34), outbox and inbox (pp.35-38).
- Course lab files: `final_project/README.md`, `use_cases/use_case_3.md`, `LAB_REFERENCE.md`, `REAL_AI_SERVICES.md`, and the reference plugins under `week06/grader/reference/`.

All evidence is in [`submission_evidence/use_case_3/`](submission_evidence/use_case_3/). It holds every run and matrix linked above, each complete with its `config.json`, summaries, events and databases, plus the `analysis/` folder.
