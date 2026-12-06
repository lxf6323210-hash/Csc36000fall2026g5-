# Individual Report: Use Case 2

**Course:** CSC 36000  
**Student name:** XIN FAN LI  
**Group:** GROUP 5  
**Repository checkout commit:** `288d483034b9897e85aae54a9855254b2939a715`  
**Final exam choice:** Individual presentation  
**Report due:** December 16, 2026, at 6:30 p.m.

---

## Executive summary

I treated Use Case 2 as an email-writing assistant. A user may ask for a revision, then follow up with a smaller change to that same draft. The next answer should build on the latest version. It should not go back to the first draft. That makes storage and conversation history part of the user-facing experience: each reply has to be written, read back, added to the archive, and reflected in the current memory view.

The broker-outage test gave the clearest result for request delivery. **DIRECT passed the six-second SLO for 60/60 requests. QUEUE and STREAM each passed 15/60.** The QUEUE summary showed 45 dependency errors and 15 worker starts. STREAM had the same 15-good/45-bad split in its SLO audit, although the saved run summary did not provide an equivalent breakdown. Based on these runs, I would keep the interactive request on the direct path and use STREAM for completion events consumed by Memory and Archive.

The protected matrix needs a closer reading than its completion totals suggest. Every schedule reported 60 completed caller responses, but that did not mean every response met the full SLO. Only the baseline and the lost-reply single-fault schedule reached 60/60. Consumer-slow and storage-loss remained below the target, as did all pair and triple schedules. S1, S2, and S3 each returned 42/60 under storage loss. Follow-up checks now provide more detail: the normal baseline passed its formal two-second SLO at 60/60, and a new matrix using the M1 protection order covered all 16 schedules. Its six-second SLO counts matched the earlier protected matrix. The SQLite inspection found 60 unique Archive event IDs in each recovery run, but the local-state/no-changelog run retained only 46 Archive rows. The final Memory value matched the greatest event sequence for all eight conversations in each of the four runs.

The surge run was the strongest result in this set: it offered 150 submissions, and all 150 passed the six-second SLO audit. The summary recorded no overload refusals, timeouts, dependency errors, or pending requests. That is a good result for this deterministic classroom simulation. It should not be read as a production capacity benchmark. The follow-up work has closed the formal two-second audit and changed-order matrix gaps. It has also identified a specific Archive recovery failure in the local-state/no-changelog configuration; this remains a limitation rather than a pass.

## 1. My use case and its required outcomes

### Service workflow

The use case starts with an ordinary writing request. A student drafts an email to a professor and asks, “Can you make this more polite?” After seeing the revision, the student might ask to shorten the second paragraph. The service should work from the version it just returned. Keeping the earlier revisions matters too, since the user may want to review or recover an earlier version.

The simulated workflow has several parts:

1. A request handler accepts the draft and sends the work to an AI worker.
2. The AI worker returns a fixed example revision supplied by the lab. It does not run a language model, and the lab does not judge whether the text is actually more polite.
3. Storage nodes keep the latest revision for the conversation. Partitioning selects its owner; routing sends the request there; replication maintains copies; and the write-completion policy determines when the write is acknowledged.
4. The service reads the revision back. This gives the caller a value that can be compared with the stored revision.
5. A completion event updates two separate views. Memory tracks the latest revision sequence for each conversation, while Archive keeps the revision history.

These views are related, but they do different jobs. Memory tells the service which revision should be used on the next turn. Archive keeps the earlier versions. A completed response in the lab's local result store does not, by itself, prove that the distributed write was acknowledged, that the immediate read returned the same value, or that both readers updated successfully.

### Fixed requirements and acceptance checklist

The normal-service target is strict: all 60 submissions must receive fresh revisions within **two simulated seconds**. Each successful revision also needs an acknowledged distributed write and an immediate read that matches it. Under the required fault schedules, all 60 submissions must finish within **six simulated seconds**.

There are data requirements as well. A retry after a lost worker response must not create a second logical revision. A slow history reader should not hold up the interactive conversation while it works through a backlog. By the 60-second stopping point, Archive is expected to contain each generated revision exactly once. Memory should hold the greatest completed sequence for each conversation; a delayed older event must not replace a newer one.

