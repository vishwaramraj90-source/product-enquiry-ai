import html
import logging
import smtplib
import socket
import time
from email.message import EmailMessage

import requests
from flask import current_app, g, has_app_context, has_request_context

from .config import select_effective_email_provider, validate_smtp_config

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
RESEND_DOMAINS_URL = "https://api.resend.com/domains"


def _set_last_email_meta(error=None, provider=None):
    if has_request_context() or has_app_context():
        g.last_email_error = error
        g.last_email_provider = provider


def get_last_email_error():
    """Return the most recent safe, secret-free email error in the current context."""
    if has_request_context() or has_app_context():
        return getattr(g, "last_email_error", None)
    return None


def get_last_email_provider():
    """Return the provider ('smtp' or 'resend') used for the most recent email attempt."""
    if has_request_context() or has_app_context():
        return getattr(g, "last_email_provider", None)
    return None


def _clean_smtp_password(server_host, raw_password):
    password = str(raw_password or "").strip()
    if "gmail.com" in str(server_host or "").lower():
        condensed = password.replace(" ", "")
        if len(condensed) == 16 and condensed.isalnum():
            return condensed
    return password


def _classify_smtp_exception(exc, recipient_type):
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return (
            f"{recipient_type} SMTP authentication failed. "
            "Verify SMTP_USERNAME/MAIL_USERNAME and your 16-character Gmail App Password."
        )
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return (
            f"{recipient_type} sender address was rejected by the SMTP server. "
            "Check MAIL_FROM / MAIL_DEFAULT_SENDER."
        )
    if isinstance(exc, ConnectionRefusedError):
        return f"SMTP connection refused for {recipient_type}."
    if isinstance(exc, smtplib.SMTPConnectError):
        return f"Could not connect to SMTP server for {recipient_type}."
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return (
            f"SMTP connection timed out for {recipient_type} "
            "(Render Free hosting blocks outbound SMTP ports 465/587; use Resend API)."
        )
    if isinstance(exc, OSError):
        detail = exc.strerror or type(exc).__name__
        return f"SMTP network error for {recipient_type}: {detail}."
    return f"SMTP error for {recipient_type}: {type(exc).__name__}."


def _is_connection_blocked_error(exc):
    return isinstance(
        exc,
        (TimeoutError, socket.timeout, ConnectionRefusedError, smtplib.SMTPConnectError, OSError),
    ) and not isinstance(exc, (smtplib.SMTPAuthenticationError, smtplib.SMTPSenderRefused))


def _open_smtp_and_login(config):
    server_host = str(config["MAIL_SERVER"]).strip()
    port = int(config["MAIL_PORT"])
    timeout = int(config.get("MAIL_TIMEOUT", 10))
    use_ssl = bool(config.get("MAIL_USE_SSL", False)) or port == 465
    use_tls = bool(config.get("MAIL_USE_TLS", True)) and not use_ssl
    username = str(config["MAIL_USERNAME"]).strip()
    password = _clean_smtp_password(server_host, config["MAIL_PASSWORD"])

    smtp_cls = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    server = smtp_cls(server_host, port, timeout=timeout)
    server.ehlo()
    if use_tls:
        server.starttls()
        server.ehlo()
    server.login(username, password)
    return server


def verify_smtp_connection():
    """Verify SMTP configuration, connection, and authentication without sending email."""
    config = current_app.config
    ok, problems = validate_smtp_config(config)
    if not ok:
        return {"ok": False, "error": "; ".join(problems)}
    try:
        with _open_smtp_and_login(config):
            return {"ok": True, "error": None}
    except Exception as exc:
        reason = _classify_smtp_exception(exc, "SMTP check")
        logger.error("SMTP verification failed: %s", reason)
        return {"ok": False, "error": reason}


