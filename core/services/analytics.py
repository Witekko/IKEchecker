# core/services/analytics.py

import math
import pandas as pd
from datetime import date, timedelta, datetime
from .calculator import PortfolioCalculator
from .market import get_cached_price, fetch_historical_data_for_timeline, update_prices_bulk
from .options import option_positions
from django.core.cache import cache
from django.utils import timezone
import logging
from core.config import BENCHMARKS, CURRENCY_TICKERS, DAILY_INFLATION_RATE

logger = logging.getLogger('core')


def _option_assets(positions, start_date=None):
    """Opcje w tej samej postaci co pozycje z analyze_holdings; w trybie okresowym tylko wyniki z okresu."""
    assets = []
    for position in positions:
        contract = position.contract
        base = {
            'is_option': True, 'symbol': contract.symbol, 'name': contract.name, 'display_name': contract.name,
            'sector': contract.kind, 'asset_type': 'Option', 'currency': '', 'is_foreign': True,
            'day_change_pct': 0.0, 'day_change_pln': 0.0,
        }
        results = [r for r in position.results if start_date is None or r.date.date() >= start_date]
        realized = sum(r.profit for r in results)
        if abs(realized) > 0.01:
            cost = sum(r.cost for r in results)
            assets.append({
                **base, 'is_closed': True, 'realized_pln': realized, 'gain_pln': realized,
                'gain_percent': (realized / cost * 100) if cost > 0.01 else 0.0,
                'price_date': results[-1].date,
                'value_pln': 0.0, 'cost_pln': 0.0, 'avg_price': 0.0, 'cur_price': 0.0, 'quantity': 0.0, 'trades': [],
            })
        if position.open_rows:
            # Bez wyceny rynkowej: wartość = zapłacona premia, wynik pojawi się przy rozliczeniu.
            assets.append({
                **base, 'is_closed': False, 'realized_pln': 0.0, 'gain_pln': 0.0, 'gain_percent': 0.0,
                'price_date': None, 'value_pln': position.open_cost, 'cost_pln': position.open_cost,
                'avg_price': 0.0, 'cur_price': 0.0, 'quantity': 0.0, 'share_pct': 0,
                'trades': [{'date': position.opened_at, 'type': 'OPTION'}],
            })
    return assets


