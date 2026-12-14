import io
from django.test import TestCase
from django.utils import timezone
from decimal import Decimal
from django.contrib.auth import get_user_model
from core.models import Portfolio, Asset, Transaction, PortfolioType, TransactionType
from core.services.calculator import PortfolioCalculator
from core.services.importers.parsers import XtbParser
import pandas as pd

User = get_user_model()

class PortfolioCalculatorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="password123")
        self.portfolio = Portfolio.objects.create(
            user=self.user,
            name="Test Portfolio",
            portfolio_type=PortfolioType.STANDARD,
            currency="PLN"
        )
        self.asset = Asset.objects.create(
            symbol="TEST.PL",
            name="Test Asset",
            currency="PLN"
        )

    def test_position_id_matching(self):
        # Buy position 1: 3 shares at 100 PLN
        t1 = Transaction.objects.create(
            portfolio=self.portfolio,
            asset=self.asset,
            date=timezone.now(),
            type=TransactionType.BUY,
            amount=Decimal('-300.00'),
            quantity=Decimal('3.0000'),
            position_id="POS_123"
        )
        # Buy position 2 (cheaper): 3 shares at 80 PLN
        t2 = Transaction.objects.create(
            portfolio=self.portfolio,
            asset=self.asset,
            date=timezone.now(),
            type=TransactionType.BUY,
            amount=Decimal('-240.00'),
            quantity=Decimal('3.0000'),
            position_id="POS_456"
        )
        # Sell position 2: 3 shares at 110 PLN (referencing POS_456)
        t3 = Transaction.objects.create(
            portfolio=self.portfolio,
            asset=self.asset,
            date=timezone.now(),
            type=TransactionType.SELL,
            amount=Decimal('330.00'),
            quantity=Decimal('3.0000'),
            position_id="POS_456"
        )

        calc = PortfolioCalculator(Transaction.objects.filter(portfolio=self.portfolio)).process()
        holdings = calc.get_holdings()

        # Realized profit for POS_456 should be: 330 - 240 = 90 PLN.
        # (Standard FIFO would match against t1 first: 330 - 300 = 30 PLN).
        self.assertEqual(holdings["TEST.PL"]["realized"], 90.0)
        # Remaining open position should be t1 (POS_123) with cost of 300 PLN.
        self.assertEqual(holdings["TEST.PL"]["cost"], 300.0)
        self.assertEqual(holdings["TEST.PL"]["qty"], 3.0)

    def test_fifo_fallback(self):
        # Buy 1: no position ID, 2 shares at 100 PLN
        Transaction.objects.create(
            portfolio=self.portfolio,
            asset=self.asset,
            date=timezone.now(),
            type=TransactionType.BUY,
            amount=Decimal('-200.00'),
            quantity=Decimal('2.0000')
        )
        # Sell 1: no position ID, 2 shares at 120 PLN
        Transaction.objects.create(
            portfolio=self.portfolio,
            asset=self.asset,
            date=timezone.now(),
            type=TransactionType.SELL,
            amount=Decimal('240.00'),
            quantity=Decimal('2.0000')
        )

        calc = PortfolioCalculator(Transaction.objects.filter(portfolio=self.portfolio)).process()
        holdings = calc.get_holdings()

        # Should fallback to FIFO and calculate: 240 - 200 = 40 PLN
        self.assertEqual(holdings["TEST.PL"]["realized"], 40.0)
        self.assertEqual(holdings["TEST.PL"]["qty"], 0.0)

    def test_consolidated_currency_calculator(self):
        # Create USD portfolio
        usd_portfolio = Portfolio.objects.create(
            user=self.user,
            name="USD Portfolio",
            portfolio_type=PortfolioType.STANDARD,
            currency="USD"
        )
        # Deposit 100 USD
        Transaction.objects.create(
            portfolio=usd_portfolio,
            date=timezone.now(),
            type=TransactionType.DEPOSIT,
            amount=Decimal('100.00'),
            quantity=Decimal('0')
        )
        # Deposit 100 PLN in PLN portfolio
        Transaction.objects.create(
            portfolio=self.portfolio,
            date=timezone.now(),
            type=TransactionType.DEPOSIT,
            amount=Decimal('100.00'),
            quantity=Decimal('0')
        )
        
        # Test consolidated cash calculation targeting PLN portfolio currency
        rates = {'USD': 4.0}
        all_trans = Transaction.objects.filter(portfolio__in=[self.portfolio, usd_portfolio])
        calc = PortfolioCalculator(all_trans, portfolio_currency="PLN", currency_rates=rates).process()
        
        cash, invested = calc.get_cash_balance()
        # 100 PLN + (100 USD * 4.0) = 500 PLN
        self.assertEqual(cash, 500.0)
        self.assertEqual(invested, 500.0)

    def test_performance_calculator_currency_conversion(self):
        # Create USD portfolio
        usd_portfolio = Portfolio.objects.create(
            user=self.user,
            name="USD Portfolio",
            portfolio_type=PortfolioType.STANDARD,
            currency="USD"
        )
        # Deposit 100 USD
        Transaction.objects.create(
            portfolio=usd_portfolio,
            date=timezone.now(),
            type=TransactionType.DEPOSIT,
            amount=Decimal('100.00'),
            quantity=Decimal('0')
        )
        # Deposit 100 PLN in PLN portfolio
        Transaction.objects.create(
            portfolio=self.portfolio,
            date=timezone.now(),
            type=TransactionType.DEPOSIT,
            amount=Decimal('100.00'),
            quantity=Decimal('0')
        )
        
        rates = {'USD': 4.0}
        all_trans = Transaction.objects.filter(portfolio__in=[self.portfolio, usd_portfolio])
        from core.services.performance import PerformanceCalculator
        perf = PerformanceCalculator(all_trans, portfolio_currency="PLN", currency_rates=rates)
        
        metrics = perf.calculate_metrics(start_date=timezone.now().date(), current_total_value=500.0)
        # profit should be: current_total_value (500) - start_value (0) - net_deposits (100 PLN + 100 USD * 4.0 = 500 PLN) = 0
        self.assertEqual(metrics['profit'], 0.0)


class XtbParserTests(TestCase):
    def test_transfer_mapping(self):
        parser = XtbParser()
        # Transfer out (Negative amount)
        row_out = {
            'ID': 12345,
            'Type': 'Transfer',
            'Time': '2026-08-01 10:00:00',
            'Amount': '-100.00',
            'Comment': 'Withdrawal'
        }
        res_out = parser.parse_row(row_out)
        self.assertEqual(res_out['type'], 'WITHDRAWAL')

        # Transfer in (Positive amount)
        row_in = {
            'ID': 12346,
            'Type': 'Transfer',
            'Time': '2026-08-01 10:05:00',
            'Amount': '150.00',
            'Comment': 'Deposit'
        }
        res_in = parser.parse_row(row_in)
        self.assertEqual(res_in['type'], 'DEPOSIT')

    def test_quantity_parsing_old_and_new_formats(self):
        parser = XtbParser()
        
        # 1. Old XTB format: OPEN BUY <qty> @ <price>
        row_old = {
            'ID': 1001,
            'Type': 'Stock purchase',
            'Ticker': 'MBR.PL',
            'Time': '2026-05-15 14:34:01',
            'Amount': '-360.50',
            'Comment': 'OPEN BUY 1 @ 360.50'
        }
        res_old = parser.parse_row(row_old)
        self.assertEqual(res_old['quantity'], 1.0)
        self.assertEqual(res_old['price'], 360.50)

        # 2. Old fractional format: OPEN BUY <qty>/<total> @ <price>
        row_old_frac = {
            'ID': 1002,
            'Type': 'Stock purchase',
            'Ticker': 'CBF.PL',
            'Time': '2026-04-07 12:39:33',
            'Amount': '-4.53',
            'Comment': 'OPEN BUY 0.026/2.026 @ 174.10'
        }
        res_old_frac = parser.parse_row(row_old_frac)
        self.assertEqual(res_old_frac['quantity'], 0.026)
        self.assertEqual(res_old_frac['price'], 174.10)

        # 3. New XTB format (Oct 2026+): OPEN BUY <TICKER> <qty>/<total> @ <price>
        row_new_frac = {
            'ID': 1003,
            'Type': 'Stock purchase',
            'Ticker': 'CBF.PL',
            'Time': '2026-10-26 08:00:17',
            'Amount': '-61.75',
            'Comment': 'OPEN BUY CBF.PL 0.3183/1.3183 @ 194.00'
        }
        res_new_frac = parser.parse_row(row_new_frac)
        self.assertEqual(res_new_frac['quantity'], 0.3183)
        self.assertEqual(res_new_frac['price'], 194.00)

        # 4. New XTB format sell: CLOSE BUY <TICKER> <qty> @ <price>
        row_new_sell = {
            'ID': 1004,
            'Type': 'Stock sell',
            'Ticker': 'NVD.DE',
            'Time': '2026-10-08 07:00:10',
            'Amount': '78.93',
            'Comment': 'CLOSE BUY NVD.DE 0.3362 @ 210.85'
        }
        res_new_sell = parser.parse_row(row_new_sell)
        self.assertEqual(res_new_sell['quantity'], 0.3362)
        self.assertEqual(res_new_sell['price'], 210.85)

    def test_parse_row_nan_id_handling(self):
        import numpy as np
        parser = XtbParser()
        row_nan = {
            'ID': np.nan,
            'Type': 'Total',
            'Time': '2026-11-02 00:00:00',
            'Amount': '1000.00'
        }
        res = parser.parse_row(row_nan)
        self.assertIsNone(res['xtb_id'])


from django.urls import reverse

class DashboardApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="apiuser", password="apipassword")
        self.portfolio = Portfolio.objects.create(
            user=self.user,
            name="API Portfolio",
            portfolio_type=PortfolioType.STANDARD,
            currency="PLN"
        )
        self.asset = Asset.objects.create(
            symbol="API.PL",
            name="API Asset",
            currency="PLN"
        )
        # Add a buy transaction to give it some data
        Transaction.objects.create(
            portfolio=self.portfolio,
            asset=self.asset,
            date=timezone.now(),
            type=TransactionType.BUY,
            amount=Decimal('-100.00'),
            quantity=Decimal('1.0000')
        )

    def test_dashboard_data_api_unauthorized(self):
        url = reverse('dashboard_data_api')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302) # Redirect to login

    def test_dashboard_data_api_authorized(self):
        self.client.login(username="apiuser", password="apipassword")
        url = reverse('dashboard_data_api')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertIn('tile_value_raw', data)
        self.assertIn('tile_total_profit_raw', data)
        self.assertIn('last_transactions', data)
        
        # Verify the transactions serialization
        txs = data['last_transactions']
        self.assertEqual(len(txs), 1)
        self.assertEqual(txs[0]['asset_symbol'], "API.PL")

    def test_force_refresh_api_unauthorized(self):
        url = reverse('dashboard_force_refresh_api')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302) # Redirect to login

    def test_force_refresh_api_non_staff(self):
        self.client.login(username="apiuser", password="apipassword")
        url = reverse('dashboard_force_refresh_api')
        response = self.client.post(url)
        self.assertEqual(response.status_code, 403) # Unauthorized for non-staff

    def test_force_refresh_api_staff(self):
        # Create a staff user
        staff_user = User.objects.create_user(username="staffuser", password="staffpassword", is_staff=True)
        self.client.login(username="staffuser", password="staffpassword")
        url = reverse('dashboard_force_refresh_api')
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('updated_assets_count', data)


from django.conf import settings

class SecuritySettingsTests(TestCase):
    def test_security_settings_active(self):
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, 'Lax')
        self.assertEqual(settings.CSRF_COOKIE_SAMESITE, 'Lax')
        self.assertEqual(settings.X_FRAME_OPTIONS, 'DENY')
        self.assertEqual(settings.SECURE_REFERRER_POLICY, 'strict-origin-when-cross-origin')
        self.assertEqual(settings.SECURE_PROXY_SSL_HEADER, ('HTTP_X_FORWARDED_PROTO', 'https'))

    def test_traditional_login_via_allauth_view(self):
        user = User.objects.create_user(username="testloginuser", password="password123", email="testlogin@example.com")
        from allauth.account.models import EmailAddress
        EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
        
        # Test email login (since only email login is enforced now)
        response = self.client.post('/', {'login': 'testlogin@example.com', 'password': 'password123'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.endswith('/dashboard/'))


from core.models import Announcement
from core.context_processors import active_announcement

class AnnouncementTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="testpassword")

    def test_context_processor_no_announcements(self):
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get('/')
        request.user = self.user
        
        context = active_announcement(request)
        self.assertEqual(len(context['active_announcements']), 0)

    def test_context_processor_with_active_announcement(self):
        Announcement.objects.create(message="First inactive", is_active=False)
        Announcement.objects.create(message="Latest active", is_active=True)
        
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get('/')
        request.user = self.user
        
        context = active_announcement(request)
        self.assertEqual(len(context['active_announcements']), 1)
        self.assertEqual(context['active_announcements'][0].message, "Latest active")

    def test_dismiss_announcement_api(self):
        ann = Announcement.objects.create(message="Critical alert", is_active=True)
        self.client.login(username="testuser", password="testpassword")
        url = reverse('dismiss_announcement', args=[ann.id])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['success'])
        
        # Verify read state is created in DB
        from core.models import UserAnnouncementRead
        self.assertTrue(UserAnnouncementRead.objects.filter(user=self.user, announcement=ann).exists())

    def test_context_processor_hides_read_announcements(self):
        ann = Announcement.objects.create(message="Verify reset", is_active=True)
        from core.models import UserAnnouncementRead
        UserAnnouncementRead.objects.create(user=self.user, announcement=ann)
        
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get('/')
        request.user = self.user
        
        context = active_announcement(request)
        self.assertEqual(len(context['active_announcements']), 0)


from core.services.market import is_cache_stale
from datetime import datetime
import pytz

class MarketCacheAndDailyChangeTests(TestCase):
    def setUp(self):
        self.asset = Asset.objects.create(
            symbol="TEST.PL",
            yahoo_ticker="TEST.WA",
            last_price=100.0,
            previous_close=95.0,
            currency="PLN"
        )

    def test_cache_stale_when_no_price_or_date(self):
        self.asset.last_updated = None
        self.assertTrue(is_cache_stale(self.asset))

    def test_cache_stale_after_15_minutes(self):
        tz = pytz.timezone('Europe/Warsaw')
        t1 = tz.localize(datetime(2026, 11, 2, 10, 0, 0))
        t2 = tz.localize(datetime(2026, 11, 2, 10, 16, 0)) # 16 mins later
        self.asset.last_updated = t1
        self.assertTrue(is_cache_stale(self.asset, now=t2))

    def test_cache_fresh_within_15_minutes(self):
        tz = pytz.timezone('Europe/Warsaw')
        t1 = tz.localize(datetime(2026, 11, 2, 10, 0, 0))
        t2 = tz.localize(datetime(2026, 11, 2, 10, 5, 0)) # 5 mins later
        self.asset.last_updated = t1
        self.assertFalse(is_cache_stale(self.asset, now=t2))

    def test_cache_stale_crossing_warsaw_open(self):
        tz = pytz.timezone('Europe/Warsaw')
        t_pre = tz.localize(datetime(2026, 11, 2, 8, 55, 0)) # pre-open
        t_open = tz.localize(datetime(2026, 11, 2, 9, 2, 0))  # 7 mins later, but crossed 09:00
        self.asset.last_updated = t_pre
        self.assertTrue(is_cache_stale(self.asset, now=t_open))

    def test_cache_stale_crossing_us_open(self):
        tz = pytz.timezone('Europe/Warsaw')
        t_pre = tz.localize(datetime(2026, 11, 2, 15, 25, 0)) # pre-US open
        t_open = tz.localize(datetime(2026, 11, 2, 15, 32, 0)) # 7 mins later, but crossed 15:30
        self.asset.last_updated = t_pre
        self.assertTrue(is_cache_stale(self.asset, now=t_open))

    def test_unopened_market_zero_day_change(self):
        # When an asset has not opened today, last_price == previous_close
        self.asset.last_price = 100.0
        self.asset.previous_close = 100.0
        self.asset.save()
        
        cur_p = float(self.asset.last_price)
        prev_c = float(self.asset.previous_close)
        chg_pct = ((cur_p - prev_c) / prev_c * 100) if prev_c > 0 else 0.0
        chg_val = (10 * (cur_p - prev_c))
        
        self.assertEqual(chg_pct, 0.0)
        self.assertEqual(chg_val, 0.0)


from unittest.mock import MagicMock, patch


class DemoLoginTests(TestCase):
    @patch('core.views.call_command')
    def test_demo_login_without_demo_user_redirects_to_login(self, mock_call_command):
        # reset_demo is mocked, so demo_user is never created
        response = self.client.get(reverse('demo_login'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('login'))


class ToggleConsolidatedPortfoliosTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="toggleuser", password="togglepassword")
        self.portfolio = Portfolio.objects.create(
            user=self.user, name="Mine", portfolio_type=PortfolioType.STANDARD, currency="PLN"
        )
        other = User.objects.create_user(username="otheruser", password="otherpassword")
        self.foreign_portfolio = Portfolio.objects.create(
            user=other, name="Not mine", portfolio_type=PortfolioType.STANDARD, currency="PLN"
        )
        self.client.login(username="toggleuser", password="togglepassword")

    def test_invalid_and_foreign_ids_are_ignored(self):
        response = self.client.post(reverse('toggle_consolidated_portfolios'), {
            'portfolio_ids': ['abc', '', '-1', str(self.foreign_portfolio.id), str(self.portfolio.id)],
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session['consolidated_portfolio_ids'], [self.portfolio.id])
        self.assertEqual(self.client.session['active_portfolio_id'], 'consolidated')


class StateChangingViewsRequirePostTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="postuser", password="postpassword")
        self.portfolio = Portfolio.objects.create(
            user=self.user, name="Main", portfolio_type=PortfolioType.STANDARD, currency="PLN"
        )
        self.client.login(username="postuser", password="postpassword")

    def test_switch_portfolio_get_not_allowed(self):
        response = self.client.get(reverse('switch_portfolio', args=[self.portfolio.id]))
        self.assertEqual(response.status_code, 405)

    def test_switch_portfolio_post_switches(self):
        response = self.client.post(reverse('switch_portfolio', args=[0]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session['active_portfolio_id'], 'consolidated')

    def test_force_refresh_get_not_allowed_for_staff(self):
        User.objects.create_user(username="staff2", password="staffpassword", is_staff=True)
        self.client.login(username="staff2", password="staffpassword")
        response = self.client.get(reverse('dashboard_force_refresh_api'))
        self.assertEqual(response.status_code, 405)

    def test_taxes_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('taxes'))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse('login')))


class UploadErrorMessageTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="uploaduser", password="uploadpassword")
        self.client.login(username="uploaduser", password="uploadpassword")

    @patch('core.views.process_xtb_file', side_effect=RuntimeError("db password=hunter2"))
    def test_unexpected_error_details_are_not_shown(self, _mock):
        from django.core.files.uploadedfile import SimpleUploadedFile
        upload = SimpleUploadedFile("report.csv", b"ID;Type\n1;x\n", content_type="text/csv")
        with self.assertLogs('core', level='ERROR'):
            response = self.client.post(reverse('upload'), {'file': upload}, follow=True)
        shown = " ".join(str(m) for m in response.context['messages'])
        self.assertNotIn("hunter2", shown)
        self.assertIn("unexpected error", shown)


