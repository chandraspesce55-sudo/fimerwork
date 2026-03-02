import frappe
from frappe.model.document import Document

SCM_EMAIL = "chandraspesce55@gmail.com"
FACTORY_EMAIL = "kavithakc8124@gmail.com"

class AdavancePaymentRequestUser(Document):
    pass

@frappe.whitelist()
def update_approval(docname, status):
    doc = frappe.get_all("Advance Payment Request User",limit=1)
    frappe,log_error(f"{doc}")
    # Get dynamic first level email
    first_level_email = doc.first_level_user
    second_level_email = doc.second_level_user  # optional, if using
    scm_email = SCM_EMAIL
    factory_email = FACTORY_EMAIL

    old_status = doc.get("approval_status") if doc.get("approval_status") else None

    # -----------------------------
    # Factory Level Approval
    # -----------------------------
    if frappe.session.user == factory_email:
        if status not in ["Factory Approved", "Factory Rejected"]:
            frappe.throw("Invalid status for Factory Level")

        doc.approval_status = status
        doc.save(ignore_permissions=True)

        # Notify SCM
        frappe.sendmail(
            recipients=[scm_email],
            subject=f"Adavance Payment Request {doc.name} - {status}",
            message=f"Factory Level has {status} the request {doc.name}."
        )

        # Notify Second Level if approved
        if status == "Factory Approved" and second_level_email:
            frappe.sendmail(
                recipients=[second_level_email],
                subject=f"Adavance Payment Request {doc.name} Ready for Second Level",
                message=f"Request {doc.name} has been approved by Factory Level. You can now modify."
            )

        return "Factory Level decision updated"

    # -----------------------------
    # First Level Approval
    # -----------------------------
    if frappe.session.user == first_level_email:
        if old_status in ["Factory Approved", "Factory Rejected"]:
            frappe.throw("Factory Level already made a decision. Cannot modify.")

        if status not in ["First Level Approved", "First Level Rejected"]:
            frappe.throw("Invalid status for First Level")

        doc.approval_status = status
        doc.save(ignore_permissions=True)

        # Notify SCM
        frappe.sendmail(
            recipients=[scm_email],
            subject=f"Adavance Payment Request {doc.name} - {status}",
            message=f"First Level has {status} the request {doc.name}."
        )

        # Notify Second Level if approved
        if status == "First Level Approved" and second_level_email:
            frappe.sendmail(
                recipients=[second_level_email],
                subject=f"Adavance Payment Request {doc.name} Ready for Second Level",
                message=f"Request {doc.name} has been approved by First Level. You can now modify."
            )

        # Notify Factory Head
        frappe.sendmail(
            recipients=[factory_email],
            subject=f"Adavance Payment Request {doc.name} Updated by First Level",
            message=f"Request {doc.name} has been approved/rejected by First Level."
        )

        return "First Level decision updated"

    frappe.throw("Not Authorized")


# -------------------------------
# Second Level Modification
# -------------------------------
@frappe.whitelist()
def update_second_level(docname, fieldname, value):
    doc = frappe.get_doc("Adavance Payment Request User", docname)

    # Only allow modification after approval
    if doc.approval_status not in ["Factory Approved", "First Level Approved"]:
        frappe.throw("Approval not completed yet. Cannot modify.")

    doc.set(fieldname, value)
    doc.save(ignore_permissions=True)

    # Notify SCM only
    scm_email = SCM_EMAIL
    frappe.sendmail(
        recipients=[scm_email],
        subject=f"Adavance Payment Request {doc.name} Modified by Second Level",
        message=f"Request {doc.name} has been modified by Second Level. Current Status: {doc.approval_status}"
    )

    return "Second Level Updated Successfully"