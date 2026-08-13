"""
Lambda: search-routes
Trigger: API Gateway  GET /routes?origin=X&destination=Y&date=YYYY-MM-DD

Public endpoint (no auth) — queries trips by route + date using the
RouteDateIndex GSI so a search never has to scan the whole table,
even as the number of trips grows.
"""

import os

import boto3

from common.db import response

dynamodb = boto3.resource("dynamodb")
TRIPS_TABLE = dynamodb.Table(os.environ["TRIPS_TABLE"])


def lambda_handler(event, context):
    params = event.get("queryStringParameters") or {}
    origin = (params.get("origin") or "").strip().upper()
    destination = (params.get("destination") or "").strip().upper()
    travel_date = (params.get("date") or "").strip()

    if not origin or not destination or not travel_date:
        return response(400, {"error": "origin, destination, and date query params are required"})

    route_key = f"{origin}#{destination}"

    result = TRIPS_TABLE.query(
        IndexName="RouteDateIndex",
        KeyConditionExpression="route_key = :rk AND travel_date = :d",
        ExpressionAttributeValues={":rk": route_key, ":d": travel_date},
    )

    return response(200, {"trips": result.get("Items", [])})