class AccountTakeoverProtectionTests(TestCase):
    def test_register_rejects_existing_email_case_insensitive(self):
        User.objects.create_user(username="first", password="x-Strong-pass-123", email="owner@example.com")
        response = self.client.post(reverse('register'), {
            'username': 'second', 'email': 'Owner@Example.com',
            'password1': 'x-Strong-pass-123', 'password2': 'x-Strong-pass-123',
        })
        self.assertEqual(response.status_code, 200)  # form re-rendered with an error
        self.assertFalse(User.objects.filter(username='second').exists())

    def test_google_login_locks_out_account_with_unverified_email(self):
        """Someone registered with the victim's e-mail and their own password.
        When the victim logs in with Google, allauth logs them into that account
        and removes the password, so the account's creator loses access."""
        from django.contrib.auth.models import AnonymousUser
        from django.contrib.sessions.backends.db import SessionStore
        from django.test import RequestFactory
        from allauth.account.models import EmailAddress
        from allauth.core import context
        from allauth.socialaccount.internal.flows.login import pre_social_login
        from allauth.socialaccount.models import SocialAccount, SocialLogin

        squatter = User.objects.create_user(username="squatter", password="squatter-pass-123", email="victim@example.com")

        request = RequestFactory().get('/')
        request.session = SessionStore()
        request.user = AnonymousUser()
        from allauth.socialaccount.adapter import get_adapter as get_social_adapter
        sociallogin = SocialLogin(
            provider=get_social_adapter().get_provider(request, 'google'),
            account=SocialAccount(provider='google', uid='google-uid-1', extra_data={'email': 'victim@example.com'}),
            user=User(email='victim@example.com'),
            email_addresses=[EmailAddress(email='victim@example.com', verified=True, primary=True)],
        )
        with context.request_context(request):
            pre_social_login(request, sociallogin)
            self.assertEqual(sociallogin.user.pk, squatter.pk)
            sociallogin._accept_login(request)

        squatter.refresh_from_db()
        self.assertFalse(squatter.has_usable_password())
        self.assertTrue(SocialAccount.objects.filter(user=squatter, uid='google-uid-1').exists())


    def test_google_login_does_not_silently_link_mixed_case_email(self):
        """The removed custom adapter matched e-mails with iexact and linked the account
        without allauth's password wipe. Now such an account must not be linked."""
        from django.contrib.auth.models import AnonymousUser
        from django.contrib.sessions.backends.db import SessionStore
        from django.test import RequestFactory
        from allauth.account.models import EmailAddress
        from allauth.core import context
        from allauth.socialaccount.adapter import get_adapter as get_social_adapter
        from allauth.socialaccount.internal.flows.login import pre_social_login
        from allauth.socialaccount.models import SocialAccount, SocialLogin

        squatter = User.objects.create_user(username="squatter2", password="squatter-pass-123", email="Victim2@Example.com")
        request = RequestFactory().get('/')
        request.session = SessionStore()
        request.user = AnonymousUser()
        sociallogin = SocialLogin(
            provider=get_social_adapter().get_provider(request, 'google'),
            account=SocialAccount(provider='google', uid='google-uid-2', extra_data={'email': 'victim2@example.com'}),
            user=User(email='victim2@example.com'),
            email_addresses=[EmailAddress(email='victim2@example.com', verified=True, primary=True)],
        )
        with context.request_context(request):
            pre_social_login(request, sociallogin)

        self.assertNotEqual(sociallogin.user.pk, squatter.pk)
        self.assertFalse(SocialAccount.objects.filter(user=squatter).exists())

class CsrfTrustedOriginsTests(TestCase):
    def test_only_https_without_wildcards(self):
        for origin in settings.CSRF_TRUSTED_ORIGINS:
            self.assertTrue(origin.startswith('https://'), origin)
            self.assertNotIn('*', origin)


class UploadSizeLimitTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="sizeuser", password="sizepassword")
        self.client.login(username="sizeuser", password="sizepassword")

    @patch('core.views.process_xtb_file')
    def test_too_large_file_is_rejected_before_import(self, mock_process):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from core.forms import MAX_UPLOAD_SIZE_MB
        big = SimpleUploadedFile("report.csv", b"x" * (MAX_UPLOAD_SIZE_MB * 1024 * 1024 + 1), content_type="text/csv")
        response = self.client.post(reverse('upload'), {'file': big})
        self.assertEqual(response.status_code, 200)
        mock_process.assert_not_called()
        shown = " ".join(str(m) for m in response.context['messages'])
        self.assertIn("too large", shown)

    @patch('core.views.process_xtb_file', return_value={'added': 1})
    def test_normal_file_is_imported(self, mock_process):
        from django.core.files.uploadedfile import SimpleUploadedFile
        small = SimpleUploadedFile("report.csv", b"ID;Type\n1;x\n", content_type="text/csv")
        response = self.client.post(reverse('upload'), {'file': small})
        self.assertEqual(response.status_code, 302)
        mock_process.assert_called_once()


class LowercaseEmailsMigrationTests(TestCase):
    def run_migration(self):
        import importlib
        from django.apps import apps
        module = importlib.import_module('core.migrations.0015_lowercase_emails')
        module.lowercase_emails(apps, None)

    def test_lowercases_unique_emails_and_skips_case_only_duplicates(self):
        from allauth.account.models import EmailAddress
        mixed = User.objects.create_user(username="mixed", email="Jan.Kowalski@Example.COM")
        EmailAddress.objects.create(user=mixed, email="Jan.Kowalski@Example.COM", verified=False, primary=True)
        dup_a = User.objects.create_user(username="dup_a", email="dup@example.com")
        dup_b = User.objects.create_user(username="dup_b", email="DUP@example.com")
        no_email = User.objects.create_user(username="no_email", email="")

        self.run_migration()

        for u in (mixed, dup_a, dup_b, no_email):
            u.refresh_from_db()
        self.assertEqual(mixed.email, "jan.kowalski@example.com")
        self.assertEqual(EmailAddress.objects.get(user=mixed).email, "jan.kowalski@example.com")
        self.assertEqual(dup_a.email, "dup@example.com")   # left for manual review
        self.assertEqual(dup_b.email, "DUP@example.com")
        self.assertEqual(no_email.email, "")


class XtbImportMatchingTests(TestCase):
    """Matching imported rows to existing transactions (base_importer._process_row)."""

    def setUp(self):
        from core.services.importers.base_importer import BaseImporter

        class FrameImporter(BaseImporter):
            def __init__(self, rows, portfolio):
                super().__init__(file=None, portfolio=portfolio)
                self.rows = rows

            def load_dataframe(self):
                return pd.DataFrame(self.rows)

        self.FrameImporter = FrameImporter
        user = User.objects.create_user(username="importuser", password="importpassword")
        self.portfolio = Portfolio.objects.create(user=user, name="Import", portfolio_type=PortfolioType.STANDARD)
        # Existing asset: the importer finds it by symbol, so there is no network lookup
        self.pkn = Asset.objects.create(symbol="PKN.PL", yahoo_ticker="PKN.WA", currency="PLN", name="Orlen")

    # Real rows from an XTB export (1.12.2026): one order for 2.2644 shares filled as 1 + 1 + 0.2644.
    # The two 1-share parts are identical and their IDs differ by exactly 1.
    PKN_ORDER = [
        {'ID': 1547847612, 'Type': 'Stock purchase', 'Ticker': 'PKN.PL', 'Time': pd.Timestamp('2026-12-01 12:31:30.887'),
         'Amount': -126.06, 'Comment': 'OPEN BUY PKN.PL 1/2.2644 @ 126.06'},
        {'ID': 1547847611, 'Type': 'Stock purchase', 'Ticker': 'PKN.PL', 'Time': pd.Timestamp('2026-12-01 12:31:30.878'),
         'Amount': -126.06, 'Comment': 'OPEN BUY PKN.PL 1/2.2644 @ 126.06'},
        {'ID': 1547847610, 'Type': 'Stock purchase', 'Ticker': 'PKN.PL', 'Time': pd.Timestamp('2026-12-01 12:31:30.860'),
         'Amount': -33.33, 'Comment': 'OPEN BUY PKN.PL 0.2644/2.2644 @ 126.06'},
    ]

    def run_import(self, rows):
        return self.FrameImporter(rows, self.portfolio).process()

    def xtb_ids(self):
        return sorted(Transaction.objects.filter(portfolio=self.portfolio).values_list('xtb_id', flat=True))

    def buggy_state(self):
        """What the old importer left behind: the 611 part merged into the 612 one."""
        Transaction.objects.filter(portfolio=self.portfolio).delete()
        Transaction.objects.create(
            portfolio=self.portfolio, asset=self.pkn, xtb_id="1547847612",
            date=timezone.make_aware(pd.Timestamp('2026-12-01 12:31:30.887').to_pydatetime()),
            type=TransactionType.BUY, amount=Decimal('-126.06'), quantity=Decimal('1'),
            comment='OPEN BUY PKN.PL 1/2.2644 @ 126.06')

    def test_identical_parts_of_one_order_are_separate_transactions(self):
        stats = self.run_import(self.PKN_ORDER)
        self.assertEqual(stats['added'], 3)
        self.assertEqual(self.xtb_ids(), ['1547847610', '1547847611', '1547847612'])
        total_qty = sum(t.quantity for t in Transaction.objects.filter(portfolio=self.portfolio))
        self.assertEqual(total_qty, Decimal('2.2644'))

    def test_importing_the_same_file_twice_adds_nothing(self):
        self.run_import(self.PKN_ORDER)
        stats = self.run_import(self.PKN_ORDER)
        self.assertEqual((stats['added'], stats['updated']), (0, 3))
        self.assertEqual(len(self.xtb_ids()), 3)

    def test_reimport_restores_the_part_lost_by_the_old_matching(self):
        for name, rows in (("file order", self.PKN_ORDER), ("reversed", list(reversed(self.PKN_ORDER)))):
            with self.subTest(order=name):
                self.buggy_state()
                self.run_import(rows)
                self.assertEqual(self.xtb_ids(), ['1547847610', '1547847611', '1547847612'])

    def test_same_transaction_from_another_format_with_id_off_by_one_is_not_duplicated(self):
        # Imported earlier from CSV, where XTB's ID was 1 higher than in the Excel export
        row = dict(self.PKN_ORDER[2])
        self.run_import([dict(row, ID=1547847611)])
        stats = self.run_import([row])
        self.assertEqual((stats['added'], stats['updated']), (0, 1))
        self.assertEqual(self.xtb_ids(), ['1547847610'])

    def test_manual_entry_without_id_does_not_break_the_row(self):
        row = self.PKN_ORDER[2]
        Transaction.objects.create(
            portfolio=self.portfolio, asset=self.pkn, xtb_id=None,
            date=timezone.make_aware(row['Time'].to_pydatetime()), type=TransactionType.BUY,
            amount=Decimal('-33.33'), quantity=Decimal('0.2644'))
        stats = self.run_import([row])
        self.assertEqual((stats['added'], stats['skipped']), (1, 0))

    def test_rows_that_cannot_be_imported_are_counted_but_the_total_line_is_not(self):
        import numpy as np
        rows = [
            self.PKN_ORDER[2],
            {'ID': np.nan, 'Type': 'Stock purchase', 'Ticker': 'PKN.PL', 'Time': pd.Timestamp('2026-12-01 13:00'),
             'Amount': -10.0, 'Comment': 'OPEN BUY PKN.PL 0.1 @ 100'},
            {'ID': np.nan, 'Type': 'Total', 'Ticker': np.nan, 'Time': np.nan, 'Amount': -169.39, 'Comment': np.nan},
        ]
        stats = self.run_import(rows)
        self.assertEqual((stats['added'], stats['skipped']), (1, 1))
        self.assertIn("missing ID", stats['skipped_details'][0])