def verify_resend_connection():
    """Verify Resend API key reachability without sending email."""
    config = current_app.config
    api_key = str(config.get("RESEND_API_KEY") or "").strip()
    if not api_key:
        return {"ok": False, "error": "RESEND_API_KEY is not configured."}
    try:
        resp = requests.get(
            RESEND_DOMAINS_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=10,
        )
        if resp.ok:
            domains = resp.json().get("data", []) if resp.content else []
            verified = [
                d.get("name")
                for d in domains
                if isinstance(d, dict) and d.get("status") == "verified"
            ]
            return {
                "ok": True,
                "verified_domains": verified,
                "error": None,
            }
        err_msg = ""
        try:
            err_msg = str((resp.json() or {}).get("message") or "")[:200]
        except Exception:
            err_msg = ""
        if resp.status_code == 401 and "only send emails" in err_msg.lower():
            return {"ok": True, "restricted_send_only": True, "error": None}
        return {
            "ok": False,
            "error": err_msg or f"Resend API check failed (HTTP {resp.status_code}).",
        }
    except requests.RequestException as exc:
        return {"ok": False, "error": f"Resend API unreachable: {type(exc).__name__}."}


def _extract_resend_error(resp, recipient_type):
    detail = ""
    try:
        body = resp.json() or {}
        if isinstance(body, dict) and body.get("message"):
            detail = str(body["message"]).strip()[:240]
    except Exception:
        detail = ""
    if detail:
        return f"Resend rejected {recipient_type} email (HTTP {resp.status_code}): {detail}"
    return f"Resend rejected {recipient_type} email (HTTP {resp.status_code})."


def _send_via_resend(
    to_email,
    subject,
    text_body,
    html_body,
    reply_to,
    recipient_type,
    *,
    idempotency_key=None,
):
    config = current_app.config
    api_key = str(config.get("RESEND_API_KEY") or "").strip()
    if not api_key:
        return False, "RESEND_API_KEY is missing."

    sender = str(
        config.get("RESEND_FROM")
        or "Product Enquiry AI <onboarding@resend.dev>"
    ).strip()

    payload = {
        "from": sender,
        "to": [to_email],
        "subject": subject,
        "text": text_body,
        "html": html_body,
    }
    if reply_to:
        payload["reply_to"] = reply_to

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if idempotency_key:
        headers["Idempotency-Key"] = str(idempotency_key)[:256]

    last_reason = f"Resend API failed for {recipient_type}."
    for attempt in range(2):
        try:
            resp = requests.post(
                RESEND_API_URL,
                headers=headers,
                json=payload,
                timeout=15,
            )
            if resp.ok:
                logger.info("%s email sent via Resend to %s", recipient_type, to_email)
                return True, None

            last_reason = _extract_resend_error(resp, recipient_type)
            # Only retry transient rate-limit / server errors.
            if resp.status_code not in (429, 500, 502, 503, 504) or attempt == 1:
                logger.error("%s", last_reason)
                return False, last_reason
        except requests.RequestException as exc:
            last_reason = f"Resend API request failed for {recipient_type}: {type(exc).__name__}."
            if attempt == 1:
                logger.error("%s", last_reason)
                return False, last_reason
        time.sleep(0.5)

    return False, last_reason


def _send_via_smtp(msg, recipient_type):
    config = current_app.config
    smtp_ok, smtp_problems = validate_smtp_config(config)
    if not smtp_ok:
        return False, f"{recipient_type} email skipped: {'; '.join(smtp_problems)}", False

    for attempt in range(2):
        try:
            with _open_smtp_and_login(config) as server:
                server.send_message(msg)
            logger.info("%s email sent successfully via SMTP to %s", recipient_type, msg["To"])
            return True, None, False
        except smtplib.SMTPServerDisconnected as exc:
            reason = _classify_smtp_exception(exc, recipient_type)
            if attempt == 0:
                logger.warning("SMTP disconnected during %s; retrying once.", recipient_type)
                time.sleep(0.5)
                continue
            logger.error("%s", reason)
            return False, reason, True
        except Exception as exc:
            reason = _classify_smtp_exception(exc, recipient_type)
            if isinstance(exc, smtplib.SMTPAuthenticationError):
                logger.error("%s", reason)
            else:
                logger.exception("Failed to send %s email via SMTP: %s", recipient_type, reason)
            return False, reason, _is_connection_blocked_error(exc)

    return False, f"SMTP failed for {recipient_type}.", False


