"""Local spot-only paper trading ledger. This module never connects to an exchange."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from uuid import uuid4

try:
    from app.database import get_connection, record_audit_event
except ModuleNotFoundError:
    from apps.backend.app.database import get_connection, record_audit_event


_SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9._-]{0,31}$")
_CURRENCY = re.compile(r"^[A-Z]{3}$")
_ZERO = Decimal("0")


def _decimal(value, label: str, *, allow_zero: bool = False) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a valid decimal number.") from exc
    if not result.is_finite() or result < 0 or (not allow_zero and result == 0):
        raise ValueError(f"{label} must be {'zero or positive' if allow_zero else 'positive'}.")
    if len(result.as_tuple().digits) > 24 or abs(result.adjusted()) > 18:
        raise ValueError(f"{label} exceeds the supported precision.")
    return result


def _money(value: Decimal) -> str:
    return format(value, "f")


class PaperTradingStore:
    def create_portfolio(self, *, name: str, base_currency: str, initial_cash) -> dict:
        clean_name = name.strip()
        currency = base_currency.strip().upper()
        cash = _decimal(initial_cash, "Initial cash")
        if not clean_name or len(clean_name) > 120:
            raise ValueError("Portfolio name must contain 1-120 characters.")
        if not _CURRENCY.fullmatch(currency):
            raise ValueError("Base currency must be a three-letter ISO-style code.")
        portfolio_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with get_connection() as connection:
            connection.execute(
                """INSERT INTO paper_portfolios
                   (id,name,base_currency,initial_cash,cash_balance,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (portfolio_id, clean_name, currency, _money(cash), _money(cash), now, now),
            )
        record_audit_event("paper_portfolio_created", actor="local_user", target=portfolio_id,
                           outcome="success", metadata={"currency": currency})
        return self.get_portfolio(portfolio_id)

    def list_portfolios(self) -> list[dict]:
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM paper_portfolios ORDER BY created_at DESC"
            ).fetchall()
        return [{**dict(row), "simulation_only": True} for row in rows]

    def get_portfolio(self, portfolio_id: str) -> dict:
        with get_connection() as connection:
            row = connection.execute("SELECT * FROM paper_portfolios WHERE id=?", (portfolio_id,)).fetchone()
        if row is None:
            raise KeyError("Paper portfolio not found.")
        return {**dict(row), "simulation_only": True}

    def record_trade(self, *, portfolio_id: str, symbol: str, side: str,
                     quantity, price, fee=0, trade_currency: str = "", notes: str = "") -> dict:
        clean_symbol = symbol.strip().upper()
        clean_side = side.strip().lower()
        currency = trade_currency.strip().upper()
        qty = _decimal(quantity, "Quantity")
        unit_price = _decimal(price, "Price")
        commission = _decimal(fee, "Fee", allow_zero=True)
        clean_notes = notes.strip()
        if not _SYMBOL.fullmatch(clean_symbol):
            raise ValueError("Symbol contains unsupported characters.")
        if clean_side not in {"buy", "sell"}:
            raise ValueError("Paper trades support buy or sell only.")
        if len(clean_notes) > 1000:
            raise ValueError("Trade notes are limited to 1000 characters.")
        lowered_notes = clean_notes.casefold()
        if any(marker in lowered_notes for marker in ("api_key", "password:", "password=", "secret:", "token:", "otp:")):
            raise ValueError("Do not store credentials or one-time codes in paper trade notes.")
        trade_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with get_connection() as connection:
            portfolio = connection.execute(
                "SELECT * FROM paper_portfolios WHERE id=?", (portfolio_id,)
            ).fetchone()
            if portfolio is None:
                raise KeyError("Paper portfolio not found.")
            if currency != portfolio["base_currency"]:
                raise ValueError("Trade currency must match the portfolio base currency; FX conversion is not simulated.")
            cash = Decimal(portfolio["cash_balance"])
            trades = connection.execute(
                """SELECT symbol,side,quantity,price,fee FROM paper_trades
                   WHERE portfolio_id=? AND symbol=? ORDER BY created_at,id""",
                (portfolio_id, clean_symbol),
            ).fetchall()
            held_qty = _ZERO
            cost_basis = _ZERO
            for item in trades:
                item_qty, item_price, item_fee = (
                    Decimal(item["quantity"]), Decimal(item["price"]), Decimal(item["fee"])
                )
                if item["side"] == "buy":
                    held_qty += item_qty
                    cost_basis += item_qty * item_price + item_fee
                else:
                    if held_qty <= 0 or item_qty > held_qty:
                        raise RuntimeError("Saved paper ledger contains an invalid sell quantity.")
                    average_cost = cost_basis / held_qty
                    cost_basis -= average_cost * item_qty
                    held_qty -= item_qty
                    if held_qty == 0:
                        cost_basis = _ZERO
            gross = qty * unit_price
            if clean_side == "buy":
                total = gross + commission
                if total > cash:
                    raise ValueError("Insufficient paper cash for this simulated buy.")
                cash -= total
            else:
                if qty > held_qty:
                    raise ValueError("Paper sell quantity exceeds the available long position; shorting is disabled.")
                net_proceeds = gross - commission
                if cash + net_proceeds < 0:
                    raise ValueError("This simulated sale would make paper cash negative.")
                cash += net_proceeds
                if qty == held_qty:
                    cost_basis = _ZERO
            connection.execute(
                """INSERT INTO paper_trades
                   (id,portfolio_id,symbol,side,quantity,price,fee,trade_currency,notes,created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (trade_id, portfolio_id, clean_symbol, clean_side, _money(qty), _money(unit_price),
                 _money(commission), currency, clean_notes, now),
            )
            connection.execute(
                "UPDATE paper_portfolios SET cash_balance=?,updated_at=? WHERE id=?",
                (_money(cash), now, portfolio_id),
            )
        record_audit_event("paper_trade_recorded", actor="local_user", target=trade_id,
                           outcome="success", metadata={"portfolio_id": portfolio_id,
                           "symbol": clean_symbol, "side": clean_side, "currency": currency})
        return self.get_trade(trade_id)

    def get_trade(self, trade_id: str) -> dict:
        with get_connection() as connection:
            row = connection.execute("SELECT * FROM paper_trades WHERE id=?", (trade_id,)).fetchone()
        if row is None:
            raise KeyError("Paper trade not found.")
        return {**dict(row), "simulation_only": True}

    def list_trades(self, portfolio_id: str, *, limit: int = 100) -> list[dict]:
        if not 1 <= limit <= 500:
            raise ValueError("Paper trade limit must be between 1 and 500.")
        self.get_portfolio(portfolio_id)
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM paper_trades WHERE portfolio_id=? ORDER BY created_at DESC LIMIT ?",
                (portfolio_id, limit),
            ).fetchall()
        return [{**dict(row), "simulation_only": True} for row in rows]

    def set_mark_price(self, *, portfolio_id: str, symbol: str, mark_price,
                       trade_currency: str) -> dict:
        clean_symbol = symbol.strip().upper()
        currency = trade_currency.strip().upper()
        mark = _decimal(mark_price, "Mark price")
        portfolio = self.get_portfolio(portfolio_id)
        if not _SYMBOL.fullmatch(clean_symbol):
            raise ValueError("Symbol contains unsupported characters.")
        if currency != portfolio["base_currency"]:
            raise ValueError("Mark currency must match the portfolio base currency.")
        with get_connection() as connection:
            trades = connection.execute(
                """SELECT side,quantity FROM paper_trades
                   WHERE portfolio_id=? AND symbol=? ORDER BY created_at,id""",
                (portfolio_id, clean_symbol),
            ).fetchall()
        held = _ZERO
        for item in trades:
            held += Decimal(item["quantity"]) if item["side"] == "buy" else -Decimal(item["quantity"])
        if held <= 0:
            raise ValueError("A mark price can only be set for an open long position.")
        now = datetime.now(timezone.utc).isoformat()
        with get_connection() as connection:
            connection.execute(
                """INSERT INTO paper_marks(portfolio_id,symbol,mark_price,trade_currency,updated_at)
                   VALUES(?,?,?,?,?) ON CONFLICT(portfolio_id,symbol) DO UPDATE SET
                   mark_price=excluded.mark_price,trade_currency=excluded.trade_currency,
                   updated_at=excluded.updated_at""",
                (portfolio_id, clean_symbol, _money(mark), currency, now),
            )
        record_audit_event("paper_mark_price_updated", actor="local_user", target=portfolio_id,
                           outcome="success", metadata={"symbol": clean_symbol, "currency": currency})
        return {"portfolio_id": portfolio_id, "symbol": clean_symbol, "mark_price": _money(mark),
                "currency": currency, "updated_at": now, "simulation_only": True,
                "price_source": "manual_user_entry"}

    def summary(self, portfolio_id: str) -> dict:
        portfolio = self.get_portfolio(portfolio_id)
        positions = self.positions(portfolio_id)
        open_positions = [item for item in positions if Decimal(item["quantity"]) > 0]
        all_marked = all(item["mark_price"] is not None for item in open_positions)
        realized = sum((Decimal(item["realized_pnl"]) for item in positions), _ZERO)
        market_value = sum(
            (Decimal(item["market_value"]) for item in open_positions if item["market_value"] is not None), _ZERO
        )
        unrealized = sum(
            (Decimal(item["unrealized_pnl"]) for item in open_positions if item["unrealized_pnl"] is not None), _ZERO
        )
        cash = Decimal(portfolio["cash_balance"])
        return {
            "portfolio_id": portfolio_id,
            "currency": portfolio["base_currency"],
            "cash_balance": _money(cash),
            "total_market_value": _money(market_value) if all_marked else None,
            "realized_pnl": _money(realized),
            "unrealized_pnl": _money(unrealized) if all_marked else None,
            "equity": _money(cash + market_value) if all_marked else None,
            "all_open_positions_marked": all_marked,
            "simulation_only": True,
            "price_source": "manual_user_entry_only",
        }

    def positions(self, portfolio_id: str) -> list[dict]:
        portfolio = self.get_portfolio(portfolio_id)
        with get_connection() as connection:
            rows = connection.execute(
                """SELECT symbol,side,quantity,price,fee,trade_currency,created_at
                   FROM paper_trades WHERE portfolio_id=? ORDER BY created_at,id""",
                (portfolio_id,),
            ).fetchall()
        with get_connection() as connection:
            mark_rows = connection.execute(
                "SELECT symbol,mark_price FROM paper_marks WHERE portfolio_id=?", (portfolio_id,)
            ).fetchall()
        marks = {row["symbol"]: Decimal(row["mark_price"]) for row in mark_rows}
        ledger: dict[str, dict[str, Decimal]] = {}
        for row in rows:
            item = ledger.setdefault(row["symbol"], {"quantity": _ZERO, "cost_basis": _ZERO, "realized_pnl": _ZERO})
            qty, price, fee = Decimal(row["quantity"]), Decimal(row["price"]), Decimal(row["fee"])
            if row["side"] == "buy":
                item["quantity"] += qty
                item["cost_basis"] += qty * price + fee
            else:
                if item["quantity"] <= 0 or qty > item["quantity"]:
                    raise RuntimeError("Paper ledger position integrity check failed.")
                average_cost = item["cost_basis"] / item["quantity"]
                item["realized_pnl"] += qty * (price - average_cost) - fee
                item["cost_basis"] -= average_cost * qty
                item["quantity"] -= qty
                if item["quantity"] == 0:
                    item["cost_basis"] = _ZERO
        results = []
        for symbol, item in sorted(ledger.items()):
            qty = item["quantity"]
            mark = marks.get(symbol)
            market_value = qty * mark if mark is not None else None
            unrealized = market_value - item["cost_basis"] if market_value is not None else None
            results.append({
                "symbol": symbol, "quantity": _money(qty),
                "average_cost": _money(item["cost_basis"] / qty if qty else _ZERO),
                "cost_basis": _money(item["cost_basis"]),
                "realized_pnl": _money(item["realized_pnl"]),
                "currency": portfolio["base_currency"],
                "mark_price": _money(mark) if mark is not None else None,
                "market_value": _money(market_value) if market_value is not None else None,
                "unrealized_pnl": _money(unrealized) if unrealized is not None else None,
                "simulation_only": True,
                "note": "Mark prices are manually entered by the owner; no live market data is connected.",
            })
        return results
