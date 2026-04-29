from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import MerchantViewSet, PayoutView

router = DefaultRouter()
router.register(r'merchants', MerchantViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path('payouts/', PayoutView.as_view(), name='payouts'),
]
