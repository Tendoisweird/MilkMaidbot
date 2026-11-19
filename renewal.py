from uuid import uuid4
from config import STAR_PRICE
from database import (
    create_payment_intent, request_manual_renewal,
    pending_manual_renewals, approve_manual_renewal,
    reject_manual_renewal, get_subscriber
)


def create_stars_invoice(user):
    payload = f"membership30:{user.id}:{uuid4().hex}"
    create_payment_intent(
        payload, user.id, user.username, user.first_name, STAR_PRICE
    )
    return payload


def request_manual_payment(user):
    return request_manual_renewal(user.id, user.username, user.first_name)


def get_owner_payment_requests():
    return pending_manual_renewals()


def owner_approves_payment(user_id):
    return approve_manual_renewal(user_id)


def owner_rejects_payment(user_id):
    return reject_manual_renewal(user_id)


def subscriber_details(user_id):
    return get_subscriber(user_id)