def analyze_holdings(transactions, currency_rates, start_date=None, portfolio_currency="PLN"):
    """
    Analizuje stan posiadania.
    Jeśli podano start_date, oblicza zyski względem tej daty (Period Profit).
    """
    calc = PortfolioCalculator(transactions, portfolio_currency=portfolio_currency, currency_rates=currency_rates).process()
    holdings_data = calc.get_holdings()
    cash, total_invested = calc.get_cash_balance()

    # --- 1. PRZYGOTOWANIE DANYCH OKRESOWYCH (Jeśli wybrano filtr) ---
    period_stats = {}
    use_period_logic = start_date is not None

    if use_period_logic:
        # Pobieramy surowe dane transakcji do obliczeń
        tx_data = list(
            transactions.values('date', 'type', 'amount', 'quantity', 'asset__symbol', 'asset__yahoo_ticker'))

        if tx_data:
            df = pd.DataFrame(tx_data)
            df['date'] = pd.to_datetime(df['date']).dt.date
            df['amount'] = df['amount'].astype(float)
            df['quantity'] = df['quantity'].astype(float)

            # A. Stan na początek okresu (ilość akcji)
            df_start = df[df['date'] < start_date]
            # Dla sprzedaży quantity jest dodatnie w bazie, ale w portfelu odejmuje, więc musimy to obsłużyć
            # W bazie: BUY qty=10, SELL qty=10.
            # Logika: bilans = suma(BUY) - suma(SELL)

            # Tworzymy kolumnę 'signed_qty': BUY +, SELL -
            df_start_signed = df_start.copy()
            df_start_signed['signed_qty'] = df_start_signed.apply(
                lambda x: x['quantity'] if x['type'] in ['BUY', 'OPEN BUY', 'DEPOSIT'] else -x['quantity'], axis=1
            )
            qty_at_start = df_start_signed.groupby('asset__symbol')['signed_qty'].sum()

            # B. Przepływy pieniężne w trakcie okresu (Flows)
            # To suma 'amount' z transakcji w zakresie dat.
            # amount jest ujemny dla BUY, dodatni dla SELL.
            df_period = df[(df['date'] >= start_date) & (df['date'] <= date.today())]
            flows_in_period = df_period.groupby('asset__symbol')['amount'].sum()

            # C. Cena historyczna na start okresu
            tickers = df['asset__yahoo_ticker'].dropna().unique().tolist()
            # Pobieramy historię z lekkim zapasem wstecz
            hist_prices = fetch_historical_data_for_timeline(tickers, start_date - timedelta(days=7))

            def get_start_price(ticker_sym):
                if hist_prices.empty: return 0.0
                try:
                    # Szukamy ceny z daty start_date lub najbliższej poprzedniej (asof)
                    target = start_date
                    if isinstance(target, str): target = pd.to_datetime(target).date()

                    if isinstance(hist_prices.columns, pd.MultiIndex):
                        if ticker_sym in hist_prices.columns.levels[0]:
                            series = hist_prices[ticker_sym]['Close'].dropna()
                            if series.empty: return 0.0
                            # asof zwraca wartość dla klucza lub mniejszego
                            idx = series.index.asof(target)
                            return float(series.loc[idx]) if pd.notnull(idx) else 0.0
                    else:
                        # Fallback dla pojedynczego indeksu
                        series = hist_prices['Close'].dropna()
                        idx = series.index.asof(target)
                        return float(series.loc[idx]) if pd.notnull(idx) else 0.0
                except:
                    return 0.0
                return 0.0

            # Mapowanie symbol -> ticker
            sym_to_ticker = {row['asset__symbol']: row['asset__yahoo_ticker'] for row in tx_data if
                             row['asset__symbol']}

            all_syms = set(qty_at_start.index).union(set(flows_in_period.index))
            for s in all_syms:
                period_stats[s] = {
                    'qty_start': qty_at_start.get(s, 0.0),
                    'flow': flows_in_period.get(s, 0.0),
                    'price_start': get_start_price(sym_to_ticker.get(s))
                }

    processed_assets = []
    portfolio_value_stock = 0.0
    total_day_change_pln = 0.0
    total_unrealized_pln = 0.0
    gainers = 0
    losers = 0
    gainers_list = []
    losers_list = []

    # --- 2. OPTYMALIZACJA: BULK UPDATE CEN ---
    # Zamiast wołać API w pętli dla każdego assetu, pobieramy raz dla wszystkich stale.
    assets_to_update = [h['asset'] for h in holdings_data.values()]
    update_prices_bulk(assets_to_update)

    # --- 3. GŁÓWNA PĘTLA PO AKTYWACH ---
    for sym, data in holdings_data.items():
        qty = data['qty']
        asset = data['asset']

        # A. POZYCJE ZAMKNIĘTE (Ilość ~ 0)
        if qty <= 0.0001:
            # Pokaż zamknięte tylko w widoku MAX (gdy start_date jest None)
            # LUB jeśli zamknięcie nastąpiło W TRAKCIE wybranego okresu.
            # Uproszczenie: Na razie zostawiamy logikę jak była,
            # ale można by tu dodać filtrowanie po dacie zamknięcia.

            if abs(data['realized']) > 0.01:
                is_foreign = asset.currency != portfolio_currency
                realized_pln = float(data['realized'])

                revenue = 0.0
                last_trade_date = None
                sorted_trades = sorted(data['trades'], key=lambda x: x['date'])
                if sorted_trades:
                    last_trade_date = sorted_trades[-1]['date']

                for t in data['trades']:
                    if t['type'] in ['SELL', 'CLOSE', 'CLOSE SELL']:
                        revenue += float(t['amount'])

                cost_basis = revenue - realized_pln
                roi_pct = (realized_pln / cost_basis * 100) if cost_basis > 0.01 else 0.0

                # Jeśli w trybie okresowym, sprawdzamy czy zamknięcie było w okresie
                show_closed = True
                if use_period_logic:
                    if not last_trade_date or last_trade_date.date() < start_date:
                        show_closed = False

                if show_closed:
                    processed_assets.append({
                        'is_closed': True,
                        'symbol': sym,
                        'name': asset.name,
                        'display_name': asset.display_name,
                        'sector': asset.get_sector_display(),
                        'asset_type': asset.get_asset_type_display(),
                        'currency': asset.currency,
                        'is_foreign': is_foreign,
                        'realized_pln': realized_pln,
                        'gain_pln': realized_pln,
                        'gain_percent': roi_pct,
                        'price_date': last_trade_date,
                        # Puste pola dla spójności
                        'value_pln': 0.0, 'day_change_pct': 0.0, 'day_change_pln': 0.0,
                        'cost_pln': 0.0, 'avg_price': 0.0, 'cur_price': 0.0, 'quantity': 0.0,
                        'trades': []
                    })
            continue

        # B. POZYCJE OTWARTE
        cost = data['cost']
        cur_price, prev_close = get_cached_price(asset)

        # Fallback ceny
        is_fallback_price = False
        if cur_price <= 0:
            cur_price = (cost / qty) if qty > 0 else 0
            prev_close = cur_price
            is_fallback_price = True

        # Waluta
        multiplier = 1.0
        is_foreign = False
        if asset.currency != portfolio_currency:
            is_foreign = True
            asset_to_pln = 1.0 if asset.currency == 'PLN' else currency_rates.get(asset.currency, 1.0)
            portfolio_to_pln = 1.0 if portfolio_currency == 'PLN' else currency_rates.get(portfolio_currency, 1.0)
            multiplier = float(asset_to_pln) / float(portfolio_to_pln) if portfolio_to_pln else 1.0
            if multiplier == 0: multiplier = 1.0
        if is_fallback_price: multiplier = 1.0

        # Wycena bieżąca
        value_pln = (qty * cur_price) * multiplier

        # Zyski (Domyślnie ALL TIME)
        current_position_unrealized = value_pln - cost

        display_profit_pln = current_position_unrealized + data['realized']
        display_return_pct = (display_profit_pln / cost * 100) if cost > 0 else 0.0

        # Zmiana dzienna (zawsze w odniesieniu do wczoraj)
        day_change_pct = ((cur_price - prev_close) / prev_close * 100) if prev_close > 0 else 0
        day_change_val = (qty * (cur_price - prev_close)) * multiplier

        # --- FIX: NADPISANIE DLA OKRESU (PERIOD VIEW) ---
        if use_period_logic and sym in period_stats:
            p_stats = period_stats[sym]

            # 1. Wartość portfela na start okresu (ilość wtedy * cena wtedy * waluta)
            qty_start = p_stats['qty_start']
            price_start = p_stats['price_start']

            # Wartość w PLN na start
            val_start_pln = qty_start * price_start * multiplier

            # 2. Przepływy (Flows) w PLN
            # p_stats['flow'] to suma 'amount' z bazy.
            # W bazie XTB amount jest już w walucie konta (PLN) zazwyczaj.
            # Jeśli nie, trzeba by mnożyć. Zakładamy, że amount jest w PLN (tak działa Twój importer).
            net_flows_pln = p_stats['flow']

            # 3. Zysk w okresie = (Wartość Koniec) - (Wartość Start) + (Suma Wpłat/Wypłat)
            # Uwaga: Kupno to ujemny amount. Sprzedaż to dodatni.
            # Wzór: Profit = End - Start + Sum(Amounts)
            # Przykład: Start 0. Kupno za 1000 (amt -1000). Koniec 1100.
            # Profit = 1100 - 0 + (-1000) = 100. Zgadza się.

            period_profit_pln = value_pln - val_start_pln + net_flows_pln

            # 4. Stopa zwrotu w okresie
            # Baza inwestycji = Wartość Startowa + (Zakupy netto, jeśli były)
            # Uproszczony mianownik: Start Value + Abs(Negative Flows)
            invested_in_period = val_start_pln + abs(min(0, net_flows_pln))

            period_return_pct = 0.0
            if invested_in_period > 0.01:
                period_return_pct = (period_profit_pln / invested_in_period) * 100

            # Nadpisujemy zmienne wyświetlane
            display_profit_pln = period_profit_pln
            display_return_pct = period_return_pct

        # Statystyki łączne
        total_unrealized_pln += (value_pln - cost)  # To zostawiamy jako All-Time w podsumowaniu technicznym
        portfolio_value_stock += value_pln
        total_day_change_pln += day_change_val

        if day_change_pct > 0:
            gainers += 1
            gainers_list.append({'symbol': sym, 'pct': day_change_pct})
        elif day_change_pct < 0:
            losers += 1
            losers_list.append({'symbol': sym, 'pct': day_change_pct})

        processed_assets.append({
            'is_closed': False,
            'symbol': sym,
            'name': asset.name,
            'display_name': asset.display_name,
            'sector': asset.get_sector_display(),
            'asset_type': asset.get_asset_type_display(),
            'quantity': float(qty),
            'avg_price': float(cost / qty) if qty else 0,
            'cur_price': float(cur_price),
            'value_pln': float(value_pln),
            'cost_pln': float(cost),

            # Te wartości są teraz dynamiczne (All Time lub Period)
            'gain_pln': float(display_profit_pln),
            'gain_percent': float(display_return_pct),

            'realized_pln': float(data['realized']),
            'day_change_pct': float(day_change_pct),
            'day_change_pln': float(day_change_val),
            'trades': data['trades'],
            'currency': asset.currency,
            'is_foreign': is_foreign,
            'price_date': asset.last_updated,
            'share_pct': 0
        })

    option_assets = _option_assets(calc.get_options(), start_date)
    processed_assets += option_assets
    portfolio_value_stock += sum(a['value_pln'] for a in option_assets)

    total_value = portfolio_value_stock + cash
    total_profit = total_value - total_invested

    for item in processed_assets:
        if not item.get('is_closed'):
            base = portfolio_value_stock if portfolio_value_stock > 0 else 1.0
            item['share_pct'] = (item['value_pln'] / base) * 100

    gainers_list.sort(key=lambda x: x['pct'], reverse=True)
    losers_list.sort(key=lambda x: x['pct'])

    return {
        'total_value': total_value, 'invested': total_invested, 'cash': cash,
        'total_profit': total_profit, 'unrealized_profit': total_unrealized_pln,
        'day_change_pln': total_day_change_pln,
        'assets': processed_assets,
        'gainers': gainers, 'losers': losers, 
        'gainers_list': gainers_list[:5], 'losers_list': losers_list[:5],
        'first_date': calc.first_date
    }


