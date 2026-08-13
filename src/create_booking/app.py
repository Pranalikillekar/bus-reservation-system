"""
Lambda: create-booking
Trigger: API Gateway  POST /bookings   (Cognito-authorized)

Reserves one or more seats on a trip using a single DynamoDB
TransactWriteItems call, so that:
  - every requested seat flips AVAILABLE -> BOOKED only if it is
    still AVAILABLE at the moment of the transaction, and
  - the trip's available_seats counter decrements by the same
    amount, only if enough seats are still available.

If ANY condition fails (someone else grabbed a seat first, or not
enough seats remain), the WHOLE transaction rolls back — no partial
bookings and no double-booked seats, even under many concurrent
requests for the same trip.
"""

import json
import os
import uuid
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

from common.db import response, user_id_from_event
from common.validation import validate_booking_request

dynamodb = boto3.client("dynamodb")

TRIPS_TABLE = os.environ["TRIPS_TABLE"]
SEATS_TABLE = os.environ["SEATS_TABLE"]
BOOKINGS_TABLE = os.environ["BOOKINGS_TABLE"]


def lambda_handler(event, context):
    user_id = user_id_from_event(event)
    if not user_id:
        return response(401, {"error": "authentication required"})

    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return response(400, {"error": "malformed JSON body"})

    is_valid, errors = validate_booking_request(body)
    if not is_valid:
        return response(400, {"error": "validation failed", "details": errors})

    trip_id = body["trip_id"]
    seat_numbers = [str(s) for s in body["seat_numbers"]]
    seat_count = len(seat_numbers)
    booking_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    transact_items = [
        {
            "Update": {
                "TableName": TRIPS_TABLE,
                "Key": {"trip_id": {"S": trip_id}},
                "ConditionExpression": "available_seats >= :n",
                "UpdateExpression": "ADD available_seats :neg",
                "ExpressionAttributeValues": {
                    ":n": {"N": str(seat_count)},
                    ":neg": {"N": str(-seat_count)},
                },
            }
        }
    ]

    for seat_number in seat_numbers:
        transact_items.append(
            {
                "Update": {
                    "TableName": SEATS_TABLE,
                    "Key": {"trip_id": {"S": trip_id}, "seat_number": {"S": seat_number}},
                    "ConditionExpression": "seat_status = :available",
                    "UpdateExpression": "SET seat_status = :booked, booking_id = :bid",
                    "ExpressionAttributeValues": {
                        ":available": {"S": "AVAILABLE"},
                        ":booked": {"S": "BOOKED"},
                        ":bid": {"S": booking_id},
                    },
                }
            }
        )

    transact_items.append(
        {
            "Put": {
                "TableName": BOOKINGS_TABLE,
                "Item": {
                    "booking_id": {"S": booking_id},
                    "user_id": {"S": user_id},
                    "trip_id": {"S": trip_id},
                    "seat_numbers": {"SS": seat_numbers},
                    "passenger_name": {"S": body["passenger_name"]},
                    "contact": {"S": body["contact"]},
                    "status": {"S": "CONFIRMED"},
                    "created_at": {"S": now},
                },
            }
        }
    )

    try:
        dynamodb.transact_write_items(TransactItems=transact_items)
    except ClientError as e:
        if e.response["Error"]["Code"] == "TransactionCanceledException":
            return response(409, {"error": "one or more selected seats are no longer available"})
        raise

    return response(
        201,
        {
            "status": "confirmed",
            "booking_id": booking_id,
            "trip_id": trip_id,
            "seat_numbers": seat_numbers,
        },
    )
