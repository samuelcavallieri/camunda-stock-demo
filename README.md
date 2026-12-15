# Stock reservation with Camunda 8 and Python

This project will demonstrate how a BPMN process and a Python worker coordinate a stock reservation for a single order.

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
- [ ] Start Camunda 8 locally with Docker Compose and open Operate.
- [ ] Deploy the BPMN model and inspect a waiting job.
- [ ] Connect a Python worker and verify the inventory change.
- [ ] Demonstrate rejection, retries, and recovery after a worker restart.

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

On a fresh database, first-demo leaves three laptops. Compare the reservation ID in SQLite with the process variables in Operate. The second order reaches **Order rejected** via the interrupting error boundary event and leaves three laptops. Repeating the first command from step 2 that submits first-demo creates a new process instance but reuses the reservation.

## 4. Rehearse failures

Stop the normal worker with Ctrl+C. Run only one worker at a time. Each flag affects every job this worker receives. Use the first terminal to submit orders and the second to switch workers.

| Worker command | Order command | Expected result |
| --- | --- | --- |
| `.venv/bin/python worker.py --failures 2` | `.venv/bin/python demo.py order 1` | Two five-second delays, then confirmation |
| `.venv/bin/python worker.py --crash` | `.venv/bin/python demo.py order 1` | Exit 42 after saving. Inspect inventory, restart normally and compare the ID and balance |
| `.venv/bin/python worker.py --failures 3` | `.venv/bin/python demo.py order 1` | Incident after three failed attempts. Restart normally and retry the incident in Operate |

Use fresh orders and enough inventory. Run the crash case with the normal worker restarted **without** flags. Once the 15-second job lease expires, look for **reused** in the terminal. A timeout allows redelivery without consuming a retry. An explicit failure decrements retries. Only the demo flags inject outages and exits.
