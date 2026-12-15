"""Deploy the workflow or submit an order to the local cluster."""
import argparse
import uuid
from pathlib import Path

from camunda_orchestration_sdk import CamundaClient, ProcessCreationById, ProcessDefinitionId
from camunda_orchestration_sdk.models import ProcessInstanceCreationInstructionByIdVariables as Variables


def start(client, order_id, quantity):
    variables = {"orderId": order_id, "sku": "LAPTOP", "quantity": quantity}
    result = client.create_process_instance(data=ProcessCreationById(
        process_definition_id=ProcessDefinitionId("stock-reservation"),
        variables=Variables.from_dict(variables),
    ))
    return str(result.process_instance_key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("deploy")
    order = commands.add_parser("order")
    order.add_argument("quantity", type=int)
    order.add_argument("--id", default=uuid.uuid4().hex)
    args = parser.parse_args()
    with CamundaClient() as client:
        if args.command == "deploy":
            model = Path(__file__).with_name("stock.bpmn")
            print("Deployment:", client.deploy_resources_from_files([str(model)]).deployment_key)
        else:
            print("Order:", args.id, "Instance:", start(client, args.id, args.quantity))
