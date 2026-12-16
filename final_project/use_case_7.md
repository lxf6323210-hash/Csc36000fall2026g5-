# Individual report: use case 7 (Department AI policy assistants)

**Report due: December 16, 2026, at 6:30 p.m.** Submitted on the main branch of the group repository.

- Student name: Ezzeldin Moussa
- Group: Group 5 (`Csc36000fall2026g5-`)
- Repository checkout commit: `288d483034b9897e85aae54a9855254b2939a715` (recorded as `instructor_commit` in every saved `config.json`)
- Final exam choice: 100-question multiple-choice quiz

All times in this report are simulated seconds from the lab, not wall-clock measurements. "Fresh" means status `completed`, `write_acknowledged: true`, and finished within 3 s of arrival. Evidence paths are relative to `final_project/`; `E/` stands for [`submission_evidence/use_case_7/`](submission_evidence/use_case_7/).

## 1. My use case and its required outcomes

Two departments share one AI assistant service. Alpha sends most of the questions and Beta sends few; Beta must still get useful answers while Alpha is busy. Separately, the service keeps a policy list that receives two policy versions and then a withdrawal, and the withdrawal has to stay recorded after readers restart and after the list is rebuilt from history.

The workload is 60 base submissions arriving at 3 per second from 0 to 19.67 s: 50 from Alpha and 10 from Beta. About 70% are document ("summarize") tasks and the rest are quick ("chat") tasks. A normal computation takes 0.3 s ±20%. The lab also publishes policy events `policy:1` at 2 s and `policy:2` at 8 s (versions 10001 and 10002) and the withdrawal `policy:3` at 18 s (version 10003). Faults start at 5, 10 and 15 s, everything recovers at 25 s, and runs stop at 60 s.

The parts of the simulated service:

- The request handler applies the protection chain (`--mitigation`) and sends each request to one of 4 AI runners, each allowed 2 active computations (8 slots in total), using 8 application workers.
- The AI worker returns a fixed example answer after simulated work time. It does not read the policy list, so nothing here shows that a real model would use the latest policy.
- Storage nodes n0, n1 and n2 hold each answer record under a key like `tenant:alpha:request:case-7-0000-0`, written through the supplied storage plugins.
- The `knowledge` reader consumes completion and policy events and keeps the live policy view; the catalog record is `alpha:policy-catalog` in the `state` table of each run's `state.sqlite3`. With `--replay on` the lab builds a second view, `replay-memory`, from the retained stream at the end of the run.

Simulation limits: one machine, deterministic seed 7, storage RPCs cost no simulated time, and runners are chosen round robin. The bulkhead separates task types, not departments, so no setting here reserves AI capacity for Beta.

Acceptance checklist. Requirement text is quoted from `use_cases/use_case_7.md`. The verdicts are for the final configuration, which is the [`matrix-retry-outside-bulkhead`](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/) matrix, unless the row says otherwise. Every number was produced by [`analysis/check_case7.py`](submission_evidence/use_case_7/analysis/check_case7.py) and saved in [`analysis/check_results.jsonl`](submission_evidence/use_case_7/analysis/check_results.jsonl).

