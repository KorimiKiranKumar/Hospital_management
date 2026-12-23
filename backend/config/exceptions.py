"""Consistent JSON exception handler for REST API responses."""
import logging
from django.db import OperationalError, IntegrityError
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("apps.exceptions")


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        detail = response.data
        message = "Request could not be processed."
        errors = None
        if isinstance(detail, dict):
            if "detail" in detail:
                message = str(detail["detail"])
            else:
                errors = detail
                first_key = next(iter(detail.keys()), None)
                if first_key:
                    first_val = detail[first_key]
                    if isinstance(first_val, (list, tuple)) and first_val:
                        message = f"{first_key}: {first_val[0]}" if first_key != "non_field_errors" else str(first_val[0])
                    else:
                        message = f"{first_key}: {first_val}"
        elif isinstance(detail, list) and detail:
            message = str(detail[0])
            errors = detail

        response.data = {
            "success": False,
            "message": message,
            "errors": errors or detail,
        }
        return response

    if isinstance(exc, DjangoValidationError):
        return Response(
            {
                "success": False,
                "message": "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc),
                "errors": exc.message_dict if hasattr(exc, "message_dict") else exc.messages,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if isinstance(exc, IntegrityError):
        logger.warning("Database integrity error: %s", exc)
        return Response(
            {
                "success": False,
                "message": "A database constraint conflict occurred (possible duplicate record or booked slot).",
                "errors": None,
            },
            status=status.HTTP_409_CONFLICT,
        )

    if isinstance(exc, OperationalError):
        logger.error("MySQL database operational error: %s", exc)
        return Response(
            {
                "success": False,
                "message": (
                    "Database connection error: Unable to reach MySQL 8 database. "
                    "Verify MySQL is running and DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT in backend/.env."
                ),
                "errors": None,
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    logger.exception("Unhandled API exception: %s", exc)
    return Response(
        {
            "success": False,
            "message": "An unexpected server error occurred. Please try again later.",
            "errors": None,
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
