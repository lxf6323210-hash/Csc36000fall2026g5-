# Individual Report: Use Case 2

**Course:** CSC 36000  

**Student name:** XIN FAN LI  

**Group:** GROUP 5  

**Repository checkout commit:** `288d483034b9897e85aae54a9855254b2939a715`

**Final Exam Choice:** Presentation
---

## Executive summary

I treated Use Case 2 as an email-writing assistant. A user may ask for a revision, then follow up with a smaller change to that same draft. The next answer should build on the latest version. It should not go back to the first draft. That makes storage and conversation history part of the user-facing experience: each reply has to be written, read back, added to the archive, and reflected in the current memory view.

The broker-outage test gave the clearest result for request delivery. **DIRECT passed the six-second SLO for 60/60 requests. QUEUE and STREAM each passed 15/60.** The QUEUE summary showed 45 dependency errors and 15 worker starts. STREAM had the same 15-good/45-bad split in its SLO audit, although the saved run summary did not provide an equivalent breakdown. Based on these runs, I would keep the interactive request on the direct path and use STREAM for completion events consumed by Memory and Archive.

The protected matrix needs a closer reading than its completion totals suggest. Every schedule reported 60 completed caller responses, but that did not mean every response met the full SLO. Only the baseline and the lost-reply single-fault schedule reached 60/60. Consumer-slow and storage-loss remained below the target, as did all pair and triple schedules. S1, S2, and S3 each returned 42/60 under storage loss. The recovery probes also produced different Archive and changelog row counts. However, the screenshots do not show the individual revision IDs or the values stored in Memory, so I cannot claim that archive uniqueness or newest-memory correctness was verified.

The surge run was the strongest result in this set: it offered 150 submissions, and all 150 passed the six-second SLO audit. The summary recorded no overload refusals, timeouts, dependency errors, or pending requests. That is a good result for this deterministic classroom simulation. It should not be read as a production capacity benchmark. Three checks are still open: a formal two-second audit for normal service, a changed-order matrix covering at least one pair and two different triples, and value-level checks of the Archive and Memory records.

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

![Acceptance checklist, first table (original table image)](assets/table_p03_01.png)

![Acceptance checklist, second table (original table image)](assets/table_p03_02.png)

![Acceptance checklist continuation (original table image)](assets/table_p04_01.png)

The normal baseline run folder is `run-20261203-212323-ed64ad`. The initial healthy run is `run-20261203-162211-03e0c8`. The two matrix folders are the no-protection matrix and the protected-chain matrix.

## 2. Storage and coordination decisions

The inspected baseline configuration recorded these choices: `SLOTS` partitioning, `FORWARD` request routing, `STATE` replication, `ACK_QUORUM` write completion, `APP_RECONCILE` conflict handling, `AT_LEAST_ONCE` processing guarantees, `LOG` resume, `READ_OWN_WRITES` session behavior, `RAFT_STYLE` leader election, and `SINGLE_KEY_ONLY` atomic commit. One field needs to be treated carefully: `leader_replication` was blank in the saved configuration. I have left it unspecified instead of assuming a default that the evidence does not show.

![Storage decisions table: partitioning, routing, and leader replication](assets/table_p05_01.png)

![Continuation of the leader-replication row](assets/table_p06_01.png)

![Storage decisions table: replication and write completion](assets/table_p06_02.png)

![Storage decisions table: conflict resolution and processing guarantees](assets/table_p07_01.png)

![Storage decisions table: session models](assets/table_p07_02.png)

![Storage decisions table: leader election and atomic commit](assets/table_p08_01.png)

### Three one-at-a-time storage experiments

I changed one setting at a time and kept the storage-loss workload and the other settings the same. S1 changed replication from `STATE` to `LOG`; S2 changed write completion from `ACK_QUORUM` to `ACK_ONE`; S3 changed the session model from `READ_OWN_WRITES` to `MONOTONIC_READS`. Each run used `storage-loss@5s`, recovery at 25 seconds, 60 requests, and the six-second SLO check.

The original S1 table and the continuation for S2 and S3 follow. The reported results remain 42/60 (70%) for all three changes. None improved the storage-loss SLO over the baseline result.

![Storage experiment S1 table (original)](assets/table_p08_02.png)

![Storage experiment table continuation header (original)](assets/table_p08_03.png)

![Storage experiments S2 and S3 (original)](assets/table_p09_01.png)

The three runs meet the requirement to test at least three relevant storage or coordination choices one at a time. They do not show that the alternatives behave the same in every situation. What they show here is narrower: none of these changes improved this particular storage-loss result.

![Commands used for the three storage-configuration comparisons](assets/figure_01_storage_commands.png)

## 3. Messaging and streaming

### What the messages represent

In the main configuration, STREAM carried completion events rather than interactive user requests. Each event represented a completed revision. One reader used it to update the latest revision in Memory; the other added the revision to Archive. Conversation was the event key, so updates for the same conversation stayed together. The stream setup had three partitions and two consumers.

