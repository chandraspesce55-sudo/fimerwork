import frappe
from frappe.model.document import Document

SCM_EMAIL = "chandraspesce55@gmail.com"
FACTORY_EMAIL = "kavithakc8124@gmail.com"


class AdavancePaymentRequest(Document):

    def after_insert(self):
        # Only SCM can create
        if frappe.session.user != SCM_EMAIL:
            frappe.throw("Only SCM can create a request")

        self.notify_users_on_creation()

    def notify_users_on_creation(self):
        """Notify Factory (fixed) and First Level (from config DocType)

        The email contains a clickable link with the document ID.
        """

        recipients = set()
        recipients.add(FACTORY_EMAIL)

        # Add all configured level users (first..fourth) to creation notification
        first, second, third, fourth = _get_level_users()
        for u in (first, second, third, fourth):
            if u:
                recipients.add(u)

        doc_url = frappe.utils.get_url_to_form(
            "Adavance Payment Request",
            self.name
        )

        message = f"""
        <p>Dear User,</p>

        <p>
        A new Advance Payment Request
        <b><a href=\"{doc_url}\">{self.name}</a></b>
        has been created by SCM.
        </p>

        <p>Please review and take action.</p>

        <p>Regards,<br>Finance Team</p>
        """

        _safe_sendmail(
            recipients=list(recipients),
            subject=f"New Advance Payment Request: {self.name}",
            message=message,
        )

    def before_save(self):
        """If SCM edits the document, reset approval flow so process restarts.

        We detect significant changes made by SCM and reset per-level statuses
        and `approval_status` to `Resubmitted by SCM`. A flag is set so
        notification is sent once in `on_update`.
        """
        try:
            if frappe.session.user != SCM_EMAIL:
                return
        except Exception:
            return

        if getattr(self, '_scm_resubmitted', False):
            return

        if not self.name:
            return

        try:
            old = frappe.get_doc(self.doctype, self.name)
        except Exception:
            return

        # fields to ignore when detecting meaningful changes
        ignore = {
            'modified', 'modified_by', 'creation', 'owner', 'idx', 'name',
            'approval_status', 'factory_status', 'first_level_status',
            'second_level_status', 'third_level_status'
        }

        changed = False
        for df in getattr(self.meta, 'fields', []):
            fname = getattr(df, 'fieldname', None)
            if not fname or fname in ignore:
                continue
            if getattr(self, fname, None) != getattr(old, fname, None):
                changed = True
                break

        if changed:
            # reset approval flow
            self.approval_status = 'Resubmitted by SCM'
            if hasattr(self, 'factory_status'):
                self.factory_status = ''
            if hasattr(self, 'first_level_status'):
                self.first_level_status = ''
            if hasattr(self, 'second_level_status'):
                self.second_level_status = ''
            if hasattr(self, 'third_level_status'):
                self.third_level_status = ''

            # mark to send notification after save
            self._scm_resubmitted = True

    def on_update(self):
        # send SCM resubmit notification if flagged
        if getattr(self, '_scm_resubmitted', False):
            try:
                first, second, third, fourth = _get_level_users()
                recipients = [FACTORY_EMAIL]
                if first:
                    recipients.append(first)
                if second:
                    recipients.append(second)
                if third:
                    recipients.append(third)
                if fourth:
                    recipients.append(fourth)

                _safe_sendmail(
                    recipients=recipients,
                    subject=f"Advance Payment Request Resubmitted: {self.name}",
                    message=_doc_link_message(self, "SCM has modified and resubmitted the request; please review"),
                )
            finally:
                # clear flag so we don't notify repeatedly
                self._scm_resubmitted = False

# -------------------------------
# Helper utilities
# -------------------------------
def _get_level_users():
    """Return tuple (first, second, third, fourth) level user emails or None."""
    row = frappe.db.get_value(
        "Adavance Payment Request User",
        {},
        ["first_level_user", "second_level_user", "third_level_user", "forth_level_user"],
        as_dict=True,
    )
    if not row:
        return (None, None, None, None)
    return (row.first_level_user, row.second_level_user, row.third_level_user, row.forth_level_user)


def _doc_link_message(doc, intro=None):
    doc_url = frappe.utils.get_url_to_form("Adavance Payment Request", doc.name)
    intro = intro or "A new Advance Payment Request has an update"
    return f"<p>{intro} <b><a href=\"{doc_url}\">{doc.name}</a></b>.</p>"


def _safe_sendmail(recipients, subject, message, cc=None, bcc=None):
    """Wrapper around frappe.sendmail that logs failures and raises the exception so
    failures are visible during testing/development.
    """
    try:
        params = {"recipients": recipients, "subject": subject, "message": message}
        if cc:
            params["cc"] = cc
        if bcc:
            params["bcc"] = bcc
        frappe.sendmail(**params)
    except Exception:
        # Log the full traceback and re-raise so callers can see the failure
        frappe.log_error(frappe.get_traceback(), "fi_finance.email.sendmail_failed")
        raise


