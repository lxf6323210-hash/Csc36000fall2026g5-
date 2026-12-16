# **Individual Report: Use Case 1 — AI Lecture Captions**

**Report due:** December 16, 2026, at 6:30 p.m. Submit on the `main` branch of your group's repository (final\_project/use\_case\_1.md).

* **Student name:** Qiuming Wang  
* **Group:** Group 5 (`Csc36000fall2026g5-`)  
* **Repository checkout commit:** `d539f320f452f05c1cc94d29d96392e725614951`  
* **Final exam choice:** 100-question multiple-choice quiz

Presentations will be recorded for later evaluation.

# **1\. My Use Case and Its Required Outcomes**

In Use Case 1 (**AI lecture captions**), a lecture application submits short speech segments to a distributed captioning service at a base rate of three requests per simulated second (60 base requests arriving over \~19.67 simulated seconds). Students following the lecture need live captions within **350 simulated milliseconds**, and they also rely on an archive of saved caption completions and non-overlapping five-second event-time activity counts afterward.

Four logical components participate in this distributed AI service workflow:

1. **Request handler and protection chain:** Accepts incoming submissions and applies ordered middleware (`--mitigation`) enforcing time budgets, bounded admission queueing, bounded retries, and remote cancellation.  
2. **AI workers (`--runners`, `--runner-capacity`):** Simulate caption generation with a base duration of `0.12s` (±20%, i.e., `0.096s–0.144s`) and return a fixed example caption (`"Caption: distributed services exchange messages."`).  
3. **Distributed storage nodes (`n0`, `n1`, `n2`):** Execute the supplied Week 6 storage and coordination plugins for partitioning, routing, replication, acknowledgment, and session reads.  
4. **Messaging/streaming broker and downstream readers:** Deliver completion notices asynchronously to the required `archive` (preserving every unique completion envelope) and `metrics` (counting unique completions in non-overlapping 5-second event-time windows) readers without blocking live caption delivery.

**Simulation limits:** All measured times are simulated discrete-event seconds on one machine rather than production cluster benchmarks. The lab does not ingest real audio, execute a real AI model, stream incremental words, or evaluate caption accuracy. Storage RPCs have zero simulated network latency, and the local SQLite result/outbox/inbox store does not establish crash recovery across separate physical machines.

My case description and exact requirements are in `final_project/use_cases/use_case_1.md` in the supplied course repository. The project README sets the shared workload, fault, recovery, and resource rules (60 base requests at 3/s, faults starting at 5s/10s/15s, recovery at 25s, observation stopping at 50s, and resource limits of at most 4 AI workers, 2 active computations per AI worker, 8 application workers, 60 waiting requests, 200 pending outbox records, 6 partitions, 6 consumers, and 5 max attempts).

## **Required Acceptance Checklist**

| Required outcome | Schedule or probe | Verdict | Evidence and explanation |
| :---- | :---- | :---- | :---- |
| **Normal service:** All 60 submissions receive fresh captions within 350 ms; zero late captions. | Protected baseline (`00-baseline`) | **met** | `submission_evidence/use_case_1/matrix-protected/00-baseline/summary.json` — 60/60 completed fresh, `p95 = 0.141971s`, `max = 0.1437s` (all \<= 0.350s), 0 late captions, 0 pending. |
| **During failure (timing):** Every submission finishes within 350 ms (fresh caption or explicit timeout/rejection); no late caption returned as success; 0 pending at 50s. | All 15 fault schedules in protected matrix | **met** | `submission_evidence/use_case_1/matrix-protected/matrix.json` — Across all 15 fault schedules, `max_elapsed <= 0.350s` (`0.1437s` without slow worker; `0.350s` with slow worker), 0 late completed captions, and 0 pending requests at 50s. |
| **During failure (availability):** At least 95% of submissions arriving while `ai-worker-slow` is NOT active receive fresh captions within 350 ms (including `surge`). | Protected `02-surge` and all 15 fault schedules | **met** | `submission_evidence/use_case_1/matrix-protected/02-surge/summary.json` and `matrix-protected/matrix.json` — 100% of non-slow arrivals received fresh captions within 350 ms in every schedule (e.g., `240/240` in `02-surge`, `90/90` in `06` and `12`, `165/165` in `13`, `105/105` in `15`, `15/15` in `01`/`04`/`05`/`10`/`11`, `30/30` in `08`/`14`). |
| **Required data (`archive`):** Archive enabled; by 50s, every unique generated completion event has exactly 1 archive record; abandoned requests produce no completion event. | All 16 schedules in protected matrix | **met** | `submission_evidence/use_case_1/matrix-protected/matrix.json` — In all 16 runs, `archive` total and unique event IDs exactly match completed captions (`60`, `15`, `240`, `90`, `30`, `180`, `165`, `105`), with `outbox_pending = 0`. Timed-out requests produce 0 archive records. |
| **Required data (`metrics`):** Metrics enabled; counts unique generated completion events once in non-overlapping 5s event-time windows using occurrence time; late events revise their original window (not shifted or dropped); sum equals unique completions. | All 16 schedules in protected matrix (`03`, `07`, `09`, `15`, etc.) | **met** | `submission_evidence/use_case_1/matrix-protected/03-late-events/summary.json` and `matrix-protected/matrix.json` — In all 16 runs, `metrics` sum equals unique completed captions with `late_window_updates_dropped = 0`. Under `late-events`, delayed completions revised their original 5s event-time windows (`window_revisions = 10` in `03`, `25` in `07`, `30` in `09`, `5` in `15`). |
| **Essential check 1 (Timeouts):** Exercise slow AI worker (`ai-worker-slow@5s`). | Protected `01-ai-worker-slow` vs Unprotected `01-ai-worker-slow` | **met** | `matrix-protected/01-ai-worker-slow/summary.json` vs `matrix-unprotected/01-ai-worker-slow/summary.json` — Unprotected returned late captions up to `1.1494s` (`p95 = 1.13399s`, **not met**); protected enforced the `0.35s` cap (`45` explicit timeouts, `15/15` non-slow fresh, `archive = 15`, `metrics = 15`). |
| **Essential check 2 (Time Windows; Out-of-Sequence Events):** Exercise delayed messages (`late-events@5s`). | Protected `03-late-events` vs `run-stream-late-drop` and `run-stream-time-append` | **met** | `matrix-protected/03-late-events/summary.json` achieved `60/60` fresh \<= `0.1437s`, `archive = 60`, `metrics = 60` with `10` window revisions and `0` drops. By contrast, `run-stream-late-drop/summary.json` dropped `10` late updates (`metrics = 50`, **not met**) and `run-stream-time-append/summary.json` misbucketed `15` delayed messages (`0` revisions, **not met**). |