def _build_email_message(to_email, sender, subject, text_body, html_body, reply_to=None):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_email
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    return msg


def _send_email(msg, recipient_type, *, text_body=None, html_body=None, idempotency_key=None):
    """Send email via the best available provider (Resend HTTPS API or SMTP)."""
    config = current_app.config
    _set_last_email_meta(error=None, provider=None)

    mode = str(config.get("EMAIL_PROVIDER") or "auto").strip().lower()
    primary = select_effective_email_provider(config)
    has_resend = bool(str(config.get("RESEND_API_KEY") or "").strip())

    if primary == "resend":
        ok, err = _send_via_resend(
            msg["To"],
            msg["Subject"],
            text_body or msg.get_content(),
            html_body or text_body or "",
            msg.get("Reply-To"),
            recipient_type,
            idempotency_key=idempotency_key,
        )
        if ok:
            _set_last_email_meta(error=None, provider="resend")
            return True
        if mode == "auto" and not config.get("IS_RENDER"):
            smtp_sent, smtp_err, _ = _send_via_smtp(msg, recipient_type)
            if smtp_sent:
                _set_last_email_meta(error=None, provider="smtp")
                return True
            err = f"{err} SMTP fallback failed: {smtp_err}"
        _set_last_email_meta(error=err, provider=None)
        return False

    # Primary is SMTP
    smtp_sent, smtp_err, blocked = _send_via_smtp(msg, recipient_type)
    if smtp_sent:
        _set_last_email_meta(error=None, provider="smtp")
        return True

    if mode == "auto" and has_resend and blocked:
        logger.info("Falling back to Resend API for %s after SMTP connection failure.", recipient_type)
        ok, resend_err = _send_via_resend(
            msg["To"],
            msg["Subject"],
            text_body or msg.get_content(),
            html_body or text_body or "",
            msg.get("Reply-To"),
            recipient_type,
            idempotency_key=idempotency_key,
        )
        if ok:
            _set_last_email_meta(error=None, provider="resend")
            return True
        smtp_err = f"{smtp_err} Resend fallback also failed: {resend_err}"

    _set_last_email_meta(error=smtp_err, provider=None)
    return False


