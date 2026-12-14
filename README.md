# Maa Annapurna Hindu Hotel — Android Admin + Dine-in QR Ordering

## Included
- Bengali/English customer menu with quantity selection.
- Dine-in orders require customer name, phone and table number.
- Cash at counter or UPI choice.
- SQLite order database.
- PIN-protected Android-friendly admin dashboard.
- Dashboard refreshes every 5 seconds; if it detects a new order while open, it attempts sound and vibration.
- Admin can update order preparation and payment status.
- QR endpoint at `/qr.png`.

## Local test
Requires Python 3.10+:
1. `python -m venv .venv`
2. Activate it (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on Mac/Linux).
3. `pip install -r requirements.txt`
4. Set environment variables before public use:
   - `ADMIN_PIN` to a private PIN
   - `SECRET_KEY` to a long random secret
   - `BASE_URL` to the final public HTTPS URL
   - `UPI_ID` to the hotel's verified UPI ID (example format: merchant@bank)
   - `UPI_NAME` to the merchant name
5. `python app.py`
6. Customer menu: `http://127.0.0.1:5000/`
7. Admin login: `http://127.0.0.1:5000/admin/login`
8. QR preview: `http://127.0.0.1:5000/qr.png`

## Deployment required before real customers use it
This project is source code only; it is not hosted or publicly reachable yet.
Deploy to a Python-capable host with HTTPS and a persistent disk/volume. Set BASE_URL to the final HTTPS domain, then print `/qr.png`.
SQLite orders can be lost if the hosting provider's filesystem is ephemeral; configure persistent storage or migrate to managed PostgreSQL before launch.

## UPI notes
The UPI button creates a UPI intent link for a supported payment app. It does not verify payment automatically. The admin must check the merchant's UPI app/bank notification and mark the order Paid manually. Do not treat a screenshot as proof of payment.

## Android admin
Open `https://your-domain/admin/login` in Chrome on the Android phone, log in, then use Chrome menu > Add to Home screen / Install app.
Keep the dashboard open and allow sound/vibration. Browser background restrictions may delay notifications; this starter does not provide guaranteed push notifications when the browser is closed.

## Before launch
- Confirm all menu prices and item names.
- Add the hotel's UPI ID.
- Change default Admin PIN and SECRET_KEY.
- Test several dummy orders and payment-status updates.
- Put a small notice on each table: "Scan QR, select items, enter table number, and place order."
- Keep a staff member checking the dashboard.
