# Copyright (c) 2023, ITEERS and contributors
# For license information, please see license.txt

from frappe.model.document import Document
import frappe
from decouple import config
import requests
from frappe import enqueue
from datetime import datetime
import base64


class Iteersc2b(Document):
	@frappe.whitelist()
	def oauth(self):
		'''
		Function that uses the consumer key and consumer secret
		to generate and authorization token for a given MPesa app
		'''
		return self.gen_oauth()

	def gen_password(self):
		organization_shortcode = self.short_code
		passkey = "bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919"
		timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
		password = base64.b64encode((organization_shortcode + passkey + timestamp).encode('ascii')).decode('utf-8') 
	
		return password, timestamp

	@frappe.whitelist()
	def gen_oauth(self):
		consumer_key = self.api_consumer_key
		consumer_secret = self.api_consumer_secret
		password = base64.b64encode((consumer_key + ":" + consumer_secret).encode('ascii')).decode('utf-8')
		headers = {
			'Authorization': 'Basic ' + password,
			'Content-type': 'application/json'
		}
  
		if self.production:
			mpesa_auth_url = 'https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials'
		else:
			mpesa_auth_url = 'https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials'
	
		#send http request
		data = (requests.get(mpesa_auth_url, headers=headers )).json()
		# print(data)
		return data['access_token']
	

	@frappe.whitelist()
	def register(self):
		'''
		Function that registers the validation and confirmation urls for an APP
		in MPesa
		'''
		organization_shortcode = self.short_code
		transaction_state = self.transaction_state
		base_url = self.base_url
  
		#determine whether mpesa is production or test
		if self.production:
			mpesa_endpoint = 'https://api.safaricom.co.ke/mpesa/c2b/v1/registerurl'
			
		else:
			mpesa_endpoint = 'https://sandbox.safaricom.co.ke/mpesa/c2b/v1/registerurl'
		
		headers = {
			'Authorization': 'Bearer ' + self.oauth(),
			'Content-type': 'application/json'
		}
  
		req_body = {
			"ShortCode":organization_shortcode,
			"ResponseType":transaction_state,
			"ConfirmationURL": base_url +"api/method/iteers_mobile_money.iteers_mobile_money.doctype.iteers_c2b.iteers_c2b.confirm",
			"ValidationURL": base_url +"api/method/iteers_mobile_money.iteers_mobile_money.doctype.iteers_c2b.iteers_c2b.validate"
		}

		response_data = requests.post(
			mpesa_endpoint,
			json = req_body,
			headers = headers
		)
		
		response_result = response_data.json()
		if not response_result.get("requestId") in response_result.keys():
			self.registered = "Registered"
		else:
			frappe.throw(response_result.get("errorMessage"))
  		#return the response data
	
		return response_data.json()

#define global variables
safcom_whitelisted_ips = [
	"192.201.214.200","196.201.214.206","196.201.213.114","196.201.214.207",
	"196.201.214.208","196. 201.213.44","196.201.212.127","196.201.212.128",
	"196.201.212.129","196.201.212.136","196.201.212.74","196.201.212.69", "127.0.0.1"
]


@frappe.whitelist(allow_guest = True)
def confirm():
	'''
	This is an endpoint that receives confirmation from 
	Mpesa when a transation is completed successfully
	'''
	request_ip = frappe.local.request_ip
	if request_ip in safcom_whitelisted_ips:
		transaction = get_request_form_data()
		print(transaction)
		#enque the payment data for processing and submission
		enqueue_transaction_payment_processing(transaction)
		print(transaction)
		
		#return process status
		return {
			'status':True,
			'message':"Transaction added successfully"
		}
	else:
		return {
			'status':False,"message":"An error occured"
		}
	

