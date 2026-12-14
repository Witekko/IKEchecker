"""Wykorzystanie rocznego limitu wpłat na IKE (mały pierścień w nagłówku dashboardu)."""
from django.db.models import Sum
from django.utils import timezone

from core.config import IKE_LIMITS
from core.models import Transaction


def ike_limit_status(portfolio, today=None):
    """Wpłaty na IKE w bieżącym roku na tle limitu; None, gdy portfel to nie IKE w PLN.

    Liczą się same wpłaty: częściowy zwrot z IKE nie odnawia limitu, więc wypłat nie odejmujemy.
    """
    year = (today or timezone.localdate()).year
    limit = IKE_LIMITS.get(year)
    if portfolio is None or portfolio.portfolio_type != 'IKE' or portfolio.currency != 'PLN' or not limit:
        return None
    paid = float(Transaction.objects.filter(
        portfolio=portfolio, type='DEPOSIT', amount__gt=0, date__year=year,
    ).exclude(  # przeniesione akcje (importers/transfers.py) to nie wpłata do limitu
        xtb_id__startswith='TRANSFER-',
    ).aggregate(total=Sum('amount'))['total'] or 0)
    pct = round(paid / limit * 100)
    return {
        'year': year,
        'pct': pct,
        'ring': min(pct, 100),
        'paid': f"{paid:,.0f}".replace(',', ' '),
        'limit': f"{limit:,}".replace(',', ' '),
    }