![Acceptance checklist, first table (original table image)](XINFAN.LI11_assets/table_p03_01.png)

![Acceptance checklist, second table (original table image)](XINFAN.LI11_assets/table_p03_02.png)

![Acceptance checklist continuation (original table image)](XINFAN.LI11_assets/table_p04_01.png)

The acceptance-checklist images above reproduce the earlier report tables. A follow-up audit was run against the normal baseline on December 6, 2026, using the exact two-second budget and all four checks (`write-ack`, `read-match`, `archive`, and `memory`). It returned **60 good, 0 bad, and 0 unknown out of 60** (`status: met`). Alpha passed 50/50, Beta passed 10/10, and both 30-submission audit windows passed 30/30. The audit output is saved as [the two-second SLO audit](submission_evidence/use_case_2/run-20261203-212323-ed64ad/slo-2s-audit.txt); the underlying run is [the normal baseline evidence](submission_evidence/use_case_2/run-20261203-212323-ed64ad/summary.json).

The follow-up checks update some verdicts shown in the original checklist images above:

| Requirement | Updated result |
| --- | --- |
| Normal service: 60 fresh revisions within 2 seconds, including all four checks | Met: 60/60 |
| Changed-order testing on at least one ordered pair and two ordered triples | Completed: the new M1-order matrix includes all six pairs and six triples |
| Archive has every expected event identity exactly once in the four recovery runs | Met in A, C, and D; not met in B (46/60, with 14 missing) |
| Memory holds the greatest completed sequence for each conversation at the final checkpoint | Met for all eight conversations in A, B, C, and D |
| Historical Memory version progression | No regression observed in A and D; not auditable from a changelog in B and C because those changelogs are empty |

The normal baseline run folder is `run-20261203-212323-ed64ad`. The initial healthy run is `run-20261203-162211-03e0c8`. The original matrix folders are [the no-protection matrix](submission_evidence/use_case_2/matrix-20261203-163509-02e7d5/matrix.json) and [the protected-chain matrix](submission_evidence/use_case_2/matrix-20261203-184540-65022b/matrix.json).

## 2. Storage and coordination decisions

The inspected baseline configuration recorded these choices: `SLOTS` partitioning, `FORWARD` request routing, `STATE` replication, `ACK_QUORUM` write completion, `APP_RECONCILE` conflict handling, `AT_LEAST_ONCE` processing guarantees, `LOG` resume, `READ_OWN_WRITES` session behavior, `RAFT_STYLE` leader election, and `SINGLE_KEY_ONLY` atomic commit. One field needs to be treated carefully: `leader_replication` was blank in the saved configuration. I have left it unspecified instead of assuming a default that the evidence does not show.

![Storage decisions table: partitioning, routing, and leader replication](XINFAN.LI11_assets/table_p05_01.png)

![Continuation of the leader-replication row](XINFAN.LI11_assets/table_p06_01.png)

![Storage decisions table: replication and write completion](XINFAN.LI11_assets/table_p06_02.png)

![Storage decisions table: conflict resolution and processing guarantees](XINFAN.LI11_assets/table_p07_01.png)

![Storage decisions table: session models](XINFAN.LI11_assets/table_p07_02.png)

![Storage decisions table: leader election and atomic commit](XINFAN.LI11_assets/table_p08_01.png)

### Three one-at-a-time storage experiments

I changed one setting at a time and kept the storage-loss workload and the other settings the same. S1 changed replication from `STATE` to `LOG`; S2 changed write completion from `ACK_QUORUM` to `ACK_ONE`; S3 changed the session model from `READ_OWN_WRITES` to `MONOTONIC_READS`. Each run used `storage-loss@5s`, recovery at 25 seconds, 60 requests, and the six-second SLO check.

The original S1 table and the continuation for S2 and S3 follow. The reported results remain 42/60 (70%) for all three changes. None improved the storage-loss SLO over the baseline result. The saved runs are [S1](submission_evidence/use_case_2/run-20261203-210628-ced0a5/summary.json), [S2](submission_evidence/use_case_2/run-20261203-210941-5c3a60/summary.json), and [S3](submission_evidence/use_case_2/run-20261203-211059-ce475d/summary.json).

