# Copyright (c) 2023, ITEERS and contributors
# For license information, please see license.txt

from __future__ import unicode_literals
from types import new_class
import frappe
from frappe.model.document import Document

#application level/local imports
from erpnext.accounts.doctype.payment_entry.payment_entry import get_outstanding_reference_documents


class MobilePaymentEntry(Document):
	'''
	This is the external Payment Entry 
	Document class
	'''
 
	def validate(self):
		'''
		Method that runs validation before the document is
		saved
		'''

		# validate  fields
		self.validate_fields()

	def before_save(self):
		'''
		Method that runs before the document is 
		saved
		'''

		#check status hence action
		if self.status == "Draft":			
			pass
		elif self.status == "Submitted":
			#prepare erpnext payment details
			self.prepare_payment_entry_details()
			
			self.create_payment_entry()
				
	def validate_fields(self):
		'''
		Method that validates the given
		fields
		'''
		if self.status == "Draft":
			pass
		elif self.status == "Submitted":
			required_fields = [
				{'field_name':'Amount','value':self.amount},
				{'field_name':'Mode of Payment','value':self.mode_of_payment},
				{'field_name':'Type of Entry','value':self.type_of_entry}
			]
			#loop through required fields
			for field in required_fields:
				if not field.get('value'):
					frappe.throw('The {} field is required'.format(field['field_name']))
			#check payment references where required
			if self.mode_of_payment != "Cash" \
			and not self.payment_reference:
				frappe.throw("A payment reference is required")

	def prepare_payment_entry_details(self):
		'''
		Method that prepares the required details for new payment entry
		'''
	
		#get mobile payment settings
		mobile_payment_settings_doc = frappe.db.get_all("Mobile Payment Settings", filters={"mpesa_shortcode": self.business_short_code}, fields=["*"])

		if mobile_payment_settings_doc[0]:
			mobile_payment_settings = mobile_payment_settings_doc[0]
   
		#define details based on account details status
		customer = mobile_payment_settings.get("unassigned_customer")
		company = mobile_payment_settings.get("company")
		paid_from = mobile_payment_settings.get("account_paid_from_unassigned")
		paid_to = mobile_payment_settings.get("account_paid_to_unassigned")
		acc_currency = mobile_payment_settings.get("account_currency_unassigned")
		#compile the erpnext payment details 
		self.payment_details = {
			'customer':customer,
			'company':company,
			'paid_from':paid_from,
			'paid_to':paid_to,
			'acc_currency':acc_currency
		}

	def create_payment_entry(self):
		'''
		Method that creates a payment entry for an associated 
		customer
		'''
		#check if the document is already linked with payment entry
		if self.linked_payment_entry:
			return 

		#create new payment entry doc
		new_payment = frappe.new_doc("Payment Entry")
		new_payment.payment_type = self.type_of_entry
		new_payment.party_type = "Customer"
		new_payment.party = self.payment_details['customer']
		new_payment.company = self.payment_details['company']
		new_payment.mode_of_payment = self.mode_of_payment
		new_payment.paid_from = self.payment_details['paid_from']
		new_payment.paid_to = self.payment_details['paid_to']
		new_payment.paid_to_account_currency = self.payment_details['acc_currency']
		new_payment.received_amount = self.amount
		new_payment.paid_amount = self.amount
		
		try:
			new_payment.validate()
		except Exception as e:
			frappe.throw(e)
		#now save to database()
		new_payment.save(ignore_permissions = True)
		frappe.db.commit()
		#now submite the payment entry
		# new_payment.submit()
		frappe.db.commit()
		#Now add the linked payment entry to payment entry
		self.linked_payment_entry = new_payment.name




		
		