class XtbDateParsingTests(TestCase):
    def test_xtb_time_values(self):
        from core.services.importers.parsers import parse_xtb_datetime
        cases = [
            ('01.12.2026 12:31:30', (2026, 12, 1, 12, 31)),   # CSV, day first (pandas alone: 12 January)
            ('02.12.2026 09:00', (2026, 12, 2, 9, 0)),
            ('13.11.2026 08:00:00', (2026, 11, 13, 8, 0)),
            ('01/12/2026 12:31:30', (2026, 12, 1, 12, 31)),
            ('2026-12-01 12:31:30', (2026, 12, 1, 12, 31)),   # ISO stays ISO (dayfirst would break it)
            ('2026-12-01 12:31:30.887', (2026, 12, 1, 12, 31)),
            (pd.Timestamp('2026-12-01 12:31:30.887'), (2026, 12, 1, 12, 31)),  # Excel cell
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                dt = parse_xtb_datetime(raw)
                self.assertEqual((dt.year, dt.month, dt.day, dt.hour, dt.minute), expected)
                self.assertTrue(timezone.is_aware(dt))
        for empty in (None, '', '   ', float('nan'), pd.NaT):
            with self.subTest(raw=repr(empty)):
                self.assertIsNone(parse_xtb_datetime(empty))


class UploadMessagesTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="msguser", password="msgpassword")
        self.client.login(username="msguser", password="msgpassword")

    @patch('core.views.process_xtb_file', return_value={
        'added': 2, 'updated': 5, 'skipped': 1,
        'skipped_details': ['Stock purchase 2026-12-01 13:00:00: missing ID']})
    def test_skipped_rows_are_reported(self, mock_process):
        from django.core.files.uploadedfile import SimpleUploadedFile
        upload = SimpleUploadedFile("report.csv", b"ID;Type\n1;x\n", content_type="text/csv")
        response = self.client.post(reverse('upload'), {'file': upload}, follow=True)
        shown = [str(m) for m in response.context['messages']]
        self.assertIn("Success! Added: 2 transactions, already imported: 5.", shown)
        self.assertTrue(any("1 row(s) could not be imported" in m and "missing ID" in m for m in shown), shown)


from django.test import SimpleTestCase
from core.templatetags import ui_format


class UiFormatFilterTests(SimpleTestCase):
    """Filtry karty wartości portfela (includes/summary_tiles.html)."""

    def test_tone_and_arrow(self):
        self.assertEqual(ui_format.tone("1 032.10"), "is-up")
        self.assertEqual(ui_format.tone("-0.57"), "is-down")
        self.assertEqual(ui_format.tone("0.00"), "is-flat")
        self.assertEqual(ui_format.tone(None), "is-flat")
        self.assertEqual(ui_format.arrow(12.5), "▲")
        self.assertEqual(ui_format.arrow("-3"), "▼")
        self.assertEqual(ui_format.arrow("0.004"), "")

    def test_signed(self):
        self.assertEqual(ui_format.signed("27.16"), "+27.16")
        self.assertEqual(ui_format.signed("-2.40"), "-2.40")
        self.assertEqual(ui_format.signed("0.00"), "0.00")
        self.assertEqual(ui_format.signed("-0.00"), "0.00")
        self.assertEqual(ui_format.signed("-1 234.50"), "-1 234.50")

    def test_money_parts(self):
        self.assertEqual(ui_format.money_int("84 312.47"), "84 312")
        self.assertEqual(ui_format.money_frac("84 312.47"), ".47")
        self.assertEqual(ui_format.money_frac("84"), "")

    def test_range_labels(self):
        self.assertEqual(ui_format.range_short("ytd"), "YTD")
        self.assertEqual(ui_format.range_short(""), "MAX")
        self.assertEqual(ui_format.range_long("1m"), "past month")
        self.assertEqual(ui_format.range_long("all"), "all time")


class TemplateCommentTests(SimpleTestCase):
    """{# ... #} w Django działa tylko w jednej linii; wieloliniowy trafia na stronę jako tekst."""

    def test_no_multiline_hash_comments(self):
        import re
        from pathlib import Path
        root = Path(__file__).resolve().parent / "templates"
        offenders = []
        for path in root.rglob("*.html"):
            for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r"\{#(?!.*#\})", line):
                    offenders.append(f"{path.relative_to(root)}:{no}")
        self.assertEqual(offenders, [], "use {% comment %} for multi-line comments")


class ResetDemoDataTests(TestCase):
    """Demo ma pokazywać 2026: wpłaty pod limitem IKE, dywidendy i gotówkę, która nigdy nie jest ujemna."""

    def test_demo_covers_2026_without_negative_cash(self):
        from django.core.management import call_command
        from django.db.models import Sum

        call_command("reset_demo", stdout=io.StringIO())
        txs = Transaction.objects.filter(portfolio__user__username="demo_user")
        year = txs.filter(date__year=2026)

        deposits = year.filter(type="DEPOSIT").aggregate(s=Sum("amount"))["s"]
        self.assertEqual(deposits, Decimal("21500.00"))
        self.assertLessEqual(deposits, Decimal("28260"))  # limit IKE 2026
        self.assertEqual(year.filter(type="DIVIDEND").count(), 8)
        self.assertEqual(year.filter(type="SELL", date__month__gte=2).count(), 2)

        cash = Decimal("0")
        for t in txs.order_by("date", "pk"):
            cash += t.amount
            if t.date.year < 2026:  # wyciąg 1:1 z 2025 ma grosze rozbieżności XTB
                continue
            self.assertGreaterEqual(cash, Decimal("-0.01"), f"gotówka ujemna po {t.date} {t.type}")


class HoldingsSnapshotTests(SimpleTestCase):
    """Paczka pozycji dla mapy cieplnej: tylko otwarte, od największej, krótkie klucze."""

    def test_open_positions_sorted_by_value(self):
        from core.services.portfolio import holdings_snapshot

        def asset(symbol, value, closed=False):
            return {'symbol': symbol, 'name': symbol + ' SA', 'value_pln': value, 'share_pct': 10.0,
                    'day_change_pct': -1.234, 'gain_percent': 5.0, 'is_closed': closed}

        rows = holdings_snapshot([asset('A.PL', 100.0), asset('B.PL', 300.0),
                                  asset('C.PL', 0.0, closed=True), asset('D.PL', 0.0)])
        self.assertEqual([r['s'] for r in rows], ['B.PL', 'A.PL'])
        self.assertEqual(rows[0], {'s': 'B.PL', 'n': 'B.PL SA', 'v': 300.0, 'w': 10.0, 'd': -1.23, 'r': 5.0})