![Storage experiment S1 table (original)](XINFAN.LI11_assets/table_p08_02.png)

![Storage experiment table continuation header (original)](XINFAN.LI11_assets/table_p08_03.png)

![Storage experiments S2 and S3 (original)](XINFAN.LI11_assets/table_p09_01.png)

The three runs meet the requirement to test at least three relevant storage or coordination choices one at a time. They do not show that the alternatives behave the same in every situation. What they show here is narrower: none of these changes improved this particular storage-loss result.

![Commands used for the three storage-configuration comparisons](XINFAN.LI11_assets/figure_01_storage_commands.png)

## 3. Messaging and streaming

### What the messages represent

In the main configuration, STREAM carried completion events rather than interactive user requests. Each event represented a completed revision. One reader used it to update the latest revision in Memory; the other added the revision to Archive. Conversation was the event key, so updates for the same conversation stayed together. The stream setup had three partitions and two consumers.

This separates the immediate request from the history work. The request can be handled directly, while Memory and Archive process completion notices independently. That is temporal decoupling, not instant processing. A reader may still fall behind. Retaining events gives it a way to process them later, but retention does not make the backlog disappear or guarantee that both views meet the user's response-time target.

### Direct, queue, and stream request delivery under broker outage

For this comparison, I kept the other settings fixed: 60 base requests, a 60-second simulated period, `broker-outage@5s` with recovery at 25 seconds, the same protection chain, and the same Memory and Archive activities. Request transport was the variable being compared.

The table below is unchanged from the submitted report. The configuration screenshots and SLO chart are also retained as originally captured. The underlying runs are [DIRECT](submission_evidence/use_case_2/run-20261203-211419-b317fb/summary.json), [QUEUE](submission_evidence/use_case_2/run-20261203-211536-1c9b92/summary.json), and [STREAM](submission_evidence/use_case_2/run-20261203-212129-332aa5/summary.json).

![Direct, QUEUE, and STREAM request-delivery comparison (original table)](XINFAN.LI11_assets/table_p10_01.png)

![Matched request-delivery run configurations](XINFAN.LI11_assets/figure_02_request_configs.png)

![SLO-good and SLO-bad submissions under broker outage](XINFAN.LI11_assets/figure_03_broker_slo_chart.png)

The difference is hard to miss. DIRECT kept the request away from the broker handoff path, and all 60 requests passed the six-second SLO. QUEUE completed 15; its summary recorded 45 dependency errors, 15 worker starts, and no retries. STREAM also passed only 15/60 in the SLO audit. Its saved summary did not expose the same error breakdown, so I have not filled in those missing details.

For an interactive writing assistant, I would not put every user request behind a broker consumer. QUEUE still has a role for batch work, where a user can tolerate waiting and the broker can absorb a burst. The consumer remains occupied while it processes a task, though, and a busy partition can delay later work. STREAM adds retention and independent readers, but it still leaves the broker on the request path. In this use case, its better fit is the completion-event path rather than the immediate request.

![QUEUE summary: 15 completed responses and 45 dependency errors](XINFAN.LI11_assets/figure_04_queue_summary.png)

### Retained-stream investigations

I looked at two aspects of the retained stream.

- **Keys, partitions, and parallelism.** The event configuration used the conversation as its key, with three partitions and two consumers. I also ran a separate request event-key probe under `consumer-slow`. That probe changed more than the key, so I treat it as exploratory; it cannot isolate the effect of the key by itself. The inspected SQLite output showed 60 events, with the Archive, execution, and Memory cursors at position 60 across the three partitions.
- **State and recovery.** I compared four combinations: local or external state, each with either no recovery or changelog recovery. Section 7 shows the database counts. One detail is worth keeping in mind: a cursor tells us how far a reader has moved. It does not prove that the reader's materialized view was rebuilt correctly.

