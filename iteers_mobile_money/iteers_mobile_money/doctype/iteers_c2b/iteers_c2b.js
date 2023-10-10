// Copyright (c) 2023, ITEERS and contributors
// For license information, please see license.txt

frappe.ui.form.on('Iteers c2b', {
	// refresh: function(frm) {

	// }
	register: function(frm){
		frappe.call({
			method: "register",
			doc: frm.doc,
			callback: function(res) {

				refresh_field('registered')
				refresh_field('response')
			}
		});
	}
});