| Required outcome | Schedule or probe | Verdict | Evidence and explanation |
| --- | --- | --- | --- |
| "Every submission from each department must receive a fresh answer with an acknowledged write within three seconds. Report Alpha and Beta separately." | Baseline | Met | [E/matrix-retry-outside-bulkhead/00-baseline](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/00-baseline/summary.json): Alpha 50/50, Beta 10/10 fresh. Slowest reply 0.359 s; all 60 writes acknowledged and every read matched the write. |
| "Every submission must finish within three seconds with a fresh answer, explicitly reduced guidance, or an explicit failure." | All 15 fault schedules | Met | 0 pending and 0 replies over 3 s in every schedule; the slowest reply is 2.8 s. Each outcome is either `completed` or `degraded`. The unprotected matrix fails this in 11 of 16 schedules (Section 5). |
| "In each department separately, at least 25% of all its offered submissions must still receive fresh, acknowledged answers within three seconds." | All 15 fault schedules | Met | The lowest margins: Alpha 34/98 (25 needed) in 04 and 10; Beta 6/10 (3 needed) in 01 and 05; Beta 12/22 (6 needed) in 04 and 10. Per-schedule counts are in Section 5. |
| "Giving Alpha useful answers while Beta receives only refusals fails the contract." | All 16 schedules | Met | Beta's fresh count is at least 6 in every schedule, and Beta was never refused outright (its non-fresh results are all `degraded`). |
| "Enable the knowledge activity." | All runs | Met | `--event-use knowledge`; `event_uses: ["knowledge"]` in every `config.json`. |
| "The knowledge reader must process that withdrawal by 30 seconds." | All 16 schedules plus probes | Met | `event_processed` for `policy:3` by reader `knowledge`: 18.22 s when no reader fault is active, 25.02–25.22 s when consumer-loss is active. The latest in any probe was 26.22 s ([broker outage](submission_evidence/use_case_7/run-msg-direct-requests-broker-outage/events.jsonl)). |
| "At the end, the live view must retain its versioned deletion." | All 16 schedules | Met | `knowledge` / `alpha:policy-catalog` = `{"version": 10003, "text": "", "deleted": true}` in every schedule. |
| (same) | Crash at 20 s with `--state-recovery none` (probe) | Not met in that probe | [E/run-stream-loss-20s-no-recovery](submission_evidence/use_case_7/run-stream-loss-20s-no-recovery/state.sqlite3): the live view keeps 1 key and the catalog record is gone. With `changelog`, the setting used in the final configuration, it is restored (Section 7). |
| "In a separate replay run, the rebuilt view must also retain the deletion." | All 16 schedules | Met | `replay-memory` / `alpha:policy-catalog` = `{"version": 10003, "deleted": true}`. `--replay on` rebuilds this separate view from the retained stream after traffic ends (`replay_record` at 60.0 s), independently of the live view. |
| "Older events must not restore the withdrawn policy." | late-events@1s probe; compacted replay | Met | [E/run-stream-late-events-1s](submission_evidence/use_case_7/run-stream-late-events-1s/events.jsonl): `policy:1` arrived after `policy:2` and the final record is still version 10003, deleted. Section 7 has the details. |
| "A retention setting that leaves no replayable withdrawal fails this recovery requirement." | `--retention 10s` probe | Demonstrated (that setting fails) | [E/run-stream-retention-10s](submission_evidence/use_case_7/run-stream-retention-10s/summary.json): 0 retained records and 0 rebuilt records. The final configuration uses 120 s. |
| "Exercise Five ways to handle too much work, Bulkheads, and Graceful degradation under a demand surge and slow document work." | Schedules 01, 02, 04, 06, plus a rate-limit probe | Exercised | Bulkhead and degrade are in the chain, and the probe adds per-department rate limiting. Sections 3, 5 and 6. |
| "Use Compaction, State, and Reprocessing to check the policy view." | Compaction on/off, retention, state recovery none/changelog/external, replay | Exercised | Section 7. |
| Activity-counting reader (optional) | Not selected | Not applicable | Only `knowledge` is enabled. Section 7 explains why a counting reader would not work with compaction. |

## 2. Storage and coordination decisions

Each answer is one independent record, written once and read back once, and none of the fault types in the case 7 menu touch storage. As a result, only placement showed a measurable difference. I changed three settings one at a time against the first-chain protected baseline ([matrix-protected/00-baseline](submission_evidence/use_case_7/matrix-protected/00-baseline/summary.json)): partitioning, request routing and write completion.

| Topic | My choice | Alternative or relevance | Tradeoff and evidence |
| --- | --- | --- | --- |
| Partitioning | `DIRECTORY` (case default) | `HASH_MOD` ([run](submission_evidence/use_case_7/run-storage-hash-mod/summary.json)) | DIRECTORY puts all Alpha records on n0 (50) and all Beta records on n2 (10); HASH_MOD spreads them 19/18/23. Before each write, DIRECTORY sends a placement pin, which costs 8056 storage RPCs against 1090 for HASH_MOD. Service results were identical (60/60 fresh). I kept DIRECTORY because each department's records stay in a known place. The extra RPCs are free in this simulation. On a real network they would add latency (a prediction). |
| Request routing | `DIRECTORY_TIER` (case default) | `FORWARD` ([run](submission_evidence/use_case_7/run-storage-forward/summary.json)) | No difference: 8056 RPCs and 60/60 acknowledged in both. No storage node fails in this case, so no request needs to be redirected. |
| Leader replication | Not selected (blank) | Not exercised | Every node reports n0 as leader in `summary.json` → `week06.leaders`. No case 7 fault affects storage leadership. |
| Replication | `STATE` | Not exercised | All 60 keys are on all three nodes (`week06.keys`) in every run. No fault removes a copy. |
| Write completion | `ACK_QUORUM` | `ACK_ALL` ([run](submission_evidence/use_case_7/run-storage-ack-all/summary.json)) | No difference: all 60 writes acknowledged, same RPC count. ACK_ALL would make writes fail if any node were unreachable, but `storage-loss` is not in the case 7 menu. I kept the quorum. |
| Conflict resolution | `APP_RECONCILE` | Not exercised | Each answer has its own key and is written once, so no write competes with another. (The supplied APP_RECONCILE reference replaces by timestamp.) The policy versions are ordered by the knowledge reader's version check, not by this plugin. |
| Processing guarantees and resume | `AT_LEAST_ONCE`, `--resume LOG` | Not central | This governs the one-step storage workflow. No case 7 fault leaves that step uncertain (`lost-reply` is not in the menu). AI retries are handled by `--mitigation retry`, and repeated message delivery by `--inbox on`. |
| Session models | `NO_SESSION` | Not central | `read_matches_write` is true for all 60 requests in the baseline. Storage replicas never lag in this case, so a stronger session model would not change any result. |
| Leader election | `RAFT_STYLE` | Not exercised | The coordinator stays n0 throughout. An unavailable AI worker does not trigger a storage election. |
| Atomic commit | `SINGLE_KEY_ONLY` | Not exercised | Case 7 does not run the two-record exercise, so this setting cannot show the answer and the policy list being saved together. |

