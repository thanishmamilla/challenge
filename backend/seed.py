import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from payouts.models import Merchant, Transaction

def run():
    if Merchant.objects.exists():
        print("Database already seeded.")
        return

    m1 = Merchant.objects.create(name="TechCorp India")
    m2 = Merchant.objects.create(name="Design Studio Bangalore")
    m3 = Merchant.objects.create(name="Freelance Dev")

    # Seed credits
    # TechCorp: 50,000 INR (5,000,000 paise)
    Transaction.objects.create(
        merchant=m1,
        type=Transaction.CREDIT,
        amount_paise=5000000,
        status=Transaction.COMPLETED
    )

    # Design Studio: 150,000 INR
    Transaction.objects.create(
        merchant=m2,
        type=Transaction.CREDIT,
        amount_paise=15000000,
        status=Transaction.COMPLETED
    )

    # Freelance Dev: 10,000 INR
    Transaction.objects.create(
        merchant=m3,
        type=Transaction.CREDIT,
        amount_paise=1000000,
        status=Transaction.COMPLETED
    )

    print("Seeded 3 merchants with credits.")

if __name__ == "__main__":
    run()
