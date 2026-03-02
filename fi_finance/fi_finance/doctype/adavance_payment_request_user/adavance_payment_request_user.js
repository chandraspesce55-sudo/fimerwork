frappe.ui.form.on("Adavance Payment Request User", {
    refresh(frm) {

        // Factory Level buttons
        if (frappe.session.user === "kavithakc8124@gmail.com") {
            frm.add_custom_button("Factory Approve", function() {
                update_status(frm, "Factory Approved");
            });
            frm.add_custom_button("Factory Reject", function() {
                update_status(frm, "Factory Rejected");
            });
        }

        // First Level buttons (dynamic email)
        if (frappe.session.user === frm.doc.first_level_user &&
            !["Factory Approved", "Factory Rejected"].includes(frm.doc.approval_status)) {
            frm.add_custom_button("First Level Approve", function() {
                update_status(frm, "First Level Approved");
            });
            frm.add_custom_button("First Level Reject", function() {
                update_status(frm, "First Level Rejected");
            });
        }
    }
});

function update_status(frm, status) {
    frappe.call({
        method: "adavance_payment.doctype.adavance_payment_request_user.adavance_payment_request_user.update_approval",
        args: {
            docname: frm.doc.name,
            status: status
        },
        callback: function(r) {
            frappe.msgprint(r.message);
            frm.reload_doc();
        }
    });
}