## 3. Messaging and streaming

Messages carry completion events for each answer, plus the three policy events, to the `knowledge` reader. Requests go straight to the AI worker (`--messaging-use events`). The case needs two properties from the transport: the live view must process the withdrawal by 30 s, and the policy list must be rebuildable from retained history. Only STREAM supports the second.

| Configuration | Purpose and activities | Result and evidence | Benefit / cost |
| --- | --- | --- | --- |
| `DIRECT`, events ([run](submission_evidence/use_case_7/run-msg-events-direct/summary.json)) | knowledge is called inline | Withdrawal at 18.02 s, live view deleted, 60/60 fresh, slowest 0.379 s | Has the lowest delay, but the caller waits for the reader and nothing is retained. The lab refuses `--replay` without STREAM, so the rebuilt-view requirement cannot be met. |
| `QUEUE`, events, outbox and inbox ([run](submission_evidence/use_case_7/run-msg-events-queue/summary.json)) | knowledge reads from a queue | Withdrawal at 18.22 s, live view deleted | Decouples the caller from the reader, but the lab refuses replay because a queue does not keep processed messages. Same problem as DIRECT. |
| `STREAM`, events, outbox, inbox, compaction, 120 s retention, replay (final) | knowledge plus the `replay-memory` rebuild | All requirements met ([baseline](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/00-baseline/summary.json)): 63 published, 9 retained after compaction, rebuilt view at version 10003 and deleted | Supports replay. The cost is retained storage, plus 126 deliveries for 63 messages: each message goes to both reader groups listed in `reader_lag` (knowledge and execution). |
| Same STREAM, compaction off ([run](submission_evidence/use_case_7/run-stream-compaction-off/summary.json)) | full history kept | 63 retained, `source_complete: true`, same final views | Keeps the full history, so a counting reader could use it. It retains 7 times as many records. |

The stream investigations, covering compaction, retention, state recovery and late events, are in Section 7.

### Getting requests to the AI worker

I compared direct request delivery with requests carried on the stream (`--messaging-use both`). Each pair used the same protections (first chain), the same knowledge activity and the same fault. The lab refuses compaction when requests travel on the stream, so both sides of each pair use `--compaction off`.

| Fault | Direct requests | Requests on the stream |
| --- | --- | --- |
| `surge@5s` | [run](submission_evidence/use_case_7/run-msg-direct-requests-surge/summary.json): Alpha 114/124, Beta 26/26 fresh; 140 worker starts; 10 degraded | [run](submission_evidence/use_case_7/run-msg-requests-stream-surge/summary.json): Alpha 68/124, Beta 14/26 fresh; 82 worker starts; 68 timed out |
| `broker-outage@5s` | [run](submission_evidence/use_case_7/run-msg-direct-requests-broker-outage/summary.json): 60/60 fresh. Completion events wait in the outbox (peak 47); withdrawal processed at 26.22 s | [run](submission_evidence/use_case_7/run-msg-requests-stream-broker-outage/summary.json): Alpha 13/50, Beta 2/10 (3 needed), so **not met**. 45 timed out; only 15 worker starts |

What happens to a request message:

- When a request cannot be handed off (broker down), it waits in the outbox (peak 48). The caller's 3 s deadline keeps running the whole time, so the 45 requests that waited past 3 s became `timed-out`.
- After recovery, the execution reader found those jobs had already expired and discarded them (`expired_jobs_discarded: 45`) instead of running stale work.
- Under surge, requests waited behind each other in the stream. The execution reader has 2 consumers, so at most 2 AI computations ran at once (`peak_ai_worker_active: 2`), and 68 requests ran past the deadline. Raising `--consumers` toward the limit of 6 might shorten that wait. I did not test it, and it would not help during a broker outage.
- A request delivered twice would be caught by the inbox receipt. The `duplicate-events` fault is not in the case 7 menu, so I did not measure that.

I recommend direct requests. The stream adds waiting in front of the AI worker, that waiting counts against the 3 s budget, and a broker outage then takes down the request path itself and breaks Beta's 25% target.

### Normal demand compared with a surge

The baseline offers 60 submissions and all 60 reach a worker. The single surge ([02-surge](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/02-surge/summary.json)) adds two submissions per arrival from 5 s until arrivals end at 19.67 s, so 150 are offered: 124 Alpha and 26 Beta.

- Without protections, all 150 started on a worker and all were fresh. At most 6 of the 8 slots were busy at once. The surge alone does not exceed capacity.
- With the first chain (bulkhead outside retry), both 4-slot pools filled at times. Ten Alpha requests (8 documents, 2 quick tasks) were refused and returned degraded, leaving 114/124 Alpha fresh and 140 worker starts ([first-chain 02-surge](submission_evidence/use_case_7/matrix-protected/02-surge/summary.json)).
- With the final chain (retry outside the bulkhead), those 10 refusals were retried 0.2 s later on another runner. There were 14 retries, all 150 requests were fresh, and the slowest reply was 0.548 s.

