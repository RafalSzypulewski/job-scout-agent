"""Job boards whose alert emails can be read. Each module has SENDER_DOMAIN, is_alert() and parse_email()."""

from email.message import EmailMessage

from job_scout.sources import nofluffjobs, pracuj

SOURCES = (nofluffjobs, pracuj)


def source_for(msg: EmailMessage):
    """The job board that sent this email, or None."""
    return next((source for source in SOURCES if source.is_alert(msg)), None)