def analyze_history(transactions, currency_rates, portfolio_currency="PLN"):
    """
    Generuje dane do wykresu historycznego.
    """
    # (Ta funkcja pozostaje bez zmian, wklejam skrótowo żeby plik był kompletny)
    if not transactions.exists():
        return {'dates': [], 'val_user': [], 'val_inv': [], 'last_date': 'N/A'}

    tx_data = list(transactions.values('date', 'type', 'amount', 'quantity', 'asset__yahoo_ticker', 'portfolio_id',
                                       'comment'))
    
    portfolio_ids = list(set(x['portfolio_id'] for x in tx_data if x.get('portfolio_id')))
    from core.models import Portfolio
    p_currencies = {p.id: p.currency for p in Portfolio.objects.filter(id__in=portfolio_ids)}

    for row in tx_data:
        tx_currency = p_currencies.get(row['portfolio_id'])
        amt = float(row['amount'])
        if tx_currency and tx_currency != portfolio_currency:
            tx_to_pln = 1.0 if tx_currency == 'PLN' else currency_rates.get(tx_currency, 1.0)
            port_to_pln = 1.0 if portfolio_currency == 'PLN' else currency_rates.get(portfolio_currency, 1.0)
            if tx_currency == 'JPY': tx_to_pln = float(tx_to_pln) / 100.0
            if portfolio_currency == 'JPY': port_to_pln = float(port_to_pln) / 100.0
            multiplier = float(tx_to_pln) / float(port_to_pln) if port_to_pln else 1.0
            amt = amt * multiplier
        row['amount'] = amt
        row['quantity'] = float(row['quantity'])

    # Opcje: otwarta jest warta tyle, ile za nią zapłacono, więc zamiast przepływów premii
    # wchodzi sam wynik, w dniu rozliczenia (tak samo liczy analyze_holdings).
    option_rows = [(r['date'], r['amount'], r['comment']) for r in tx_data if r['type'] == 'OPTION']
    tx_data = [r for r in tx_data if r['type'] != 'OPTION'] + [
        {'date': result.date, 'type': 'OPTION', 'amount': result.profit, 'quantity': 0.0, 'asset__yahoo_ticker': None}
        for position in option_positions(option_rows) for result in position.results
    ]
    if not tx_data:
        return {'dates': [], 'val_user': [], 'val_inv': [], 'last_date': 'N/A'}

    df_tx = pd.DataFrame(tx_data)
    df_tx['date'] = pd.to_datetime(df_tx['date']).dt.date
    df_tx = df_tx.sort_values(by=['date', 'type'])

    start_date = df_tx['date'].min()
    end_date = date.today()
    if df_tx['date'].max() > end_date: end_date = df_tx['date'].max()

    last_tx_id = transactions.last().id
    count_tx = transactions.count()
    cache_key = f"history_v22_{last_tx_id}_{count_tx}_{start_date}_{end_date}_{portfolio_currency}"
    cached = cache.get(cache_key)
    if cached: return cached

    user_tickers = df_tx['asset__yahoo_ticker'].dropna().unique().tolist()

    CURRENCY_MAP = {
        'USD': CURRENCY_TICKERS['USD'], 'EUR': CURRENCY_TICKERS['EUR'], 'GBP': CURRENCY_TICKERS['GBP'],
        'CHF': CURRENCY_TICKERS['CHF'], 'NOK': CURRENCY_TICKERS['NOK'], 'SEK': CURRENCY_TICKERS['SEK'],
        'DKK': CURRENCY_TICKERS['DKK'], 'CZK': CURRENCY_TICKERS['CZK'], 'PLN': None
    }
    needed_currencies = [v for v in CURRENCY_TICKERS.values() if v]
    benchmarks = [BENCHMARKS['SP500'], BENCHMARKS['WIG'], BENCHMARKS['ACWI']]
    full_ticker_list = list(set(user_tickers + needed_currencies + benchmarks))

    hist_data = fetch_historical_data_for_timeline(full_ticker_list, start_date)

    last_market_date_str = "N/A"
    if not hist_data.empty:
        last_market_date_str = hist_data.index[-1].strftime('%d %b %Y')

    full_dates = pd.date_range(start=start_date, end=end_date, freq='D').date
    timeline_df = pd.DataFrame(index=full_dates)
    timeline_df.index.name = 'date'

    def get_series(tk):
        if hist_data.empty: return pd.Series(dtype=float)
        try:
            if isinstance(hist_data.columns, pd.MultiIndex):
                if tk in hist_data.columns.levels[0]:
                    return hist_data[tk]['Close']
            elif tk in hist_data.columns:
                return hist_data[tk]
        except:
            pass
        return pd.Series(dtype=float)

    def smart_fill(series, target_dates):
        if series.empty: return pd.Series(0.0, index=target_dates)
        combined_idx = series.index.union(target_dates).sort_values()
        extended = series.reindex(combined_idx).ffill()
        return extended.reindex(target_dates).fillna(0)

    daily_cash = df_tx.groupby('date')['amount'].sum()
    timeline_df['cash_flow'] = daily_cash
    timeline_df['cash_flow'] = timeline_df['cash_flow'].fillna(0)
    timeline_df['cash_balance'] = timeline_df['cash_flow'].cumsum()

    mask_inv = df_tx['type'].isin(['DEPOSIT', 'WITHDRAWAL'])
    daily_inv_change = df_tx[mask_inv].groupby('date')['amount'].sum().reindex(full_dates, fill_value=0.0)
    invested_series = []
    curr_invested = 0.0
    for chg in daily_inv_change:
        if chg > 0:
            curr_invested += chg;
        elif chg < 0:
            curr_invested -= abs(chg);
        if curr_invested < 0: curr_invested = 0.0
        invested_series.append(curr_invested)
    timeline_df['invested'] = invested_series

    mask_holdings = df_tx['type'].isin(['BUY', 'SELL']) & df_tx['asset__yahoo_ticker'].notnull()
    daily_qty = pd.DataFrame(index=full_dates)
    if mask_holdings.any():
        df_h = df_tx[mask_holdings].copy()
        df_h.loc[df_h['type'] == 'SELL', 'quantity'] *= -1
        grouped = df_h.groupby(['date', 'asset__yahoo_ticker'])['quantity'].sum().unstack(fill_value=0)
        daily_qty = grouped.reindex(full_dates, fill_value=0).cumsum()

    price_df = pd.DataFrame(index=full_dates)
    for col in daily_qty.columns:
        s = get_series(col)
        price_df[col] = smart_fill(s, full_dates)

    from ..models import Asset
    assets_in_chart = Asset.objects.filter(yahoo_ticker__in=daily_qty.columns)
    ticker_currency_map = {a.yahoo_ticker: a.currency for a in assets_in_chart}

    def get_rate_series(c_code):
        if c_code == 'PLN':
            return pd.Series(1.0, index=full_dates)
        c_ticker = CURRENCY_MAP.get(c_code)
        if c_ticker:
            s = get_series(c_ticker)
            filled = smart_fill(s, full_dates)
            fallback = currency_rates.get(c_code, 1.0)
            return filled.replace(0.0, fallback)
        return pd.Series(1.0, index=full_dates)

    portfolio_rate_series = get_rate_series(portfolio_currency)

    mult_df = pd.DataFrame(1.0, index=full_dates, columns=price_df.columns)
    for t_col in mult_df.columns:
        c_code = ticker_currency_map.get(t_col, 'PLN')
        asset_rate_series = get_rate_series(c_code)
        mult_df[t_col] = asset_rate_series / portfolio_rate_series

    common = daily_qty.columns.intersection(price_df.columns)
    stock_val = daily_qty[common] * price_df[common] * mult_df[common]

    timeline_df['user_value'] = timeline_df['cash_balance'] + stock_val.sum(axis=1)
    timeline_df['user_value'] = timeline_df['user_value'].clip(lower=0.0)

    mask_flow = df_tx['type'].isin(['DEPOSIT', 'WITHDRAWAL'])
    daily_deposits = df_tx[mask_flow].groupby('date')['amount'].sum().reindex(full_dates, fill_value=0)

    usd_bm = get_rate_series('USD')
    sp500_price = smart_fill(get_series(BENCHMARKS['SP500']), full_dates)
    denom_sp = sp500_price * (usd_bm / portfolio_rate_series)
    units_sp = daily_deposits / denom_sp
    units_sp = units_sp.fillna(0.0)
    units_sp[denom_sp <= 0.001] = 0.0
    timeline_df['sp500_val'] = units_sp.cumsum() * denom_sp
    timeline_df.loc[timeline_df['sp500_val'] <= 0.01, 'sp500_val'] = timeline_df['invested']

    wig_price = smart_fill(get_series(BENCHMARKS['WIG']), full_dates)
    denom_wig = wig_price * (1.0 / portfolio_rate_series)
    units_wig = daily_deposits / denom_wig
    units_wig = units_wig.fillna(0.0)
    units_wig[denom_wig <= 0.001] = 0.0
    timeline_df['wig_val'] = units_wig.cumsum() * denom_wig
    timeline_df.loc[timeline_df['wig_val'] <= 0.01, 'wig_val'] = timeline_df['invested']

    acwi_price = smart_fill(get_series(BENCHMARKS['ACWI']), full_dates)
    denom_acwi = acwi_price * (usd_bm / portfolio_rate_series)
    units_acwi = daily_deposits / denom_acwi
    units_acwi = units_acwi.fillna(0.0)
    units_acwi[denom_acwi <= 0.001] = 0.0
    timeline_df['acwi_val'] = units_acwi.cumsum() * denom_acwi
    timeline_df.loc[timeline_df['acwi_val'] <= 0.01, 'acwi_val'] = timeline_df['invested']

    inf_series = []
    inf_cap = 0.0
    daily_rate = DAILY_INFLATION_RATE
    for amt in daily_inv_change:
        if amt > 0:
            inf_cap += amt;
        elif amt < 0:
            inf_cap -= abs(amt);
        if inf_cap < 0: inf_cap = 0.0
        inf_cap *= daily_rate
        inf_series.append(inf_cap)
    timeline_df['inf_val'] = inf_series

    def calc_pct(v_col, b_col):
        base = timeline_df[b_col]
        val = timeline_df[v_col]
        res = (val - base) / base * 100
        res[base <= 1.0] = 0.0
        return res.round(2)

    timeline_df['pct_user'] = calc_pct('user_value', 'invested')
    timeline_df['pct_sp'] = calc_pct('sp500_val', 'invested')
    timeline_df['pct_wig'] = calc_pct('wig_val', 'invested')
    timeline_df['pct_acwi'] = calc_pct('acwi_val', 'invested')
    timeline_df['pct_inf'] = calc_pct('inf_val', 'invested')

    timeline_df['points'] = 0
    timeline_df.loc[daily_deposits > 0, 'points'] = 6

    res = {
        'dates': timeline_df.index.map(lambda d: d.strftime("%Y-%m-%d")).tolist(),
        'points': timeline_df['points'].tolist(),
        'val_user': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['user_value'].round(2).tolist()],
        'val_inv': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['invested'].round(2).tolist()],
        'val_sp': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['sp500_val'].round(2).tolist()],
        'val_wig': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['wig_val'].round(2).tolist()],
        'val_acwi': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['acwi_val'].round(2).tolist()],
        'val_inf': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['inf_val'].round(2).tolist()],
        'pct_user': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['pct_user'].tolist()],
        'pct_sp': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['pct_sp'].tolist()],
        'pct_wig': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['pct_wig'].tolist()],
        'pct_acwi': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['pct_acwi'].tolist()],
        'pct_inf': [0.0 if math.isnan(x) or math.isinf(x) else x for x in timeline_df['pct_inf'].tolist()],
        'last_market_date': timezone.now() if not hist_data.empty else None
    }

    cache.set(cache_key, res, 900)
    return res