These runs use the course's teaching implementation. A production stream platform would have additional moving parts, including broker metadata, partition leadership, in-sync replica handling, persisted segments and indexes, replay rules, and separate checks of consumer progress. The current experiments do not test those mechanisms.

### Normal demand versus surge

The [normal baseline run](submission_evidence/use_case_2/run-20261203-212323-ed64ad/summary.json) offered and completed 60 submissions. The [matched surge run](submission_evidence/use_case_2/run-20261203-212436-db0f65/summary.json) used the same 60-second observation period and configuration, but added two submissions per scheduled arrival while the surge fault was active. The total reached 150: 124 for Alpha and 26 for Beta. All 150 completed, and the six-second SLO audit marked all of them good (150 good, 0 bad, 0 unknown). The two audit windows recorded 60/60 and 90/90 good submissions.

The original comparison table is kept below. Values that were not extracted in the visible baseline summary remain described that way; I have not substituted estimates.

![Normal baseline versus surge comparison (original table)](XINFAN.LI11_assets/table_p13_01.png)

The surge summary recorded zero reduced responses, overload refusals, timeouts, dependency errors, circuit-open responses, pending requests, and retries. It showed 150 AI-worker starts and a P95 response time of 0.331266 simulated seconds. Alpha passed 124/124 and Beta passed 26/26. This was an extra exploration, not one of the three permitted matrix problems for Use Case 2.

![Surge run summary](XINFAN.LI11_assets/figure_05_surge_summary.png)

![Six-second SLO audit for the 150 surge submissions](XINFAN.LI11_assets/figure_06_surge_slo_audit.png)

![Offered and completed submissions in the normal and surge runs](XINFAN.LI11_assets/figure_07_normal_surge_chart.png)

## 4. My three problems and predictions

I selected three problems for the Use Case 2 matrix. Each one represents a different point of failure in the writing workflow: the worker's reply may be lost, a history reader may fall behind, or a storage node may become unreachable.

The original problem-and-prediction table is included unchanged.

![Three selected problems and predictions (original table)](XINFAN.LI11_assets/table_p16_01.png)

The matrix starts the first selected fault at 5 simulated seconds, the second at 10, and the third at 15. Each fault is removed at 25 seconds. An arrow indicates which fault starts first, then second, then third. The fault intervals overlap; the arrow does not mean that one fault ends before the next begins.

## 5. Experiments and evidence

### Matrix commands and configuration

The initial matrix used the same 60-request workload, 60-second simulated duration, three problems, and event activities, but did not include request-protection middleware:

```powershell
python final_project/distributed_ai_lab.py matrix `
  --use-case 2 --requests 60 --duration 60s `
  --messaging-streaming STREAM --messaging-use events `
  --event-use memory --event-use archive `
  --problems lost-reply consumer-slow storage-loss `
  --fault-spacing 5s --recover-at 25s
```

The protected matrix kept that workload and fault schedule. I added the following ordered chain and settings:

```powershell
python final_project/distributed_ai_lab.py matrix `
  --use-case 2 --requests 60 --duration 60s `
  --messaging-streaming STREAM --messaging-use events `
  --event-use memory --event-use archive `
  --problems lost-reply consumer-slow storage-loss `
  --fault-spacing 5s --recover-at 25s `
  --mitigation deadline --mitigation queue --mitigation retry `
  --mitigation circuit-breaker --mitigation attempt-timeout `
  --deadline 5s --attempt-timeout 500ms --max-attempts 3 `
  --backoff exponential --jitter on --queue-limit 12
```

The [no-protection matrix](submission_evidence/use_case_2/matrix-20261203-163509-02e7d5/matrix.json) and [original protected matrix](submission_evidence/use_case_2/matrix-20261203-184540-65022b/matrix.json) each contain 16 schedules. Each schedule has a `config.json`, `summary.md`, `summary.json`, request, event, observation, and database records. I transcribed the six-second SLO results from those runs, including write acknowledgment, read match, Archive, and Memory. A response marked completed in `summary.md` is not automatically SLO-good; the audit checks all four conditions.

The two original matrix-result table segments are reproduced below without changing any entries. The exported audit screenshots follow them.