@frappe.whitelist()
def approve_doc(docname, level):
    """Approve a document at given level: 'factory', 'first_level', 'second_level', 'third_level'"""
    doc = frappe.get_doc("Adavance Payment Request", docname)
    user = frappe.session.user
    first, second, third, fourth = _get_level_users()

    # Prevent any changes if factory already decided to reject
    if getattr(doc, 'approval_status', None) == "Factory Rejected":
        frappe.throw("Factory has rejected this request. No further actions allowed.")

    # Factory approval: only factory user
    if level == "factory":
        if user != FACTORY_EMAIL:
            frappe.throw("Only Factory can perform factory-level approval")
        if getattr(doc, 'approval_status', '').startswith("Factory"):
            frappe.throw("Factory has already taken action on this request")
        doc.approval_status = "Factory Approved"
        # update per-level status field if present
        if hasattr(doc, 'factory_status'):
            doc.factory_status = 'Approved'
        doc.save()

        # Notify SCM (and keep message consistent)
        _safe_sendmail(
            recipients=[SCM_EMAIL],
            subject=f"Factory Approved: {doc.name}",
            message=_doc_link_message(doc, "Factory has approved the request"),
        )

    elif level == "first_level":
        if user != first:
            frappe.throw("Only First Level user can perform this action")
        if getattr(doc, 'approval_status', None) == "Factory Approved":
            frappe.throw("Factory has already approved; first level cannot change this")
        if getattr(doc, 'approval_status', None) == "Factory Rejected":
            frappe.throw("Factory has rejected this request")
        doc.approval_status = "First Level Approved"
        if hasattr(doc, 'first_level_status'):
            doc.first_level_status = 'Approved'
        doc.save()

        # Notify Factory, SCM and Second Level user
        recipients = [SCM_EMAIL, FACTORY_EMAIL]
        if second:
            recipients.append(second)
        if third:
            recipients.append(third)
        if fourth:
            recipients.append(fourth)

        _safe_sendmail(
            recipients=recipients,
            subject=f"First Level Approved: {doc.name}",
            message=_doc_link_message(doc, "First Level has approved the request"),
        )

    elif level == "second_level":
        if user != second:
            frappe.throw("Only Second Level user can perform this action")
        if getattr(doc, 'approval_status', None) != "First Level Approved":
            frappe.throw("Second level actions are allowed only after First Level approval")
        doc.approval_status = "Second Level Approved"
        if hasattr(doc, 'second_level_status'):
            doc.second_level_status = 'Approved'
        doc.save()

        # Notify Third level user (if configured) and SCM + First level per requirements
        recipients = [SCM_EMAIL]
        if first:
            recipients.append(first)
        if third:
            recipients.append(third)
        if fourth:
            recipients.append(fourth)

        _safe_sendmail(
            recipients=recipients,
            subject=f"Second Level Approved: {doc.name}",
            message=_doc_link_message(doc, "Second Level has approved the request"),
        )

    elif level == "third_level":
        if user != third:
            frappe.throw("Only Third Level user can perform this action")
        if getattr(doc, 'approval_status', None) != "Second Level Approved":
            frappe.throw("Third level actions are allowed only after Second Level approval")
        doc.approval_status = "Third Level Approved"
        if hasattr(doc, 'third_level_status'):
            doc.third_level_status = 'Approved'
        doc.save()

        # Notify SCM that document finished approvals
        _safe_sendmail(
            recipients=[SCM_EMAIL],
            subject=f"Third Level Approved: {doc.name}",
            message=_doc_link_message(doc, "Third Level has approved the request"),
        )

    else:
        frappe.throw("Invalid approval level")

    frappe.db.commit()


@frappe.whitelist()
def reject_doc(docname, level):
    """Reject a document at a given level. SCM is notified for all rejects; other recipients depend on level."""
    doc = frappe.get_doc("Adavance Payment Request", docname)
    user = frappe.session.user
    first, second, third, fourth = _get_level_users()

    # If factory has already approved, block rejects from lower levels
    if getattr(doc, 'approval_status', None) == "Factory Approved":
        frappe.throw("Factory has approved. No further rejection allowed.")

    if level == "factory":
        if user != FACTORY_EMAIL:
            frappe.throw("Only Factory can reject at factory level")
        doc.approval_status = "Factory Rejected"
        if hasattr(doc, 'factory_status'):
            doc.factory_status = 'Rejected'
        doc.save()

        # SCM must be notified
        _safe_sendmail(
            recipients=[SCM_EMAIL],
            subject=f"Factory Rejected: {doc.name}",
            message=_doc_link_message(doc, "Factory has rejected the request"),
        )

    elif level == "first_level":
        if user != first:
            frappe.throw("Only First Level user can reject at first level")
        doc.approval_status = "First Level Rejected"
        if hasattr(doc, 'first_level_status'):
            doc.first_level_status = 'Rejected'
        doc.save()

        # Notify only SCM per requirements
        _safe_sendmail(
            recipients=[SCM_EMAIL],
            subject=f"First Level Rejected: {doc.name}",
            message=_doc_link_message(doc, "First Level has rejected the request"),
        )

    elif level == "second_level":
        if user != second:
            frappe.throw("Only Second Level user can reject at second level")
        doc.approval_status = "Second Level Rejected"
        if hasattr(doc, 'second_level_status'):
            doc.second_level_status = 'Rejected'
        doc.save()

        # Notify SCM and First Level
        recipients = [SCM_EMAIL]
        if first:
            recipients.append(first)

        _safe_sendmail(
            recipients=recipients,
            subject=f"Second Level Rejected: {doc.name}",
            message=_doc_link_message(doc, "Second Level has rejected the request"),
        )

    else:
        frappe.throw("Invalid rejection level")

    frappe.db.commit()


