import json
from decimal import Decimal


# =========================================================
# JSON ENCODER
# =========================================================

class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):

        # DynamoDB Decimal values
        if isinstance(obj, Decimal):
            if obj % 1 == 0:
                return int(obj)
            return float(obj)

        # DynamoDB String Set / Python set
        if isinstance(obj, set):
            return list(obj)

        return super().default(obj)


# =========================================================
# API RESPONSE
# =========================================================

def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
        },
        "body": json.dumps(body, cls=DecimalEncoder),
    }


# =========================================================
# GET USER ID FROM COGNITO
# =========================================================

def user_id_from_event(event):
    """
    Extract the Cognito authenticated user's unique ID (sub)
    from an API Gateway + Cognito authorizer event.
    """

    request_context = event.get("requestContext", {})

    authorizer = request_context.get("authorizer", {})

    # REST API + Cognito User Pool authorizer
    claims = authorizer.get("claims", {})

    user_id = claims.get("sub")

    if user_id:
        return user_id

    # Fallback for JWT-style authorizer
    jwt_data = authorizer.get("jwt", {})
    jwt_claims = jwt_data.get("claims", {})

    user_id = jwt_claims.get("sub")

    if user_id:
        return user_id

    return None