def send_new_enquiry_notification(enquiry):
    config = current_app.config
    admin_email = str(config.get("ADMIN_EMAIL") or "").strip()
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()

    if not admin_email:
        reason = "Admin notification email skipped: ADMIN_EMAIL is missing."
        logger.error("%s", reason)
        _set_last_email_meta(error=reason, provider=None)
        return False

    subject = f"New Product Enquiry: {enquiry['product_name']}"
    text_body = (
        "A new product enquiry has been submitted.\n\n"
        f"Customer: {enquiry['customer_name']}\n"
        f"Product: {enquiry['product_name']}\n"
        f"Email: {enquiry['email']}\n"
        f"Phone: {enquiry['phone']}\n"
        f"Message: {enquiry['message']}\n"
    )
    html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">New Product Enquiry</h2>
          <p>A customer has submitted a new enquiry on <strong>Product Enquiry AI</strong>.</p>
          <table style="border-collapse: collapse; width: 100%; margin: 16px 0;">
            <tr><td style="padding: 8px; border-bottom: 1px solid #e2e8f0; color: #64748b;">Product</td><td style="padding: 8px; border-bottom: 1px solid #e2e8f0;"><strong>{html.escape(str(enquiry['product_name']))}</strong></td></tr>
            <tr><td style="padding: 8px; border-bottom: 1px solid #e2e8f0; color: #64748b;">Customer</td><td style="padding: 8px; border-bottom: 1px solid #e2e8f0;">{html.escape(str(enquiry['customer_name']))}</td></tr>
            <tr><td style="padding: 8px; border-bottom: 1px solid #e2e8f0; color: #64748b;">Email</td><td style="padding: 8px; border-bottom: 1px solid #e2e8f0;">{html.escape(str(enquiry['email']))}</td></tr>
            <tr><td style="padding: 8px; border-bottom: 1px solid #e2e8f0; color: #64748b;">Phone</td><td style="padding: 8px; border-bottom: 1px solid #e2e8f0;">{html.escape(str(enquiry['phone']))}</td></tr>
          </table>
          <p style="color: #64748b; margin-bottom: 4px;">Message:</p>
          <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; white-space: pre-wrap;">{html.escape(str(enquiry['message']))}</div>
        </div>
    """

    msg = _build_email_message(
        admin_email,
        sender or "noreply@localhost",
        subject,
        text_body,
        html_body,
        reply_to=enquiry.get("email"),
    )
    eid = str(enquiry.get("_id") or enquiry.get("id") or "")
    return _send_email(
        msg,
        "Admin notification",
        text_body=text_body,
        html_body=html_body,
        idempotency_key=f"admin-new-{eid}" if eid else None,
    )


def send_customer_enquiry_confirmation(enquiry):
    config = current_app.config
    customer_email = str(enquiry.get("email", "")).strip()
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()

    if not customer_email:
        reason = "Customer confirmation skipped: customer email is missing."
        logger.error("%s", reason)
        _set_last_email_meta(error=reason, provider=None)
        return False

    subject = f"Enquiry Received: {enquiry['product_name']}"
    text_body = (
        f"Hello {enquiry['customer_name']},\n\n"
        "Thank you for contacting Product Enquiry AI!\n\n"
        "We have successfully received your product enquiry.\n\n"
        f"Product: {enquiry['product_name']}\n"
        f"Your Message: {enquiry['message']}\n\n"
        "Our team will review your enquiry and get back to you soon.\n\n"
        "Thank you,\n"
        "Product Enquiry AI Team"
    )
    html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">We Received Your Enquiry</h2>
          <p>Hello {html.escape(str(enquiry['customer_name']))},</p>
          <p>Thank you for contacting <strong>Product Enquiry AI</strong>! We have received your enquiry for <strong>{html.escape(str(enquiry['product_name']))}</strong>.</p>
          <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; margin: 16px 0; white-space: pre-wrap;">{html.escape(str(enquiry['message']))}</div>
          <p>Our team will review your enquiry and get back to you soon.</p>
          <p style="color: #64748b; font-size: 13px;">— Product Enquiry AI Team</p>
        </div>
    """

    msg = _build_email_message(
        customer_email,
        sender or "noreply@localhost",
        subject,
        text_body,
        html_body,
    )
    eid = str(enquiry.get("_id") or enquiry.get("id") or "")
    return _send_email(
        msg,
        "Customer confirmation",
        text_body=text_body,
        html_body=html_body,
        idempotency_key=f"customer-confirm-{eid}" if eid else None,
    )


def send_admin_reply_email(enquiry, reply_message):
    config = current_app.config
    customer_email = str(enquiry.get("email", "")).strip()
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()
    admin_email = str(config.get("ADMIN_EMAIL") or "").strip()

    if not customer_email:
        reason = "Admin reply email skipped: customer email is missing."
        logger.error("%s", reason)
        _set_last_email_meta(error=reason, provider=None)
        return False

    subject = f"Reply to Your Enquiry: {enquiry['product_name']}"
    text_body = (
        f"Hello {enquiry['customer_name']},\n\n"
        f"Our team has replied to your enquiry about {enquiry['product_name']}:\n\n"
        f"{reply_message}\n\n"
        "Thank you,\n"
        "Product Enquiry AI Team"
    )
    html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">New Reply to Your Enquiry</h2>
          <p>Hello {html.escape(str(enquiry['customer_name']))},</p>
          <p>Our team has replied regarding <strong>{html.escape(str(enquiry['product_name']))}</strong>:</p>
          <div style="background: #f5f3ff; border-left: 4px solid #7c3aed; border-radius: 6px; padding: 14px; margin: 16px 0; white-space: pre-wrap;">{html.escape(str(reply_message))}</div>
          <p style="color: #64748b; font-size: 13px;">— Product Enquiry AI Team</p>
        </div>
    """

    msg = _build_email_message(
        customer_email,
        sender or "noreply@localhost",
        subject,
        text_body,
        html_body,
        reply_to=admin_email or None,
    )
    return _send_email(msg, "Admin reply", text_body=text_body, html_body=html_body)


def send_customer_status_update_email(enquiry):
    config = current_app.config
    customer_email = str(enquiry.get("email", "")).strip()
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()

    if not customer_email:
        return False

    status = enquiry.get("status", "Updated")
    subject = f"Enquiry {status}: {enquiry['product_name']}"
    text_body = (
        f"Hello {enquiry['customer_name']},\n\n"
        f"The status of your enquiry for {enquiry['product_name']} has been updated to: {status}.\n\n"
        "Thank you,\n"
        "Product Enquiry AI Team"
    )
    html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">Enquiry Status Update</h2>
          <p>Hello {html.escape(str(enquiry['customer_name']))},</p>
          <p>Your enquiry for <strong>{html.escape(str(enquiry['product_name']))}</strong> is now marked as <strong>{html.escape(str(status))}</strong>.</p>
          <p style="color: #64748b; font-size: 13px;">— Product Enquiry AI Team</p>
        </div>
    """

    msg = _build_email_message(
        customer_email,
        sender or "noreply@localhost",
        subject,
        text_body,
        html_body,
    )
    return _send_email(msg, "Customer status update", text_body=text_body, html_body=html_body)