This separates the immediate request from the history work. The request can be handled directly, while Memory and Archive process completion notices independently. That is temporal decoupling, not instant processing. A reader may still fall behind. Retaining events gives it a way to process them later, but retention does not make the backlog disappear or guarantee that both views meet the user's response-time target.

### Direct, queue, and stream request delivery under broker outage

For this comparison, I kept the other settings fixed: 60 base requests, a 60-second simulated period, `broker-outage@5s` with recovery at 25 seconds, the same protection chain, and the same Memory and Archive activities. Request transport was the variable being compared.

The table below is unchanged from the submitted report. The configuration screenshots and SLO chart are also retained as originally captured.

![Direct, QUEUE, and STREAM request-delivery comparison (original table)](assets/table_p10_01.png)

![Matched request-delivery run configurations](assets/figure_02_request_configs.png)

![SLO-good and SLO-bad submissions under broker outage](assets/figure_03_broker_slo_chart.png)

The difference is hard to miss. DIRECT kept the request away from the broker handoff path, and all 60 requests passed the six-second SLO. QUEUE completed 15; its summary recorded 45 dependency errors, 15 worker starts, and no retries. STREAM also passed only 15/60 in the SLO audit. Its saved summary did not expose the same error breakdown, so I have not filled in those missing details.

For an interactive writing assistant, I would not put every user request behind a broker consumer. QUEUE still has a role for batch work, where a user can tolerate waiting and the broker can absorb a burst. The consumer remains occupied while it processes a task, though, and a busy partition can delay later work. STREAM adds retention and independent readers, but it still leaves the broker on the request path. In this use case, its better fit is the completion-event path rather than the immediate request.

![QUEUE summary: 15 completed responses and 45 dependency errors](assets/figure_04_queue_summary.png)

### Retained-stream investigations

I looked at two aspects of the retained stream.

- **Keys, partitions, and parallelism.** The event configuration used the conversation as its key, with three partitions and two consumers. I also ran a separate request event-key probe under `consumer-slow`. That probe changed more than the key, so I treat it as exploratory; it cannot isolate the effect of the key by itself. The inspected SQLite output showed 60 events, with the Archive, execution, and Memory cursors at position 60 across the three partitions.
- **State and recovery.** I compared four combinations: local or external state, each with either no recovery or changelog recovery. Section 7 shows the database counts. One detail is worth keeping in mind: a cursor tells us how far a reader has moved. It does not prove that the reader's materialized view was rebuilt correctly.

These runs use the course's teaching implementation. A production stream platform would have additional moving parts, including broker metadata, partition leadership, in-sync replica handling, persisted segments and indexes, replay rules, and separate checks of consumer progress. The current experiments do not test those mechanisms.

### Normal demand versus surge

The normal baseline offered and completed 60 submissions. The matched surge run used the same 60-second observation period and configuration, but added two submissions per scheduled arrival while the surge fault was active. The total reached 150: 124 for Alpha and 26 for Beta. All 150 completed, and the six-second SLO audit marked all of them good (150 good, 0 bad, 0 unknown). The two audit windows recorded 60/60 and 90/90 good submissions.

The original comparison table is kept below. Values that were not extracted in the visible baseline summary remain described that way; I have not substituted estimates.

![Normal baseline versus surge comparison (original table)](assets/table_p13_01.png)

The surge summary recorded zero reduced responses, overload refusals, timeouts, dependency errors, circuit-open responses, pending requests, and retries. It showed 150 AI-worker starts and a P95 response time of 0.331266 simulated seconds. Alpha passed 124/124 and Beta passed 26/26. This was an extra exploration, not one of the three permitted matrix problems for Use Case 2.

![Surge run summary](assets/figure_05_surge_summary.png)

![Six-second SLO audit for the 150 surge submissions](assets/figure_06_surge_slo_audit.png)

![Offered and completed submissions in the normal and surge runs](assets/figure_07_normal_surge_chart.png)

## 4. My three problems and predictions

I selected three problems for the Use Case 2 matrix. Each one represents a different point of failure in the writing workflow: the worker's reply may be lost, a history reader may fall behind, or a storage node may become unreachable.

The original problem-and-prediction table is included unchanged.

![Three selected problems and predictions (original table)](assets/table_p16_01.png)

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

Both matrix folders contain 16 schedules. Each schedule has a `config.json`, `summary.md`, `summary.json`, request, event, observation, and database records. I transcribed the six-second SLO results from those runs, including write acknowledgment, read match, Archive, and Memory. A response marked completed in `summary.md` is not automatically SLO-good; the audit checks all four conditions.

The two original matrix-result table segments are reproduced below without changing any entries. The exported audit screenshots follow them.

![No-protection and protected matrix results, first segment (original table)](assets/table_p17_01.png)

