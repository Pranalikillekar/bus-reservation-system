import os
import boto3

from boto3.dynamodb.conditions import Key
from common.db import response


dynamodb = boto3.resource("dynamodb")

bookings_table = dynamodb.Table(
    os.environ.get("BOOKINGS_TABLE", "Bookings")
)


def convert_sets(obj):
    """
    Convert DynamoDB sets into JSON-serializable lists.
    Also recursively handles nested dictionaries/lists.
    """

    if isinstance(obj, set):
        return [convert_sets(item) for item in obj]

    if isinstance(obj, dict):
        return {
            key: convert_sets(value)
            for key, value in obj.items()
        }

    if isinstance(obj, list):
        return [
            convert_sets(item)
            for item in obj
        ]

    return obj


def lambda_handler(event, context):

    try:
        # Cognito user information
        claims = (
            event.get("requestContext", {})
            .get("authorizer", {})
            .get("claims", {})
        )

        user_id = (
            claims.get("sub")
            or claims.get("username")
        )

        if not user_id:
            return response(
                401,
                {
                    "error": "Unauthorized: user identity not found."
                }
            )

        # Get bookings belonging to this user
        result = bookings_table.query(
            IndexName="UserBookingsIndex",
            KeyConditionExpression=Key("user_id").eq(user_id),
            ScanIndexForward=False
        )

        bookings = result.get("Items", [])

        # Convert DynamoDB sets to normal JSON lists
        bookings = convert_sets(bookings)

        return response(
            200,
            {
                "bookings": bookings
            }
        )

    except Exception as e:

        print(f"ERROR: {str(e)}")

        return response(
            500,
            {
                "error": str(e)
            }
        )