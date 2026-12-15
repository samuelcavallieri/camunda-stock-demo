# Stock reservation with Camunda 8 and Python

This project demonstrates how a BPMN process and a Python worker coordinate a stock reservation for a single order.

## Example order

An order requests two laptops. If five are available, the worker reserves two, leaving three, and returns a reservation ID. If only one is available, the order is rejected and the stock count stays unchanged.

## How the parts fit together

1. The BPMN diagram defines the steps and possible outcomes of an order.
2. Camunda runs the process. When it reaches **Reserve stock**, it creates a job and waits for its outcome.
3. A Python worker requests the job, checks inventory, and reports the result to Camunda.
4. Camunda follows the corresponding path to **Order confirmed** or **Order rejected**.

A temporary inventory outage should trigger a retry. If the worker stops after saving a reservation, processing the same order again should leave the stock count unchanged.

## Build plan

- [x] Define the workflow and expected outcomes.
- [x] Start Camunda 8 locally with Docker Compose and open Operate.
- [x] Deploy the BPMN model and inspect a waiting job.
- [x] Connect a Python worker and verify the inventory change.
- [x] Demonstrate rejection, retries, and recovery after a worker restart.

## 1. Start Camunda

Use Docker Desktop and Python 3.11+ on macOS. Run all commands from the repository root.

```sh
docker compose up -d
curl --retry 60 --retry-connrefused --retry-delay 2 -fsS http://localhost:8080/v2/topology
```

Open [Operate](http://localhost:8080/operate/) with **demo / demo**. The dashboard starts empty. The engine runs workflows and Operate shows their history. This single-node setup uses embedded H2 for the history view. The REST API has no authentication and the port is bound to localhost for this exercise.

## 2. Deploy the diagram and start an order

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python demo.py deploy
.venv/bin/python demo.py order 2 --id first-demo
```

Deploying registers a workflow definition. Starting an order creates a separate instance of that definition. In Operate, open **Stock reservation** and select the printed instance key. Before the worker starts, **Reserve stock** stays active. Its job type is `reserve-stock`. The history view may take a few seconds to update.

## 3. Run the Python worker

Keep this running in a second terminal at the repository root.

```sh
.venv/bin/python worker.py
```

In the first terminal, check the inventory and submit another order.

```sh
.venv/bin/python inventory.py
.venv/bin/python demo.py order 10
```

On a fresh database, first-demo leaves three laptops. Compare the reservation ID in SQLite with the process variables in Operate. The second order reaches **Order rejected** via the interrupting error boundary event and leaves three laptops. Submitting first-demo again with the same quantity creates a new process instance but reuses the reservation.

## 4. Rehearse failures

Stop the normal worker with Ctrl+C. Run only one worker at a time. Each flag affects every job this worker receives. Use the first terminal to submit orders and the second to switch workers.

| Worker command | Order command | Expected result |
| --- | --- | --- |
| `.venv/bin/python worker.py --failures 2` | `.venv/bin/python demo.py order 1` | Two five-second delays, then confirmation |
| `.venv/bin/python worker.py --crash` | `.venv/bin/python demo.py order 1` | Exit 42 after saving. Inspect inventory, restart normally and compare the ID and balance |
| `.venv/bin/python worker.py --failures 3` | `.venv/bin/python demo.py order 1` | Incident after three failed attempts. Restart normally and retry the incident in Operate |

Use fresh orders and enough inventory. Run the crash case with the normal worker restarted **without** flags. Once the 15-second job lease expires, look for **reused** in the terminal. A timeout allows redelivery without consuming a retry. An explicit failure decrements retries. Only the demo flags inject outages and exits.

## Checks

Run `.venv/bin/python -m unittest -v` for isolated inventory tests. For the full exercise, deploy the model, stop the interactive worker and make sure there are no waiting jobs. Run `.venv/bin/python check_demo.py` against the default local cluster. It launches its own workers and uses temporary stock. It creates real history in Operate, including a deliberate incident. Cancel that test instance in Operate when done. Retrying it with a normal worker would use your regular inventory. A forced exit can produce Python resource cleanup warnings.

## Design decisions

**Why Python?** The business logic fits in a small function and Python ships with SQLite and a test runner. The official SDK handles job polling and completion. A synchronous handler runs in a thread so database calls do not block the SDK event loop. Processing one job at a time makes logs easy to follow but limits throughput.

**Why one service task?** Checking stock and writing the reservation belong in the same transaction. Splitting them across two jobs would allow another order to take the last unit between steps. The error boundary event shows what the process does when this operation cannot fulfill the order. A gateway would also work if the inventory API returned a decision instead of raising a business error.

**What can fail?** A shortage takes the rejection branch. A temporary outage stays at the same task and consumes the retry budget. Invalid data or a conflicting order ID goes straight to an incident. For unexpected handler exceptions the SDK reports a job failure and decrements retries. An incident requires an operator to address the cause and retry or cancel the instance.

**What if the worker disappears?** SQLite and Camunda commit independently. A crash before the inventory commit rolls back local changes. A crash after it can leave Camunda waiting for completion. On redelivery the worker looks up the order ID and returns the saved reservation. The ID, stock change and reservation share a transaction. This protects the inventory effect even when delivery happens twice. It assumes one immutable reservation per order, on one shared database. It does not prevent duplicate process instances.

**What would change in production?** Use a shared inventory service with transactional deduplication, a key per order line and revision, and an expiry or release policy. Remove fault injection. Secure the API with TLS and authentication, use a resilient cluster with backups, monitor incidents and job age, and tune concurrency, leases and backoff with jitter using measured latency. Add reconciliation for reservations whose processes were canceled.

## Stop and resume

Stop the worker with Ctrl+C and run `docker compose stop`. Run `docker compose up -d` and restart the worker to resume. Volumes retain workflow history. SQLite keeps stock in `data/stock.db`. For a fresh rehearsal, use a new database path such as `STOCK_DB=data/rehearsal.db` for both worker and inventory commands, only after finishing old jobs.

See [the interview walkthrough](INTERVIEW.md), [Camunda's Docker Compose guide](https://docs.camunda.io/docs/8.9/self-managed/quickstart/developer-quickstart/docker-compose/) and [Python job workers](https://docs.camunda.io/docs/apis-tools/python-sdk/job-workers/).