![No-protection and protected matrix results, continuation (original table)](assets/table_p18_01.png)

![SLO results from the no-protection matrix](assets/figure_08_no_protection_matrix_audit.png)

![SLO results from the protected matrix](assets/figure_09_protected_matrix_audit.png)

![Comparison of no-protection and protected SLO rates](assets/figure_10_matrix_comparison_chart.png)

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

![M1 and M2 protection-order comparison (original table)](assets/table_p20_01.png)

![M1 probe summary](assets/figure_11_m1_probe.png)

![M2 probe summary](assets/figure_12_m2_probe.png)

M1 passed the single-fault test, but it needed 45 extra retries. M2 put `attempt-timeout` outside `retry`, so the timeout applied to the whole retry sequence rather than to each attempt. It completed fewer requests and recorded more retries and 21 timeouts. Its lower P95 should not be treated as better performance: failed requests were included in the statistic, and many of them failed quickly.

There is still a specific requirement gap. The README asks for the changed mitigation order to be tested on at least one ordered pair and two different ordered triples. M1 and M2 were single-fault probes. The two 16-run matrices included pairs and triples, but they used the original order. The changed-order matrix requirement is therefore not demonstrated yet. The M1-order matrix command and its results still need to be added before submission.

## 7. Recovery and streaming investigation

### State and recovery combinations

I compared four configurations under `consumer-loss@5s`, with recovery at 25 seconds. This probe looks at reader loss and state recovery. During the fault, readers stop and local views may be lost, while their saved positions remain available.

The original database comparison table is kept below. No row counts, key counts, changelog counts, or SLO values have been changed.

![State and recovery comparison (original table)](assets/table_p21_01.png)

All four inspected databases had 60 event rows. The Archive, execution, and Memory reader cursors were at position 60. The displayed checks also showed empty inbox, outbox, and dead-letter tables. Figure 13 contains the database output used for this comparison.

![Database row counts from the four state/recovery configurations](assets/figure_13_recovery_database.png)

The difference appears in the Archive state rows. With local state and no recovery, Archive ended with 46 rows; the other three configurations showed 60. Changelog recovery preserved 60 Archive and 60 Memory changelog rows in A and D. Those are useful comparisons, but they are still counts. The screenshots do not identify every revision or show whether each Memory key holds the greatest completed sequence. A cursor at position 60 cannot establish either condition. Both checks remain unverified.

### Connection to the resilience study guide

- **Timeouts and propagation.** The deadline begins when the request arrives. It includes queue time and retries, so a short attempt timeout cannot replace the end-to-end budget. M2 is a useful example of what can happen when the timeout wraps the full retry sequence.
- **Retries and idempotency.** In Lost Reply, the worker finishes, but the waiting service does not receive its first reply before the lab commits the result. A bounded retry can restore the caller's response. That alone does not prove the archive contains only one entry for the logical revision.
- **Temporal decoupling and delivery versus processing.** A retained stream lets history readers handle completion notices separately from the interactive request. That helps keep the request path independent. It does not remove the backlog: the protected `consumer-slow` schedule still reached only 25/60 SLO-good submissions.
- **Message recovery.** A reader cursor and a materialized view describe different things. In the four consumer-loss probes, all cursors reached 60, but the Archive state counts did not all match. Replay and identity-level deduplication need to be checked before recovery can be called complete.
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

Using `--messaging-use events` keeps the interactive request direct while STREAM carries the completion events to Memory and Archive. That matches the successful DIRECT request test and gives the readers their own event path. I would still call this a candidate, not a finished solution. The protected matrix missed the slow-reader and storage-loss requirements, and the actual values stored by the readers have not been checked.

Two requirements remain unmet or unverified. The protected matrix missed the six-second target for `consumer-slow` and `storage-loss`, and the stored Archive and Memory values still need to be checked. For a follow-up design, I would consider an outbox to preserve publication intent, an idempotent consumer for repeated delivery, replay to rebuild reader state, and a storage routing or replication design that can return a confirmed write and matching read while one node is unreachable. These are proposed changes, not tested results.

QUEUE may still be useful for batch jobs where the user can wait and the broker can absorb a short burst. The trade-off is different for this assistant. Its normal response target is two seconds, so adding a broker handoff puts another dependency on the interactive path. In a production service, I would expect a load balancer to choose a healthy, less-busy worker and the model to read the current conversation before generating another revision. The lab does neither: its worker returns fixed text, responses arrive as a whole, and the storage policies are teaching implementations. These service-level points are predictions informed by `REAL_AI_SERVICES.md`, not measurements from this project.

Every time in this report is a simulated second. The experiments ran on one machine in a deterministic teaching environment. SQLite provides real local transactions for the result, event, and view store. The simulated node communication, policy modes, retries, broker behavior, and worker capacity are not production benchmarks. They also do not prove process-crash recovery, production durability, or consensus.
