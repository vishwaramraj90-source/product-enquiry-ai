
import html
import logging
import smtplib
from email.message import EmailMessage
from flask import current_app

logger = logging.getLogger(__name__)


def _clean_smtp_password(server_host, raw_password):
    password = str(raw_password or "").strip()
    if "gmail.com" in str(server_host or "").lower():
        condensed = password.replace(" ", "")
        if len(condensed) == 16 and condensed.isalnum():
            return condensed
    return password


def _send_email(msg, recipient_type):
    config = current_app.config

    required = [
        "MAIL_SERVER",
        "MAIL_PORT",
        "MAIL_USERNAME",
        "MAIL_PASSWORD",
    ]

    missing = [
        key for key in required
        if not config.get(key)
    ]

    if missing:
        logger.error(
            "%s email skipped. Missing SMTP settings: %s",
            recipient_type,
            ", ".join(missing),
        )
        return False

    server_host = str(config["MAIL_SERVER"]).strip()
    port = int(config["MAIL_PORT"])
    timeout = int(config.get("MAIL_TIMEOUT", 10))
    use_ssl = bool(config.get("MAIL_USE_SSL", False)) or port == 465
    use_tls = bool(config.get("MAIL_USE_TLS", True)) and not use_ssl
    username = str(config["MAIL_USERNAME"]).strip()
    password = _clean_smtp_password(server_host, config["MAIL_PASSWORD"])

    try:
        smtp_cls = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
        with smtp_cls(server_host, port, timeout=timeout) as server:
            server.ehlo()
            if use_tls:
                server.starttls()
                server.ehlo()

            server.login(username, password)
            server.send_message(msg)

        logger.info(
            "%s email sent successfully to %s",
            recipient_type,
            msg["To"],
        )
        return True

    except smtplib.SMTPAuthenticationError:
        logger.error(
            "Failed to send %s email: SMTP authentication failed. Check MAIL_USERNAME and Gmail App Password.",
            recipient_type,
        )
        return False
    except Exception as e:
        logger.exception(
            "Failed to send %s email. Error: %s",
            recipient_type,
            str(e),
        )
        return False


def send_new_enquiry_notification(enquiry):
    config = current_app.config

    admin_email = str(config.get("ADMIN_EMAIL") or "").strip()
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()

    if not admin_email:
        logger.error("Admin email skipped: ADMIN_EMAIL is missing.")
        return False

    msg = EmailMessage()
    msg["Subject"] = f"New Product Enquiry: {enquiry['product_name']}"
    msg["From"] = sender
    msg["To"] = admin_email
    if enquiry.get("email"):
        msg["Reply-To"] = enquiry["email"]

    msg.set_content(
        "A new product enquiry has been submitted.\n\n"
        f"Customer: {enquiry['customer_name']}\n"
        f"Product: {enquiry['product_name']}\n"
        f"Email: {enquiry['email']}\n"
        f"Phone: {enquiry['phone']}\n"
        f"Message: {enquiry['message']}\n"
    )

    msg.add_alternative(
        f"""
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
        """,
        subtype="html",
    )

    return _send_email(msg, "Admin notification")


def send_customer_enquiry_confirmation(enquiry):
    config = current_app.config

    customer_email = str(enquiry.get("email", "")).strip()
    sender = str(config.get("MAIL_FROM") or config.get("MAIL_USERNAME") or "").strip()

    if not customer_email:
        logger.error("Customer confirmation skipped: customer email is missing.")
        return False

    msg = EmailMessage()
    msg["Subject"] = f"Enquiry Received: {enquiry['product_name']}"
    msg["From"] = sender
    msg["To"] = customer_email

    msg.set_content(
        f"Hello {enquiry['customer_name']},\n\n"
        "Thank you for contacting Product Enquiry AI!\n\n"
        "We have successfully received your product enquiry.\n\n"
        f"Product: {enquiry['product_name']}\n"
        f"Your Message: {enquiry['message']}\n\n"
        "Our team will review your enquiry and get back to you soon.\n\n"
        "Thank you,\n"
        "Product Enquiry AI Team"
    )

    msg.add_alternative(
        f"""
        <div style="font-family: Arial, sans-serif; color: #1e293b; max-width: 600px;">
          <h2 style="color: #7c3aed; margin-bottom: 12px;">We Received Your Enquiry</h2>
          <p>Hello {html.escape(str(enquiry['customer_name']))},</p>
          <p>Thank you for contacting <strong>Product Enquiry AI</strong>! We have received your enquiry for <strong>{html.escape(str(enquiry['product_name']))}</strong>.</p>
          <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; margin: 16px 0; white-space: pre-wrap;">{html.escape(str(enquiry['message']))}</div>
          <p>Our team will review your enquiry and get back to you soon.</p>
          <p style="color: #64748b; font-size: 13px;">— Product Enquiry AI Team</p>
        </div>
        """,
        subtype="html",
    )

    return _send_email(msg, "Customer confirmation")
