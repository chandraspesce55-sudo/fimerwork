frappe.ui.form.on('Adavance Payment Request', {
    refresh: function(frm) {
        if (frm.is_new()) return;

        // Default: read-only. We'll selectively allow editing below.
        frm.set_read_only();

        // Don't show buttons after factory final approval
        if (frm.doc.approval_status === 'Factory Approved') return;

        // Get configured level users from server
        frappe.call({
            method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.get_level_users',
            callback: function(r) {
                const users = r.message || {};
                const first = users.first;
                const second = users.second;
                const third = users.third;
                const fourth = users.fourth;
                const me = frappe.session.user;

                // Factory actions
                if (me === 'kavithakc8124@gmail.com') {
                    if (!frm.doc.approval_status || frm.doc.approval_status.indexOf('Factory') === -1) {
                        frm.add_custom_button('Factory Approve', function() {
                            frappe.confirm('Approve this document as Factory?', function() {
                                frappe.call({
                                    method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.approve_doc',
                                    args: { docname: frm.doc.name, level: 'factory' },
                                    freeze: true,
                                    callback: function() { frm.reload_doc(); }
                                });
                            });
                        });

                        frm.add_custom_button('Factory Reject', function() {
                            frappe.confirm('Reject this document as Factory?', function() {
                                frappe.call({
                                    method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.reject_doc',
                                    args: { docname: frm.doc.name, level: 'factory' },
                                    freeze: true,
                                    callback: function() { frm.reload_doc(); }
                                });
                            });
                        });
                    }
                }

                // First level actions — allow editing when document is Draft or Resubmitted
                if (me === first) {
                    if (!frm.doc.approval_status || frm.doc.approval_status === 'Resubmitted by SCM' || frm.doc.approval_status === 'Draft') {
                        // allow first level to edit fields
                        frm.set_read_only(false);
                    }

                    if (frm.doc.approval_status !== 'Factory Approved' && frm.doc.approval_status !== 'Factory Rejected') {
                        frm.add_custom_button('Approve (First)', function() {
                            frappe.call({
                                method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.approve_doc',
                                args: { docname: frm.doc.name, level: 'first_level' },
                                freeze: true,
                                callback: function() { frm.reload_doc(); }
                            });
                        });

                        frm.add_custom_button('Reject (First)', function() {
                            frappe.confirm('Reject this document?', function() {
                                frappe.call({
                                    method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.reject_doc',
                                    args: { docname: frm.doc.name, level: 'first_level' },
                                    freeze: true,
                                    callback: function() { frm.reload_doc(); }
                                });
                            });
                        });
                    }
                }

                // Second level actions — allow editing and modifications when First approved
                if (me === second) {
                    if (frm.doc.approval_status === 'First Level Approved') {
                        // allow second level to edit fields
                        frm.set_read_only(false);

                        frm.add_custom_button('Modify (Second)', function() {
                            const d = new frappe.ui.Dialog({
                                title: 'Second Level Modify',
                                fields: [ { fieldname: 'changes', fieldtype: 'Text', label: 'Changes (JSON)' } ],
                                on_submit: function(data) {
                                    const payload = data.changes;
                                    try { JSON.parse(payload); } catch(e) { frappe.msgprint('Invalid JSON'); return; }
                                    frappe.call({
                                        method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.second_level_modify',
                                        args: { docname: frm.doc.name, changes: payload },
                                        freeze: true,
                                        callback: function() { d.hide(); frm.reload_doc(); }
                                    });
                                }
                            });
                            d.show();
                        });

                        frm.add_custom_button('Approve (Second)', function() {
                            frappe.call({
                                method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.approve_doc',
                                args: { docname: frm.doc.name, level: 'second_level' },
                                freeze: true,
                                callback: function() { frm.reload_doc(); }
                            });
                        });

                        frm.add_custom_button('Reject (Second)', function() {
                            frappe.confirm('Reject this document?', function() {
                                frappe.call({
                                    method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.reject_doc',
                                    args: { docname: frm.doc.name, level: 'second_level' },
                                    freeze: true,
                                    callback: function() { frm.reload_doc(); }
                                });
                            });
                        });
                    }
                }

                // Third level comment/proceed
                if (me === third && frm.doc.approval_status === 'Second Level Approved') {
                    frm.add_custom_button('Comment / Proceed (Third)', function() {
                        const d = new frappe.ui.Dialog({
                            title: 'Third Level Action',
                            fields: [ { fieldname: 'comment', fieldtype: 'Small Text', label: 'Comment (optional)' } ],
                            on_submit: function(data) {
                                if (data.comment) {
                                    frappe.call({
                                        method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.third_level_comment',
                                        args: { docname: frm.doc.name, comment: data.comment },
                                        freeze: true
                                    });
                                }
                                // proceed
                                frappe.call({
                                    method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.approve_doc',
                                    args: { docname: frm.doc.name, level: 'third_level' },
                                    freeze: true,
                                    callback: function() { d.hide(); frm.reload_doc(); }
                                });
                            }
                        });
                        d.show();
                    });
                }

                // SCM: allow edit and resubmit at any time (resets approval flow)
                if (me === 'chandraspesce55@gmail.com') {
                    // SCM can always edit the form to apply fixes
                    frm.set_read_only(false);

                    // Show resubmit button to allow SCM to make changes and push back to approvers
                    frm.add_custom_button('SCM Modify & Resubmit', function() {
                        const d = new frappe.ui.Dialog({
                            title: 'SCM Modify & Resubmit',
                            fields: [ { fieldname: 'changes', fieldtype: 'Text', label: 'Changes (JSON) - optional' } ],
                            on_submit: function(data) {
                                const payload = data.changes || '{}';
                                try { JSON.parse(payload); } catch(e) { frappe.msgprint('Invalid JSON'); return; }
                                frappe.call({
                                    method: 'fi_finance.fi_finance.doctype.adavance_payment_request.adavance_payment_request.scm_resubmit',
                                    args: { docname: frm.doc.name, changes: payload },
                                    freeze: true,
                                    callback: function() { d.hide(); frm.reload_doc(); }
                                });
                            }
                        });
                        d.show();
                    });
                }
            }
        });
    }
});