# **2\. Storage and Coordination Decisions**

In Use Case 1, each completed caption writes to its own per-request key (`tenant:<tenant>:request:<request_id>`) across the three simulated storage nodes (`n0`, `n1`, `n2`). Neither `storage-loss` nor `network-split` belongs to Case 1's permitted failure menu, and the two-key transaction exercise is not invoked. Accordingly, storage choices primarily affect RPC overhead, write-confirmation strength, and read semantics rather than multi-writer conflict merging or cross-key atomicity.

To test storage tradeoffs directly, I ran four single-factor baseline comparisons keeping all other settings fixed (changing three storage/coordination options one at a time):

* **Base (`run-storage-base`):** `--partitioning HASH_MOD --request-routing FORWARD --write-completion ACK_ONE --processing-guarantees AT_MOST_ONCE --session-models NO_SESSION` \-\> `60/60` completed, `p95 = 0.141971s`, `week06_rpcs = 1102`, `write_failures = 0` (`submission_evidence/use_case_1/run-storage-base/summary.json`).  
* **Change 1 (`run-storage-ack-quorum`):** `--write-completion ACK_QUORUM` \-\> `60/60` completed, `week06_rpcs = 1102`, `write_failures = 0` (`submission_evidence/use_case_1/run-storage-ack-quorum/summary.json`).  
* **Change 2 (`run-storage-client-aware`):** `--request-routing CLIENT_AWARE` \-\> `60/60` completed, `week06_rpcs = 1028`, `write_failures = 0` (`submission_evidence/use_case_1/run-storage-client-aware/summary.json`).  
* **Change 3 (`run-storage-at-least-once`):** `--processing-guarantees AT_LEAST_ONCE` \-\> `60/60` completed, `week06_rpcs = 1102`, `write_failures = 0` (`submission_evidence/use_case_1/run-storage-at-least-once/summary.json`).

Note on reproducibility: The two 16-schedule matrices in Section 5 ran with the Case 1 default `--request-routing FORWARD` (`1102` RPCs on the 60-request baseline). Because the single-factor test (run-storage-client-aware) verified that \--request-routing CLIENT\_AWARE lowers inter-node storage RPCs to `1028` (−74 RPCs, −6.7%) with identical `60/60` completion timing and `0` write failures, my final recommended command in Section 8 adopts `CLIENT_AWARE`.

| Topic | My choice | Alternative or relevance | Tradeoff and evidence |
| :---- | :---- | :---- | :---- |
| Partitioning (`--partitioning`) | `HASH_MOD` | `SLOTS`, `CONSISTENT_HASH`, `RANGE`, `DIRECTORY` | Distributes independent per-request caption keys uniformly across `n0`, `n1`, and `n2` without maintaining a directory or manual tenant pins. Cost: in a real cluster, resizing the node set remaps most keys compared to `SLOTS` or `CONSISTENT_HASH`. Evidence: `submission_evidence/use_case_1/run-storage-base/summary.json`. |
| Request routing (`--request-routing`) | `CLIENT_AWARE` (recommended; matrices tested with default `FORWARD`) | Tested `FORWARD` vs `CLIENT_AWARE` | `CLIENT_AWARE` contacts the key owner directly instead of routing every write through `n0` for forwarding, reducing simulated inter-node storage RPCs from `1102` to `1028` (−74 RPCs, −6.7%) with `0` write failures (`run-storage-base/summary.json` vs `run-storage-client-aware/summary.json`). Cost: clients must maintain fresh partition ownership maps and fail immediately if an owner becomes unreachable rather than relying on server-side forwarding. |
| Leader replication (`--leader-replication`) | `OWNER` (default) | `SINGLE_LEADER`, `MULTI_LEADER`, `LEADERLESS` | Delegates writes to each key's partition owner rather than funneling all keys through one leader (hotspot) or introducing multi-leader divergence. Well suited because each caption key has a single logical writer. |
| Replication (`--replication`) | `STATE` (default) | `LOG`, `LOG_WITH_SNAPSHOT` | Copies full current values to replicas. Lightweight for small, write-once caption entries without multi-version mutation histories. Cost: scales less efficiently than log shipping for large, frequently updated records in real systems. |
| Write completion (`--write-completion`) | `ACK_ONE` | Tested `ACK_ONE` vs `ACK_QUORUM` (`ACK_ALL`) | Both `ACK_ONE` (`run-storage-base/summary.json`) and `ACK_QUORUM` (`run-storage-ack-quorum/summary.json`) recorded `1102` RPCs and `0` write failures because the teaching `ACK_ONE` implementation still attempts peer copying and simulated RPC latency is zero. In a real low-latency caption service, `ACK_ONE` avoids waiting on cross-node quorum round-trips on the 350 ms critical path, trading weaker multi-copy durability if a single node crashes before replication finishes. |
| Conflict resolution (`--conflicts`) | `APP_RECONCILE` (default) | `LWW`, `STATE_CRDT`, `OP_CRDT` | Not central to Case 1: each caption writes to a distinct `request_id` key, so concurrent competing writes to the same key do not occur. Changing this mode does not change observed caption outcomes here. |
| Processing guarantees and resume (`--processing-guarantees`, `--resume`) | `AT_MOST_ONCE`, `--resume LOG` | Tested `AT_MOST_ONCE` vs `AT_LEAST_ONCE` (`EXACTLY_ONCE`, `--resume SNAPSHOT`) | Governs only the supplied one-step storage workflow (`RunStart`/`RunResume`), separate from request retries and stream inbox deduplication. Comparing `run-storage-base/summary.json` (`AT_MOST_ONCE`, `1102` RPCs) with `run-storage-at-least-once/summary.json` (`AT_LEAST_ONCE`, `1102` RPCs) shows identical healthy-run cost because no storage step became uncertain. Keeping `AT_MOST_ONCE` avoids blocking live captions on storage-step re-execution while `STREAM` \+ `outbox`/`inbox` ensures archive/metrics completeness. |
| Session models (`--session-models`) | `NO_SESSION` | `READ_OWN_WRITES`, `MONOTONIC_READS`, `MONOTONIC_WRITES` | Viewers receive captions directly in the live reply and inspect the separate archive later; enforcing strict session consistency on the projection store adds unnecessary coordination for a live feed. Cost: immediate secondary reads from lagging replicas could see stale state in production. |
| Leader election (`--leader-election`) | `RAFT_STYLE` (default) | `BULLY`, `RING` | Runs at cluster setup and upon storage connectivity changes, not per request. Not heavily exercised because storage outages are outside Case 1's permitted fault menu; `RAFT_STYLE` provides majority-based leadership if storage connectivity changes. |
| Atomic commit (`--atomic-commit`) | `SINGLE_KEY_ONLY` (default) | `TWO_PC`, `SAGA` | **Not exercised in Use Case 1\.** Only Cases 5 and 6 invoke the two-key transaction path. Changing `--atomic-commit` here has no effect and does not atomically tie the storage projection to the `archive` or `metrics` consumers. |