![No-protection and protected matrix results, first segment (original table)](XINFAN.LI11_assets/table_p17_01.png)

![No-protection and protected matrix results, continuation (original table)](XINFAN.LI11_assets/table_p18_01.png)

![SLO results from the no-protection matrix](XINFAN.LI11_assets/figure_08_no_protection_matrix_audit.png)

![SLO results from the protected matrix](XINFAN.LI11_assets/figure_09_protected_matrix_audit.png)

![Comparison of no-protection and protected SLO rates](XINFAN.LI11_assets/figure_10_matrix_comparison_chart.png)

The chart helps explain why the completion count alone can be misleading. Every schedule in the protected matrix reported 60 completed caller responses. The SLO audit checks more: a confirmed write, a matching read, an Archive update, and a Memory update. Any of those can be missing even when the caller receives a response.

Protection helped with lost-reply and several mixed schedules. It did not improve the single consumer-slow or storage-loss results, and no pair or triple reached 60/60. Lost Reply was the clearest success: its SLO result rose from 15/60 to 60/60. That fits the idea that a bounded retry can recover the caller's response when the first worker reply goes missing.

The other two problems behaved differently. Under `consumer-slow`, the history reader is the bottleneck; retrying the interactive request does not shorten its backlog. With `storage-loss`, the owner is unreachable, so the same middleware chain cannot guarantee both a confirmed write and an immediate matching read.

## 6. Protection order

The protected matrix used this request-entry order:

```text
deadline -> queue -> retry -> circuit-breaker -> attempt-timeout -> AI worker
```

The first wrapper is the outermost one. The result returns through the wrappers in reverse order. With `queue` outside `retry`, a queue slot remains occupied while the request waits between attempts. Reversing those two changes the slot behavior: the request can release the slot during backoff and take one again when it retries. The deadline still covers the overall request budget. `attempt-timeout` limits the operation inside the wrapper that contains it.

I ran two single-fault probes with a different order. Both used the Lost Reply fault at five seconds and recovery at 25 seconds. Their original comparison table is reproduced below, with its values unchanged.

![M1 and M2 protection-order comparison (original table)](XINFAN.LI11_assets/table_p20_01.png)

![M1 probe summary](XINFAN.LI11_assets/figure_11_m1_probe.png)

![M2 probe summary](XINFAN.LI11_assets/figure_12_m2_probe.png)

M1 passed the single-fault test, but it needed 45 extra retries. M2 put `attempt-timeout` outside `retry`, so the timeout applied to the whole retry sequence rather than to each attempt. It completed fewer requests and recorded more retries and 21 timeouts. Its lower P95 should not be treated as better performance: failed requests were included in the statistic, and many of them failed quickly.

The follow-up changed-order matrix used the M1 order: `deadline -> retry -> queue -> circuit-breaker -> attempt-timeout`. Its evidence is saved in [the changed-order matrix folder](submission_evidence/use_case_2/matrix-20261206-223027-0812f4/matrix.json), with the 16 per-schedule SLO outputs in [the six-second audit folder](submission_evidence/use_case_2/matrix-20261206-223027-0812f4/slo-audits-6s/summary.csv). This completes the required changed-order test: the matrix includes all six ordered pairs and all six ordered triples.

| Changed-order schedule | SLO good | Result |
| --- | ---: | --- |
| Baseline | 60/60 | Met |
| Lost Reply | 60/60 | Met |
| Consumer Slow | 25/60 | Breached |
| Storage Loss | 42/60 | Breached |
| Lost Reply -> Consumer Slow | 38/60 | Breached |
| Lost Reply -> Storage Loss | 47/60 | Breached |
| Consumer Slow -> Lost Reply | 25/60 | Breached |
| Consumer Slow -> Storage Loss | 25/60 | Breached |
| Storage Loss -> Lost Reply | 42/60 | Breached |
| Storage Loss -> Consumer Slow | 34/60 | Breached |
| Lost Reply -> Consumer Slow -> Storage Loss | 38/60 | Breached |
| Lost Reply -> Storage Loss -> Consumer Slow | 45/60 | Breached |
| Consumer Slow -> Lost Reply -> Storage Loss | 25/60 | Breached |
| Consumer Slow -> Storage Loss -> Lost Reply | 25/60 | Breached |
| Storage Loss -> Lost Reply -> Consumer Slow | 40/60 | Breached |
| Storage Loss -> Consumer Slow -> Lost Reply | 34/60 | Breached |