@frappe.whitelist()
def second_level_modify(docname, changes):
    """Allow second level user to modify the document. `changes` is expected as JSON dict of field->value."""
    import json

    doc = frappe.get_doc("Adavance Payment Request", docname)
    user = frappe.session.user
    _, second, _, _ = _get_level_users()

    if user != second:
        frappe.throw("Only Second Level user can modify at this stage")
    if getattr(doc, 'approval_status', None) != "First Level Approved":
        frappe.throw("Document can be modified by Second Level only after First Level approval")

    try:
        data = json.loads(changes) if isinstance(changes, str) else changes
    except Exception:
        frappe.throw("Invalid changes payload; expected JSON")

    for k, v in data.items():
        # only update existing fields
        if hasattr(doc, k):
            setattr(doc, k, v)

    doc.save()

    # Notify SCM, First Level and Factory about the modification
    first, _, _, _ = _get_level_users()
    recipients = [SCM_EMAIL]
    if first:
        recipients.append(first)
    recipients.append(FACTORY_EMAIL)

    _safe_sendmail(
        recipients=recipients,
        subject=f"Advance Payment Request Modified: {doc.name}",
        message=_doc_link_message(doc, "Second Level has modified the request; please review"),
    )

    frappe.db.commit()


@frappe.whitelist()
def third_level_comment(docname, comment):
    """Third level user can add an optional comment and 'proceed'. SCM gets notified on comment or proceed."""
    doc = frappe.get_doc("Adavance Payment Request", docname)
    user = frappe.session.user
    _, _, third, _ = _get_level_users()

    if user != third:
        frappe.throw("Only Third Level user can comment/proceed")
    if getattr(doc, 'approval_status', None) != "Second Level Approved":
        frappe.throw("Third Level actions allowed only after Second Level approval")

    if comment:
        doc.add_comment("Comment", comment)

        _safe_sendmail(
            recipients=[SCM_EMAIL],
            subject=f"Third Level Comment on {doc.name}",
            message=_doc_link_message(doc, "Third Level has added a comment") + f"<p>Comment: {frappe.utils.escape_html(comment)}</p>",
        )

    # If 'proceed' is intended, the front-end should call `approve_doc(docname, 'third_level')` afterwards.

    frappe.db.commit()


@frappe.whitelist()
def get_level_users():
    """Return configured level users for client-side UI."""
    first, second, third, fourth = _get_level_users()
    return {"first": first, "second": second, "third": third, "fourth": fourth}


@frappe.whitelist()
def scm_resubmit(docname, changes):
    """Allow SCM to modify the document after rejection and resubmit to factory/first level."""
    import json

    if frappe.session.user != SCM_EMAIL:
        frappe.throw("Only SCM can resubmit the document")

    doc = frappe.get_doc("Adavance Payment Request", docname)

    try:
        data = json.loads(changes) if isinstance(changes, str) else changes
    except Exception:
        frappe.throw("Invalid changes payload; expected JSON")

    for k, v in data.items():
        if hasattr(doc, k):
            setattr(doc, k, v)

    # set status back to Resubmitted so factory/first can act again
    doc.approval_status = "Resubmitted by SCM"
    # reset per-level status fields so approvers see pending state
    if hasattr(doc, 'factory_status'):
        doc.factory_status = ''
    if hasattr(doc, 'first_level_status'):
        doc.first_level_status = ''
    if hasattr(doc, 'second_level_status'):
        doc.second_level_status = ''
    if hasattr(doc, 'third_level_status'):
        doc.third_level_status = ''
    doc.save()

    # Notify Factory and First Level (and others configured)
    first, second, third, fourth = _get_level_users()
    recipients = [FACTORY_EMAIL]
    if first:
        recipients.append(first)
    if second:
        recipients.append(second)
    if third:
        recipients.append(third)
    if fourth:
        recipients.append(fourth)

    _safe_sendmail(
        recipients=recipients,
        subject=f"Advance Payment Request Resubmitted: {doc.name}",
        message=_doc_link_message(doc, "SCM has modified and resubmitted the request; please review"),
    )

    frappe.db.commit()