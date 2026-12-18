"""Billing cutoff: unlinks billing from the project when actual spend reaches the budget.

Triggered by the budget's Pub/Sub notifications. Only acts on actual cost (not forecast),
and only on the project named in TARGET_PROJECT. Unlinking billing stops every paid
service in the project, including the site, until billing is linked again by hand.
"""
import base64
import json
import os

import functions_framework
import google.auth
from google.auth.transport.requests import AuthorizedSession

PROJECT = os.environ["TARGET_PROJECT"]


@functions_framework.cloud_event
def stop_billing(event):
    data = json.loads(base64.b64decode(event.data["message"]["data"]).decode())
    cost = float(data.get("costAmount", 0))
    budget = float(data.get("budgetAmount", 0))
    print(f"Budget notification: cost {cost} of {budget} {data.get('currencyCode')}")
    if budget <= 0 or cost < budget:
        return
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-billing"])
    s = AuthorizedSession(creds)
    url = f"https://cloudbilling.googleapis.com/v1/projects/{PROJECT}/billingInfo"
    info = s.get(url).json()
    if not info.get("billingEnabled"):
        print("Billing already disabled")
        return
    r = s.put(url, json={"billingAccountName": ""})
    print(f"Billing disabled for {PROJECT}: {r.status_code} {r.text[:200]}")