The six-second SLO counts in this changed-order matrix were identical to the original protected-matrix counts for all 16 schedules. For this workload, the new order did not improve the number of SLO-good submissions. That comparison satisfies the changed-order experiment requirement, but it does not show that the two middleware orders have identical effects on every resource or timing metric. The individual M1 and M2 probes remain available as [M1](submission_evidence/use_case_2/run-20261203-204827-36da3e/summary.json) and [M2](submission_evidence/use_case_2/run-20261203-205632-fff96c/summary.json).

## 7. Recovery and streaming investigation

### State and recovery combinations

I compared four configurations under `consumer-loss@5s`, with recovery at 25 seconds. This probe looks at reader loss and state recovery. During the fault, readers stop and local views may be lost, while their saved positions remain available. The four saved runs are [A: Local + changelog](submission_evidence/use_case_2/run-20261203-194915-6aa47a/summary.json), [B: Local + none](submission_evidence/use_case_2/run-20261203-195053-f9bd20/summary.json), [C: External + none](submission_evidence/use_case_2/run-20261203-200253-93a6da/summary.json), and [D: External + changelog](submission_evidence/use_case_2/run-20261203-201505-4676fb/summary.json).

The original database comparison table is kept below. No row counts, key counts, changelog counts, or SLO values have been changed.

![State and recovery comparison (original table)](XINFAN.LI11_assets/table_p21_01.png)

All four inspected databases had 60 event rows. The Archive, execution, and Memory reader cursors were at position 60. The displayed checks also showed empty inbox, outbox, and dead-letter tables. Figure 13 contains the database output used for this comparison.

![Database row counts from the four state/recovery configurations](XINFAN.LI11_assets/figure_13_recovery_database.png)

The state-table comparison showed 46 Archive rows in B and 60 in A, C, and D. I then inspected the stored event identities and JSON values rather than relying only on those counts. Each database contained 60 events with 60 unique event IDs. Archive contained 60 unique IDs in A, C, and D; B contained 46 unique Archive IDs and was missing 14 expected IDs. No duplicate Archive IDs were found in any of the four runs.

The final Memory values matched the greatest completed event sequence for all eight conversations in each configuration. A and D each had 60 Memory changelog rows, and the inspected changelog values showed no version decrease for a state key. B and C had no Memory changelog rows, so their historical version progression could not be evaluated from a changelog. The inspection reported zero event-JSON parse errors. These checks support final-state correctness for Memory in all four runs, while confirming an Archive recovery gap in B. A cursor at position 60 remains a progress indicator; the value-level checks provide the separate evidence for the stored views. The generated reports are [the validation summary CSV](submission_evidence/use_case_2/sqlite-validation/validation-summary.csv), [the detailed validation JSON](submission_evidence/use_case_2/sqlite-validation/validation-details.json), and [the schema inventory](submission_evidence/use_case_2/sqlite-validation/schema-inventory.txt).

### Connection to the resilience study guide

- **Timeouts and propagation.** The deadline begins when the request arrives. It includes queue time and retries, so a short attempt timeout cannot replace the end-to-end budget. M2 is a useful example of what can happen when the timeout wraps the full retry sequence.
- **Retries and idempotency.** In Lost Reply, the worker finishes, but the waiting service does not receive its first reply before the lab commits the result. A bounded retry can restore the caller's response. That alone does not prove the archive contains only one entry for the logical revision.
- **Temporal decoupling and delivery versus processing.** A retained stream lets history readers handle completion notices separately from the interactive request. That helps keep the request path independent. It does not remove the backlog: the protected `consumer-slow` schedule still reached only 25/60 SLO-good submissions.
- **Message recovery.** A reader cursor and a materialized view describe different things. In the four consumer-loss probes, all cursors reached 60, but configuration B still had 14 missing Archive identities. The other three Archive views retained all 60 unique IDs. This is why the cursor position alone is not enough to establish recovery.
- **Too much work and thundering herds.** The surge run added two requests for each scheduled arrival while the fault was active. The simulator still selected workers using a fixed rule. It did not model a production load balancer choosing the least-busy worker, so the absence of refusals applies only to this workload and setup.

