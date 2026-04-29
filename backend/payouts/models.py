import uuid
from django.db import models
from django.db.models import Sum, Q
from django.db.models.functions import Coalesce

class Merchant(models.fields.UUIDField):
    pass # Wait, let's just use regular model definition

class Merchant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)

    def get_balances(self):
        # Calculate available balance and held balance dynamically
        totals = self.transactions.aggregate(
            credits=Coalesce(Sum('amount_paise', filter=Q(type=Transaction.CREDIT, status=Transaction.COMPLETED)), 0),
            completed_debits=Coalesce(Sum('amount_paise', filter=Q(type=Transaction.DEBIT, status=Transaction.COMPLETED)), 0),
            held_debits=Coalesce(Sum('amount_paise', filter=Q(type=Transaction.DEBIT, status__in=[Transaction.PENDING, Transaction.PROCESSING])), 0)
        )
        
        credits = totals['credits']
        completed_debits = totals['completed_debits']
        held_debits = totals['held_debits']
        
        available_balance = credits - (completed_debits + held_debits)
        total_balance = available_balance + held_debits # Technically total minus completed debits? Total balance = what is displayed? Usually total = available + held.
        
        return {
            'available_balance': available_balance,
            'held_balance': held_debits,
            'total_balance': available_balance + held_debits
        }

    def __str__(self):
        return self.name


class Transaction(models.Model):
    CREDIT = 'CREDIT'
    DEBIT = 'DEBIT'
    TYPE_CHOICES = [
        (CREDIT, 'Credit'),
        (DEBIT, 'Debit'),
    ]

    PENDING = 'PENDING'
    PROCESSING = 'PROCESSING'
    COMPLETED = 'COMPLETED'
    FAILED = 'FAILED'
    STATUS_CHOICES = [
        (PENDING, 'Pending'),
        (PROCESSING, 'Processing'),
        (COMPLETED, 'Completed'),
        (FAILED, 'Failed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, related_name='transactions')
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    amount_paise = models.BigIntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    
    idempotency_key = models.CharField(max_length=255, null=True, blank=True, db_index=True)
    bank_account_id = models.CharField(max_length=255, null=True, blank=True)
    
    attempts = models.IntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.type} {self.amount_paise} - {self.status}"