class DividendDataTests(TestCase):
    """Dywidendy spółek z Yahoo: zapis, odświeżanie raz na dobę, stopa liczona z historii."""

    def setUp(self):
        self.asset = Asset.objects.create(symbol="CDR.PL", yahoo_ticker="CDR.WA", currency="PLN",
                                          name="CD Projekt", last_price=Decimal("250.00"))
        from django.core.cache import cache
        cache.clear()  # blokada po błędzie sieci jest w cache, a pk aktywa się powtarza

    def _fake_ticker(self, info=None, info_error=None):
        from unittest.mock import MagicMock
        tk = MagicMock()
        tk.dividends = pd.Series([1.0, 2.5], index=pd.to_datetime(["2025-06-27", "2026-06-20"]))
        if info_error:
            type(tk).info = property(lambda self: (_ for _ in ()).throw(info_error))
        else:
            tk.info = info or {}
        return tk

    def test_refresh_saves_history_and_announced_dividend(self):
        from unittest.mock import patch
        from datetime import date
        from core.models import DividendEvent
        from core.services import dividend_data

        announced = int(timezone.datetime(2026, 12, 21, tzinfo=timezone.UTC).timestamp())
        tk = self._fake_ticker(info={"exDividendDate": announced, "lastDividendDate": announced,
                                     "lastDividendValue": 1.2})
        with patch.object(dividend_data.yf, "Ticker", return_value=tk),                 patch.object(dividend_data.timezone, "localdate", return_value=date(2026, 12, 3)):
            self.assertTrue(dividend_data.refresh_dividends(self.asset))
            self.assertFalse(dividend_data.refresh_dividends(self.asset))  # druga próba tego samego dnia
            summary = dividend_data.dividend_summary(self.asset, today=date(2026, 12, 3))

        self.assertEqual(DividendEvent.objects.filter(asset=self.asset).count(), 3)
        self.assertEqual(summary["ttm_dps"], 2.5)
        self.assertEqual(summary["yield_pct"], 1.0)  # 2.50 / 250.00
        self.assertEqual(summary["last"]["ex_date"], "2026-06-20")
        self.assertEqual(summary["next"], {"ex_date": "2026-12-21", "amount": 1.2, "pay_date": None})

    def test_missing_fundamentals_keeps_history(self):
        from unittest.mock import patch
        from core.services import dividend_data

        tk = self._fake_ticker(info_error=Exception("404 No fundamentals data found"))
        with patch.object(dividend_data.yf, "Ticker", return_value=tk):
            self.assertTrue(dividend_data.refresh_dividends(self.asset))
        self.assertEqual(self.asset.dividend_events.count(), 2)

    def test_network_error_backs_off(self):
        from unittest.mock import patch
        from django.core.cache import cache
        from core.services import dividend_data

        cache.clear()
        with patch.object(dividend_data.yf, "Ticker", side_effect=ConnectionError("offline")) as ticker:
            self.assertFalse(dividend_data.refresh_dividends(self.asset))
            self.assertFalse(dividend_data.refresh_dividends(self.asset))
        self.assertEqual(ticker.call_count, 1)  # po błędzie nie pytamy Yahoo przez godzinę
        self.assertIsNone(self.asset.dividends_checked_at)
        self.assertIsNone(dividend_data.dividend_summary(self.asset)["yield_pct"])


class TickerSearchApiTests(TestCase):
    """Wyszukiwarka: tylko spółki użytkownika (transakcje + watchlista), dywidendy, gwiazdka."""

    def setUp(self):
        from core.models import Watchlist
        self.user = User.objects.create_user(username="searcher", password="pw-search-1")
        other = User.objects.create_user(username="other", password="pw-other-1")
        self.portfolio = Portfolio.objects.create(user=self.user, name="IKE", portfolio_type=PortfolioType.IKE)
        other_portfolio = Portfolio.objects.create(user=other, name="Other", portfolio_type=PortfolioType.IKE)
        self.held = Asset.objects.create(symbol="HELD.PL", name="Held_Co", currency="PLN", last_price=Decimal("50"))
        self.watched = Asset.objects.create(symbol="WATCH.PL", name="Watched", currency="PLN")
        self.foreign = Asset.objects.create(symbol="SECRET.PL", name="Someone else's", currency="PLN")
        for portfolio, asset, kind, amount, qty in [
            (self.portfolio, self.held, "BUY", "-100.00", "2"),
            (self.portfolio, self.held, "DIVIDEND", "3.50", "0"),
            (other_portfolio, self.foreign, "BUY", "-10.00", "1"),
        ]:
            Transaction.objects.create(portfolio=portfolio, asset=asset, date=timezone.now(), type=kind,
                                       amount=Decimal(amount), quantity=Decimal(qty))
        Watchlist.objects.create(user=self.user, asset=self.watched)
        self.client.login(username="searcher", password="pw-search-1")

    def test_index_lists_only_own_assets(self):
        data = self.client.get(reverse("search_index_api")).json()
        items = {it["s"]: it for it in data["items"]}
        self.assertEqual(set(items), {"HELD.PL", "WATCH.PL"})
        self.assertEqual(data["items"][0]["s"], "HELD.PL")  # posiadane najpierw
        self.assertEqual(items["HELD.PL"]["n"], "Held Co")
        self.assertIsNotNone(items["HELD.PL"]["pos"])
        self.assertTrue(items["WATCH.PL"]["watch"])
        self.assertIsNone(items["WATCH.PL"]["pos"])

    def test_asset_card_with_dividends_received(self):
        from unittest.mock import patch
        with patch("core.services.search.refresh_dividends") as refresh:
            data = self.client.get(reverse("search_asset_api", args=["HELD.PL"])).json()
        refresh.assert_called_once()
        self.assertEqual(data["received"], 3.5)
        self.assertEqual(data["url"], "/asset/HELD.PL/")
        self.assertIn("yield_pct", data["dividends"])

    def test_other_users_asset_is_not_found(self):
        from unittest.mock import patch
        with patch("core.services.search.refresh_dividends"):
            self.assertEqual(self.client.get(reverse("search_asset_api", args=["SECRET.PL"])).status_code, 404)
        self.assertEqual(self.client.post(reverse("watchlist_toggle_api", args=["SECRET.PL"])).status_code, 404)

    def test_watchlist_toggle(self):
        url = reverse("watchlist_toggle_api", args=["HELD.PL"])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertTrue(self.client.post(url).json()["watched"])
        self.assertFalse(self.client.post(url).json()["watched"])


class DividendCalendarTests(TestCase):
    """Kalendarz dywidend: ogłoszone, przewidywane (zeszły rok + 1 rok), oczekujące na wypłatę, kwoty i podatek."""

    def setUp(self):
        from datetime import timedelta
        from core.models import DividendEvent
        self.today = timezone.localdate()
        self.user = User.objects.create_user(username="divcal", password="pw-divcal-1")
        self.portfolio = Portfolio.objects.create(user=self.user, name="IKE", portfolio_type=PortfolioType.IKE)
        self.asset = Asset.objects.create(symbol="PAY.PL", name="Pay_Co", currency="PLN", yahoo_ticker="PAY.WA",
                                          last_price=Decimal("50"), previous_close=Decimal("50"),
                                          dividends_checked_at=timezone.now())
        Transaction.objects.create(portfolio=self.portfolio, asset=self.asset, date=timezone.now() - timedelta(days=400),
                                   type="BUY", amount=Decimal("-500.00"), quantity=Decimal("10"))
        # rok temu (za 30 dni minie rocznica) i dawniej niż rok (nie powinna się powtórzyć)
        DividendEvent.objects.create(asset=self.asset, ex_date=self.today - timedelta(days=335), amount=Decimal("2.00"))
        DividendEvent.objects.create(asset=self.asset, ex_date=self.today - timedelta(days=400), amount=Decimal("9.00"))
        self.client.login(username="divcal", password="pw-divcal-1")

    def _get(self):
        from unittest.mock import patch
        with patch("core.services.dividend_calendar.refresh_many") as refresh:
            data = self.client.get(reverse("dividend_calendar_api")).json()
        refresh.assert_called_once()
        return data

    def test_expected_from_last_year(self):
        from datetime import timedelta
        data = self._get()
        self.assertEqual(len(data["events"]), 1)
        e = data["events"][0]
        self.assertEqual(e["status"], "expected")
        from core.services.dividend_calendar import _plus_year
        self.assertEqual(e["ex_date"], _plus_year(self.today - timedelta(days=335)).isoformat())
        self.assertEqual(e["amount"], 20.0)   # 2.00 zł * 10 akcji
        self.assertEqual(e["net"], 20.0)      # IKE: bez podatku
        self.assertEqual(data["tax"], "tax_free")
        self.assertEqual(len(data["months"]), 12)
        self.assertEqual(sum(m["count"] for m in data["months"]), 1)
        self.assertEqual(data["total"], 20.0)

    def test_standard_account_net_after_19_percent(self):
        self.portfolio.portfolio_type = PortfolioType.STANDARD
        self.portfolio.save()
        e = self._get()["events"][0]
        self.assertEqual(e["amount"], 20.0)
        self.assertEqual(e["net"], 16.2)

    def test_announced_replaces_expected(self):
        from datetime import timedelta
        from core.models import DividendEvent
        DividendEvent.objects.create(asset=self.asset, ex_date=self.today + timedelta(days=40), amount=Decimal("2.50"))
        events = self._get()["events"]
        self.assertEqual([(e["status"], e["dps"]) for e in events], [("announced", 2.5)])

    def test_upcoming_events_rules(self):
        from datetime import date
        from types import SimpleNamespace as E
        from core.services.dividend_calendar import _horizon_end, _month_keys, upcoming_events
        today = date(2026, 12, 3)
        horizon = _horizon_end(today)
        self.assertEqual(horizon, date(2027, 11, 30))
        self.assertEqual(_month_keys(today)[0], "2026-12")
        self.assertEqual(_month_keys(today)[-1], "2027-11")
        events = [
            E(ex_date=date(2026, 6, 17), amount=Decimal("8"), pay_date=None),            # -> expected 2027-06-17
            E(ex_date=date(2025, 12, 21), amount=Decimal("1"), pay_date=None),           # zastąpiona przez ogłoszoną
            E(ex_date=date(2026, 12, 21), amount=Decimal("1.2"), pay_date=None),         # ogłoszona
            E(ex_date=date(2026, 11, 20), amount=Decimal("3"), pay_date=date(2026, 12, 10)),  # wypłata przed nami
            E(ex_date=date(2025, 11, 1), amount=Decimal("5"), pay_date=None),            # ponad rok temu: pomijana
            E(ex_date=date(2024, 2, 29), amount=Decimal("5"), pay_date=None),            # stara, pomijana
        ]
        got = sorted((ex.isoformat(), status) for ex, _, _, status in upcoming_events(events, today, horizon))
        self.assertEqual(got, [
            ("2026-11-20", "pending"),
            ("2026-12-21", "announced"),
            ("2027-06-17", "expected"),
            ("2027-11-20", "expected"),
        ])

    def test_leap_day_projection(self):
        from datetime import date
        from core.services.dividend_calendar import _plus_year
        self.assertEqual(_plus_year(date(2028, 2, 29)), date(2029, 2, 28))

    def test_refresh_many_fetches_in_parallel_and_backs_off_on_error(self):
        from datetime import date
        from unittest.mock import patch
        from django.core.cache import cache
        from core.services.dividend_data import refresh_many
        cache.clear()
        ok = Asset.objects.create(symbol="OK.PL", currency="PLN", yahoo_ticker="OK.WA")
        bad = Asset.objects.create(symbol="BAD.PL", currency="PLN", yahoo_ticker="BAD.WA")
        fresh = self.asset  # sprawdzone przed chwilą: bez zapytania

        def fake_fetch(ticker, today=None):
            if ticker == "BAD.WA":
                raise ConnectionError("offline")
            return [(date(2026, 6, 1), Decimal("1.5"), None)]

        with patch("core.services.dividend_data.fetch_dividend_events", side_effect=fake_fetch) as fetch:
            self.assertEqual(refresh_many([ok, bad, fresh]), 1)
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(refresh_many([ok, bad, fresh]), 0)  # OK sprawdzone, BAD w blokadzie po błędzie
            self.assertEqual(fetch.call_count, 2)
        ok.refresh_from_db()
        self.assertIsNotNone(ok.dividends_checked_at)
        self.assertEqual(ok.dividend_events.count(), 1)

    def test_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("dividend_calendar_api")).status_code, 302)


