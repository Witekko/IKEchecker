import pandas as pd
import logging
from abc import ABC, abstractmethod
from datetime import timedelta
from core.models import Transaction, Asset
from core.config import SUFFIX_MAP
from core.services.market import fetch_asset_metadata
from .parsers import XtbParser, OtherBrokerParser

logger = logging.getLogger('core')

class BaseImporter(ABC):
    """Abstract base class for transaction importers."""

    def __init__(self, file, portfolio):
        self.file = file
        self.portfolio = portfolio
        self.stats = {'added': 0, 'updated': 0, 'skipped': 0, 'new_assets': 0, 'transferred': 0, 'skipped_details': []}
        self.asset_cache = {}
        self.parsers = [XtbParser(), OtherBrokerParser()]
        # Transactions already created or matched in this import. IDs are unique within
        # one XTB file, so a later row must never be merged into one of these.
        self.matched_pks = set()

    @abstractmethod
    def load_dataframe(self):
        """Load file content into a standardized DataFrame."""
        pass

    def process(self):
        """Main processing loop."""
        df = self.load_dataframe()
        if df is None or df.empty:
            raise ValueError("Empty or invalid file content.")

        # Normalize columns
        df.columns = [str(c).strip() for c in df.columns]
        
        # Select parser
        parser = self._get_parser(df.columns)
        if not parser:
             raise ValueError("Unknown report format. Could not find a matching parser.")

        for _, row in df.iterrows():
            try:
                self._process_row(row, parser)
            except Exception as e:
                logger.warning(f"Skipping row due to error: {e}")
                self._skip(row, f"error: {e}")
                continue

        return self.stats

    MAX_SKIPPED_DETAILS = 20

    def _skip(self, row, reason):
        self.stats['skipped'] += 1
        if len(self.stats['skipped_details']) < self.MAX_SKIPPED_DETAILS:
            time_val = row.get('Time')
            when = '' if time_val is None or (not isinstance(time_val, str) and pd.isna(time_val)) else f" {time_val}"
            self.stats['skipped_details'].append(f"{str(row.get('Type', '')).strip() or '?'}{when}: {reason}")

    @staticmethod
    def _is_summary_or_blank(row):
        """The "Total" line at the end of XTB exports, or an empty spreadsheet row."""
        if str(row.get('Type', '')).strip().lower() == 'total':
            return True
        return all(
            row.get(col) is None or (not isinstance(row.get(col), str) and pd.isna(row.get(col)))
            or str(row.get(col)).strip() == ''
            for col in ('ID', 'Type', 'Time')
        )

    def _get_parser(self, columns):
        for p in self.parsers:
            if p.is_match(columns):
                return p
        return None

    def _process_row(self, row, parser):
        # Parse row using the selected parser
        data = parser.parse_row(row)

        if not data.get('xtb_id') or not data.get('date'):
            if not self._is_summary_or_blank(row):
                self._skip(row, "missing ID" if not data.get('xtb_id') else "unreadable date")
            return

        # Resolve Asset
        asset_obj = self._resolve_asset(data.get('symbol'), name_hint=data.get('name_hint'), category_hint=data.get('category'))

        # 1. Same XTB ID = same transaction (the same or an overlapping export imported again).
        existing_tx = Transaction.objects.filter(portfolio=self.portfolio, xtb_id=data['xtb_id']).first()
        # 2. The same transaction imported earlier from a file in another format (see below).
        if existing_tx is None:
            existing_tx = self._find_cross_format_duplicate(data, asset_obj)

        fields = {
            'asset': asset_obj,
            'xtb_id': data['xtb_id'],
            'position_id': data.get('position_id'),
            'date': data['date'],
            'type': data['type'],
            'amount': data['amount'],
            'quantity': data['quantity'],
            'price': data['price'],
            'comment': data['comment'],
        }
        if existing_tx:
            for name, value in fields.items():
                setattr(existing_tx, name, value)
            existing_tx.save()
            tx, created = existing_tx, False
        else:
            tx, created = Transaction.objects.create(portfolio=self.portfolio, **fields), True

        self.matched_pks.add(tx.pk)
        if created:
            self.stats['added'] += 1
        else:
            self.stats['updated'] += 1

    def _find_cross_format_duplicate(self, data, asset_obj):
        """XTB CSV/HTML order IDs often differ from the Excel ones by exactly 1, so a row can
        already be in the database under a neighbouring ID. Match only on identical content
        within 2 seconds, and never against a transaction already matched in this import:
        XTB splits one order into identical parts with consecutive IDs (e.g. two times
        "OPEN BUY PKN.PL 1/2.2644 @ 126.06"), and each part is a separate transaction."""
        window = timedelta(seconds=2)
        candidates = Transaction.objects.filter(
            portfolio=self.portfolio,
            type=data['type'],
            amount=data['amount'],
            quantity=data['quantity'],
            asset=asset_obj,
            date__range=(data['date'] - window, data['date'] + window),
        ).exclude(pk__in=self.matched_pks)

        best, best_diff = None, None
        for tx in candidates:
            try:
                diff = abs(int(tx.xtb_id) - int(data['xtb_id']))
            except (TypeError, ValueError):  # manual entries have no numeric ID
                continue
            if diff <= 1 and (best is None or diff < best_diff):
                best, best_diff = tx, diff
        return best

    def _resolve_asset(self, sym, name_hint=None, category_hint=None):
        if not sym or sym.lower() == 'nan': return None

        if sym in self.asset_cache:
            return self.asset_cache[sym]

        asset_obj, created = self._get_or_create_asset_smart(sym, name_hint=name_hint, category_hint=category_hint)
        self.asset_cache[sym] = asset_obj
        if created:
            self.stats['new_assets'] += 1
        return asset_obj

    def _get_or_create_asset_smart(self, xtb_symbol, name_hint=None, category_hint=None):
        # 1. Search by exact symbol
        existing = Asset.objects.filter(symbol=xtb_symbol).first()
        if existing: return existing, False

        # 2. Search by exact name
        existing_by_name = Asset.objects.filter(name__iexact=xtb_symbol).first()
        if existing_by_name: return existing_by_name, False

        # 3. Create new
        yahoo_ticker = xtb_symbol
        currency = 'PLN'
        name = name_hint if name_hint else xtb_symbol
        asset_type = 'STOCK'
        if category_hint in ['STOCK', 'ETF']:
            asset_type = category_hint
        sector = 'OTHER'

        # Guess suffix
        for suffix, rule in SUFFIX_MAP.items():
            if xtb_symbol.endswith(suffix):
                base = xtb_symbol.replace(suffix, '')
                yahoo_suf = rule['yahoo_suffix'] if rule['yahoo_suffix'] is not None else ''
                yahoo_ticker = f"{base}{yahoo_suf}"
                currency = rule['default_currency']
                break
        
        # Fetch metadata
        try:
            meta = fetch_asset_metadata(yahoo_ticker)
            if meta['success']:
                name = meta.get('name') or name
                asset_type = meta.get('asset_type') or asset_type
                sector = meta.get('sector') or sector
                currency = meta.get('currency') or currency
        except:
            pass

        return Asset.objects.create(
            symbol=xtb_symbol,
            yahoo_ticker=yahoo_ticker,
            currency=currency,
            name=name,
            asset_type=asset_type,
            sector=sector
        ), True