I tested per-department rate limiting in one probe ([rate limit, surge then slow documents](submission_evidence/use_case_7/run-extra-rate-limit-surge-slowdocs/summary.json), default 5 per second per department). It refused 33 Alpha submissions and cut Alpha's fresh answers to 51/124, compared with 66/124 in the same schedule without it ([06](submission_evidence/use_case_7/matrix-protected/06-surge-then-slow-documents/summary.json)). Beta stayed at 17/26 either way. Beta's traffic (about 1.3 per second) never comes near its allowance, and Beta was not starved without the limit, so the rate limit only costs Alpha. I left it out.

## 4. My three problems and predictions

| Problem | What happens and why it matters | CLI name | My prediction |
| --- | --- | --- | --- |
| A | **Timeouts; Progressive Collapse.** Document preparation takes 3 s longer. Documents are about 70% of the work, so they hold worker slots past the 3 s budget and crowd out quick questions. | `slow-documents` | Without protections, replies exceed 3 s and the runners fill up. With an 0.8 s attempt timeout and degrade, every reply stays under 3 s, and enough answers stay fresh to keep each department above 25%. |
| B | **Five ways to handle too much work; Thundering Herds.** Alpha's rush adds two submissions per arrival, which could push Beta out of shared capacity. | `surge` | Alone it may fit within 8 slots. Combined with A, it overloads the runners and Alpha's fresh share drops the most. |
| C | **Delivery vs processing; Message replay; State.** The knowledge reader stops and loses its local view. Its saved positions remain. | `consumer-loss` | Answers are unaffected. The withdrawal is processed only after 25 s recovery, which is still before 30 s. The changelog restores the view. |

Additional single checks with the same settings: `ai-worker-unavailable`, run with and without protections. It is one of the three problems the lab lists for case 7, and the only one of those not in my matrix. I also ran `broker-outage`, `late-events` and `replica-lag`, which are in the case 7 menu, as streaming probes.

- [Unprotected](submission_evidence/use_case_7/run-extra-ai-worker-unavailable-unprotected/summary.json): Alpha 40/50 and Beta 8/10 fresh. The other 12 failed fast as `dependency-error`, and the run still passes the 25% target.
- [Protected](submission_evidence/use_case_7/run-extra-ai-worker-unavailable/summary.json): 12 retries moved that work to other runners. Result 50/50 and 10/10, slowest 0.559 s. Retrying makes sense for this fault because the other workers are healthy. In a real service a load balancer would usually stop sending work to the down worker, so fewer requests would need a retry in the first place (a prediction).

## 5. Experiments and evidence

Settings shared by every assessed run: 4 runners × 2 slots and 8 workers (the resource limits), 3 stream partitions, 2 consumers, queue limit 20, outbox limit 200, and at most 3 attempts. No run used `--exploratory` or `--no-evidence`.

```
# Shared part of every command
python final_project/distributed_ai_lab.py matrix --use-case 7 --duration 60s --recover-at 25s \
  --runners 4 --runner-capacity 2 --workers 8 \
  --messaging-streaming STREAM --messaging-use events --event-use knowledge \
  --outbox on --inbox on --compaction on --retention 120s --replay on --cancel-remote on \
  --problems slow-documents surge consumer-loss --fault-spacing 5s \
  [PROTECTIONS] --output <evidence folder>

# matrix-unprotected:              no --mitigation flags
# matrix-protected (first chain):  --mitigation deadline --mitigation degrade --mitigation bulkhead \
#                                  --mitigation retry --mitigation attempt-timeout \
#                                  --deadline 3s --attempt-timeout 800ms --max-attempts 3 --backoff fixed --jitter off
# matrix-retry-outside-bulkhead:   same flags with retry and bulkhead swapped (final chain)
```

The exact command for each run is saved as `command` in its `config.json`. The single-change probes are `run` commands built from the first-chain settings, with one flag changed or one `--fault` added (Section 9 lists them). I ran them before testing the order swap. Each probe is compared with a run that uses the same chain.

Results (A = slow-documents, B = surge, C = consumer-loss; each counted as fresh / offered, with the 25% minimum in brackets):