def send_customer_message_notification_to_admin(enquiry, customer_message):
    config = current_app.config
    admin_email = str(config.get("ADMIN_EMAIL") or "").strip()
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()

    if not admin_email:
        return False

    subject = f"New Customer Message: {enquiry['product_name']}"
    text_body = (
        f"{enquiry['customer_name']} ({enquiry['email']}) sent a follow-up message on {enquiry['product_name']}:\n\n"
        f"{customer_message}\n"
    )
    html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">New Customer Follow-up Message</h2>
          <p><strong>{html.escape(str(enquiry['customer_name']))}</strong> ({html.escape(str(enquiry['email']))}) sent a message regarding <strong>{html.escape(str(enquiry['product_name']))}</strong>:</p>
          <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; margin: 16px 0; white-space: pre-wrap;">{html.escape(str(customer_message))}</div>
        </div>
    """

    msg = _build_email_message(
        admin_email,
        sender or "noreply@localhost",
        subject,
        text_body,
        html_body,
        reply_to=enquiry.get("email"),
    )
    return _send_email(msg, "Admin follow-up notification", text_body=text_body, html_body=html_body)


def send_test_email():
    """Send a diagnostic test email to ADMIN_EMAIL and return status metadata."""
    config = current_app.config
    admin_email = str(config.get("ADMIN_EMAIL") or "").strip()
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()

    if not admin_email:
        return {"ok": False, "provider": None, "error": "ADMIN_EMAIL is not configured."}

    subject = "PricePilot AI – Email Delivery Test"
    text_body = (
        "This is a diagnostic test email from PricePilot AI.\n"
        "If you received this message, your production email delivery is working correctly."
    )
    html_body = (
        "<div style='font-family: Arial, sans-serif; color: #1e293b;'>"
        "<h2 style='color: #7c3aed;'>Email Delivery Test Successful</h2>"
        "<p>Your <strong>PricePilot AI</strong> backend can successfully deliver emails.</p>"
        "</div>"
    )
    msg = _build_email_message(
        admin_email,
        sender or "noreply@localhost",
        subject,
        text_body,
        html_body,
    )
    sent = _send_email(msg, "Diagnostic test", text_body=text_body, html_body=html_body)
    return {
        "ok": bool(sent),
        "provider": get_last_email_provider(),
        "error": None if sent else (get_last_email_error() or "Test email delivery failed."),
    }


def send_welcome_email(user):
    """Send welcome & registration confirmation email to a newly registered user."""
    email = str(user.get("email") or "").strip()
    if not email:
        return False
    config = current_app.config
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()
    name = str(user.get("name") or "Shopper").strip()

    subject = "Welcome to PricePilot AI – Smart Shopping Starts Here"
    text_body = (
        f"Hello {name},\n\n"
        "Welcome to PricePilot AI! Your account has been created successfully.\n\n"
        "You can now compare prices across stores, track price history, build your wishlist, "
        "set target price alerts, and ask our AI Shopping Assistant.\n\n"
        "— PricePilot AI Team"
    )
    html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">Welcome to PricePilot AI</h2>
          <p>Hello {html.escape(name)},</p>
          <p>Your <strong>PricePilot AI</strong> account is active. You can now save wishlists, set target price alerts, and get AI-powered deal insights.</p>
          <p style="color: #64748b; font-size: 13px;">— PricePilot AI Team</p>
        </div>
    """
    msg = _build_email_message(email, sender or "noreply@localhost", subject, text_body, html_body)
    uid = str(user.get("user_id") or "")
    return _send_email(
        msg,
        "Welcome email",
        text_body=text_body,
        html_body=html_body,
        idempotency_key=f"welcome-{uid}" if uid else None,
    )


