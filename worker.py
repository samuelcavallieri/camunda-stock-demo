import asyncio

from camunda_orchestration_sdk import CamundaAsyncClient, JobError, JobFailure, WorkerConfig

from inventory import OutOfStock, reserve


def handle(job):
    order = job.variables.to_dict()
    order_id = order.get("orderId")
    try:
        reservation, created = reserve(order_id, order.get("sku"), order.get("quantity"))
    except OutOfStock as error:
        print(order_id, "rejected:", error, flush=True)
        raise JobError(error_code="OUT_OF_STOCK", message=str(error)) from error
    except ValueError as error:
        raise JobFailure(message=str(error), retries=0) from error

    print(order_id, "created" if created else "reused", reservation, flush=True)
    return {"reservationId": reservation, "status": "CONFIRMED"}


async def main():
    async with CamundaAsyncClient() as client:
        client.create_job_worker(
            config=WorkerConfig(job_type="reserve-stock", worker_name="stock-worker",
                                job_timeout_milliseconds=15000, max_concurrent_jobs=1),
            callback=handle, execution_strategy="thread",
        )
        await client.run_workers()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