## 8. Recommendation and limitations

### Candidate configuration

For this email-revision workflow, I would keep the interactive request off the broker and use the retained stream for completion events. The matched outage runs support that choice: DIRECT passed 60/60, while QUEUE and STREAM each passed 15/60. The conversation key keeps the revisions for one conversation together, and the event setup used three partitions and two consumers.

For storage, I would retain `STATE`, `ACK_QUORUM`, `READ_OWN_WRITES`, `APP_RECONCILE`, `AT_LEAST_ONCE` with `LOG` resume, and `RAFT_STYLE`. None of the one-at-a-time tests improved the storage-loss SLO beyond 42/60. This is a candidate based on the runs available, not a claim that the design meets every requirement.

A reproducible healthy candidate command is:

```powershell
python final_project/distributed_ai_lab.py run `
  --use-case 2 --requests 60 --duration 60s `
  --messaging-streaming STREAM --messaging-use events `
  --event-use memory --event-use archive --event-key conversation `
  --partitions 3 --consumers 2 `
  --state-location local --state-recovery changelog `
  --partitioning SLOTS --request-routing FORWARD `
  --replication STATE --write-completion ACK_QUORUM `
  --conflicts APP_RECONCILE --processing-guarantees AT_LEAST_ONCE `
  --resume LOG --session-models READ_OWN_WRITES `
  --leader-election RAFT_STYLE --atomic-commit SINGLE_KEY_ONLY `
  --mitigation deadline --mitigation queue --mitigation retry `
  --mitigation circuit-breaker --mitigation attempt-timeout `
  --deadline 5s --attempt-timeout 500ms --max-attempts 3 `
  --backoff exponential --jitter on --queue-limit 12
```

Using `--messaging-use events` keeps the interactive request direct while STREAM carries the completion events to Memory and Archive. That matches the successful DIRECT request test and gives the readers their own event path. I would still call this a candidate, not a finished solution. The two-second healthy baseline passed, and the final Memory-value check passed in the four reader-recovery runs. However, the protected matrices still missed the six-second target for `consumer-slow` and `storage-loss`, and the local-state/no-changelog recovery run retained only 46 of 60 expected Archive identities.

The main unresolved service weaknesses are the slow-reader and storage-loss SLO failures, plus the Archive loss observed in configuration B. For a follow-up design, I would consider an outbox to preserve publication intent, an idempotent consumer for repeated delivery, replay to rebuild reader state, and a storage routing or replication design that can return a confirmed write and matching read while one node is unreachable. These are proposed changes, not tested results.

QUEUE may still be useful for batch jobs where the user can wait and the broker can absorb a short burst. The trade-off is different for this assistant. Its normal response target is two seconds, so adding a broker handoff puts another dependency on the interactive path. In a production service, I would expect a load balancer to choose a healthy, less-busy worker and the model to read the current conversation before generating another revision. The lab does neither: its worker returns fixed text, responses arrive as a whole, and the storage policies are teaching implementations. These service-level points are predictions informed by `REAL_AI_SERVICES.md`, not measurements from this project.

Every time in this report is a simulated second. The experiments ran on one machine in a deterministic teaching environment. SQLite provides real local transactions for the result, event, and view store. The simulated node communication, policy modes, retries, broker behavior, and worker capacity are not production benchmarks. They also do not prove process-crash recovery, production durability, or consensus.

## 9. Individual contribution and sources

### Individual contribution

