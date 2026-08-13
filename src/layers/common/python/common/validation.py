"""Validation for incoming booking requests."""


def validate_booking_request(body: dict):
    """Return (is_valid: bool, errors: list[str])."""
    errors = []

    trip_id = body.get("trip_id")
    if not trip_id or not isinstance(trip_id, str):
        errors.append("trip_id is required")

    seat_numbers = body.get("seat_numbers")
    if not seat_numbers or not isinstance(seat_numbers, list):
        errors.append("seat_numbers must be a non-empty list")
    else:
        for s in seat_numbers:
            if not isinstance(s, (int, str)) or str(s).strip() == "":
                errors.append(f"invalid seat number: {s}")
                break

    passenger_name = body.get("passenger_name")
    if not passenger_name or not str(passenger_name).strip():
        errors.append("passenger_name is required")

    contact = body.get("contact")
    if not contact or not str(contact).strip():
        errors.append("contact is required")

    return (len(errors) == 0), errors