@frappe.whitelist(allow_guest = True)
def validate():
	'''
	Function that recives a validation request from mpesa before a
	transaction is completed. A request is only sent to this URL is 
	external validation is activated
	'''			
	# The file is automatically closed when the 'with' block ends
	request_ip = frappe.local.request_ip
	# print(request_ip)
	if request_ip in safcom_whitelisted_ips:
		response = frappe._dict({
			"ResultCode": 0,
			"ResultDesc":"Accepted"
		})
	else:
		response = frappe._dict({
			"ResultCode": "C2B00016",
			"ResultDesc":"Rejected"
        })
	#return a response to allow mpesa Accept payment
	frappe.local.response = response
	# print(frappe.local.response)
 
def process_payment(transaction):
	'''
	Function that uses the data from the transaction response i.e confirm
	url to create process payment that can be stored locally
	input: 
	 	transaction - dict
	 output:
	 	None
	'''
	#set the user to Administrator to avoid permission issue
	frappe.session.user = "Administrator"

	# {'TransactionType': 'Pay Bill', 'TransID': 'RJ30HPV3A4', 'TransTime': '20231003215555', 'TransAmount': '1.00', 'BusinessShortCode': '123115', 'BillRefNumber': 'test', 'InvoiceNumber': '', 'OrgAccountBalance': '840.00', 'ThirdPartyTransID': '', 'MSISDN': '2547 ***** 560', 'FirstName': 'Daniel'}
	
 	#get various details
	customer_acc = transaction.get('BillRefNumber')
	customer_phone_num = transaction.get('MSISDN')
	customer_first_name = transaction.get('FirstName')
	customer_middle_name = transaction.get('MiddleName')
	customer_last_name = transaction.get('LastName')
	transaction_amount = transaction.get('TransAmount')
	transaction_id = transaction.get('TransID')
	transaction_type = transaction.get('TransactionType')
	transaction_time = transaction.get('TransTime')
	business_short_code = transaction.get('BusinessShortCode')
	third_party_id = transaction.get('ThirdPartyTransID')
	invoice_number = transaction.get('InvoiceNumber')
	organization_balance = transaction.get('OrgAccountBalance')
	#now create the payment in the system here etc.
	#create external payment entry
	doc = frappe.new_doc('Mobile Payment Entry')
	doc.account  = customer_acc
	doc.amount = transaction_amount
	doc.mode_of_payment = "Mpesa"
	doc.type_of_entry = "Receive"
	doc.payment_reference = transaction_id
	doc.customer_phone_number = customer_phone_num
	doc.customer_first_name = customer_first_name
	doc.customer_middle_name = customer_middle_name
	doc.customer_last_name = customer_last_name
	doc.transaction_time = transaction_time
	doc.business_short_code = business_short_code 
	doc.third_party_id = third_party_id
	doc.invoice_number = invoice_number
	doc.note = transaction_type
	doc.new_org_account_balance = organization_balance
	#now save the doc
	doc.insert(ignore_permissions = True)
	# doc.save()
	frappe.db.commit()
 
	#now  enque the saved transaction for submission
	enqueue_transaction_submission(doc.name)

def submit_payment(transaction_doc_name):
	'''
	Function that changes the status of a saved 
	transaction and to submitted allowing it 
	to make changes in the system
	input:
		transaction_doc_name - str
	output:
		None
	'''

	frappe.session.user = "Administrator"
 
	payment_doc = frappe.get_doc("Mobile Payment Entry",transaction_doc_name)
 
	payment_doc.status = "Submitted"
	payment_doc.save(ignore_permissions=True)
	frappe.db.commit()
 
def enqueue_transaction_payment_processing(transaction):
    enqueue('iteers_mobile_money.iteers_mobile_money.doctype.iteers_c2b.iteers_c2b.process_payment', transaction=transaction)

def enqueue_transaction_submission(transaction_doc_name):
    enqueue('iteers_mobile_money.iteers_mobile_money.doctype.iteers_c2b.iteers_c2b.submit_payment', transaction_doc_name=transaction_doc_name) 
    
def get_request_form_data():
    if frappe.local.form_dict.data is None:
        data = frappe.safe_decode(frappe.local.request.get_data())
    else:
        data = frappe.local.form_dict.data
    
    return frappe.parse_json(data)