def send_price_alert_email(to_email, user_name, product_name, current_price, target_price, merchant_name=None, alert_id=None):
    """Send target-price-reached or price-drop notification email."""
    email = str(to_email or "").strip()
    if not email:
        return False
    config = current_app.config
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()
    merchant_label = f" on {merchant_name}" if merchant_name else ""

    subject = f"Price Drop Alert: {product_name} is now ₹{current_price:,.2f}"
    text_body = (
        f"Hello {user_name or 'Shopper'},\n\n"
        f"Great news! {product_name} has reached ₹{current_price:,.2f}{merchant_label}, "
        f"meeting your target price of ₹{target_price:,.2f}.\n\n"
        "Open PricePilot AI to compare verified offers before the price changes.\n\n"
        "— PricePilot AI"
    )
    html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">Target Price Reached!</h2>
          <p>Hello {html.escape(str(user_name or 'Shopper'))},</p>
          <p><strong>{html.escape(str(product_name))}</strong> is now available for <strong>₹{current_price:,.2f}</strong>{html.escape(merchant_label)}.</p>
          <p style="color: #64748b;">Your target price was ₹{target_price:,.2f}.</p>
          <p style="color: #64748b; font-size: 13px;">— PricePilot AI</p>
        </div>
    """
    msg = _build_email_message(email, sender or "noreply@localhost", subject, text_body, html_body)
    idem = f"alert-{alert_id}-{current_price}" if alert_id else None
    return _send_email(
        msg,
        "Price alert",
        text_body=text_body,
        html_body=html_body,
        idempotency_key=idem,
    )


def send_password_reset_email(user, reset_url, expires_minutes=30):
    """Send a password reset email containing a single-use expiring link."""
    email = str(user.get("email") or "").strip()
    if not email:
        return False
    config = current_app.config
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()
    name = str(user.get("name") or "Shopper").strip()
    safe_url = html.escape(str(reset_url), quote=True)

    subject = "Reset Your PricePilot AI Password"
    text_body = (
        f"Hello {name},\n\n"
        "We received a request to reset your PricePilot AI password.\n\n"
        f"Reset your password using this link (expires in {expires_minutes} minutes):\n"
        f"{reset_url}\n\n"
        "If you did not request a password reset, you can safely ignore this email.\n\n"
        "— PricePilot AI Team"
    )
    html_body = f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">Password Reset Request</h2>
          <p>Hello {html.escape(name)},</p>
          <p>We received a request to reset your <strong>PricePilot AI</strong> password. This link expires in <strong>{int(expires_minutes)} minutes</strong> and can only be used once.</p>
          <p style="margin: 20px 0;">
            <a href="{safe_url}" style="background: #7c3aed; color: #ffffff; padding: 12px 20px; border-radius: 8px; text-decoration: none; display: inline-block; font-weight: 600;">Reset Password</a>
          </p>
          <p style="color: #64748b; font-size: 12px;">If the button doesn't work, copy and paste this link into your browser:<br>{safe_url}</p>
          <p style="color: #64748b; font-size: 13px;">If you did not request this, you can safely ignore this email.</p>
          <p style="color: #64748b; font-size: 13px;">— PricePilot AI Team</p>
        </div>
    """
    msg = _build_email_message(email, sender or "noreply@localhost", subject, text_body, html_body)
    return _send_email(
        msg,
        "Password reset",
        text_body=text_body,
        html_body=html_body,
    )