class StaticFilesTests(SimpleTestCase):
    """Na produkcji nazwy plików pochodzą z manifestu: brakujący plik w {% static %} daje błąd 500."""

    def test_every_static_reference_in_templates_exists(self):
        import re
        from pathlib import Path
        from django.contrib.staticfiles import finders
        root = Path(__file__).resolve().parent / "templates"
        missing = []
        for path in root.rglob("*.html"):
            for name in re.findall(r"""\{%\s*static\s+['"]([^'"]+)['"]""", path.read_text(encoding="utf-8")):
                if not finders.find(name):
                    missing.append(f"{path.relative_to(root)}: {name}")
        self.assertEqual(missing, [])

    def test_staticfiles_backend_is_configured(self):
        from django.conf import settings
        self.assertIn("staticfiles", settings.STORAGES)
        self.assertFalse(hasattr(settings, "STATICFILES_STORAGE"), "Django 5.1+ ignores STATICFILES_STORAGE")


class SmallFixesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="owner", password="password123")
        self.other = User.objects.create_user(username="other", password="password123")
        self.portfolio = Portfolio.objects.create(user=self.user, name="Mine", portfolio_type=PortfolioType.IKE)
        self.asset = Asset.objects.create(symbol="PEO.PL", name="Pekao", currency="PLN")
        self.tx = Transaction.objects.create(
            portfolio=self.portfolio, asset=self.asset, date=timezone.now(), type=TransactionType.BUY,
            amount=Decimal("-100.00"), quantity=Decimal("1.0000"), price=Decimal("100.0000"))

    def test_error_message_uses_the_bootstrap_class(self):
        response = self.client.post("/register/", {"username": ""})
        self.assertContains(response, "alert-danger")
        self.assertNotContains(response, "alert-error")

    def test_allauth_signup_goes_to_our_register_page(self):
        self.assertRedirects(self.client.get("/accounts/signup/"), "/register/")

    def test_manage_assets_is_forbidden_for_regular_user(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/assets/manage/").status_code, 403)
        self.user.is_staff = True
        self.user.save()
        self.assertEqual(self.client.get("/assets/manage/").status_code, 200)

    def test_manage_assets_sends_guest_to_login(self):
        self.assertEqual(self.client.get("/assets/manage/").status_code, 302)

    def test_transaction_is_deleted_only_by_post_of_its_owner(self):
        url = f"/settings/delete-transaction/{self.tx.id}/"
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Transaction.objects.filter(id=self.tx.id).exists())
        self.client.force_login(self.user)
        self.client.post(url)
        self.assertFalse(Transaction.objects.filter(id=self.tx.id).exists())

    def test_spinoff_creates_the_new_asset_and_splits_the_cost(self):
        self.client.force_login(self.user)
        self.client.post("/settings/corporate-action/spinoff/", {
            "original_asset": "PEO.PL", "new_ticker": "NEW.PL", "new_name": "New company",
            "allocation_ratio": "1", "retain_basis": "90", "move_basis": "10",
            "cutoff_date": timezone.now().strftime("%Y-%m-%d"),
        })
        new = Asset.objects.get(symbol="NEW.PL")
        self.assertEqual(new.asset_type, "STOCK")
        self.assertEqual(Transaction.objects.get(asset=new).amount, Decimal("-10.00"))
        self.tx.refresh_from_db()
        self.assertEqual(self.tx.amount, Decimal("-90.00"))


class OptionContractTests(SimpleTestCase):
    def test_contract_is_read_from_the_comment(self):
        from datetime import date
        from core.services.options import parse_contract
        call = parse_contract("option_instrument: MSFT.US_261218_C_500.0")
        self.assertEqual((call.symbol, call.name, call.expiry),
                         ("MSFT C500", "MSFT call 500, 18 Dec 2026", date(2026, 12, 18)))
        self.assertEqual(parse_contract("option_instrument: KO.US_261218_P_72.5").symbol, "KO P72.5")
        for broken in ("something else", "", None, "X.US_269999_C_1.0"):
            self.assertEqual(parse_contract(broken).name, "Option")


class OptionPositionsTests(SimpleTestCase):
    COMMENT = "option_instrument: TEST.US_261211_C_100.0"

    def _positions(self, rows, today):
        from datetime import date, datetime, timezone as tz
        from core.services.options import option_positions
        return option_positions(
            [(datetime(2026, 12, d, 15, 0, tzinfo=tz.utc), amount, self.COMMENT) for d, amount in rows],
            today=date(2026, 12, today))

    def test_each_round_trip_has_its_own_result(self):
        position, = self._positions([(1, -30.0), (2, 25.0), (3, -20.0), (4, 26.0)], today=5)
        self.assertEqual([round(r.profit, 2) for r in position.results], [-5.0, 6.0])
        self.assertEqual(position.open_rows, [])

    def test_open_option_has_no_result_until_it_is_sold_or_expires(self):
        position, = self._positions([(1, -30.0)], today=11)
        self.assertEqual((position.results, position.open_cost), ([], 30.0))

        position, = self._positions([(1, -30.0)], today=12)
        self.assertEqual(position.open_cost, 0)
        self.assertEqual((position.results[0].profit, position.results[0].date.day), (-30.0, 11))

    def test_position_sold_in_parts_keeps_the_full_result(self):
        position, = self._positions([(1, -60.0), (2, 40.0), (3, 35.0)], today=4)
        self.assertEqual(sum(r.profit for r in position.results), 15.0)


