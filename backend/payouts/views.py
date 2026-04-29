from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.views import APIView
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
import logging

from .models import Merchant, Transaction
from .serializers import MerchantSerializer, TransactionSerializer, PayoutRequestSerializer
from .tasks import process_payout_task

logger = logging.getLogger(__name__)

class MerchantViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Merchant.objects.all()
    serializer_class = MerchantSerializer

    @action(detail=True, methods=['get'])
    def transactions(self, request, pk=None):
        merchant = self.get_object()
        transactions = merchant.transactions.all().order_by('-created_at')
        serializer = TransactionSerializer(transactions, many=True)
        return Response(serializer.data)


class PayoutView(APIView):
    def post(self, request, *args, **kwargs):
        # We need to know which merchant is making the request. 
        # For simplicity, we assume there's a merchant_id in the request header or body.
        # Let's say merchant_id is passed in the body or header. 
        # But wait, typically it's authenticated. Since we have no auth, let's pass merchant_id in headers or body.
        # Actually, let's pass it in the body for testing.
        merchant_id = request.data.get('merchant_id')
        idempotency_key = request.headers.get('Idempotency-Key')
        
        if not merchant_id:
            return Response({"error": "merchant_id is required."}, status=status.HTTP_400_BAD_REQUEST)
            
        if not idempotency_key:
            return Response({"error": "Idempotency-Key header is required."}, status=status.HTTP_400_BAD_REQUEST)

        serializer = PayoutRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        amount_paise = serializer.validated_data['amount_paise']
        bank_account_id = serializer.validated_data['bank_account_id']

        # 1. Idempotency Check (outside the lock to be fast, but we also re-check inside or rely on constraints)
        # Check if transaction exists within the last 24 hours
        time_threshold = timezone.now() - timedelta(hours=24)
        existing_tx = Transaction.objects.filter(
            merchant_id=merchant_id,
            idempotency_key=idempotency_key,
            created_at__gte=time_threshold
        ).first()

        if existing_tx:
            # Idempotent response
            return Response(TransactionSerializer(existing_tx).data, status=status.HTTP_200_OK)

        # 2. Concurrency Control and Check-then-Deduct
        try:
            with transaction.atomic():
                # Lock the merchant row
                try:
                    merchant = Merchant.objects.select_for_update().get(id=merchant_id)
                except Merchant.DoesNotExist:
                    return Response({"error": "Merchant not found."}, status=status.HTTP_404_NOT_FOUND)

                # Double check idempotency inside lock to prevent race condition on creating the idempotency key itself
                existing_tx_locked = Transaction.objects.filter(
                    merchant_id=merchant_id,
                    idempotency_key=idempotency_key,
                    created_at__gte=time_threshold
                ).first()
                
                if existing_tx_locked:
                    return Response(TransactionSerializer(existing_tx_locked).data, status=status.HTTP_200_OK)

                # Calculate available balance
                balances = merchant.get_balances()
                available_balance = balances['available_balance']

                if available_balance < amount_paise:
                    return Response({"error": "Insufficient balance.", "available_balance": available_balance}, status=status.HTTP_400_BAD_REQUEST)

                # Create PENDING transaction
                new_tx = Transaction.objects.create(
                    merchant=merchant,
                    type=Transaction.DEBIT,
                    amount_paise=amount_paise,
                    status=Transaction.PENDING,
                    bank_account_id=bank_account_id,
                    idempotency_key=idempotency_key
                )

        except Exception as e:
            logger.error(f"Error processing payout: {str(e)}")
            return Response({"error": "Internal server error."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # 3. Trigger Background Worker
        from django_q.tasks import async_task
        async_task('payouts.tasks.process_payout_task', new_tx.id)

        return Response(TransactionSerializer(new_tx).data, status=status.HTTP_201_CREATED)
