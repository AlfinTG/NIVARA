# 10 Demo & Pitch

*Nivara: demo workflow, judge-facing innovation and presentation outline*

## 1. The one-line pitch
**Nivara finds why complaints keep coming back, tells officers what to fix, and proves whether the fix worked.**

Tagline: *Fix the cause, not just the complaint.*

## 2. Story for judges
1. **Problem:** the same complaint returns because tickets are closed, not fixed.
2. **Gap:** existing channels handle tickets one by one; nobody sees the pattern or checks whether closure held.
3. **Insight:** group complaints, measure resolution quality, find the likely cause.
4. **Solution:** Nivara's loop: detect, explain, recommend, track.
5. **Proof:** a live run that finds planted patterns, then a before and after view for a completed action.
6. **Responsibility:** advisory only, redacted, audited.

## 3. What is genuinely different (say this, with evidence)
- Works on **clusters and recurrence**, not single-ticket labels.
- Detects **closed but returned** complaints (fake closure).
- Closes the loop with **intervention tracking and before and after repeat rate**.
- **Explainable:** every hypothesis shows the complaints behind it.
- **Safe by design:** redaction first, human review, audit log, no person-level scoring.

Do not say: revolutionary, first of its kind, proven in the real world, or any accuracy claim on real data, or that the demo intervention caused the drop.

## 4. Five-minute demo script

| Time | Step | What to show | What to say |
|---|---|---|---|
| 0:00 | Hook | Overview queue | Every row here is a problem that keeps coming back, ranked by impact |
| 0:30 | Upload and run | Upload the sample CSV, run the pipeline | Data is redacted first, then grouped by meaning in Hindi and English |
| 1:15 | Cluster | Open the top cluster | Here are 34 complaints that are really one issue; this is the cause we suspect and these are the complaints that show it |
| 2:00 | Closed but returned | Timeline view | This was closed in two days, and returned within three weeks, so it was not fixed |
| 2:30 | Review | Accept or edit the cause | The officer decides; nothing happens automatically |
| 3:00 | Intervene | Create an action from a template | A preventive action, not another ticket |
| 3:30 | Result | Completed intervention with before and after | Repeats fell after the action; this shows association, and the pilot would test it properly. Say this is a planted effect in synthetic data (only the seeded E1 intervention has post-window data; live-created interventions remain baseline-only until new data arrives). |
| 4:15 | Alerts and map | Spike alert, ward map and table view | We catch new problems early and show where |
| 4:40 | Trust | Audit log, LLM-off fallback | Every AI output is logged; the system works without an external model |
| 5:00 | Close | Metrics page | The five success measures from the brief |

Numbers in the script are placeholders: replace them with what the seeded data actually shows.

## 5. Demo setup checklist
- Seed database loaded and tested the same day.
- Three accounts ready (officer, supervisor, admin).
- Precomputed embeddings and cached cluster results so the demo does not wait on a model.
- Gemini key set, and a tested switch to the rule-based fallback.
- Browser zoom and window sized for a projector; Hindi font verified.
- Screen recording of the full demo as a backup.
- Offline copy of slides and screenshots.

## 6. Failure plan
- If the network fails: use the local build and cached results.
- If the LLM fails: switch to the fallback and say so calmly; it is a designed feature.
- If the deployed app fails: run locally; show the recording.

## 7. Slide outline (about 10 slides)
1. Title and one-line pitch
2. The problem: tickets closed, causes untouched
3. Why existing approaches fall short (from the brief, no invented claims)
4. Nivara in one picture: detect, explain, recommend, track
5. How it works: pipeline and AI boundaries
6. Live demo (or screenshots)
7. Governance: redaction, human review, audit, no adverse action
8. Evaluation: tests, metrics, the six criteria, with real numbers and the synthetic-data note
9. Pilot plan: one department, 3 to 5 districts, 8 to 12 weeks, shadow mode
10. Limitations, future scope and thanks

## 8. Likely judge questions
- **How is this different from a classifier?** It groups causes, flags fake closures and measures outcomes.
- **Where is the data from?** Synthetic and de-identified with planted patterns; we do not claim real-world accuracy. Including the drop after the demo intervention, which the generator plants to show the mechanism.
- **Can the model make things up?** It can only choose from a fixed list, must cite real complaints, is validated, and falls back to rules.
- **Could it blame officers?** No: no person-level scoring, advisory language, full audit.
- **Does it work without an LLM?** Yes, via the rule-based adapter.
- **How would you prove value?** Shadow-mode pilot and the five measures.
- **Hindi support?** Multilingual embeddings handle Hindi and mixed text; we state the limits for dialects.
- **How does it scale?** Block-wise comparison and caching now; Postgres, worker queue and vector index later.

## 9. Submission checklist
- README with problem, architecture, setup, test results, limitations and a PS-to-feature map.
- Public repository without secrets; `.env.example` present.
- Architecture diagram and screenshots.
- Deployed link and a backup recording.
- Test and audit outputs saved in `docs/evidence/`.
- Every claim in slides traceable to the code or a saved result.