# **3\. Messaging and Streaming**

## **Purpose, Transport Choice, and Activity Comparison**

In Use Case 1, messages carry **caption completion events** (`<request_id>:completed`, containing `request_id`, occurrence timestamp, `sequence`, and caption payload). Two independent downstream consumers must process every generated completion event:

* **`archive`:** Saves one envelope per unique completed caption for post-lecture review.  
* **`metrics`:** Aggregates unique completions into non-overlapping 5-second **event-time** windows.

I selected **`--messaging-streaming STREAM --messaging-use events --event-use archive --event-use metrics --outbox on --inbox on`**:

* **Why not `DIRECT`?** Under `DIRECT`, the caller waits inline for `archive` and `metrics` before receiving the live caption. Under `consumer-slow@5s` (2.0s per message), `45/60` callers timed out at `0.35s` (triggering `45` retries), leaving only `15/60` (`25%`) fresh captions (**not met**)—and because local direct activity processing still ran after worker completion, `archive` and `metrics` ended up recording `60` items despite only `15` completed caller responses.  
* **Why not `QUEUE` for events?** A queue removes messages after one consumer finishes and in this lab allows at most one `--event-use` activity; it cannot independently feed both `archive` and `metrics` or support replay.  
* **Why `STREAM`?** A retained, partitioned stream temporally decouples live caption responses from slow or lagging readers, gives `archive` and `metrics` independent consumer offsets, and preserves history for replay and out-of-order window revision. Cost: extra broker storage/operations, eventual consistency of background views, and explicit need for `--outbox on` (to survive broker outages) and `--inbox on` (to suppress duplicate deliveries).

| Configuration | Purpose and activities | Result and evidence | Benefit / cost |
| :---- | :---- | :---- | :---- |
| `DIRECT`, `--messaging-use events`, `archive` \+ `metrics`, `--fault consumer-slow@5s` | Synchronous inline archive & metrics on the caller path | `submission_evidence/use_case_1/run-msg-direct-consumer-slow/summary.json` — `15/60` completed, `45` timed out (`p95 = 0.35s`), `45` retries, `archive = 60`, `metrics = 60` (**not met**). | **Benefit:** No broker component. **Cost:** Slow downstream readers directly stall live captions past 350 ms and cause caller timeouts to diverge from recorded events. |
| `STREAM`, `--messaging-use events`, `archive` \+ `metrics`, `--outbox on --inbox on`, `--fault consumer-slow@5s` | Retained asynchronous stream feeding independent `archive` and `metrics` readers | `submission_evidence/use_case_1/run-msg-stream-events-consumer-slow/summary.json` — `60/60` completed (`p95 = 0.141971s`, `max = 0.1437s`), `0` retries, `archive = 60 (uniq=60)`, `metrics = 60` (`9` window revisions, `0` dropped), `outbox_pending = 0` (**met**). | **Benefit:** Complete temporal decoupling keeps 100% of live captions \<= 350 ms while both readers catch up by 50s. **Cost:** Broker complexity, temporary reader lag, and outbox/inbox management. |

## **Getting Requests to the AI Worker**

I compared **direct request delivery (`STREAM --messaging-use events`)** against **streamed request delivery (`STREAM --messaging-use both`)** under identical workloads, protections, activities (archive, metrics), and fault schedules (late-events@5s and `broker-outage@5s`):

| Request delivery path | Fault schedule | Evidence path | Observed effect |
| :---- | :---- | :---- | :---- |
| Direct to AI worker (--messaging-use events) | `late-events@5s` | `submission_evidence/use_case_1/matrix-protected/03-late-events/summary.json` | `60/60` completed (`p95 = 0.141971s`, `max = 0.1437s`), `archive = 60`, `metrics = 60` (`10` window revisions, `0` drops) (**met**). Delayed publications affect only background completion notices. |
| Streamed to AI worker (--messaging-use both) | `late-events@5s` | `submission_evidence/use_case_1/run-req-stream-both-late-events/summary.json` | `36/60` (`60%`) completed, `24` timed out (`p95 = 0.35s`), `delayed_publications = 23`, `worker_starts = 43`, `remote_cancels = 7`, `archive = 36`, `metrics = 36` (`6` revisions) (**not met**). Delayed request messages (8s), 0.1s broker polling, and single-message-per-consumer partition serialization exhaust the 350 ms budget; 7 requests even started computation late and had to be cancelled. |
| Direct to AI worker (--messaging-use events) | `broker-outage@5s` | `submission_evidence/use_case_1/run-req-stream-events-broker-outage/summary.json` | `60/60` completed (`p95 = 0.141971s`, `max = 0.1437s`), `outbox_pending = 0`, `archive = 60`, `metrics = 60` (`9` revisions) (**met**). Outbox safely buffers completion notices until broker recovery at 25s. |
| Streamed to AI worker (--messaging-use both) | `broker-outage@5s` | `submission_evidence/use_case_1/run-req-stream-both-broker-outage/summary.json` | `12/60` (`20%`) completed, `48` timed out (`p95 = 0.35s`), `worker_starts = 15`, `remote_cancels = 3`, `archive = 12`, `metrics = 12` (**not met**). Although `--outbox on` preserves handoff intent, waiting for broker recovery at 25s far exceeds the 350 ms live deadline, so expired queued jobs are discarded upon later delivery. |