class OptionImportTests(TestCase):
    """Dane zmyślone; układ kolumn i komentarzy jak w eksporcie XTB z grudnia 2026."""

    def setUp(self):
        self.user = User.objects.create_user(username="trader", password="password123")
        self.portfolio = Portfolio.objects.create(
            user=self.user, name="USD", portfolio_type=PortfolioType.STANDARD, currency="USD")
        self.underlying = Asset.objects.create(symbol="TEST.US", yahoo_ticker="TEST", name="Test Inc", currency="USD")

    def _file(self, rows):
        columns = ["Type", "Instrument", "Ticker", "Category", "Time", "Amount", "ID", "Comment", "Product", "Position ID"]
        df = pd.DataFrame(rows, columns=columns)
        buf = io.BytesIO()
        with pd.ExcelWriter(buf) as writer:
            df.to_excel(writer, sheet_name="Cash Operations", index=False)
        buf.seek(0)
        buf.name = "USD.xlsx"
        return buf

    def _rows(self):
        call, worthless = "option_instrument: TEST.US_261211_C_100.0", "option_instrument: TEST.US_261120_P_90.5"
        when = lambda d: pd.Timestamp(2026, 11, d, 15, 30)
        return [
            ["Deposit", None, None, None, when(2), 1000.00, 1, "deposit", "My Trades", None],
            ["Stock purchase", "Test Inc", "TEST.US", "STOCK", when(3), -200.00, 2, "OPEN BUY 2 @ 100.00", "My Trades", 77],
            ["Option BTO raw premium", "Test Inc", "TEST.US", "OPTION", when(4), -30.00, 3, call, "My Trades", None],
            ["Option STC raw premium", "Test Inc", "TEST.US", "OPTION", when(5), 22.50, 4, call, "My Trades", None],
            ["Option BTO raw premium", "Other Inc", "OTHR.US", "OPTION", when(6), -10.00, 5, worthless, "My Trades", None],
        ]

    def _import(self):
        from core.services import process_xtb_file
        with patch("core.services.importers.base_importer.fetch_asset_metadata", return_value={"success": False}):
            return process_xtb_file(self._file(self._rows()), self.portfolio)

    def _stats(self):
        from core.services.analytics import analyze_holdings
        with patch("core.services.analytics.update_prices_bulk"), \
                patch("core.services.analytics.get_cached_price", return_value=(110.0, 110.0)):
            return analyze_holdings(Transaction.objects.filter(portfolio=self.portfolio), {"USD": 4.0},
                                    portfolio_currency="USD")

    def test_premiums_are_options_without_an_asset(self):
        self._import()
        options = Transaction.objects.filter(type=TransactionType.OPTION)
        self.assertEqual(options.count(), 3)
        self.assertFalse(options.filter(asset__isnull=False).exists())
        self.assertFalse(Asset.objects.filter(symbol="OTHR.US").exists())

    def test_option_result_does_not_touch_the_stock_position(self):
        self._import()
        stats = self._stats()
        stock = next(a for a in stats["assets"] if a["symbol"] == "TEST.US")
        self.assertEqual((stock["cost_pln"], stock["gain_pln"], stock["quantity"]), (200.0, 20.0, 2.0))
        closed = {a["symbol"]: a["gain_pln"] for a in stats["assets"] if a["is_closed"]}
        self.assertEqual(closed, {"TEST C100": -7.5, "TEST P90.5": -10.0})
        self.assertAlmostEqual(stats["cash"], 782.5)
        self.assertAlmostEqual(stats["total_profit"], 20.0 - 17.5)

    def test_open_option_is_kept_at_cost(self):
        Transaction.objects.create(
            portfolio=self.portfolio, date=timezone.now(), type=TransactionType.DEPOSIT, amount=Decimal("100"), quantity=0)
        Transaction.objects.create(
            portfolio=self.portfolio, date=timezone.now(), type=TransactionType.OPTION, amount=Decimal("-40"), quantity=0,
            comment="option_instrument: TEST.US_601231_C_100.0")
        stats = self._stats()
        self.assertEqual((stats["cash"], stats["total_value"], stats["total_profit"]), (60.0, 100.0, 0.0))

        from core.services.portfolio import enrich_assets_context
        context = {}
        enrich_assets_context(context, stats["assets"], stats["total_value"])
        item, = context["option_items"]
        self.assertEqual((item["value_pln"], item["quantity"], item["cur_price_str"]), ("40.00", "–", "–"))

    def test_tax_report_includes_options(self):
        from core.services.taxes import _calculate_standard_tax_report
        self._import()
        context = _calculate_standard_tax_report(Transaction.objects.filter(portfolio=self.portfolio))
        self.assertEqual(context["report"][0]["stock_result"], "-17.50")
        self.assertEqual([r["symbol"] for r in context["tax_rows"]], ["TEST P90.5", "TEST C100"])

    def test_reimport_fixes_rows_imported_before_options_were_supported(self):
        self._import()
        Transaction.objects.filter(type=TransactionType.OPTION).update(type=TransactionType.OTHER, asset=self.underlying)
        stats = self._import()
        self.assertEqual(stats["added"], 0)
        self.assertEqual(Transaction.objects.filter(type=TransactionType.OPTION, asset=None).count(), 3)

    def test_migration_reclassifies_old_rows(self):
        import importlib
        from django.apps import apps
        self._import()
        Transaction.objects.filter(type=TransactionType.OPTION).update(type=TransactionType.OTHER, asset=self.underlying)
        migration = importlib.import_module("core.migrations.0017_option_transactions")
        with patch("builtins.print"):
            migration.reclassify_option_premiums(apps, None)
        self.assertEqual(Transaction.objects.filter(type=TransactionType.OPTION, asset=None).count(), 3)

    def test_history_books_the_result_on_the_settlement_day(self):
        from django.core.cache import cache
        from core.services.analytics import analyze_history
        self._import()
        cache.clear()
        with patch("core.services.analytics.fetch_historical_data_for_timeline", return_value=pd.DataFrame()):
            history = analyze_history(Transaction.objects.filter(portfolio=self.portfolio), {"USD": 4.0},
                                      portfolio_currency="USD")
        value = dict(zip(history["dates"], history["val_user"]))
        # Bez cen rynkowych zostaje gotówka: 1000 - 200 za akcje, opcje tylko wynikiem.
        self.assertEqual([value[f"2026-11-{d:02d}"] for d in (4, 5, 6, 19, 20)], [800.0, 792.5, 792.5, 792.5, 782.5])

    def test_us_stock_in_a_usd_portfolio_is_not_listed_as_gpw(self):
        from core.services.portfolio import enrich_assets_context
        self._import()
        stats = self._stats()
        context = {}
        enrich_assets_context(context, stats["assets"], stats["total_value"])
        self.assertEqual([a["symbol"] for a in context["foreign_stocks"]], ["TEST.US"])
        self.assertEqual(context["pln_stocks"], [])

    def test_assets_page_shows_options_without_links(self):
        self._import()
        self.client.force_login(self.user)
        with patch("core.services.analytics.update_prices_bulk"), \
                patch("core.services.analytics.get_cached_price", return_value=(110.0, 110.0)), \
                patch("core.services.analytics.fetch_historical_data_for_timeline", return_value=pd.DataFrame()):
            response = self.client.get("/assets/")
        self.assertContains(response, "TEST call 100, 11 Dec 2026")
        self.assertNotContains(response, "/asset/TEST%20C100/")


class IkeLimitTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="saver", password="password123")
        self.ike = Portfolio.objects.create(user=self.user, name="IKE", portfolio_type=PortfolioType.IKE, currency="PLN")

    def _add(self, kind, amount, year):
        Transaction.objects.create(
            portfolio=self.ike, type=kind, amount=Decimal(amount), quantity=0,
            date=timezone.make_aware(timezone.datetime(year, 3, 1, 12, 0)))

    def _status(self, portfolio=None, year=2026):
        from datetime import date
        from core.services.ike_limit import ike_limit_status
        return ike_limit_status(portfolio or self.ike, today=date(year, 6, 1))

    def test_counts_only_deposits_of_the_current_year(self):
        self._add("DEPOSIT", "5000.00", 2025)
        self._add("DEPOSIT", "7065.00", 2026)
        self._add("WITHDRAWAL", "-1000.00", 2026)
        self._add("DIVIDEND", "300.00", 2026)
        self.assertEqual(self._status(), {"year": 2026, "pct": 25, "ring": 25, "paid": "7 065", "limit": "28 260"})

    def test_ring_stops_at_full_circle(self):
        self._add("DEPOSIT", "30000.00", 2026)
        status = self._status()
        self.assertEqual((status["pct"], status["ring"]), (106, 100))

    def test_transferred_shares_do_not_use_the_limit(self):
        self._add("DEPOSIT", "2826.00", 2026)
        Transaction.objects.create(
            portfolio=self.ike, type="DEPOSIT", amount=Decimal("5000.00"), quantity=0, xtb_id="TRANSFER-IN-7",
            date=timezone.make_aware(timezone.datetime(2026, 4, 1, 12, 0)))
        self.assertEqual(self._status()["pct"], 10)

    def test_hidden_for_other_accounts_and_unknown_years(self):
        standard = Portfolio.objects.create(user=self.user, name="PLN", portfolio_type=PortfolioType.STANDARD)
        self.assertIsNone(self._status(standard))
        self.assertIsNone(self._status(year=2050))

    def test_dashboard_shows_the_ring_only_for_ike(self):
        self._add("DEPOSIT", "100.00", timezone.localdate().year)
        self.client.force_login(self.user)
        with patch("core.views.get_market_summary", return_value={"summary": []}), \
                patch.dict("core.services.ike_limit.IKE_LIMITS", {timezone.localdate().year: 1000}):
            self.assertContains(self.client.get("/dashboard/"), "limit-ring")
            Portfolio.objects.update(portfolio_type=PortfolioType.STANDARD)
            self.assertNotContains(self.client.get("/dashboard/"), "limit-ring")


class UnknownTickerImportTests(TestCase):
    """Spółka, której Yahoo już nie zna (np. zdjęta z giełdy): import bierze nazwę i walutę z pliku XTB."""

    def setUp(self):
        self.user = User.objects.create_user(username="importer", password="password123")
        self.portfolio = Portfolio.objects.create(user=self.user, name="PLN", portfolio_type=PortfolioType.STANDARD)

    def _file(self):
        columns = ["Type", "Instrument", "Ticker", "Category", "Time", "Amount", "ID", "Comment", "Product", "Position ID"]
        rows = [
            ["Deposit", None, None, None, pd.Timestamp(2026, 3, 1, 9), 1000.00, 1, "deposit", "My Trades", None],
            ["Stock purchase", "Gone_Company", "GONE.PL", "STOCK", pd.Timestamp(2026, 3, 4, 13), -200.00, 2, "OPEN BUY 100 @ 2.00", "My Trades", 5],
            ["Stock sell", "Gone_Company", "GONE.PL", "STOCK", pd.Timestamp(2026, 5, 13, 14), 150.00, 3, "CLOSE BUY 100/100 @ 1.50", "My Trades", 5],
            ["Stock purchase", "Some ETF", "SETF.DE", "ETF", pd.Timestamp(2026, 5, 14, 10), -100.00, 4, "OPEN BUY 1 @ 23.00", "My Trades", 6],
        ]
        buf = io.BytesIO()
        with pd.ExcelWriter(buf) as writer:
            pd.DataFrame(rows, columns=columns).to_excel(writer, sheet_name="Cash Operations", index=False)
        buf.seek(0)
        buf.name = "PLN.xlsx"
        return buf

    def test_rows_of_a_ticker_unknown_to_yahoo_are_imported(self):
        from core.services import process_xtb_file
        ticker = MagicMock()
        ticker.info = {"trailingPegRatio": None}   # tak wygląda odpowiedź dla nieznanego tickera
        with patch("core.services.market.yf.Ticker", return_value=ticker):
            stats = process_xtb_file(self._file(), self.portfolio)
        self.assertEqual((stats["added"], stats["skipped"], stats["new_assets"]), (4, 0, 2))
        gone = Asset.objects.get(symbol="GONE.PL")
        self.assertEqual((gone.name, gone.currency, gone.asset_type, gone.yahoo_ticker), ("Gone_Company", "PLN", "STOCK", "GONE.WA"))
        etf = Asset.objects.get(symbol="SETF.DE")
        self.assertEqual((etf.name, etf.currency, etf.asset_type), ("Some ETF", "EUR", "ETF"))

    def test_metadata_without_a_name_is_a_miss(self):
        from core.services.market import fetch_asset_metadata
        for info in ({}, None, {"trailingPegRatio": None}, {"quoteType": "EQUITY"}):
            ticker = MagicMock()
            ticker.info = info
            with patch("core.services.market.yf.Ticker", return_value=ticker):
                self.assertFalse(fetch_asset_metadata("GONE.WA")["success"], info)

    def test_metadata_sync_does_not_reset_types_when_yahoo_is_down(self):
        from core.services.actions import sync_all_assets_metadata
        Asset.objects.create(symbol="KEEP.PL", yahoo_ticker="KEEP.WA", name="Keep", asset_type="STOCK", sector="FINANCE")
        ticker = MagicMock()
        ticker.info = {}
        with patch("core.services.market.yf.Ticker", return_value=ticker):
            sync_all_assets_metadata()
        self.assertEqual(Asset.objects.get(symbol="KEEP.PL").asset_type, "STOCK")


