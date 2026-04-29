from rest_framework import serializers
from .models import Merchant, Transaction

class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ['id', 'type', 'amount_paise', 'status', 'bank_account_id', 'created_at', 'updated_at', 'idempotency_key']
        read_only_fields = ['id', 'status', 'created_at', 'updated_at']

class PayoutRequestSerializer(serializers.Serializer):
    amount_paise = serializers.IntegerField(min_value=1)
    bank_account_id = serializers.CharField(max_length=255)

class MerchantSerializer(serializers.ModelSerializer):
    balances = serializers.SerializerMethodField()
    
    class Meta:
        model = Merchant
        fields = ['id', 'name', 'balances']
        
    def get_balances(self, obj):
        return obj.get_balances()