I selected Use Case 2 and ran the supplied command-line lab for the two original 16-schedule matrices, the M1 and M2 protection-order probes, the three one-at-a-time storage changes, the four state/recovery combinations, the DIRECT/QUEUE/STREAM request-delivery comparison, and the normal-versus-surge comparison. I also ran a formal two-second SLO audit on the normal baseline and a 16-schedule matrix using the M1 protection order. For the recovery investigation, I inspected the SQLite table structures, event identities, Archive state, Memory values, and available Memory changelog entries. I compared the saved summaries and audit outputs with the fixed requirements and recorded cases where the evidence showed a failure or did not support a stronger conclusion.

### Course sources

- `final_project/README.md` — individual submission rules, required matrix experiments, evidence retention, messaging comparison, surge investigation, and main-branch submission instructions.
- `final_project/use_cases/use_case_2.md` — the AI writing assistant workflow and its fixed acceptance requirements.
- `final_project/REPORT_TEMPLATE.md` — the required nine-section individual report structure.
- `final_project/LAB_REFERENCE.md` — storage and coordination settings, messaging/streaming investigations, protection ordering, and recovery guidance.
- `final_project/TERMINOLOGY.md` — the course terminology for distributed service participants, faults, and protection patterns.
- `final_project/REAL_AI_SERVICES.md` — the differences between the teaching simulation and real AI services; production-related comments in this report are presented as predictions, not lab measurements.

### Evidence index

All paths below are relative to this report in `final_project/`. Keep the complete run and matrix folders in the repository; these links point to representative summary, configuration, audit, and validation files.

- **No-protection matrix:** [matrix manifest](submission_evidence/use_case_2/matrix-20261203-163509-02e7d5/matrix.json).
- **Original protected matrix:** [matrix manifest](submission_evidence/use_case_2/matrix-20261203-184540-65022b/matrix.json).
- **Changed-order matrix:** [matrix manifest](submission_evidence/use_case_2/matrix-20261206-223027-0812f4/matrix.json) and [six-second audit summary](submission_evidence/use_case_2/matrix-20261206-223027-0812f4/slo-audits-6s/summary.csv).
- **Normal two-second audit:** [saved SLO audit output](submission_evidence/use_case_2/run-20261203-212323-ed64ad/slo-2s-audit.txt).
- **Storage experiments:** [S1](submission_evidence/use_case_2/run-20261203-210628-ced0a5/summary.json), [S2](submission_evidence/use_case_2/run-20261203-210941-5c3a60/summary.json), and [S3](submission_evidence/use_case_2/run-20261203-211059-ce475d/summary.json).
- **Request-delivery comparison:** [DIRECT](submission_evidence/use_case_2/run-20261203-211419-b317fb/summary.json), [QUEUE](submission_evidence/use_case_2/run-20261203-211536-1c9b92/summary.json), and [STREAM](submission_evidence/use_case_2/run-20261203-212129-332aa5/summary.json).
- **Protection-order probes:** [M1](submission_evidence/use_case_2/run-20261203-204827-36da3e/summary.json) and [M2](submission_evidence/use_case_2/run-20261203-205632-fff96c/summary.json).
- **State/recovery runs:** [A](submission_evidence/use_case_2/run-20261203-194915-6aa47a/summary.json), [B](submission_evidence/use_case_2/run-20261203-195053-f9bd20/summary.json), [C](submission_evidence/use_case_2/run-20261203-200253-93a6da/summary.json), and [D](submission_evidence/use_case_2/run-20261203-201505-4676fb/summary.json).
- **Normal baseline and surge:** [normal baseline](submission_evidence/use_case_2/run-20261203-212323-ed64ad/summary.json) and [surge run](submission_evidence/use_case_2/run-20261203-212436-db0f65/summary.json).
- **SQLite checks:** [validation summary](submission_evidence/use_case_2/sqlite-validation/validation-summary.csv), [validation details](submission_evidence/use_case_2/sqlite-validation/validation-details.json), and [schema inventory](submission_evidence/use_case_2/sqlite-validation/schema-inventory.txt).

The full `submission_evidence/use_case_2/` folder, including every run's configuration, summaries, JSONL outputs, SQLite databases, both original matrices, the changed-order matrix, the two-second audit, and the SQLite validation output, must be copied to the group's repository. The report and evidence are to be committed on the group's `main` branch. No new application code is being submitted.

