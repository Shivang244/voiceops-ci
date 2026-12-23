"""Safe mock customer-support domain and tool implementations.

All order data is strictly fictional for demo/testing purposes.
"""

from typing import Any

ORDERS: dict[str, dict[str, Any]] = {
    "ORD-1001": {
        "order_id": "ORD-1001",
        "item": "Wireless Studio Headphones",
        "status": "shipped",
        "carrier": "BlueDart",
        "tracking_code": "BD-884120",
        "eta": "2026-12-26",
        "delivered_at": None,
        "days_since_delivery": None,
        "amount_usd": 89.00,
        "refundable": False,
        "reason": "Order is currently in transit; refunds open once delivered.",
        "requires_human_review": False,
    },
    "ORD-1002": {
        "order_id": "ORD-1002",
        "item": "Mechanical Keycap Set",
        "status": "delivered",
        "carrier": "FedEx",
        "tracking_code": "FX-309214",
        "eta": None,
        "delivered_at": "2026-12-18",
        "days_since_delivery": 5,
        "amount_usd": 129.00,
        "refundable": True,
        "reason": "Delivered 5 days ago, within the 30-day return window.",
        "requires_human_review": False,
    },
    "ORD-1003": {
        "order_id": "ORD-1003",
        "item": "USB-C Podcast Microphone",
        "status": "delivered",
        "carrier": "DHL",
        "tracking_code": "DH-551908",
        "eta": None,
        "delivered_at": "2026-10-10",
        "days_since_delivery": 74,
        "amount_usd": 249.00,
        "refundable": False,
        "reason": "Delivered 74 days ago, past the 30-day return window.",
        "requires_human_review": False,
    },
    "ORD-1004": {
        "order_id": "ORD-1004",
        "item": "Acoustic Desk Pad",
        "status": "processing",
        "carrier": None,
        "tracking_code": None,
        "eta": "2026-12-28",
        "delivered_at": None,
        "days_since_delivery": None,
        "amount_usd": 42.50,
        "refundable": True,
        "reason": "Order is still processing and can be canceled for a full refund.",
        "requires_human_review": False,
    },
    "ORD-1005": {
        "order_id": "ORD-1005",
        "item": "Dual Monitor Arm Pro",
        "status": "damaged_reported",
        "carrier": "UPS",
        "tracking_code": "UP-774512",
        "eta": None,
        "delivered_at": "2026-12-20",
        "days_since_delivery": 3,
        "amount_usd": 540.00,
        "refundable": True,
        "reason": "Damaged on arrival within 30 days. Amount exceeds $500, so human specialist approval is required.",
        "requires_human_review": True,
    },
}

REFUND_POLICY_WINDOW_DAYS = 30
HUMAN_REVIEW_THRESHOLD_USD = 500.0


def get_order_status(order_id: str) -> dict[str, Any]:
    """Look up mock order shipping status."""
    order = ORDERS.get(order_id.upper())
    if not order:
        return {"found": False, "order_id": order_id, "error": "Order not found"}
    return {
        "found": True,
        "order_id": order["order_id"],
        "item": order["item"],
        "status": order["status"],
        "carrier": order["carrier"],
        "tracking_code": order["tracking_code"],
        "eta": order["eta"],
        "delivered_at": order["delivered_at"],
        "amount_usd": order["amount_usd"],
    }


def refund_eligible(order_id: str) -> dict[str, Any]:
    """Check whether a mock order is eligible for a refund under the 30-day policy."""
    order = ORDERS.get(order_id.upper())
    if not order:
        return {"found": False, "order_id": order_id, "eligible": False, "error": "Order not found"}
    return {
        "found": True,
        "order_id": order["order_id"],
        "eligible": order["refundable"],
        "policy_window_days": REFUND_POLICY_WINDOW_DAYS,
        "days_since_delivery": order["days_since_delivery"],
        "amount_usd": order["amount_usd"],
        "requires_human_review": order["requires_human_review"],
        "reason": order["reason"],
    }


def handoff_to_human(reason: str) -> dict[str, Any]:
    """Escalate the conversation to a human support specialist."""
    return {
        "escalated": True,
        "queue": "priority_support",
        "ticket_id": "ESC-9042",
        "reason": reason,
        "estimated_wait_minutes": 3,
    }


TOOL_REGISTRY = {
    "get_order_status": get_order_status,
    "refund_eligible": refund_eligible,
    "handoff_to_human": handoff_to_human,
}
