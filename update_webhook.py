# -*- coding: utf-8 -*-
from twilio.rest import Client
from dotenv import load_dotenv
import os

load_dotenv()

account_sid = os.getenv('TWILIO_ACCOUNT_SID')
auth_token  = os.getenv('TWILIO_AUTH_TOKEN')
phone_num   = os.getenv('TWILIO_PHONE_NUMBER')

print("Account SID : " + str(account_sid))
print("Phone Number: " + str(phone_num))
print()

client = Client(account_sid, auth_token)

numbers = client.incoming_phone_numbers.list(phone_number=phone_num)

if not numbers:
    print("ERROR: No Twilio number found matching " + str(phone_num))
    exit(1)

phone_number = numbers[0]

WEBHOOK_URL = 'https://reconvene-senate-armrest.ngrok-free.dev/incoming-call'

phone_number.update(
    voice_url=WEBHOOK_URL,
    voice_method='POST'
)

print("[SUCCESS] Webhook updated successfully!")
print("   Number SID : " + phone_number.sid)
print("   Voice URL  : " + WEBHOOK_URL)
print("   Method     : POST")