| Schedule | Prediction | Without protections ([matrix](submission_evidence/use_case_7/matrix-unprotected/)) | With final chain ([matrix](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/)) |
| --- | --- | --- | --- |
| No problem | All fresh | A 50/50, B 10/10. [Met](submission_evidence/use_case_7/matrix-unprotected/00-baseline/summary.json) | A 50/50, B 10/10. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/00-baseline/summary.json) |
| A | Unprotected too slow | A 21/50, B 6/10; 24 replies over 3 s (up to 3.359 s), 9 refused. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/01-slow-documents/summary.json) | A 22/50 [13], B 6/10 [3]; 32 degraded; slowest 2.8 s. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/01-slow-documents/summary.json) |
| B | Fits in capacity | A 124/124, B 26/26. [Met](submission_evidence/use_case_7/matrix-unprotected/02-surge/summary.json) | A 124/124, B 26/26; 14 retries. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/02-surge/summary.json) |
| C | Service unaffected | A 50/50, B 10/10; withdrawal 25.12 s. [Met](submission_evidence/use_case_7/matrix-unprotected/03-consumer-loss/summary.json) | Same; withdrawal 25.12 s. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/03-consumer-loss/summary.json) |
| A→B | Worst case | A 22/98 [25], B 6/22 [6]; 31 over 3 s, 61 refused. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/04-slow-documents-then-surge/summary.json) (timing and Alpha share) | A 34/98 [25], B 12/22 [6]; 74 degraded. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/04-slow-documents-then-surge/summary.json) |
| B→A | Overload | A 58/124, B 12/26; 24 over 3 s. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/06-surge-then-slow-documents/summary.json) | A 70/124 [31], B 17/26 [7]; 63 degraded. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/06-surge-then-slow-documents/summary.json) |
| A→C | Like A | A 21/50, B 6/10; 24 over 3 s. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/05-slow-documents-then-consumer-loss/summary.json) | A 22/50, B 6/10; withdrawal 25.02 s. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/05-slow-documents-then-consumer-loss/summary.json) |
| C→A | Like A | A 30/50, B 7/10; 17 over 3 s. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/08-consumer-loss-then-slow-documents/summary.json) | A 32/50, B 7/10; withdrawal 25.22 s. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/08-consumer-loss-then-slow-documents/summary.json) |
| B→C | Like B | A 124/124, B 26/26. [Met](submission_evidence/use_case_7/matrix-unprotected/07-surge-then-consumer-loss/summary.json) | A 124/124, B 26/26; withdrawal 25.02 s. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/07-surge-then-consumer-loss/summary.json) |
| C→B | Like B | A 98/98, B 22/22. [Met](submission_evidence/use_case_7/matrix-unprotected/09-consumer-loss-then-surge/summary.json) | A 98/98, B 22/22; withdrawal 25.02 s. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/09-consumer-loss-then-surge/summary.json) |
| A→B→C | Like A→B | Same as A→B. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/10-slow-documents-then-surge-then-consumer-loss/summary.json) | A 34/98, B 12/22; withdrawal 25.02 s. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/10-slow-documents-then-surge-then-consumer-loss/summary.json) |
| A→C→B | Like A→B | A 24/74, B 7/16; 28 over 3 s. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/11-slow-documents-then-consumer-loss-then-surge/summary.json) | A 32/74 [19], B 10/16 [4]. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/11-slow-documents-then-consumer-loss-then-surge/summary.json) |
| B→A→C | Like B→A | A 58/124, B 12/26; 24 over 3 s. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/12-surge-then-slow-documents-then-consumer-loss/summary.json) | A 70/124, B 17/26. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/12-surge-then-slow-documents-then-consumer-loss/summary.json) |
| B→C→A | Overload, A late | A 94/124, B 18/26; 13 over 3 s. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/13-surge-then-consumer-loss-then-slow-documents/summary.json) | A 103/124, B 23/26. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/13-surge-then-consumer-loss-then-slow-documents/summary.json) |
| C→A→B | Like A→B | A 33/74, B 8/16; 21 over 3 s. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/14-consumer-loss-then-slow-documents-then-surge/summary.json) | A 42/74 [19], B 11/16 [4]. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/14-consumer-loss-then-slow-documents-then-surge/summary.json) |
| C→B→A | Overload, A late | A 68/98, B 14/22; 13 over 3 s. [**Not met**](submission_evidence/use_case_7/matrix-unprotected/15-consumer-loss-then-surge-then-slow-documents/summary.json) | A 77/98 [25], B 19/22 [6]. [Met](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/15-consumer-loss-then-surge-then-slow-documents/summary.json) |

The unprotected service meets the case in 5 of 16 schedules: every schedule that includes slow-documents fails. The cause is progressive collapse. Each document holds a runner slot for about 3.3 s, all 8 slots fill (`peak_ai_worker_active: 8`), later arrivals are refused (`runner_rejections`), and those that do run finish after 3 s. Surge and consumer-loss alone never hurt the answers. Surge comes in under capacity, as noted in Section 3. My prediction for B→A and the triples was only partly right: they fail on timing, but Alpha's share stays above 25% everywhere except A→B and A→B→C.

Both protected chains meet every requirement in all 16 schedules. The first chain's numbers are in Section 6 and in [`check_results.jsonl`](submission_evidence/use_case_7/analysis/check_results.jsonl).

One result surprised me. Under slow-documents, every document that arrived after 5 s was degraded. In [01-slow-documents](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/01-slow-documents/observations.jsonl), the 28 fresh answers are 15 quick tasks plus 13 documents that arrived before 5 s; the other 32 documents were degraded. A document now takes about 3.3 s, so no 0.8 s attempt can finish it. Arrivals end at 19.67 s, before the 25 s recovery, so no document submitted during the fault ever gets a fresh answer. The case is met only because about 30% of the work is quick tasks and the fault starts after some documents have already finished.

## 6. Protection order

The first `--mitigation` flag is the outermost layer.

Final chain: `--mitigation deadline --mitigation degrade --mitigation retry --mitigation bulkhead --mitigation attempt-timeout`

