from django.db import models
from django.utils import timezone
from django.conf import settings
from cryptography.fernet import Fernet
import base64
import hashlib


class FuturesStatement(models.Model):
    """Model for Charles Schwab futures account statements"""
    statement_date = models.DateField()
    account_number = models.CharField(max_length=50)
    beginning_balance = models.DecimalField(max_digits=12, decimal_places=2)
    ending_balance = models.DecimalField(max_digits=12, decimal_places=2)
    net_liquidating_value = models.DecimalField(max_digits=12, decimal_places=2)
    cash_balance = models.DecimalField(max_digits=12, decimal_places=2)
    open_trade_equity = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_profit_loss = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-statement_date']
        unique_together = ['statement_date', 'account_number']
    
    def __str__(self):
        return f"Statement {self.account_number} - {self.statement_date}"


class Trade(models.Model):
    """Model for individual trades"""
    TRADE_TYPES = [
        ('BUY', 'Buy'),
        ('SELL', 'Sell'),
    ]
    
    POSITION_TYPES = [
        ('LONG', 'Long'),
        ('SHORT', 'Short'),
    ]
    
    trade_date = models.DateTimeField()
    account_number = models.CharField(max_length=50)
    symbol = models.CharField(max_length=20)
    description = models.CharField(max_length=200)
    trade_type = models.CharField(max_length=4, choices=TRADE_TYPES)
    position_type = models.CharField(max_length=5, choices=POSITION_TYPES)
    quantity = models.IntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    commission = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    fees = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    net_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-trade_date']
    
    def __str__(self):
        return f"{self.trade_type} {self.quantity} {self.symbol} @ {self.price}"


class Position(models.Model):
    """Model for current open positions"""
    account_number = models.CharField(max_length=50)
    symbol = models.CharField(max_length=20)
    description = models.CharField(max_length=200)
    quantity = models.IntegerField()
    average_price = models.DecimalField(max_digits=10, decimal_places=2)
    current_price = models.DecimalField(max_digits=10, decimal_places=2)
    market_value = models.DecimalField(max_digits=12, decimal_places=2)
    unrealized_pl = models.DecimalField(max_digits=12, decimal_places=2)
    unrealized_pl_percent = models.DecimalField(max_digits=6, decimal_places=2)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['symbol']
        unique_together = ['account_number', 'symbol']
    
    def __str__(self):
        return f"{self.symbol} - {self.quantity} contracts"


class PerformanceMetric(models.Model):
    """Model for tracking performance metrics over time"""
    date = models.DateField()
    account_number = models.CharField(max_length=50)
    total_trades = models.IntegerField(default=0)
    winning_trades = models.IntegerField(default=0)
    losing_trades = models.IntegerField(default=0)
    win_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    total_profit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_loss = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_profit_loss = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    average_win = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    average_loss = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    profit_factor = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    largest_win = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    largest_loss = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-date']
        unique_together = ['date', 'account_number']
    
    def __str__(self):
        return f"Performance {self.account_number} - {self.date}"


class SchwabCredentials(models.Model):
    """Model for storing encrypted Schwab API credentials"""
    account_number = models.CharField(max_length=50, unique=True)
    app_key_encrypted = models.BinaryField()  # Encrypted App Key (Client ID)
    app_secret_encrypted = models.BinaryField()  # Encrypted App Secret
    access_token_encrypted = models.BinaryField(null=True, blank=True)  # OAuth access token
    refresh_token_encrypted = models.BinaryField(null=True, blank=True)  # OAuth refresh token
    token_expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_sync_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = "Schwab Credentials"

    def __str__(self):
        return f"Schwab Credentials - {self.account_number}"

    @staticmethod
    def _get_cipher():
        """Get or create encryption cipher using Django SECRET_KEY"""
        # Derive a 32-byte key from Django's SECRET_KEY
        key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        return Fernet(base64.urlsafe_b64encode(key))

    def set_app_key(self, app_key: str):
        """Encrypt and store app key"""
        cipher = self._get_cipher()
        self.app_key_encrypted = cipher.encrypt(app_key.encode())

    def get_app_key(self) -> str:
        """Decrypt and return app key"""
        cipher = self._get_cipher()
        return cipher.decrypt(self.app_key_encrypted).decode()

    def set_app_secret(self, app_secret: str):
        """Encrypt and store app secret"""
        cipher = self._get_cipher()
        self.app_secret_encrypted = cipher.encrypt(app_secret.encode())

    def get_app_secret(self) -> str:
        """Decrypt and return app secret"""
        cipher = self._get_cipher()
        return cipher.decrypt(self.app_secret_encrypted).decode()

    def set_access_token(self, access_token: str):
        """Encrypt and store access token"""
        cipher = self._get_cipher()
        self.access_token_encrypted = cipher.encrypt(access_token.encode())

    def get_access_token(self) -> str:
        """Decrypt and return access token"""
        if not self.access_token_encrypted:
            return None
        cipher = self._get_cipher()
        return cipher.decrypt(self.access_token_encrypted).decode()

    def set_refresh_token(self, refresh_token: str):
        """Encrypt and store refresh token"""
        cipher = self._get_cipher()
        self.refresh_token_encrypted = cipher.encrypt(refresh_token.encode())

    def get_refresh_token(self) -> str:
        """Decrypt and return refresh token"""
        if not self.refresh_token_encrypted:
            return None
        cipher = self._get_cipher()
        return cipher.decrypt(self.refresh_token_encrypted).decode()

    def is_token_valid(self) -> bool:
        """Check if the current access token is still valid"""
        if not self.token_expires_at:
            return False
        return timezone.now() < self.token_expires_at
