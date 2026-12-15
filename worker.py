import argparse
import os
from functools import partial
import asyncio

from camunda_orchestration_sdk import CamundaAsyncClient, JobError, JobFailure, WorkerConfig

from inventory import OutOfStock, reserve


def handle(job, *, failures=0, crash=False):
    order = job.variables.to_dict()
    order_id = order.get("orderId")
    # Demo only. The BPMN task starts with three attempts.
    if 3 - job.retries < failures:
        print(order_id, "inventory offline, attempts left:", job.retries - 1, flush=True)
        raise JobFailure(message="Inventory unavailable", retry_back_off=5000)
    try:
        reservation, created = reserve(order_id, order.get("sku"), order.get("quantity"))
    except OutOfStock as error:
        print(order_id, "rejected:", error, flush=True)
        raise JobError(error_code="OUT_OF_STOCK", message=str(error)) from error
    except ValueError as error:
        raise JobFailure(message=str(error), retries=0) from error

    print(order_id, "created" if created else "reused", reservation, flush=True)
    if crash and created:
        print("Stopping after commit and before job completion", flush=True)
        os._exit(42)
    return {"reservationId": reservation, "status": "CONFIRMED"}


async def main(options):
    async with CamundaAsyncClient() as client:
        client.create_job_worker(
            config=WorkerConfig(job_type="reserve-stock", worker_name="stock-worker",
                                job_timeout_milliseconds=15000, max_concurrent_jobs=1),
            callback=partial(handle, failures=options.failures, crash=options.crash),
            execution_strategy="thread",
        )
        await client.run_workers()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--failures", type=int, choices=range(4), default=0,
                        help="Simulate an outage for the first N attempts of each job")
    parser.add_argument("--crash", action="store_true",
                        help="Exit after committing a new reservation")
    try:
        asyncio.run(main(parser.parse_args()))
    except KeyboardInterrupt:
        pass