1. **deadline (3 s)** wraps everything and fails a request whose time since arrival exceeds 3 s.
2. **degrade** turns any non-permanent failure from inside into an explicit `degraded` answer, so a failed request still finishes on time with reduced guidance.
3. **retry** allows up to 3 attempts with a fixed 0.2 s backoff, each on the next runner. It retries dependency errors, timeouts, overload refusals and open-breaker refusals.
4. **bulkhead** gives document tasks and quick tasks 4 slots each (`workers // 2`), with no waiting line. When a pool is full it refuses at once with OVERLOAD.
5. **attempt-timeout (0.8 s)** limits each worker attempt. With `--cancel-remote on`, the worker is told to stop.

The timer that expires first is always the 0.8 s attempt timeout. A normal computation finishes in at most 0.36 s, while a slow document takes about 3.3 s. Three attempts and two backoffs total at most 3 × 0.8 + 2 × 0.2 = 2.8 s, so the 3 s deadline never fired: the slowest reply in every protected run is 2.8 s. Four attempts would need 3.8 s, so I kept `--max-attempts 3`. Jitter is off to keep runs repeatable. A real service would want jitter so that retries don't line up. The lab's attempt timeout covers the whole attempt; a real client would also need a separate, shorter timeout for opening the connection, which the lab does not simulate.

What stays held while retry waits depends on the order:

- **First chain** (`deadline, degrade, bulkhead, retry, attempt-timeout`): the bulkhead is outside retry. A request takes a pool slot once and keeps it through every attempt and both 0.2 s backoff waits, up to 2.8 s. Under slow-documents, one document can tie up a document slot for its whole retry sequence.
- **Final chain**: retry is outside the bulkhead. The slot is released after each attempt, so the request holds no pool slot during the backoff, though the deadline keeps counting.

The counts show this. In the first chain, bulkhead entries equal the offered requests (60 in A, 150 in B). In the final chain they equal offered requests plus retries (60 + 66 = 126 in A, 150 + 14 = 164 in B), because every attempt enters the pool again.

The first chain had bulkhead outside retry (`deadline, degrade, bulkhead, retry, attempt-timeout`). I tested the swapped order on the full 16-schedule matrix. That covers the ordered pairs A→B and B→A and all six triples, with every other flag unchanged.

| Schedule | Alpha fresh (first → final) | Beta fresh | Worker starts | Retries | Bulkhead entries |
| --- | --- | --- | --- | --- | --- |
| B (surge) | 114 → 124 | 26 → 26 | 140 → 150 | 0 → 14 | 150 → 164 |
| A (slow docs) | 22 → 22 | 6 → 6 | 85 → 89 | 46 → 66 | 60 → 126 |
| A→B | 32 → 34 | 12 → 12 | 104 → 114 | 51 → 156 | 120 → 276 |
| B→A | 66 → 70 | 17 → 17 | 126 → 137 | 36 → 141 | 150 → 291 |
| C→B | 90 → 98 | 22 → 22 | 112 → 120 | 0 → 11 | 120 → 131 |
| A→C→B | 30 → 32 | 10 → 10 | 97 → 108 | 52 → 103 | 90 → 193 |
| B→C→A | 95 → 103 | 23 → 23 | 142 → 152 | 16 → 61 | 150 → 211 |
| C→A→B | 40 → 42 | 11 → 11 | 91 → 98 | 36 → 84 | 90 → 174 |
| C→B→A | 71 → 77 | 19 → 19 | 114 → 122 | 16 → 58 | 120 → 178 |

Evidence: [matrix-protected](submission_evidence/use_case_7/matrix-protected/) and [matrix-retry-outside-bulkhead](submission_evidence/use_case_7/matrix-retry-outside-bulkhead/), using each child's `summary.json` → `counts`.

- **With bulkhead outside retry**, a full pool refuses the request once and the refusal goes straight out to degrade. Retry only sees attempt timeouts and worker errors from inside the pool.
- **With retry outside the bulkhead**, the OVERLOAD refusal counts as retryable. The request tries again 0.2 s later on another runner and often finds a free slot.
- **Effect on results:** Alpha's fresh count was the same or higher in every schedule, and Beta's was unchanged. Neither chain queues requests.
- **Cost:** more retries and worker starts. Under slow-documents, many of those retries are wasted: a slow document times out again on every runner, so for A, 66 retries produced no extra fresh answers.
- **Retry-generated demand (Thundering Herds):** in B→A, retries nearly doubled the admissions the bulkhead had to handle (150 → 291) while offered demand stayed at 150. The surge is outside demand; the extra bulkhead entries are demand the service created itself. Three attempts and the 3 s deadline keep that extra load bounded.

I kept the swapped order because it gives more fresh answers within the same time limit and the same resources. Most of the gain comes from sending a refused request to another runner. A real load balancer that picks the least busy worker would usually do that without a retry, so in a real service the order would likely matter less (a prediction). Section 8 notes the waste.

## 7. Recovery and streaming investigation

I investigated compaction and retention (Reprocessing and replay), state recovery after reader failure (State and stream-table duality), and late events (out-of-sequence events). I also ran broker problems as extra probes.

**Compaction and retention**

