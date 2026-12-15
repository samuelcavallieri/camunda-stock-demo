# Live walkthrough

## Start with a waiting order

“I have five laptops and an order for two. Before I start the worker, I want to show you where the order waits.”

Use the README setup on a fresh inventory. Show the active task in Operate and the matching job type in stock.bpmn and worker.py. Explain that the engine persists the waiting state. The worker can join later.

## Show a real change

Start the worker. Compare the reservation ID in Operate with the output of inventory.py.

“The stock dropped from five to three. If I submit the same order ID again, Camunda creates another instance, but the worker returns the same reservation. Let's check the balance.”

Repeat the order with the same ID and quantity. Then request ten laptops with a new ID. Show the rejected end event. Both instances finish, with different business outcomes.

## Explain the failure window

“Suppose the database commits and the worker stops before reporting success. How would a second worker know that the order was already reserved?”

Stop the worker, follow the crash example in the README, and compare the reservation ID and balance before and after restarting. Show the lookup and transaction in inventory.py. The job lease can expire while another worker is still running. The transaction protects against concurrent delivery too.

## Close with the trade-off

“The workflow shows the business outcome. The retry policy deals with a temporary outage. If the outage lasts too long, the incident tells an operator where to intervene. For production I would move the reservation guarantee into the shared inventory service, so every worker sees the same committed result.”

If time is short, show the existing incident from the integration check and explain why a technical outage must never be interpreted as a stock shortage.
