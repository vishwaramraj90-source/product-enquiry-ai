
import logging
import smtplib
from email.message import EmailMessage
from flask import current_app

logger = logging.getLogger(__name__)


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

    try:
        with smtplib.SMTP(
            config["MAIL_SERVER"],
            config["MAIL_PORT"],
            timeout=60,
        ) as server:

            if config.get("MAIL_USE_TLS", True):
                server.starttls()

            server.login(
                config["MAIL_USERNAME"],
                config["MAIL_PASSWORD"],
            )

            server.send_message(msg)

        logger.info(
            "%s email sent successfully to %s",
            recipient_type,
            msg["To"],
        )
        return True

    except Exception as e:
        logger.exception(
            "Failed to send %s email. Error: %s",
            recipient_type,
            str(e),
        )
        return False


def send_new_enquiry_notification(enquiry):
    config = current_app.config

    admin_email = config.get("ADMIN_EMAIL")

    if not admin_email:
        logger.error("Admin email skipped: ADMIN_EMAIL is missing.")
        return False

    msg = EmailMessage()
    msg["Subject"] = (
        f"New Product Enquiry: {enquiry['product_name']}"
    )
    msg["From"] = config["MAIL_USERNAME"]
    msg["To"] = admin_email

    msg.set_content(
        "A new product enquiry has been submitted.\n\n"
        f"Customer: {enquiry['customer_name']}\n"
        f"Product: {enquiry['product_name']}\n"
        f"Email: {enquiry['email']}\n"
        f"Phone: {enquiry['phone']}\n"
        f"Message: {enquiry['message']}\n"
    )

    return _send_email(msg, "Admin notification")


def send_customer_enquiry_confirmation(enquiry):
    config = current_app.config

    customer_email = str(
        enquiry.get("email", "")
    ).strip()

    if not customer_email:
        logger.error(
            "Customer confirmation skipped: customer email is missing."
        )
        return False

    msg = EmailMessage()
    msg["Subject"] = "Your Product Enquiry Has Been Received!"
    msg["From"] = config["MAIL_USERNAME"]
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

    return _send_email(msg, "Customer confirmation")
