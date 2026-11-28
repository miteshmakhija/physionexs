"""Emails sent when a Super Admin changes something about someone's account or clinic.

Best effort: the change has already been saved and audited, so a failed email never undoes it.
"""

import logging

from app.core.config import get_settings
from app.models.clinic import Clinic, Subscription, SubscriptionPlan
from app.models.user import User
from app.services import email as mailer

log = logging.getLogger(__name__)
SUPPORT = "Reply to this email if you have questions."


def _send(user: User | None, subject: str, lines: list[str]) -> None:
    if user is None or not user.email:
        return
    text = f"Hi {user.full_name.split()[0]},\n\n" + "\n\n".join(lines) + f"\n\n{SUPPORT}\n\nPhysionexs"
    try:
        mailer.send_email(user.email, subject, text)
    except Exception:  # noqa: BLE001
        log.warning("admin notice to %s failed", user.id, exc_info=True)


def account_status(user: User, active: bool, reason: str | None) -> None:
    if active:
        _send(user, "Your Physionexs account is active again", ["Your Physionexs account has been reactivated. You can sign in again."])
    else:
        _send(user, "Your Physionexs account has been deactivated",
              ["Your Physionexs account has been deactivated, and you've been signed out.", f"Reason: {reason}"])


def clinic_status(owner: User | None, clinic: Clinic, active: bool, reason: str | None) -> None:
    if active:
        _send(owner, f"{clinic.name} is active again on Physionexs",
              [f"{clinic.name}'s Physionexs account has been reactivated. Your team can sign in to the practice console again, and patients can find and book you."])
    else:
        _send(owner, f"{clinic.name} has been suspended on Physionexs", [
            f"{clinic.name}'s Physionexs account has been suspended. Your team can't use the practice console, and patients can't book you, until it's reactivated.",
            f"Reason: {reason}",
        ])


def billing_changed(owner: User | None, clinic: Clinic, sub: Subscription, reason: str | None) -> None:
    if sub.plan == SubscriptionPlan.COMMISSION:
        plan = f"Pay per booking: {clinic.platform_fee_bps / 100:g}% of each app booking"
    else:
        every = "month" if sub.plan == SubscriptionPlan.MONTHLY else "year"
        plan = f"₹{sub.price_paise / 100:,.0f} per {every}" + (f", plus {clinic.platform_fee_bps / 100:g}% of each app booking" if clinic.platform_fee_bps else "")
    lines = [f"Your Physionexs plan for {clinic.name} has changed. It's now: {plan}."]
    if reason:
        lines.append(f"Note from Physionexs: {reason}")
    lines.append(f"See it any time under Billing in the practice console: {get_settings().web_url.rstrip('/')}/clinic/billing")
    _send(owner, f"Your Physionexs plan for {clinic.name} has changed", lines)


def verification(user: User | None, approved: bool, reason: str | None = None) -> None:
    if approved:
        _send(user, "You're verified on Physionexs",
              ["Your council registration is verified. Your profile is now live, and patients can find and book you on Physionexs."])
    else:
        _send(user, "We couldn't verify your registration", [
            "We couldn't verify the council registration on your Physionexs profile.",
            f"Reason: {reason}",
            f"You can correct your details and send them again from Profile & hours in the practice console: {get_settings().web_url.rstrip('/')}/clinic/hours",
        ])