**Recommendation:** Deliver requests **directly to AI workers (`--messaging-use events`)** and use `STREAM` exclusively for completion events. Putting a broker in front of a 350 ms interactive caption path introduces polling delay, per-consumer partition head-of-line blocking, fatal sensitivity to broker outages, and duplicate-work risk if request messages are delivered twice.

## **Unusual Surge in Requests**

Because `surge` is one of my three matrix faults, I compared the protected baseline (`00-baseline`, 60 offered requests) against the protected single-surge run (`02-surge`, 240 offered requests — 4 extra submissions per scheduled arrival between 5s and 25s, producing 5 simultaneous arrivals every 0.333s) and a lower-capacity surge probe (`run-capacity-2runners-surge` with `--runners 2 --runner-capacity 2 --workers 4`):

* **Protected baseline (4 runners x 2 capacity \= 8 worker slots):** `submission_evidence/use_case_1/matrix-protected/00-baseline/summary.json` — `60` offered, `60` completed (`100%`), `60` worker starts, `0` timeouts/rejections, `p95 = 0.141971s`, `max = 0.1437s`.  
* **Protected surge (4 runners x 2 capacity \= 8 worker slots):** `submission_evidence/use_case_1/matrix-protected/02-surge/summary.json` — `240` offered, `240` completed (`100%`), `240` worker starts, `0` retries/rejections/timeouts, `p95 = 0.141971s`, `max = 0.1437s`, `archive = 240`, `metrics = 240` (**met**).  
* **Default-capacity surge (2 runners x 2 capacity \= 4 worker slots, `--workers 4 --queue-limit 20`):** `submission_evidence/use_case_1/run-capacity-2runners-surge/summary.json` — `240` offered, `240` completed (`100%`), `240` worker starts, `0` retries/rejections/timeouts, `p95 = 0.26575s`, `max = 0.2873s`, `archive = 240`, `metrics = 240` (**met**).

**Analysis:** Even with 2 runners (4 worker slots), the bounded application `queue` absorbs the 5th simultaneous request in each surge burst with \~120 ms wait time, keeping max\_elapsed \= 0.2873s under the 350 ms limit (62.7 ms headroom). Provisioning 4 runners (8 slots, within the assessed budget) eliminates burst queueing completely, cutting surge p95 nearly in half (`0.141971s` vs `0.26575s`) and preserving \>200 ms of latency margin. The cost is 2x provisioned AI worker capacity that sits mostly idle during normal 3 req/s lecture traffic; because unlimited provisioning is neither permitted nor economical, bounded queue \+ deadline remains essential to cap latency when demand exceeds provisioned slots.

# **4\. My Three Problems and Predictions**

All three problems come from Use Case 1's permitted matrix menu and directly include both required essential single-problem checks (`ai-worker-slow` and `late-events`) plus `surge`.

| Problem | What happens and why it matters | CLI name | My prediction |
| :---- | :---- | :---- | :---- |
| **A** | **Timeouts / Why waiting forever is dangerous:** AI worker computations take 8x longer (`0.77s–1.15s` instead of `0.096s–0.144s`), occupying worker slots and exceeding the 350 ms live caption budget. *(Essential check 1\)* | `ai-worker-slow` | Without protections, slow calls finish late (\~1s), violating the 350 ms hard limit. With `deadline (350ms)` \+ `attempt-timeout (220ms)` \+ `--cancel-remote on`, slow-phase requests time out cleanly at \<= 350 ms without harming non-slow requests. |
| **B** | **Five ways to handle too much work / Thundering Herds:** Between 5s and 25s, each scheduled arrival adds 4 extra submissions (5 simultaneous arrivals every `0.333s`, expanding offered load from 60 to up to 240). | `surge` | Alone, 4 runners x 2 capacity handles 5-way bursts within 350 ms. Overlapping with `ai-worker-slow`, unprotected workers will saturate and reject excess calls with `overloaded`, while protected timeouts \+ remote cancellation will shed slow work promptly within 350 ms. |
| **C** | **Time Windows; Out-of-Sequence Events:** While active, the first publication attempt for every third distinct broker message is delayed by 8 simulated seconds while keeping its original occurrence timestamp. *(Essential check 2\)* | `late-events` | Because completion notices travel asynchronously over `STREAM`, live captions stay \<= 350 ms. With `--time-basis event`, 5s tumbling windows, `--allowed-lateness 15s`, and `--late-policy revise`, late events will revise their original windows and reconcile to 100% of unique completions by 50s. |

# **5\. Experiments and Evidence**

## **Matrix Commands**

**Matrix 1 — Unprotected (no `--mitigation`, `--cancel-remote off`):**

```
python final_project/distributed_ai_lab.py matrix --use-case 1 --duration 50s --recover-at 25s --runners 4 --runner-capacity 2 --workers 8 --queue-limit 20 --partitions 3 --consumers 3 --messaging-streaming STREAM --messaging-use events --event-use archive --event-use metrics --outbox on --inbox on --time-basis event --window-size 5s --window-advance 5s --allowed-lateness 15s --late-policy revise --retention 120s --problems ai-worker-slow surge late-events --fault-spacing 5s --output final_project/submission_evidence/use_case_1/matrix-unprotected
```

