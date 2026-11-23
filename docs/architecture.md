# Architecture

The README contains the canonical current-versus-target Mermaid diagram. An isolated synthetic Isolation Forest experiment has been trained and evaluated but failed its event-detection objective; a separate bounded synthetic preview has been exercised on two synthetic inputs but remains experimental, and neither experiment nor preview is connected to the industrial investigation. See [experiment results](../evaluation/ml/README.md). Current: Streamlit invokes deterministic keyword overlap or optional local ONNX embedding similarity on paragraphs in local text files; source filenames and excerpts are displayed. Optionally, after explicit opt-in and with a key, the question and retrieved passages go to an OpenAI endpoint. Network errors fall back to the evidence. The system does not validate model claims or citations. Local embeddings and LangGraph branching are optional and implemented. The graph can optionally invoke an MCP stdio client to search synthetic mock work orders, while preserving document and work-order statuses separately. The demo client validates response shape and exact known mock fixtures; it does not provide general authentication or isolation. Larger-scale indexing, real-system access and in-app approval remain proposals.

## Accepted target extension 2026-11-14

[Industrial Diagnostics MVP](industrial-diagnostics-mvp.md) contains the accepted business and technical target diagrams, MQTT/OPC UA and time-series data plan, human-review loop and acceptance criteria. The current behavior described above remains the baseline; target components must be implemented and tested before being described as delivered.

## M1 delivered: offline fixture boundary

[Scene and contract](m1-scene-contract.md) defines three synthetic pumps, fictional manuals, raw and normalized lineage, six labelled scenarios, and a report example. The fixture generator feeds the local MQTT and OPC UA simulation paths. Scenario labels are not automatic detection results.

## M2 implementation in progress

The M2 MQTT adapter, normalization, TimescaleDB storage and query components have passed controlled synthetic ingestion, replay and consumer reconnect checks; uncached publisher outage samples remained absent. These checks do not prove production no-loss behavior or complete protocol coverage. See [M2 status and local instructions](m2-data-pipeline.md). They are separate from the existing UI. The local synthetic OPC UA server supports snapshot reads and subscriptions into the same data model, with source status, missing-node and reconnect tests. This is not a real equipment integration; disconnected uncached samples are not recovered. A deterministic investigation service now queries the local database and generates an unreviewed, source-linked synthetic report. A separate stdio MCP server provides read-only equipment, metric, deterministic window-candidate analysis, manual and fictional work-order history tools. LangGraph compares the rule service result with a second computation over previously fetched evidence; they share the same rules, so this is consistency checking rather than independent algorithm validation. The industrial UI also offers an optional separate mock-template or loopback local-model explanation; the mock and an earlier free-text local model call have been exercised. The UI now asks the local model to select existing report observations and retains all gaps; four synthetic cases and one simulated-service UI run were exercised with a real local model. Selection and report semantics remain unvalidated. It does not change the report, review or task. The history query uses the 30 days before the investigation window, exact known synthetic fixtures and fictional timestamps; failures and empty results remain distinct, and history is not proof of the present cause. A separate industrial Streamlit app invokes LangGraph, which calls the MCP tools; a deterministic template creates the report. Simulated human review and local mock task writing go through a separate application service. It is not connected to a real work-order system and has no real authentication or authorization.

## Local synthetic alarm history and investigation

The current-time Python publisher sends synthetic three-pump readings through local Mosquitto, the existing governed consumer and TimescaleDB. A local Python worker started by the demo script polls the database every two seconds and persists a candidate for six consecutive seconds of running temperature above the fictional 80 °C threshold. Missing, stale, bad-quality or unavailable data is shown separately; evidence includes source records and UTC window. Closing the browser does not stop the worker while the script and computer remain running. The page lists episodes, records simulated acknowledgement, and opens the investigation with device and time. It does not backfill worker downtime, send notifications, provide real identity, create tasks or control devices. See [the walkthrough](mqtt-docker-alarm-zh.md).

## Synthetic quality and evaluation

The report computes versioned spike and constant-reading quality candidates from queried samples without trusting injected scenario labels; source IDs remain attached and candidate-affected measurements do not support the temperature rule. A six-case MQTT-to-database-to-MCP/graph evaluation is recorded in evaluation/industrial. It is a self-authored synthetic regression, not real sensor validation.


## Planned extension: synthetic ML experiment (not implemented)

```mermaid
flowchart LR
  S[Synthetic longer pump sequences] --> Q[Data quality gate]
  Q --> R[Existing deterministic rules]
  Q --> M[Planned offline anomaly model]
  R --> E[Compare findings and evaluation]
  M --> E
  E -. only if validated .-> T[Possible future read-only model result tool]
  T -. possible future .-> G[Investigation workflow and human review]
```

This is a target only. The current industrial workflow does not run a machine-learning anomaly model or LLM. Existing embedding retrieval is a separate legacy document feature. See [ML experiment plan](ml-anomaly-plan.md) for leakage prevention, quality gating, test criteria and limits.

## 2026-11-23 combined synthetic evaluation

The existing architecture was exercised in one isolated run from synthetic MQTT to MCP/LangGraph reports, actual local Ollama observation selection, and separately scripted simulated reviews/tasks. A separate Streamlit AppTest exercised the current-time alarm-to-investigation-to-local-model-to-simulated-review path. This is validation of existing boundaries, not an additional model-driven diagnostic or production deployment. See [evaluation](../evaluation/industrial/results/2026-11-23-evaluation-summary.md).

## 2026-11-23 model-selection presentation and challenge

The UI presents copied selected observations and a visible omission count, retaining original manual references, quality candidates, hypotheses and evidence gaps. Local service failure clears the previous selection and leaves the original report and review intact. A separate research-only free-text experiment exposed unsupported statements; it is not connected to the user-facing investigation. See [synthetic challenge](../evaluation/industrial/results/2026-11-23-local-model-challenge-summary.md).
