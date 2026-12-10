import re
from datetime import datetime

import pandas as pd
from django.utils import timezone

# Formats tried in order. ISO first: pandas/dateutil with dayfirst=True would read
# "2026-12-01" as 12 January. Day-first after that: XTB writes "01.12.2026", which
# pd.to_datetime() alone reads as 12 January (month first when the day is <= 12).
_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
    "%d.%m.%Y %H:%M:%S.%f", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y",
    "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
)
_YEAR_FIRST = re.compile(r"^\d{4}[-/.]")


def parse_xtb_datetime(value):
    """Turn an XTB "Time" cell (datetime from Excel or text from CSV) into an aware datetime, or None."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    if isinstance(value, pd.Timestamp):
        dt = value.to_pydatetime()
    elif isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            return None
        dt = None
        for fmt in _DATE_FORMATS:
            try:
                dt = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        if dt is None:
            ts = pd.to_datetime(text, dayfirst=not _YEAR_FIRST.match(text), errors="coerce")
            if pd.isna(ts):
                return None
            dt = ts.to_pydatetime()

    return timezone.make_aware(dt) if timezone.is_naive(dt) else dt


class BaseParser:
    """Base class for row parsers."""
    
    def is_match(self, columns):
        """Check if this parser can handle the dataframe based on columns."""
        return False

    def parse_row(self, row):
        """Parse a single row into a standardized dictionary."""
        raise NotImplementedError

    def _parse_amount(self, val):
        try:
            if isinstance(val, str):
                val = val.replace(',', '.').replace(' ', '').replace('\xa0', '')
            return float(val)
        except:
            return 0.0

    def _parse_date(self, val_time):
        try:
            return parse_xtb_datetime(val_time)
        except (TypeError, ValueError, OverflowError):
            return None

    def _parse_quantity(self, trans_type, comment):
        if trans_type in ['BUY', 'SELL']:
            # Supports both formats:
            # Old format: "OPEN BUY 0.5175 @ 306.40" or "OPEN BUY 1/1.6087 @ 193.80"
            # New format (XTB Oct 2026+): "OPEN BUY CBF.PL 1/1.3183 @ 194.00"
            match = re.search(r'(?:BUY|SELL)\s+(?:[A-Za-z0-9_.-]*[A-Za-z][A-Za-z0-9_.-]*\s+)?([0-9.,/]+)', comment, re.IGNORECASE)
            if match:
                try:
                    val = match.group(1).replace(',', '.')
                    if '/' in val: val = val.split('/')[0]
                    return float(val)
                except:
                    pass
        return 0.0

    def _parse_price(self, comment):
        if '@' in comment:
            match = re.search(r'@\s*([0-9.,]+)', comment)
            if match:
                try:
                    val = match.group(1).replace(',', '.')
                    return float(val)
                except:
                    pass
        return None


class XtbParser(BaseParser):
    """Unified Parser for XTB (Old & New formats)."""
    
    def is_match(self, columns):
        # Matches if either 'Symbol', 'Instrument', or 'Ticker' is present
        return ('Symbol' in columns or 'Instrument' in columns or 'Ticker' in columns) and 'Type' in columns

    def parse_row(self, row):
        raw_type = str(row.get('Type', '')).strip()
        comment = str(row.get('Comment', ''))
        amount = self._parse_amount(row.get('Amount'))
        
        trans_type = self._map_type(raw_type)
        if trans_type == 'OTHER' and 'transfer' in raw_type.lower():
            trans_type = 'DEPOSIT' if amount > 0 else 'WITHDRAWAL'

        # Extract XTB ID safely
        xtb_id = None
        if 'ID' in row and pd.notna(row['ID']):
            xtb_id = str(int(row['ID'])) if isinstance(row['ID'], (int, float)) else str(row['ID']).strip()

        # Extract Position ID
        position_id = None
        if 'Position ID' in row and pd.notna(row['Position ID']):
            position_id = str(int(row['Position ID'])) if isinstance(row['Position ID'], (int, float)) else str(row['Position ID']).strip()

        # Extract Category
        category = None
        if 'Category' in row and pd.notna(row['Category']):
            category = str(row['Category']).strip().upper()

        # Resolve symbol prioritizing Ticker -> Symbol -> Instrument -> Comment fallback
        symbol = None
        name_hint = None
        
        if 'Ticker' in row and pd.notna(row['Ticker']) and str(row['Ticker']).strip() != '':
            symbol = str(row['Ticker']).strip()
            if 'Instrument' in row and pd.notna(row['Instrument']) and str(row['Instrument']).strip() != '':
                name_hint = str(row['Instrument']).strip()
        elif 'Symbol' in row and pd.notna(row['Symbol']) and str(row['Symbol']).strip() != '':
            symbol = str(row['Symbol']).strip()
            if 'Instrument' in row and pd.notna(row['Instrument']) and str(row['Instrument']).strip() != '':
                name_hint = str(row['Instrument']).strip()
        elif 'Instrument' in row and pd.notna(row['Instrument']) and str(row['Instrument']).strip() != '':
            symbol = str(row['Instrument']).strip()

        if not symbol and trans_type in ['BUY', 'SELL']:
            sym_match = re.search(r'(?:BUY|SELL)\s+([A-Za-z0-9_.-]*[A-Za-z][A-Za-z0-9_.-]*)\s+[0-9.,/]+', comment, re.IGNORECASE)
            if sym_match:
                symbol = sym_match.group(1).strip()

        # "Ticker" of an option row is the underlying stock, which the user may not own.
        # The contract itself stays in the comment (core/services/options.py).
        if trans_type == 'OPTION':
            symbol = name_hint = None

        return {
            'xtb_id': xtb_id,
            'position_id': position_id,
            'category': category,
            'date': self._parse_date(row.get('Time')),
            'type': trans_type,
            'amount': amount,
            'quantity': self._parse_quantity(trans_type, comment),
            'price': self._parse_price(comment),
            'comment': comment,
            'symbol': symbol,
            'name_hint': name_hint
        }

    def _map_type(self, raw):
        raw = raw.lower()
        if raw.startswith('option'): return 'OPTION'
        if 'stock' in raw and 'purchase' in raw: return 'BUY'
        if 'stock' in raw and ('sale' in raw or 'sell' in raw): return 'SELL'
        if 'close' in raw or 'profit' in raw: return 'CLOSE'
        if 'tax' in raw: return 'TAX'
        if 'return' in raw or 'withdrawal' in raw: return 'WITHDRAWAL'
        if 'deposit' in raw: return 'DEPOSIT'
        if 'divident' in raw or 'dividend' in raw: return 'DIVIDEND'
        if 'fee' in raw: return 'FEE'
        if 'interest' in raw: return 'OTHER'
        return 'OTHER'


class OtherBrokerParser(BaseParser):
    """Placeholder for other brokers."""
    
    def is_match(self, columns):
        return False 

    def parse_row(self, row):
        return {}