| Setting | Retained records | Rebuilt `replay-memory` view |
| --- | --- | --- |
| Compaction on, 120 s retention (final) | 9; 54 removed; `source_complete: false` | 9 keys, catalog version 10003 deleted |
| [Compaction off](submission_evidence/use_case_7/run-stream-compaction-off/summary.json) | 63; `source_complete: true` | Same |
| [Compaction on, 10 s retention](submission_evidence/use_case_7/run-stream-retention-10s/summary.json) | 0; 63 removed | 0 records, no deletion. This **fails** the rebuilt-view requirement. |

In this lab the withdrawal is stored as a record with `deleted: true` and a version. Compaction keeps the latest record for each key, so it keeps that deletion record, and the rebuild cannot bring the policy back. Retention is different: it deletes by age, and 10 s removed the deletion along with everything else. Retention has to be longer than the time until any rebuild, and 120 s covers this 60 s run.

This is a difference from a real broker. In Kafka, a compacted topic marks a deletion with a tombstone record, and the broker removes even tombstones after a configured delay. A rebuild started after that delay could miss the withdrawal, so a real service would need that delay to be longer than its longest rebuild window (a prediction; the lab has a single simulated broker and keeps the deletion record for the whole run).

The optional counting reader would need every event, which compaction removes by design (`source_complete: false`). It would need compaction off and the full history, which is why I did not select one.

**State recovery after reader failure (`consumer-loss`)**

The matrix uses the lab default `--state-recovery changelog`.

| Run | Crash at | Recovery | Live knowledge view | Deletion kept? |
| --- | --- | --- | --- | --- |
| [no recovery](submission_evidence/use_case_7/run-stream-loss-no-recovery/state.sqlite3) | 5 s | none | 9 keys | Yes |
| [external state](submission_evidence/use_case_7/run-stream-loss-external-state/state.sqlite3) | 5 s | external store | 9 keys | Yes |
| [no recovery](submission_evidence/use_case_7/run-stream-loss-20s-no-recovery/state.sqlite3) (targeted) | 20 s | none | 1 key, no catalog record | **No (fails)** |
| [changelog](submission_evidence/use_case_7/run-stream-loss-20s-changelog/state.sqlite3) (targeted) | 20 s | changelog | 9 keys, version 10003 deleted | Yes |

The 5 s crash hid the problem. Every key received a newer event after the reader came back, so the view looked complete even with no recovery. I added the 20 s crash so that the withdrawal (processed at 18.22 s) is already in the view when it is lost. Without recovery, the reader resumes from its saved position after the withdrawal, so it never rereads it. The live view loses the deletion while the rebuilt view still has it.

This is the delivery versus processing point: a saved position records what was read, not the state that reading produced. The `changelog` option matches the stream-table duality idea from the outline: the reader's table is restored from a log of its own changes, much as Kafka Streams restores a state store from its changelog topic. The 20 s crash starts outside the standard 5/10/15 s schedule, so it is an extra probe, not an assessed run.