Complete evidence folder: `submission_evidence/use_case_1/matrix-unprotected/matrix.json`

**Matrix 2 — Protected (`deadline -> queue -> retry -> attempt-timeout` \+ `--cancel-remote on`):**

```
python final_project/distributed_ai_lab.py matrix --use-case 1 --duration 50s --recover-at 25s --runners 4 --runner-capacity 2 --workers 8 --queue-limit 20 --partitions 3 --consumers 3 --messaging-streaming STREAM --messaging-use events --event-use archive --event-use metrics --outbox on --inbox on --time-basis event --window-size 5s --window-advance 5s --allowed-lateness 15s --late-policy revise --retention 120s --mitigation deadline --mitigation queue --mitigation retry --mitigation attempt-timeout --deadline 350ms --attempt-timeout 220ms --max-attempts 2 --backoff fixed --jitter off --cancel-remote on --problems ai-worker-slow surge late-events --fault-spacing 5s --output final_project/submission_evidence/use_case_1/matrix-protected
```

Complete evidence folder: `submission_evidence/use_case_1/matrix-protected/matrix.json`

## **32-Run Matrix Comparison (A \= `ai-worker-slow`, B \= `surge`, C \= `late-events`)**

*(All 32 runs had `pending = 0` at 50s, `late_window_updates_dropped = 0`, `outbox_pending = 0`, and unique `archive` records equal to `completed`. Each run's detailed evidence is in `submission_evidence/use_case_1/matrix-unprotected/<dir>/summary.json` and `submission_evidence/use_case_1/matrix-protected/<dir>/summary.json`.)*

| Schedule | Prediction | Without protections: outcome and evidence | With protections: outcome and evidence |
| :---- | :---- | :---- | :---- |
| No problem (`00-baseline`) | 60/60 fresh \<= 350ms; arch=60, met=60. | `60/60` comp, `p95=0.142s`, `max=0.1437s`, arch=60, met=60 (**met**) | `60/60 comp, p95=0.142s, max=0.1437s, arch=60, met=60 (met)` |
| A (`01-ai-worker-slow`) | Unprotected returns late \~1s captions; protected bounds all \<= 350ms. | `60/60` comp, `p95=1.134s`, `max=1.1494s`, arch=60, met=60 (**not met**: 45 late captions \> 350ms) | `15/60 comp, 45 timed-out, p95=0.35s, max=0.35s, non-slow 15/15, arch=15, met=15 (met)` |
| B (`02-surge`) | 240 offered; 8 slots handle 5-way bursts \<= 350ms. | `240/240` comp, `p95=0.142s`, `max=0.1437s`, arch=240, met=240 (**met**) | `240/240 comp, p95=0.142s, max=0.1437s, arch=240, met=240 (met)` |
| C (`03-late-events`) | Live captions \<= 350ms; late events revise 5s windows. | `60/60` comp, `p95=0.142s`, `max=0.1437s`, arch=60, met=60 (`rev=10`) (**met**) | `60/60 comp, p95=0.142s, max=0.1437s, arch=60, met=60 (rev=10) (met)` |
| A-\>B (`04-ai-worker-slow-then-surge`) | Slow at 5s, surge at 10s; unprotected suffers late captions \+ overload rejections. | `102/180` comp, `78` overloaded, `p95=1.113s`, `max=1.1494s`, arch=102, met=102 (**not met**) | `15/180 comp, 165 timed-out, p95=0.35s, max=0.35s, non-slow 15/15, arch=15, met=15 (met)` |
| A-\>C (`05-ai-worker-slow-then-late-events`) | Slow at 5s, late at 10s; unprotected completes late \+ revises; protected sheds slow work. | `60/60` comp, `p95=1.134s`, `max=1.1494s`, arch=60, met=60 (`rev=10`) (**not met**) | `15/60 comp, 45 timed-out, p95=0.35s, max=0.35s, non-slow 15/15, arch=15, met=15 (rev=0) (met)` |
| B-\>A (`06-surge-then-ai-worker-slow`) | Surge at 5s (non-slow `90/90` must pass \<= 350ms), slow at 10s. | `162/240` comp, `78` overloaded, `p95=1.083s`, `max=1.1494s`, arch=162, met=162 (**not met**) | `90/240 comp, 150 timed-out, p95=0.35s, max=0.35s, non-slow 90/90, arch=90, met=90 (met)` |
| B-\>C (`07-surge-then-late-events`) | Surge at 5s, late at 10s; 240 fresh \<= 350ms \+ window revisions. | `240/240` comp, `p95=0.142s`, `max=0.1437s`, arch=240, met=240 (`rev=25`) (**met**) | `240/240 comp, p95=0.142s, max=0.1437s, arch=240, met=240 (rev=25) (met)` |
| C-\>A (`08-late-events-then-ai-worker-slow`) | Late at 5s, slow at 10s; 0–10s cohort (`30/30`) fresh \<= 350ms. | `60/60` comp, `p95=1.113s`, `max=1.1494s`, arch=60, met=60 (`rev=14`) (**not met**) | `30/60 comp, 30 timed-out, p95=0.35s, max=0.35s, non-slow 30/30, arch=30, met=30 (rev=0) (met)` |
| C-\>B (`09-late-events-then-surge`) | Late at 5s, surge at 10s; 180 fresh \<= 350ms \+ window revisions. | `180/180` comp, `p95=0.142s`, `max=0.1437s`, arch=180, met=180 (`rev=30`) (**met**) | `180/180 comp, p95=0.142s, max=0.1437s, arch=180, met=180 (rev=30) (met)` |
| A-\>B-\>C (`10-ai-worker-slow-then-surge-then-late-events`) | Slow 5s, surge 10s, late 15s; only 0–5s non-slow (`15/15`) fresh. | `102/180` comp, `78` overloaded, `p95=1.113s`, `max=1.1494s`, arch=102, met=102 (`rev=11`) (**not met**) | `15/180 comp, 165 timed-out, p95=0.35s, max=0.35s, non-slow 15/15, arch=15, met=15 (rev=0) (met)` |
| A-\>C-\>B (`11-ai-worker-slow-then-late-events-then-surge`) | Slow 5s, late 10s, surge 15s; fewer surge arrivals (120 total); protected \<= 350ms. | `84/120` comp, `36` overloaded, `p95=1.084s`, `max=1.1494s`, arch=84, met=84 (`rev=16`) (**not met**) | `15/120 comp, 105 timed-out, p95=0.35s, max=0.35s, non-slow 15/15, arch=15, met=15 (rev=0) (met)` |
| B-\>A-\>C (`12-surge-then-ai-worker-slow-then-late-events`) | Surge 5s, slow 10s, late 15s; 0–10s surge (`90/90`) fresh; 10–20s shed \<= 350ms. | `162/240` comp, `78` overloaded, `p95=1.083s`, `max=1.1494s`, arch=162, met=162 (`rev=10`) (**not met**) | `90/240 comp, 150 timed-out, p95=0.35s, max=0.35s, non-slow 90/90, arch=90, met=90 (met)` |
| B-\>C-\>A (`13-surge-then-late-events-then-ai-worker-slow`) | Surge 5s, late 10s, slow 15s; largest non-slow surge cohort (`165/165`) fresh. | `205/240` comp, `35` overloaded, `p95=0.908s`, `max=1.0775s`, arch=205, met=205 (`rev=35`) (**not met**) | `165/240 comp, 75 timed-out, p95=0.35s, max=0.35s, non-slow 165/165, arch=165, met=165 (met)` |
| C-\>A-\>B (`14-late-events-then-ai-worker-slow-then-surge`) | Late 5s, slow 10s, surge 15s; 0–10s cohort (`30/30`) fresh; 10–20s shed \<= 350ms. | `84/120` comp, `36` overloaded, `p95=1.078s`, `max=1.1494s`, arch=84, met=84 (`rev=20`) (**not met**) | `30/120 comp, 90 timed-out, p95=0.35s, max=0.35s, non-slow 30/30, arch=30, met=30 (rev=0) (met)` |
| C-\>B-\>A (`15-late-events-then-surge-then-ai-worker-slow`) | Late 5s, surge 10s, slow 15s; 0–15s cohort (`105/105`) fresh \+ window revisions. | `145/180` comp, `35` overloaded, `p95=0.971s`, `max=1.0775s`, arch=145, met=145 (`rev=40`) (**not met**) | `105/180 comp, 75 timed-out, p95=0.35s, max=0.35s, non-slow 105/105, arch=105, met=105 (rev=5) (met)` |

## **Key Causal Findings Across the 32 Runs**

1. **Unprotected failure mode (`11/16` NOT MET, `5/16` MET):** Every schedule containing `ai-worker-slow` (all 11 schedules with fault A) failed without timeouts because worker calls ran for `0.77s–1.15s` and returned late captions (`max = 1.0775s–1.1494s`), directly breaking the 350 ms live limit. When `surge` overlapped `ai-worker-slow` (`04`, `06`, `10`–`15`), slow computations occupied all 8 worker slots for \~1s each, causing `35–78` `overloaded` runner rejections in addition to late captions.  
2. **Protected success (`16/16` MET):** Enforcing `deadline (350ms)` \+ `attempt-timeout (220ms)` \+ `--cancel-remote on` converted every unmeetable slow-period request into an explicit timeout at `0.35s` while freeing worker slots at `0.22s`. As a result, `0` late captions were returned, `0` overload rejections occurred, `100%` of non-slow arrivals succeeded within `0.1437s`, and every `archive`/`metrics` view reconciled exactly to the completed caption count.  
3. **Why fault order matters:** Starting `surge` before `ai-worker-slow` (`B->C->A`: `165` fresh captions; `C->B->A`: `105` fresh captions) yields dramatically more useful live captions than starting `ai-worker-slow` first (`A->B->C`: `15` fresh captions). Fault order also governs stream revisions: in `15` (`C->B->A`), `late-events` delays 5–10s completions while the 10–15s surge advances the watermark, triggering `5` window revisions (`rev=5`), whereas in `08` (`C->A`), all post-10s requests time out so no newer completions advance the watermark past the delayed 5–10s events (`rev=0`).

# **6\. Protection Order**

## **Primary Protection Chain**

`caller -> deadline (350ms) -> queue (8 active, 20 waiting) -> retry (max 2, 200ms fixed backoff) -> attempt-timeout (220ms) -> AI worker`

* **`deadline` (outermost):** Bounds end-to-end caller latency at `350ms` across queueing, backoff, and execution.  
* **`queue`:** Bounds active admission (`--workers 8`) and waiting (`--queue-limit 20`) inside the caller deadline.  
* **`retry`:** Wraps `attempt-timeout` inside `queue`, holding the queue permit during backoff and rotating runners (`(runner + 1) % 4`) on retryable errors. When a slow call hits `attempt-timeout` at `0.22s`, `--cancel-remote on` releases the AI worker slot immediately; `retry` then schedules a `0.20s` backoff (`0.22s + 0.20s = 0.42s > 0.35s`), so the outer `deadline` expires at `0.35s` before a futile second slow attempt starts. However, if a runner immediately rejects a healthy call (`0ms + 200ms + 120ms = 320ms <= 350ms`), a second attempt can still succeed.  
* **`attempt-timeout` (innermost):** Caps each worker call at `220ms` and triggers remote cancellation.

## **Changed-Order Comparison**

I swapped `retry` and `attempt-timeout` so that `attempt-timeout (220ms)` surrounds `retry`:

`caller -> deadline (350ms) -> queue (8 active, 20 waiting) -> attempt-timeout (220ms) -> retry (max 2, 200ms fixed backoff) -> AI worker`Tested on one ordered pair and two distinct ordered triples with all other settings identical:

| Schedule | Primary order (... \-\> retry \-\> attempt-timeout) | Changed order (... \-\> attempt-timeout \-\> retry) | Measured difference |
| :---- | :---- | :---- | :---- |
| Pair: `ai-worker-slow -> surge` | `matrix-protected/04-ai-worker-slow-then-surge/summary.json` — `15/180` comp, `165` timed-out, `p95 = 0.35s`, `max = 0.35s` (**met**) | `run-order-pair-slow-surge/summary.json` — `15/180` comp, `165` timed-out, `p95 = 0.22s`, `max = 0.22s`, `worker_starts = 180`, `remote_cancels = 165`, `retries = 0` (**met**) | Timeout latency dropped by `130ms` (`0.35s -> 0.22s`) and queue permits were released `130ms` earlier with `0` backoff waits. |
| Triple 1: `ai-worker-slow -> surge -> late-events` | `matrix-protected/10-ai-worker-slow-then-surge-then-late-events/summary.json` — `15/180` comp, `165` timed-out, `p95 = 0.35s`, `max = 0.35s` (**met**) | `run-order-triple-slow-surge-late/summary.json` — `15/180` comp, `165` timed-out, `p95 = 0.22s`, `max = 0.22s`, `worker_starts = 180`, `remote_cancels = 165`, `retries = 0` (**met**) | Identical completion counts (`15`), `archive = 15`, `metrics = 15`, but slow calls fail fast at `0.22s` instead of sitting in dead retry backoff until `0.35s`. |
| Triple 2: `surge -> ai-worker-slow -> late-events` | `matrix-protected/12-surge-then-ai-worker-slow-then-late-events/summary.json` — `90/240` comp, `150` timed-out, `p95 = 0.35s`, `max = 0.35s` (**met**) | `run-order-triple-surge-slow-late/summary.json` — `90/240` comp, `150` timed-out, `p95 = 0.22s`, `max = 0.22s`, `worker_starts = 240`, `remote_cancels = 150`, `retries = 0` (**met**) | Non-slow surge cohort (`90/90`) unchanged; all `150` slow-period failures terminate at `0.22s` (`150` remote cancellations) instead of `0.35s`. |

**Why order matters:** Placing `attempt-timeout (220ms)` **outside** `retry` makes `220ms` cap the entire retry loop. During `ai-worker-slow`, this is strictly faster and holds queue slots for `130ms` less (`0.22s` vs 0.35s) because no request sits in a 200ms backoff waiting for the outer `350ms` deadline. The tradeoff is that `attempt-timeout` outside `retry` effectively disables retries even for instant transient rejections, since a 200ms backoff leaves only 20ms inside the 220ms budget—too short for a 96–144ms caption computation. Keeping `retry` outside `attempt-timeout` (both inside `deadline`) preserves instant-rejection retryability while capping total latency at `350ms`.

# **7\. Recovery and Streaming Investigation**

Because my architecture relies on a retained `STREAM`, I ran three targeted streaming and recovery investigations:

## **Investigation 1: Time Basis and Late-Data Policy (late-events@5s)**

Compared three metrics configurations under identical `late-events@5s` (8-second publication delay on every third message):

1. **Recommended (`--time-basis event --allowed-lateness 15s --late-policy revise`):** `submission_evidence/use_case_1/matrix-protected/03-late-events/summary.json` — `60/60` completed, `archive = 60`, `metrics = 60`, `window_revisions = 10`, `late_window_updates_dropped = 0` (**met**).  
2. **Tight drop (`--time-basis event --allowed-lateness 2s --late-policy drop`):** `submission_evidence/use_case_1/run-stream-late-drop/summary.json` — `60/60` completed, `delayed_publications = 15`, `archive = 60`, **`metrics = 50`, `late_window_updates_dropped = 10`, `window_revisions = 0`** (**not met**). Ten delayed messages arrived past the 2-second lateness window and were silently dropped from the counts, violating the reconciliation requirement (`50 != 60`).  
3. **Append time (`--time-basis append --allowed-lateness 15s --late-policy revise`):** `submission_evidence/use_case_1/run-stream-time-append/summary.json` — `60/60` completed, `delayed_publications = 15`, `archive = 60`, `metrics = 60`, **`window_revisions = 0`**, `late_window_updates_dropped = 0` (**not met semantically**). Although the sum equals `60`, having `0` revisions despite `15` eight-second delayed publications demonstrates that delayed captions were placed into later broker append-time windows rather than their original 5-second occurrence-time windows, violating Case 1's event-time window rule.

*Connection to readings:* Directly illustrates **Time Windows & Out-of-Sequence Events** (Messaging & Streaming Outline, Chapter 11). Note that the lab implements a single-reader highest-seen-timestamp watermark rather than a distributed multi-partition production watermark protocol.

## **Investigation 2: Retention and Replay (`--replay on`)**

Compared `--retention 120s` vs `--retention 10s` over the 50-second run with `--replay on`:

* **120s retention** (`submission_evidence/use_case_1/run-stream-replay-120s/summary.json`): `replay = {"source_complete": true, "records": 8, "new_requests": 0}`. All retained events remained readable to rebuild the 8 conversation-memory entries without invoking AI workers again (`worker_starts = 60`).  
* **10s retention** (`submission_evidence/use_case_1/run-stream-replay-10s/summary.json`): `replay = {"source_complete": false, "records": 0, "new_requests": 0}`. Because base completions ended around `20s`, all segments expired before `50s` under a 10-second retention window, breaking replay completely.

## **Investigation 3: Partitions, Parallelism, and Ordering (`consumer-slow@5s`)**

Compared `--partitions 3 --consumers 3` (`submission_evidence/use_case_1/run-msg-stream-events-consumer-slow/summary.json`) against `--partitions 1 --consumers 3` (`submission_evidence/use_case_1/run-stream-1part-3cons-slow/summary.json`) under `consumer-slow@5s`:

* Both runs completed `60/60` live captions in \<= `0.1437s` and caught up to `archive = 60`, `metrics = 60` by `50s` (post-recovery catch-up at `0.02s/msg` drains the \~50-message backlog in \~1s).  
* **Crucial ordering tradeoff observed:** With `1` partition (`2` of `3` consumers idle), `metrics` recorded **`0` window revisions** because a single partition enforces strict global FIFO delivery in occurrence order. With `3` partitions and `3` active consumers, parallel consumption across partitions progressed at slightly different rates during the slowdown, producing **`9` window revisions** (`0` dropped, exact total `60`). Increasing parallelism requires increasing partitions, which relaxes ordering from global to per-partition.

## **Connection to Resilience Study Guide and Production Gaps**

* **Timeouts & Progressive Collapse (Resilience Study Guide, Chapters 2 & 7):** Without `attempt-timeout` \+ `--cancel-remote on`, slow computations held worker slots for \~1s and triggered `35–78` overload rejections during bursts.  
* **Temporal Decoupling, Outbox & Inbox (Chapter 6):** Separating local result persistence (`--outbox on`), broker delivery, and idempotent reader application (`--inbox on`) allowed live captions to survive `broker-outage@5s` (`60/60` \<= `0.1437s`) while guaranteeing `archive = 60` and `metrics = 60` after recovery.  
* **Production gaps:** A production Kafka/stream deployment additionally requires broker metadata/controller consensus, replicated partition leaders with ISR log segments/indexes, true distributed watermarks across partitions, and externalized compacted changelog state stores rather than single-machine SQLite simulation.

# **8\. Recommendation and Limitations**

## **Final Recommended Command**

```
python final_project/distributed_ai_lab.py run --use-case 1 --duration 50s --recover-at 25s --runners 4 --runner-capacity 2 --workers 8 --queue-limit 20 --partitions 3 --consumers 3 --partitioning HASH_MOD --request-routing CLIENT_AWARE --leader-replication OWNER --replication STATE --write-completion ACK_ONE --conflicts APP_RECONCILE --processing-guarantees AT_MOST_ONCE --resume LOG --session-models NO_SESSION --leader-election RAFT_STYLE --atomic-commit SINGLE_KEY_ONLY --messaging-streaming STREAM --messaging-use events --event-use archive --event-use metrics --outbox on --inbox on --time-basis event --window-size 5s --window-advance 5s --allowed-lateness 15s --late-policy revise --retention 120s --mitigation deadline --mitigation queue --mitigation retry --mitigation attempt-timeout --deadline 350ms --attempt-timeout 220ms --max-attempts 2 --backoff fixed --jitter off --cancel-remote on
```

*(All durations and timestamps above are simulated seconds. Note: the 16-schedule protected matrix ran with default `FORWARD` routing, while `CLIENT_AWARE` routing was verified separately in `run-storage-client-aware` to reduce storage RPCs from `1102` to `1028` with identical latency and zero failures.)*

## **Summary of Compliance and Tradeoffs**

* **Compliance verdict:** Every fixed normal-service, failure-service, archive, 5-second event-time metrics, and essential-check requirement for Use Case 1 is **met** across all 16 protected matrix schedules and supporting probes.  
* **Core tradeoffs:** Provisioning 4 runners x 2 capacity keeps surge latency flat at `p95 = 0.141971s` (versus `0.26575s` with 2 runners) at the cost of 2x idle compute capacity during normal lecture traffic. `CLIENT_AWARE` \+ `ACK_ONE` \+ `AT_MOST_ONCE` \+ `NO_SESSION` minimizes storage-path RPC overhead (`1028` RPCs) at the cost of weaker replication durability during storage crashes. `STREAM` \+ `outbox`/`inbox` \+ `15s` `allowed-lateness` \+ `120s` `retention` guarantees accurate archive and 5s event-time metrics at the cost of broker operations and temporary downstream lag.

## **Unresolved Weaknesses and Real AI Service Predictions**

Distinguishing **measured** simulation results from **predictions** about a real AI service (per final\_project/REAL\_AI\_SERVICES.md):

* **Measured:** During `ai-worker-slow`, all slow-period arrivals time out cleanly within `350ms` (`45/60` in `01-ai-worker-slow`, `165/180` in `04`). While compliant with the spec, students receive no live captions for the duration of the slowdown.  
* **Prediction (load balancing & variable inference time):** The lab routes across AI workers in strict round-robin (`submission % runners`) with uniform compute time (`0.096–0.144s`). A real load balancer routes to the least-busy healthy GPU worker, while real speech-to-text/LLM latency varies with utterance length and streams tokens incrementally (where Time-To-First-Token matters more than all-or-nothing completion).  
* **Prediction (when I would choose differently):**  
  1. **Faster fallback model:** If a production captioning service had a lightweight backup speech model, I would add `--mitigation degrade` (or fallback routing) during `ai-worker-slow` to emit lower-accuracy live captions rather than timeouts.  
  2. **Stronger storage durability:** If the storage cluster needed to tolerate node crashes without losing saved captions, I would switch to `--write-completion ACK_QUORUM` and move distributed storage writes asynchronously behind the `STREAM` so quorum round-trips never jeopardize the 350 ms live caption budget.  
  3. **Fault isolation at scale:** Across a multi-campus lecture platform, a **cell-based architecture** isolating lecture halls into independent cells (a design argument not deployed by this lab) would bound the blast radius of traffic surges or slow worker pools.

# **9\. Individual Contribution and Sources**

## **Individual Contribution**

I independently selected Use Case 1, designed and executed all storage single-factor comparisons (4 runs), messaging/request-delivery comparisons (5 runs), capacity/surge probe (1 run), both 16-schedule fault matrices (32 runs), changed-order protection comparisons (3 runs), and streaming/recovery investigations (5 runs)—50 saved runs total—verified every Use Case 1 acceptance criterion against the generated JSON/JSONL evidence, and wrote this report.

## **Sources**

* Instructor-supplied project materials: `final_project/README.md`, `final_project/use_cases/use_case_1.md`, `final_project/LAB_REFERENCE.md`, `final_project/TERMINOLOGY.md`, `final_project/REAL_AI_SERVICES.md`.  
* Course readings: `StudyGuide-TopicsInResilience.pdf`, `ResilienceStudyGuideOverview.pdf`, `Week_07_Messaging_Streaming_and_Event_Driven_Systems_Outline.docx`.  
* Complete saved experiment evidence: `final_project/submission_evidence/use_case_1/`.

