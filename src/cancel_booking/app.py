"""
Lambda: cancel-booking
Trigger: API Gateway  DELETE /bookings/{booking_id}   (Cognito-authorized)

Cancels a CONFIRMED booking owned by the caller and releases its
seats back to AVAILABLE, again as one atomic transaction.
"""

import os

import boto3
from botocore.exceptions import ClientError

from common.db import response, user_id_from_event

dynamodb = boto3.client("dynamodb")
resource = boto3.resource("dynamodb")

TRIPS_TABLE = os.environ["TRIPS_TABLE"]
SEATS_TABLE = os.environ["SEATS_TABLE"]
BOOKINGS_TABLE = os.environ["BOOKINGS_TABLE"]

bookings_table = resource.Table(BOOKINGS_TABLE)


def lambda_handler(event, context):
    user_id = user_id_from_event(event)
    if not user_id:
        return response(401, {"error": "authentication required"})

    booking_id = (event.get("pathParameters") or {}).get("booking_id")
    if not booking_id:
        return response(400, {"error": "booking_id is required"})

    booking = bookings_table.get_item(Key={"booking_id": booking_id}).get("Item")
    if not booking:
        return response(404, {"error": "booking not found"})
    if booking["user_id"] != user_id:
        return response(403, {"error": "not your booking"})
    if booking["status"] != "CONFIRMED":
        return response(409, {"error": f"booking is already {booking['status']}"})

    trip_id = booking["trip_id"]
    seat_numbers = list(booking["seat_numbers"])
    seat_count = len(seat_numbers)

    transact_items = [
        {
            "Update": {
                "TableName": BOOKINGS_TABLE,
                "Key": {"booking_id": {"S": booking_id}},
                "ConditionExpression": "#s = :confirmed",
                "UpdateExpression": "SET #s = :cancelled",
                "ExpressionAttributeNames": {"#s": "status"},
                "ExpressionAttributeValues": {
                    ":confirmed": {"S": "CONFIRMED"},
                    ":cancelled": {"S": "CANCELLED"},
                },
            }
        },
        {
            "Update": {
                "TableName": TRIPS_TABLE,
                "Key": {"trip_id": {"S": trip_id}},
                "UpdateExpression": "ADD available_seats :n",
                "ExpressionAttributeValues": {":n": {"N": str(seat_count)}},
            }
        },
    ]

    for seat_number in seat_numbers:
        transact_items.append(
            {
                "Update": {
                    "TableName": SEATS_TABLE,
                    "Key": {"trip_id": {"S": trip_id}, "seat_number": {"S": seat_number}},
                    "UpdateExpression": "SET seat_status = :available REMOVE booking_id",
                    "ExpressionAttributeValues": {":available": {"S": "AVAILABLE"}},
                }
            }
        )

    try:
        dynamodb.transact_write_items(TransactItems=transact_items)
    except ClientError as e:
        return response(500, {"error": "cancellation failed", "detail": e.response["Error"]["Code"]})

    return response(200, {"status": "cancelled", "booking_id": booking_id})