In a real policy assistant, the AI model would look up the policy list before answering. In the no-recovery case, a lookup after 20 s would find no catalog record at all. If the service then fell back to an older copy, it could answer from the withdrawn policy (a prediction; the lab's worker never reads the view).

In the matrix consumer-loss runs, the withdrawal was published at about 18.1 s but processed only at 25.02–25.22 s, after the readers came back. Published is not the same as processed.

**Late events (`late-events`)**

- [Fault at 5 s](submission_evidence/use_case_7/run-stream-late-events/summary.json): 15 messages were delayed, but none was a policy event, so this run did not test policy ordering.
- [Fault at 1 s](submission_evidence/use_case_7/run-stream-late-events-1s/events.jsonl), a targeted extra probe outside the standard schedule: 20 messages were delayed.
  - `policy:1` (version 10001) was delayed from 2 s, so the reader processed `policy:2` (10002) at 8.22 s and then `policy:1` at 10.12 s.
  - The withdrawal was delayed to 26.12 s. That is still within 30 s, but it is the second-latest processing time I saw.
  - The final live and rebuilt records are both version 10003, deleted.
  - The event log marks the late `policy:1` as `applied`. The reader itself skips any update older than the stored version: see the supplied messaging plugin, `week06/messaging_streaming.py` lines 534–542 in the course repository, which the lab imports. The summary counts 14 ignored stale updates, compared with 13 at 5 s.
  - So an older event cannot overwrite a newer one or the deletion, as long as the deletion record is still present.

**Broker problems (extra probes)**

- [broker-outage@5s](submission_evidence/use_case_7/run-msg-direct-requests-broker-outage/summary.json) with direct requests: the outbox held up to 47 events, and they were published after recovery. The withdrawal was processed at 26.22 s.
- [replica-lag@5s](submission_evidence/use_case_7/run-extra-replica-lag/summary.json): the broker refused 4710 publish attempts because `producer_acks: all` needs 2 in-sync copies. The outbox kept retrying, and the withdrawal was processed at 25.32 s.
- In both runs answers were unaffected (60/60 fresh), because events are sent after the answer is saved and the caller does not wait for them.

## 8. Recommendation and limitations

Final configuration, with the output path shortened:

```
python final_project/distributed_ai_lab.py matrix --use-case 7 --duration 60s --recover-at 25s \
  --runners 4 --runner-capacity 2 --workers 8 \
  --messaging-streaming STREAM --messaging-use events --event-use knowledge \
  --outbox on --inbox on --compaction on --retention 120s --replay on --cancel-remote on \
  --mitigation deadline --mitigation degrade --mitigation retry --mitigation bulkhead --mitigation attempt-timeout \
  --deadline 3s --attempt-timeout 800ms --max-attempts 3 --backoff fixed --jitter off \
  --problems slow-documents surge consumer-loss --fault-spacing 5s \
  --output final_project/submission_evidence/use_case_7/matrix-retry-outside-bulkhead
```

Storage stays at the case defaults (DIRECTORY, DIRECTORY_TIER, ACK_QUORUM, STATE, and the rest), and state recovery stays at the default `changelog`.

With this configuration, every fixed requirement in Section 1 is **met** in all 16 schedules. Three probes fail a requirement, and I did not use any of those settings in the final configuration:

- 10 s retention: no rebuilt view.
- No state recovery with a 20 s crash: the live deletion is lost.
- Requests carried on the stream during a broker outage: Beta 2/10.

Limitations and open problems:

- During slow-documents, fresh answers depend on quick tasks and on documents that arrived before the fault. With more document work, or a fault from time 0, the 25% target would fail. The attempt timeout cannot rescue a document that always takes 3.3 s.
- Retrying slow documents wastes worker time, as Section 6 shows. Not retrying document timeouts, or adding a circuit breaker, might save that work. I did not test either, so this is a prediction.
- Beta's protection comes from its low volume and from round-robin runner selection. Neither the bulkhead nor DIRECTORY placement reserves AI capacity for a department. If Beta's traffic were as heavy as Alpha's, or worker choice were not round robin, this result could change.
- The withdrawal deadline holds because every reader or broker fault ends at 25 s. After recovery, the withdrawal took 0.02 s to 1.22 s to process (latest 26.22 s). A reader or broker outage that ended only a few seconds later would miss the 30 s deadline with any stream setting I tested.
- Storage RPCs cost no simulated time, so DIRECTORY's roughly 7 times higher RPC count does not show up as latency.
- The fixed answers cannot show that a model used the current policy, and the deterministic seed means each result is a single sample.

When I would choose differently:

- If no rebuild were required, DIRECT or QUEUE events would be simpler.
- If a counting reader were added, compaction would have to be off.
- If Beta needed guaranteed capacity, I would want separate capacity per department. Examples are a cell per department, or a bulkhead keyed by department instead of task type. The lab cannot deploy either, so this is a design argument, not a measured result.

What a real service would change (predictions, based on `REAL_AI_SERVICES.md`):

- A load balancer would pick the least busy worker, so fewer requests would be refused only because of the lab's fixed rotation.
- Real document summaries take longer than chat replies even without a fault, so separating the two task types matters more than these runs show.
- A retry would produce a different answer, so the service would need to return the first saved answer for a repeated request.

## 9. Individual contribution and sources

I chose case 7 and its three matrix problems. I ran every experiment from the course checkout at the commit above with my system Python, saving output directly into this repository's evidence folder: 69 runs in total.

- 3 full matrices (48 runs): unprotected, first chain, swapped chain.
- 3 storage probes: `run-storage-hash-mod`, `run-storage-forward`, `run-storage-ack-all`.
- 6 messaging probes: `run-msg-events-direct`, `run-msg-events-queue`, and direct-versus-stream requests under surge and under broker outage.
- 8 stream probes: compaction off, 10 s retention, four state-recovery runs, and late events at 5 s and 1 s.
- 4 extra problem probes: AI worker unavailable with and without protections, rate limit under surge then slow documents, and broker replica lag.

I wrote the read-only checker [`analysis/check_case7.py`](submission_evidence/use_case_7/analysis/check_case7.py). For each run it reads `observations.jsonl`, `events.jsonl`, `config.json` and `state.sqlite3`, and computes:

- per-department fresh counts against the 25% minimum;
- late and pending replies;
- the withdrawal processing time;
- the live and rebuilt catalog records.

Its output for all 69 runs is [`analysis/check_results.jsonl`](submission_evidence/use_case_7/analysis/check_results.jsonl). No application code was changed.

Sources:

- Course repository at commit `288d483`: `final_project/README.md`, `final_project/use_cases/use_case_7.md`, `final_project/LAB_REFERENCE.md`, `final_project/TERMINOLOGY.md`, `final_project/REAL_AI_SERVICES.md`, `final_project/REPORT_TEMPLATE.md`, and the supplied plugin `week06/messaging_streaming.py` (knowledge reader version check).
- Resilience study guide: Timeouts and Progressive Collapse (Section 4, problem A; Section 6); Five ways to handle too much work and Thundering Herds (problem B; surge comparison); When retries are appropriate (AI worker unavailable probe); Bulkheads and Graceful degradation (Section 6); Temporal decoupling and Transactional outbox (broker probes); Delivery vs processing and Message replay (Section 7).
- Messaging and streaming outline: State and Stream-Table Duality; Time Windows and Out-of-Sequence Events; Replication, Produce Requests and Fetch Requests (Section 7).
- Complete evidence: [`submission_evidence/use_case_7/`](submission_evidence/use_case_7/).
