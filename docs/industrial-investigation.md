# Synthetic industrial investigation (M4 in progress)

A deterministic, offline-template report queries a synthetic device and a bounded half-open window, combines bearing temperature and running state, and cites the source records. The `example-1.0` demonstration rule requires six consecutive one-second samples above 80 degC while running. The rule and manuals are fictional; an observation or hypothesis is not a confirmed root cause or repair instruction. Reports explicitly mark human review pending.

The service distinguishes empty results, inconsistent query context and query failure; it reports missing seconds, truncation and stale/non-good source flags. Stale historical records can support an observation of their historical window, not a claim about the current state. Toy window rules flag isolated temperature spikes (over 30 degC relative to both neighbors) and eight identical temperature samples while running as data-quality candidates. They do not establish actual sensor failure; step changes, missing state, bad source quality and window boundaries limit interpretation. They do not identify offline causes or validate semantic support. Exact citation existence, equipment, window and raw delivery are covered by a local database integration test, not expert review.

With the synthetic database running, run:

```bash
python -m industrial_mvp.investigation --scenario sustained --equipment P-101 --start 2026-01-01T00:00:00Z --end 2026-01-01T00:00:12Z
```

This requires previously ingested synthetic data for that scenario. `industrial_mvp.mcp_server` separately exposes get_equipment, query_metrics, get_anomaly_events, retrieve_manual and search_work_orders via local MCP stdio. The bounded anomaly tool returns synthetic quality findings and unconfirmed hypotheses with record references; graph-side comparison checks the two queries agree using the same rule implementation. A failed tool is explicit, and an inconsistent result withholds the device hypothesis. This is not independent diagnosis validation. These use the development database credentials; they are a read-only *tool interface*, not database-level access control. The separate `industrial_mvp.investigation_graph` workflow invokes these tools through local stdio MCP and feeds validated responses to the deterministic report. The manual must match the local synthetic fixture, and its text remains untrusted data. The `industrial_app.py` UI saves a report and provides simulated human review and local mock tasks through the separate review service. The graph calls the historical lookup with the 30 days before the investigation window; it displays the fictional observation, source, fixture-assigned fictional timestamp and query window. It distinguishes tool failure, no device records and no records in the window. Fixture matching rejects unexpected records; the historical observation is separate from current evidence and does not confirm a cause. This is not real authentication or a real work-order system.

2026-11-15: full local verification with MQTT, OPC UA, MCP and database integration enabled ran 69 tests without skips or failures. Those results demonstrate the synthetic implementation and do not establish real equipment accuracy.


## Local demonstration and verification

With Docker Desktop running, start services with `docker compose -f infra/compose.yaml up -d`. For an existing database created before review was added, run `docker compose -f infra/compose.yaml exec -T timescaledb psql -U industrial -d industrial -v ON_ERROR_STOP=1 < infra/migrations/002_review.sql`. New database volumes apply both init scripts automatically. Start the MQTT consumer, publish the `sustained` synthetic scenario, wait until it is ingested, then run `streamlit run industrial_app.py`. Select P-101 and the default window, inspect report and sources, explicitly accept/modify/return, and optionally complete the mock task with a synthetic outcome. The original `app.py` remains available.

Each simulated review has a unique request key; an exact retry returns the same mock task, and a conflicting retry fails. The reviewed report is stored unchanged with a hash; the database stores the actual decision and a simulated reviewer separately. The UI currently keeps the selected report in session state; durable report browsing and production authentication are not implemented.

On 2026-11-15, a full run with `INDUSTRIAL_TEST_MQTT=1 INDUSTRIAL_TEST_OPCUA=1 INDUSTRIAL_TEST_DSN=... python -B scripts/verify.py` executed 77 tests with no skips or failures, including actual local MCP stdio, LangGraph, TimescaleDB, Streamlit AppTest, review idempotency and mock task completion. A later local MQTT simulation verified uncached publisher-disconnect samples remain missing, and a real stdio MCP test rejected a wrong-model manual. Broader OPC UA scenarios, independent evaluation and expert review remain open.

The UI displays computed data-quality candidates separately from device hypotheses; affected samples cannot support the temperature-duration hypothesis. A separate test covers coexistence of a device candidate and a quality issue. The rules are synthetic and should not be used as engineering limits.

The synthetic SVG trend draws separate line segments when measurements are more than 1.5 seconds apart and retains individual markers; it does not interpolate across a missing interval. The title includes the selected half-open UTC window.

For the shorter local setup and six preloaded demo scenarios, see [Chinese quickstart](quickstart-zh.md). The start script keeps containers running after the UI exits; stop them explicitly when not needed.