class TransferredPositionsTests(TestCase):
    """Akcje przeniesione od innego brokera: są tylko w arkuszach pozycji, bez zakupu w operacjach
    gotówkowych. Dane zmyślone; układ arkuszy jak w eksporcie XTB z grudnia 2026."""

    CASH = ["Type", "Instrument", "Ticker", "Category", "Time", "Amount", "ID", "Comment", "Product", "Position ID"]
    OPEN = ["Product", "Instrument/Position", "Ticker", "Category", "Type", "Volume", "Value", "Current price",
            "Open price", "Open time (UTC)", "Net Profit", "Gross Profit"]
    CLOSED = ["Instrument", "Ticker", "Category", "Type", "Volume", "Open Price", "Open Time (UTC)", "Close Price",
              "Close Time (UTC)", "Product", "Purchase Value", "Sale Value", "Position ID"]

    def setUp(self):
        self.user = User.objects.create_user(username="mover", password="password123")
        self.portfolio = Portfolio.objects.create(user=self.user, name="PLN", portfolio_type=PortfolioType.STANDARD)

    def _cash_rows(self):
        return [
            ["Deposit", None, None, None, pd.Timestamp(2026, 2, 1, 9), 1000.00, 1, "deposit", "My Trades", None],
            ["Stock purchase", "Here Corp", "HERE.PL", "STOCK", pd.Timestamp(2026, 2, 2, 10), -100.00, 2, "OPEN BUY 10 @ 10.00", "My Trades", 11],
            ["Stock sell", "Sold Co", "SOLD.PL", "STOCK", pd.Timestamp(2026, 3, 2, 11), 60.00, 3, "CLOSE BUY 5/5 @ 12.00", "My Trades", 22],
        ]

    def _file(self, cash_rows):
        open_rows = [
            ["My Trades", "Here Corp", "HERE.PL", "STOCK", None, 10, 110.0, None, 10.0, None, 10.0, 10.0],
            ["My Trades", 11, "HERE.PL", "STOCK", "BUY", 10, 110.0, 11.0, 10.0, pd.Timestamp(2026, 2, 2, 9), 10.0, 10.0],
            ["My Trades", "Far Away SA", "FAR.FR", "STOCK", None, 15, 600.0, None, 26.0, None, -1150.0, -1150.0],
            ["My Trades", 33, "FAR.FR", "STOCK", "BUY", 15, 600.0, 9.0, 26.0, pd.Timestamp(2023, 7, 4, 22), -1150.0, -1150.0],
            ["My Trades", "Spun Off", "SPUN.PL", "STOCK", None, 3, 30.0, None, 0.0, None, 30.0, 30.0],
            ["My Trades", 44, "SPUN.PL", "STOCK", "BUY", 3, 30.0, 10.0, 0.0, pd.Timestamp(2026, 1, 5, 8), 30.0, 30.0],
        ]
        closed_rows = [
            ["Sold Co", "SOLD.PL", "STOCK", "BUY", 5, 10.0, pd.Timestamp(2022, 1, 10, 9), 12.0, pd.Timestamp(2026, 3, 2, 10), "My Trades", 50.0, 60.0, 22],
            ["Spun Off", "SPUN.PL", "STOCK", "BUY", 2, 0.0, pd.Timestamp(2026, 1, 5, 8), 9.0, pd.Timestamp(2026, 3, 3, 10), "My Trades", 0.0, 18.0, 55],
            ["Test Inc", "TEST.US", "OPTION", "BUY", 1, 3.0, pd.Timestamp(2026, 1, 6, 15), 0.0, pd.Timestamp(2026, 2, 6, 21), "My Trades", 300.0, 0.0, 66],
        ]
        buf = io.BytesIO()
        with pd.ExcelWriter(buf) as writer:
            pd.DataFrame(cash_rows, columns=self.CASH).to_excel(writer, sheet_name="Cash Operations", index=False)
            for name, columns, rows in (("Open Positions", self.OPEN, open_rows), ("Closed Positions", self.CLOSED, closed_rows)):
                # XTB wstawia nad tabelą kilka wierszy z danymi konta
                pd.DataFrame([["Account", "Demo"]]).to_excel(writer, sheet_name=name, index=False, header=False)
                pd.DataFrame(rows, columns=columns).to_excel(writer, sheet_name=name, index=False, startrow=3)
        buf.seek(0)
        buf.name = "PLN.xlsx"
        return buf

    def _import(self, cash_rows=None):
        from core.services import process_xtb_file
        with patch("core.services.importers.base_importer.fetch_asset_metadata", return_value={"success": False}):
            return process_xtb_file(self._file(cash_rows or self._cash_rows()), self.portfolio)

    def _transfers(self):
        return Transaction.objects.filter(portfolio=self.portfolio, xtb_id__startswith="TRANSFER")

    def test_position_without_a_purchase_gets_a_buy_and_a_matching_deposit(self):
        stats = self._import()
        self.assertEqual(stats["transferred"], 2)
        buy = Transaction.objects.get(xtb_id="TRANSFER-33")
        self.assertEqual((buy.type, buy.asset.symbol, buy.quantity, buy.price, buy.amount, buy.position_id),
                         ("BUY", "FAR.FR", Decimal("15"), Decimal("26"), Decimal("-1750.00"), "33"))
        from datetime import datetime, timezone as dt_timezone
        self.assertEqual(buy.date, datetime(2023, 7, 4, 22, tzinfo=dt_timezone.utc))   # kolumna jest w UTC
        deposit = Transaction.objects.get(xtb_id="TRANSFER-IN-33")
        self.assertEqual((deposit.type, deposit.amount, deposit.asset), ("DEPOSIT", Decimal("1750.00"), None))
        self.assertEqual(sum(t.amount for t in self._transfers()), 0)   # gotówka bez zmian

    def test_sold_transferred_lot_is_matched_with_its_sale(self):
        self._import()
        buy = Transaction.objects.get(xtb_id="TRANSFER-22")
        self.assertEqual((buy.asset.symbol, buy.quantity, buy.amount), ("SOLD.PL", Decimal("5"), Decimal("-50.00")))
        from core.services.analytics import analyze_holdings
        with patch("core.services.analytics.update_prices_bulk"), \
                patch("core.services.analytics.get_cached_price", return_value=(11.0, 11.0)):
            stats = analyze_holdings(Transaction.objects.filter(portfolio=self.portfolio), {"EUR": 4.0})
        sold = next(a for a in stats["assets"] if a["symbol"] == "SOLD.PL")
        self.assertEqual((sold["is_closed"], round(sold["realized_pln"], 2)), (True, 10.0))
        far = next(a for a in stats["assets"] if a["symbol"] == "FAR.FR")
        self.assertEqual((far["quantity"], far["cost_pln"]), (15.0, 1750.0))

    def test_positions_with_a_purchase_without_cost_or_of_options_are_not_transfers(self):
        self._import()
        self.assertEqual(sorted(self._transfers().filter(type="BUY").values_list("position_id", flat=True)), ["22", "33"])
        self.assertFalse(Asset.objects.filter(symbol__in=["SPUN.PL", "TEST.US"]).exists())

    def test_importing_again_adds_nothing(self):
        self._import()
        count = Transaction.objects.count()
        self.assertEqual(self._import()["transferred"], 0)
        self.assertEqual(Transaction.objects.count(), count)

    def test_real_purchase_imported_later_replaces_the_transfer(self):
        self._import()
        with_purchase = self._cash_rows() + [
            ["Stock purchase", "Far Away SA", "FAR.FR", "STOCK", pd.Timestamp(2023, 7, 5, 10), -1750.00, 9, "OPEN BUY 15 @ 26.00", "My Trades", 33]]
        self._import(with_purchase)
        self.assertEqual(list(Transaction.objects.filter(position_id="33").values_list("xtb_id", flat=True)), ["9"])
        self.assertFalse(Transaction.objects.filter(xtb_id="TRANSFER-IN-33").exists())

    def test_manually_added_shares_are_not_doubled(self):
        far = Asset.objects.create(symbol="FAR.FR", yahoo_ticker="FAR.PA", name="Far Away SA", currency="EUR")
        Transaction.objects.create(portfolio=self.portfolio, asset=far, type="BUY", amount=Decimal("-1700"),
                                   quantity=15, xtb_id="MAN-1", date=timezone.now())
        stats = self._import()
        self.assertFalse(Transaction.objects.filter(xtb_id__in=["TRANSFER-33", "TRANSFER-IN-33"]).exists())
        self.assertIn("FAR.FR: transferred position not added", " ".join(stats["skipped_details"]))


class ForeignNewsTests(SimpleTestCase):
    def test_news_for_a_foreign_stock_are_read(self):
        from types import SimpleNamespace
        from core.services.news import get_asset_news
        entry = SimpleNamespace(title="Far Away beats estimates", link="https://example.com/a",
                                published_parsed=timezone.now().timetuple(), source=SimpleNamespace(title="Example"))
        with patch("core.services.news.feedparser.parse", return_value=SimpleNamespace(entries=[entry])):
            news = get_asset_news("FAR.FR", "Far Away SA")
        self.assertEqual([n["title"] for n in news], ["Far Away beats estimates"])
