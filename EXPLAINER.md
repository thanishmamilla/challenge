# Playto Payout Engine Notes

I focused mostly on getting the architecture and race conditions right. Here is a breakdown of how the backend handles everything.

## Data Integrity

The prompt mentioned making sure balance calculations are airtight. If we just stored the balance as an integer on the merchant and tried adding or subtracting from it, a bug or race condition would eventually corrupt the data. 

Instead, I didn't store the balance at all. The Transaction table is the only source of truth. Every payment in is a credit, and every payout is a debit. Amounts are stored as big integers in paise so we never deal with floats.

To get the balance, we just aggregate the ledger directly in the database:
- Available Balance is the sum of all completed credits minus the sum of any pending, processing, or completed debits.
- Held Balance is just the sum of the debits that are still pending or processing.

If a transaction fails, it naturally stops being subtracted from the available balance, which makes returning funds atomic and automatic.

## Concurrency and Double Spends

Check-then-deduct race conditions are the easiest way to lose money. If a merchant has 100 rupees and hits the payout button twice for 60 rupees at the exact same time, two threads could read the 100 rupee balance and approve both.

I used Django's select_for_update to handle this. When a payout request hits the API:
1. It opens a database transaction.
2. It locks the specific Merchant row. 
3. It calculates the available balance.
4. If there are enough funds, it creates the pending transaction and commits.

Because of the database lock, any simultaneous requests for the same merchant literally have to wait until the first one is done. By the time the second request gets the lock, the balance has been updated and it gets rejected. 

(Note: I built this using SQLite locally, which simulates this with db-level locks, but the code works exactly the same way using row-level locks on Postgres).

## Idempotency

To stop duplicate payouts from network retries, the API requires an Idempotency-Key header. 

We check the transaction table to see if a transaction with that key and merchant ID was created in the last 24 hours. If it was, the API just returns the existing transaction data without doing anything.

I put this check inside the select_for_update lock as well. This handles the rare edge case where two identical requests arrive so fast that the first one hasn't finished writing to the database by the time the second one checks for it.

## Background Worker & Retries

I used django-q2 for the background worker since Redis wasn't natively available on my machine, and it uses the database as a broker which fits the requirements.

When a payout is created, it triggers an async task. That task picks up the transaction, moves it to processing, and simulates a bank API call. I added a lock on the transaction row here too, just in case a retry task tries to grab it at the exact same time.

For retries, there is a scheduled task that runs every minute. It looks for any transactions stuck in processing for more than 30 seconds. It increments an attempts counter and re-queues them. If a transaction fails 3 times, it gets marked as failed, and the funds are instantly released back to the merchant's available balance.
