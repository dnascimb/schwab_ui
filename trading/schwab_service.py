"""
Schwab API Integration Service

This module handles all interactions with the Schwab API including:
- OAuth authentication
- Account data fetching
- Trade history retrieval
- Position updates
- Data synchronization with local models
"""

import schwab
from schwab import auth, client
from decimal import Decimal
from datetime import datetime, timedelta
from django.utils import timezone
from django.db.models import Sum, Count, Avg, Max, Min, Q
import logging
import json

from .models import (
    SchwabCredentials,
    FuturesStatement,
    Trade,
    Position,
    PerformanceMetric
)


logger = logging.getLogger(__name__)


class SchwabAPIService:
    """Service for interacting with Schwab API"""

    def __init__(self, credentials: SchwabCredentials):
        """
        Initialize the service with encrypted credentials

        Args:
            credentials: SchwabCredentials model instance
        """
        self.credentials = credentials
        self.client = None

    def authenticate(self, callback_url='https://127.0.0.1:8000/schwab/callback/'):
        """
        Authenticate with Schwab API using OAuth

        Args:
            callback_url: OAuth callback URL (must match app registration)

        Returns:
            bool: True if authentication successful
        """
        try:
            app_key = self.credentials.get_app_key()
            app_secret = self.credentials.get_app_secret()

            # Check if we have valid tokens
            if self.credentials.is_token_valid():
                # Use existing tokens
                token_dict = {
                    'access_token': self.credentials.get_access_token(),
                    'refresh_token': self.credentials.get_refresh_token(),
                    'expires_at': self.credentials.token_expires_at.timestamp()
                }

                # Create client with existing tokens
                self.client = auth.client_from_token_file(
                    token_path=None,  # We manage tokens ourselves
                    api_key=app_key,
                    app_secret=app_secret,
                    callback_url=callback_url
                )

                logger.info(f"Authenticated with existing tokens for account {self.credentials.account_number}")
                return True
            else:
                # Need to get new tokens via OAuth flow
                logger.warning("Tokens expired or missing - OAuth flow required")
                return False

        except Exception as e:
            logger.error(f"Authentication failed: {str(e)}")
            return False

    def initiate_oauth_flow(self, callback_url='https://127.0.0.1:8000/schwab/callback/'):
        """
        Initiate OAuth authentication flow

        Returns:
            str: Authorization URL for user to visit
        """
        try:
            app_key = self.credentials.get_app_key()
            app_secret = self.credentials.get_app_secret()

            # This would typically be handled by the schwab-py library
            # The user needs to visit the authorization URL and get a code
            auth_url = f"https://api.schwabapi.com/v1/oauth/authorize?client_id={app_key}&redirect_uri={callback_url}"

            return auth_url

        except Exception as e:
            logger.error(f"Failed to initiate OAuth flow: {str(e)}")
            raise

    def save_tokens(self, access_token: str, refresh_token: str, expires_in: int):
        """
        Save OAuth tokens to encrypted storage

        Args:
            access_token: OAuth access token
            refresh_token: OAuth refresh token
            expires_in: Token expiration time in seconds
        """
        try:
            self.credentials.set_access_token(access_token)
            self.credentials.set_refresh_token(refresh_token)
            self.credentials.token_expires_at = timezone.now() + timedelta(seconds=expires_in)
            self.credentials.save()

            logger.info(f"Tokens saved for account {self.credentials.account_number}")

        except Exception as e:
            logger.error(f"Failed to save tokens: {str(e)}")
            raise

    def get_account_info(self):
        """
        Fetch account information from Schwab

        Returns:
            dict: Account information
        """
        if not self.client:
            if not self.authenticate():
                raise Exception("Authentication required")

        try:
            # Get account numbers
            accounts_response = self.client.get_account_numbers()

            if accounts_response.status_code != 200:
                raise Exception(f"Failed to get accounts: {accounts_response.status_code}")

            accounts_data = accounts_response.json()

            # Get detailed account info for the first futures account found
            for account in accounts_data:
                account_hash = account.get('hashValue')
                if account_hash:
                    account_details = self.client.get_account(
                        account_hash,
                        fields=client.Client.Account.Fields.POSITIONS
                    )

                    if account_details.status_code == 200:
                        return account_details.json()

            return None

        except Exception as e:
            logger.error(f"Failed to get account info: {str(e)}")
            raise

    def sync_account_balance(self):
        """
        Sync account balance and create FuturesStatement record

        Returns:
            FuturesStatement: Created statement object
        """
        try:
            account_data = self.get_account_info()

            if not account_data:
                raise Exception("No account data available")

            # Extract balance information
            securities_account = account_data.get('securitiesAccount', {})
            initial_balances = securities_account.get('initialBalances', {})
            current_balances = securities_account.get('currentBalances', {})

            # Create or update statement for today
            statement, created = FuturesStatement.objects.update_or_create(
                statement_date=timezone.now().date(),
                account_number=self.credentials.account_number,
                defaults={
                    'beginning_balance': Decimal(str(initial_balances.get('accountValue', 0))),
                    'ending_balance': Decimal(str(current_balances.get('liquidationValue', 0))),
                    'net_liquidating_value': Decimal(str(current_balances.get('liquidationValue', 0))),
                    'cash_balance': Decimal(str(current_balances.get('cashBalance', 0))),
                    'open_trade_equity': Decimal(str(current_balances.get('equity', 0))),
                    'total_profit_loss': Decimal(str(current_balances.get('equity', 0))) - Decimal(str(initial_balances.get('accountValue', 0)))
                }
            )

            logger.info(f"{'Created' if created else 'Updated'} statement for {self.credentials.account_number}")
            return statement

        except Exception as e:
            logger.error(f"Failed to sync account balance: {str(e)}")
            raise

    def sync_positions(self):
        """
        Sync current positions from Schwab

        Returns:
            int: Number of positions synced
        """
        try:
            account_data = self.get_account_info()

            if not account_data:
                raise Exception("No account data available")

            securities_account = account_data.get('securitiesAccount', {})
            positions_data = securities_account.get('positions', [])

            synced_count = 0
            synced_symbols = []

            for pos_data in positions_data:
                instrument = pos_data.get('instrument', {})
                symbol = instrument.get('symbol', '')

                # Only process futures positions
                if instrument.get('assetType') != 'FUTURE':
                    continue

                quantity = pos_data.get('longQuantity', 0) - pos_data.get('shortQuantity', 0)
                average_price = Decimal(str(pos_data.get('averagePrice', 0)))
                current_price = Decimal(str(pos_data.get('marketValue', 0))) / Decimal(str(abs(quantity))) if quantity != 0 else Decimal('0')
                market_value = Decimal(str(pos_data.get('marketValue', 0)))

                # Calculate unrealized P&L
                cost_basis = average_price * Decimal(str(abs(quantity)))
                unrealized_pl = market_value - cost_basis
                unrealized_pl_percent = (unrealized_pl / cost_basis * 100) if cost_basis != 0 else Decimal('0')

                position, created = Position.objects.update_or_create(
                    account_number=self.credentials.account_number,
                    symbol=symbol,
                    defaults={
                        'description': instrument.get('description', ''),
                        'quantity': quantity,
                        'average_price': average_price,
                        'current_price': current_price,
                        'market_value': market_value,
                        'unrealized_pl': unrealized_pl,
                        'unrealized_pl_percent': unrealized_pl_percent
                    }
                )

                synced_symbols.append(symbol)
                synced_count += 1
                logger.info(f"{'Created' if created else 'Updated'} position: {symbol}")

            # Remove positions that are no longer in the account
            Position.objects.filter(
                account_number=self.credentials.account_number
            ).exclude(
                symbol__in=synced_symbols
            ).delete()

            logger.info(f"Synced {synced_count} positions for {self.credentials.account_number}")
            return synced_count

        except Exception as e:
            logger.error(f"Failed to sync positions: {str(e)}")
            raise

    def sync_transactions(self, days_back=30):
        """
        Sync transaction history (trades) from Schwab

        Args:
            days_back: Number of days of history to fetch

        Returns:
            int: Number of transactions synced
        """
        try:
            if not self.client:
                if not self.authenticate():
                    raise Exception("Authentication required")

            # Get account hash
            accounts_response = self.client.get_account_numbers()
            accounts_data = accounts_response.json()

            if not accounts_data:
                raise Exception("No accounts found")

            account_hash = accounts_data[0].get('hashValue')

            # Calculate date range
            end_date = timezone.now()
            start_date = end_date - timedelta(days=days_back)

            # Fetch transactions
            transactions_response = self.client.get_transactions(
                account_hash,
                start_date=start_date,
                end_date=end_date
            )

            if transactions_response.status_code != 200:
                raise Exception(f"Failed to get transactions: {transactions_response.status_code}")

            transactions_data = transactions_response.json()
            synced_count = 0

            for trans in transactions_data:
                trans_type = trans.get('type', '')

                # Only process trade transactions
                if trans_type not in ['TRADE', 'RECEIVE_AND_DELIVER']:
                    continue

                trans_item = trans.get('transactionItem', {})
                instrument = trans_item.get('instrument', {})

                # Only process futures
                if instrument.get('assetType') != 'FUTURE':
                    continue

                symbol = instrument.get('symbol', '')
                amount = Decimal(str(trans.get('netAmount', 0)))
                quantity = int(trans_item.get('amount', 0))
                price = Decimal(str(trans_item.get('price', 0)))

                # Determine trade type
                trade_type = 'BUY' if amount < 0 else 'SELL'
                position_type = 'LONG' if quantity > 0 else 'SHORT'

                # Parse trade date
                trade_date_str = trans.get('transactionDate', '')
                trade_date = datetime.fromisoformat(trade_date_str.replace('Z', '+00:00'))

                # Extract fees
                fees_data = trans.get('fees', {})
                commission = Decimal(str(fees_data.get('commission', 0)))
                total_fees = Decimal(str(sum(fees_data.values())))

                # Create trade record (avoid duplicates)
                trade, created = Trade.objects.get_or_create(
                    trade_date=trade_date,
                    account_number=self.credentials.account_number,
                    symbol=symbol,
                    quantity=abs(quantity),
                    price=price,
                    defaults={
                        'description': instrument.get('description', ''),
                        'trade_type': trade_type,
                        'position_type': position_type,
                        'commission': commission,
                        'fees': total_fees - commission,
                        'net_amount': amount
                    }
                )

                if created:
                    synced_count += 1
                    logger.info(f"Created trade: {trade_type} {quantity} {symbol} @ {price}")

            logger.info(f"Synced {synced_count} new trades for {self.credentials.account_number}")
            return synced_count

        except Exception as e:
            logger.error(f"Failed to sync transactions: {str(e)}")
            raise

    def calculate_performance_metrics(self, date=None):
        """
        Calculate performance metrics for a given date

        Args:
            date: Date to calculate metrics for (defaults to today)

        Returns:
            PerformanceMetric: Created performance metric object
        """
        try:
            if date is None:
                date = timezone.now().date()

            # Get all trades up to this date
            trades = Trade.objects.filter(
                account_number=self.credentials.account_number,
                trade_date__date__lte=date
            ).order_by('trade_date')

            # Calculate metrics
            total_trades = trades.count()

            if total_trades == 0:
                # Create empty metrics
                metric, created = PerformanceMetric.objects.update_or_create(
                    date=date,
                    account_number=self.credentials.account_number,
                    defaults={
                        'total_trades': 0,
                        'winning_trades': 0,
                        'losing_trades': 0,
                        'win_rate': Decimal('0'),
                        'total_profit': Decimal('0'),
                        'total_loss': Decimal('0'),
                        'net_profit_loss': Decimal('0'),
                        'average_win': Decimal('0'),
                        'average_loss': Decimal('0'),
                        'profit_factor': Decimal('0'),
                        'largest_win': Decimal('0'),
                        'largest_loss': Decimal('0')
                    }
                )
                return metric

            # Calculate P&L per trade (simplified - groups by symbol and calculates realized P&L)
            winning_trades = 0
            losing_trades = 0
            total_profit = Decimal('0')
            total_loss = Decimal('0')
            largest_win = Decimal('0')
            largest_loss = Decimal('0')

            # Group trades by symbol to calculate P&L
            symbols = trades.values_list('symbol', flat=True).distinct()

            for symbol in symbols:
                symbol_trades = trades.filter(symbol=symbol).order_by('trade_date')
                position = 0
                avg_price = Decimal('0')

                for trade in symbol_trades:
                    if trade.trade_type == 'BUY':
                        # Opening or adding to long position
                        if position >= 0:
                            avg_price = ((avg_price * position) + (trade.price * trade.quantity)) / (position + trade.quantity)
                            position += trade.quantity
                        else:
                            # Closing short position
                            closed_qty = min(trade.quantity, abs(position))
                            pnl = (avg_price - trade.price) * closed_qty

                            if pnl > 0:
                                winning_trades += 1
                                total_profit += pnl
                                largest_win = max(largest_win, pnl)
                            else:
                                losing_trades += 1
                                total_loss += abs(pnl)
                                largest_loss = max(largest_loss, abs(pnl))

                            position += trade.quantity
                            if position > 0:
                                avg_price = trade.price

                    else:  # SELL
                        # Closing long or opening short
                        if position > 0:
                            # Closing long position
                            closed_qty = min(trade.quantity, position)
                            pnl = (trade.price - avg_price) * closed_qty

                            if pnl > 0:
                                winning_trades += 1
                                total_profit += pnl
                                largest_win = max(largest_win, pnl)
                            else:
                                losing_trades += 1
                                total_loss += abs(pnl)
                                largest_loss = max(largest_loss, abs(pnl))

                            position -= trade.quantity
                            if position < 0:
                                avg_price = trade.price
                        else:
                            # Opening short position
                            avg_price = ((avg_price * abs(position)) + (trade.price * trade.quantity)) / (abs(position) + trade.quantity)
                            position -= trade.quantity

            # Calculate derived metrics
            completed_trades = winning_trades + losing_trades
            win_rate = (Decimal(winning_trades) / Decimal(completed_trades) * 100) if completed_trades > 0 else Decimal('0')
            average_win = (total_profit / Decimal(winning_trades)) if winning_trades > 0 else Decimal('0')
            average_loss = (total_loss / Decimal(losing_trades)) if losing_trades > 0 else Decimal('0')
            profit_factor = (total_profit / total_loss) if total_loss > 0 else Decimal('0')
            net_profit_loss = total_profit - total_loss

            # Create or update performance metric
            metric, created = PerformanceMetric.objects.update_or_create(
                date=date,
                account_number=self.credentials.account_number,
                defaults={
                    'total_trades': total_trades,
                    'winning_trades': winning_trades,
                    'losing_trades': losing_trades,
                    'win_rate': win_rate,
                    'total_profit': total_profit,
                    'total_loss': total_loss,
                    'net_profit_loss': net_profit_loss,
                    'average_win': average_win,
                    'average_loss': average_loss,
                    'profit_factor': profit_factor,
                    'largest_win': largest_win,
                    'largest_loss': largest_loss
                }
            )

            logger.info(f"{'Created' if created else 'Updated'} performance metrics for {date}")
            return metric

        except Exception as e:
            logger.error(f"Failed to calculate performance metrics: {str(e)}")
            raise

    def sync_all_data(self, days_back=30):
        """
        Sync all data from Schwab: balances, positions, transactions, and performance

        Args:
            days_back: Number of days of transaction history to fetch

        Returns:
            dict: Summary of sync results
        """
        results = {
            'success': False,
            'statement': None,
            'positions': 0,
            'trades': 0,
            'performance': None,
            'errors': []
        }

        try:
            # Sync account balance
            try:
                statement = self.sync_account_balance()
                results['statement'] = statement
            except Exception as e:
                results['errors'].append(f"Balance sync failed: {str(e)}")

            # Sync positions
            try:
                positions_count = self.sync_positions()
                results['positions'] = positions_count
            except Exception as e:
                results['errors'].append(f"Positions sync failed: {str(e)}")

            # Sync transactions
            try:
                trades_count = self.sync_transactions(days_back=days_back)
                results['trades'] = trades_count
            except Exception as e:
                results['errors'].append(f"Transactions sync failed: {str(e)}")

            # Calculate performance metrics
            try:
                performance = self.calculate_performance_metrics()
                results['performance'] = performance
            except Exception as e:
                results['errors'].append(f"Performance calculation failed: {str(e)}")

            # Update last sync time
            self.credentials.last_sync_at = timezone.now()
            self.credentials.save()

            results['success'] = len(results['errors']) == 0
            logger.info(f"Sync completed for {self.credentials.account_number}. Success: {results['success']}")

        except Exception as e:
            results['errors'].append(f"Sync failed: {str(e)}")
            logger.error(f"Sync failed for {self.credentials.account_number}: {str(e)}")

        return results
