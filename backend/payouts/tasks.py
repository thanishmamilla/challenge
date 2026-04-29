import random
import time
from django.db import transaction
from django.utils import timezone
import logging

from .models import Transaction

logger = logging.getLogger(__name__)

def process_payout_task(transaction_id):
    logger.info(f"Starting process_payout_task for transaction {transaction_id}")
    try:
        with transaction.atomic():
            # Lock the transaction row to prevent concurrent processing/retries
            try:
                # In SQLite, select_for_update may not be row-level, but it's safe within the transaction
                tx = Transaction.objects.select_for_update().get(id=transaction_id)
            except Transaction.DoesNotExist:
                logger.error(f"Transaction {transaction_id} not found.")
                return

            if tx.status not in [Transaction.PENDING, Transaction.PROCESSING]:
                logger.info(f"Transaction {transaction_id} is already in state {tx.status}. Skipping.")
                return
                
            if tx.status == Transaction.PENDING:
                # Transition to PROCESSING
                tx.status = Transaction.PROCESSING
                tx.save()
                
    except Exception as e:
        logger.error(f"Error locking transaction {transaction_id}: {str(e)}")
        return

    # Simulate bank API (outside the lock so we don't hold the DB lock while sleeping)
    # Actually, we shouldn't hold the DB lock while doing network calls anyway!
    
    # Simulate network delay
    time.sleep(1) # We use sleep here, but in async contexts we'd just wait. This is a celery worker so sync is fine.

    # 70% success, 20% fail, 10% hang
    outcome = random.choices(
        ['SUCCESS', 'FAIL', 'HANG'], 
        weights=[70, 20, 10], 
        k=1
    )[0]

    if outcome == 'HANG':
        logger.info(f"Transaction {transaction_id} hanging in PROCESSING state.")
        return # Do nothing, it stays in PROCESSING

    # Update state based on outcome
    try:
        with transaction.atomic():
            tx = Transaction.objects.select_for_update().get(id=transaction_id)
            if tx.status != Transaction.PROCESSING:
                return # Might have been altered by another worker

            if outcome == 'SUCCESS':
                tx.status = Transaction.COMPLETED
            elif outcome == 'FAIL':
                tx.status = Transaction.FAILED
                
            tx.save()
            logger.info(f"Transaction {transaction_id} finished with status {tx.status}.")
    except Exception as e:
        logger.error(f"Error completing transaction {transaction_id}: {str(e)}")


def retry_stuck_payouts_task():
    logger.info("Running retry_stuck_payouts_task")
    # Find transactions stuck in PROCESSING for more than 30 seconds
    thirty_seconds_ago = timezone.now() - timezone.timedelta(seconds=30)
    stuck_txs = Transaction.objects.filter(
        status=Transaction.PROCESSING,
        updated_at__lt=thirty_seconds_ago
    )

    from django_q.tasks import async_task

    for tx in stuck_txs:
        # Re-try logic
        try:
            with transaction.atomic():
                tx_locked = Transaction.objects.select_for_update().get(id=tx.id)
                if tx_locked.status != Transaction.PROCESSING:
                    continue # Status changed
                    
                if tx_locked.attempts < 3:
                    tx_locked.attempts += 1
                    tx_locked.save() # This updates updated_at so it won't be picked up again immediately
                    logger.info(f"Retrying transaction {tx_locked.id}. Attempt {tx_locked.attempts}.")
                    # Wait exponential backoff? Just pass to Q with a schedule. Or simply queue it now since updated_at gives it a delay natively.
                    async_task('payouts.tasks.process_payout_task', tx_locked.id)
                else:
                    logger.info(f"Transaction {tx_locked.id} failed after {tx_locked.attempts} attempts. Moving to FAILED.")
                    tx_locked.status = Transaction.FAILED
                    tx_locked.save()
                    # The merchant's balance automatically reflects this because FAILED debits aren't subtracted from balance.
        except Exception as e:
            logger.error(f"Error retrying transaction {tx.id}: {str(e)}")
