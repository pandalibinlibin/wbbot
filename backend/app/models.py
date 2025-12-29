import uuid
from datetime import datetime

from pydantic import EmailStr
from sqlmodel import Field, Relationship, SQLModel, Column, JSON


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on update, all are optional
class UserUpdate(UserBase):
    email: EmailStr | None = Field(default=None, max_length=255)  # type: ignore
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# Database model, database table inferred from class name
class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    items: list["Item"] = Relationship(back_populates="owner", cascade_delete=True)


# Properties to return via API, id is always required
class UserPublic(UserBase):
    id: uuid.UUID


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


# Shared properties
class ItemBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Properties to receive on item creation
class ItemCreate(ItemBase):
    pass


# Properties to receive on item update
class ItemUpdate(ItemBase):
    title: str | None = Field(default=None, min_length=1, max_length=255)  # type: ignore


# Database model, database table inferred from class name
class Item(ItemBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    owner: User | None = Relationship(back_populates="items")


# Properties to return via API, id is always required
class ItemPublic(ItemBase):
    id: uuid.UUID
    owner_id: uuid.UUID


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int


# Generic message
class Message(SQLModel):
    message: str


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


# Wildberries Token models
class WBTokenBase(SQLModel):
    """Base model for Wildberries API tokens"""

    name: str = Field(
        max_length=100, description="Token name, e.g., Production Main Token"
    )
    environment: str = Field(
        default="production", description="Environment: production or sandbox"
    )
    is_active: bool = Field(default=True, description="Whether this token is active")


class WBTokenCreate(WBTokenBase):
    """Model for creating a new WB token"""

    token: str = Field(description="Wildberries API token value")


class WBTokenUpdate(SQLModel):
    """Model for updating a WB token"""

    name: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


class WBToken(WBTokenBase, table=True):
    """Database model for WB tokens"""

    __tablename__ = "wb_token"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    # Encrypted token value (never expose in API responses)
    token_encrypted: str = Field(description="Encrypted token value")

    # Seller information (fetched from WB API)
    seller_id: str | None = Field(default=None, description="Seller ID (sid)")
    seller_name: str | None = Field(default=None, max_length=255)
    trade_mark: str | None = Field(default=None, max_length=255)

    # Token validation status
    is_valid: bool | None = Field(default=None)
    last_validated_at: datetime | None = Field(default=None)
    validation_error: str | None = Field(default=None)

    # Usage statistics
    total_requests: int = Field(default=0)
    failed_requests: int = Field(default=0)
    last_used_at: datetime | None = Field(default=None)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class WBTokenPublic(WBTokenBase):
    """Public model for WB tokens (excludes sensitive token value)"""

    id: uuid.UUID
    seller_id: str | None
    seller_name: str | None
    trade_mark: str | None

    is_valid: bool | None
    last_validated_at: datetime | None

    total_requests: int
    failed_requests: int
    last_used_at: datetime | None
    created_at: datetime
    updated_at: datetime


class WBTokensPublic(SQLModel):
    """Model for returning a list of WB tokens"""

    data: list[WBTokenPublic]
    count: int


# Product Cache Models - for storing WB product data locally
class WBProductCacheBase(SQLModel):
    """Base model for WB product cache with shared fields"""

    token_id: uuid.UUID = Field(foreign_key="wb_token.id", index=True)
    wb_product_id: str = Field(index=True)  # WB product ID for fast lookup
    product_data: dict = Field(
        default_factory=dict, sa_column=Column(JSON)
    )  # Complete product JSON
    last_updated: datetime = Field(default_factory=datetime.utcnow, index=True)
    cache_version: int = Field(default=1)  # For cache invalidation strategy
    is_active: bool = Field(default=True, index=True)


class WBProductCache(WBProductCacheBase, table=True):
    """Product cache table for storing WB product data locally"""

    __tablename__ = "wb_product_cache"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class WBProductCacheCreate(WBProductCacheBase):
    """Model for creating product cache entries"""

    pass


class WBProductCacheUpdate(SQLModel):
    """Model for updating product cache entries"""

    product_data: dict | None = None
    last_updated: datetime | None = None
    cache_version: int | None = None
    is_active: bool | None = None


class WBProductCachePublic(WBProductCacheBase):
    """Public model for product cache (includes ID and timestamp)"""

    id: uuid.UUID
    created_at: datetime


# Subject Characteristics Cache Models - for storing WB subject characteristics data globally
class WBSubjectCharacteristicsCacheBase(SQLModel):
    """Base model for WB subject characteristics cache with shared fields"""

    subject_id: int = Field(
        unique=True, index=True
    )  # WB subject ID, unique across platform
    characteristics_data: dict = Field(
        default_factory=dict, sa_column=Column(JSON)
    )  # Complete characteristics JSON from WB Content API
    last_updated: datetime = Field(default_factory=datetime.utcnow, index=True)
    cache_version: int = Field(default=1)  # For cache invalidation strategy
    is_active: bool = Field(default=True, index=True)


class WBSubjectCharacteristicsCache(WBSubjectCharacteristicsCacheBase, table=True):
    """Subject characteristics cache table for storing WB subject characteristics data globally"""

    __tablename__ = "wb_subject_characteristics_cache"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class WBSubjectCharacteristicsCacheCreate(WBSubjectCharacteristicsCacheBase):
    """Model for creating subject characteristics cache entries"""

    pass


class WBSubjectCharacteristicsCacheUpdate(SQLModel):
    """Model for updating subject characteristics cache entries"""

    characteristics_data: dict | None = None
    last_updated: datetime | None = None
    cache_version: int | None = None
    is_active: bool | None = None


class WBSubjectCharacteristicsCachePublic(WBSubjectCharacteristicsCacheBase):
    """Public model for subject characteristics cache (includes ID and timestamp)"""

    id: uuid.UUID
    created_at: datetime


# Cache Sync Log Models - for tracking synchronization status
class CacheSyncLogBase(SQLModel):
    """Base model for cache synchronization logs"""

    token_id: uuid.UUID = Field(foreign_key="wb_token.id", index=True)
    sync_type: str = Field(max_length=50)  # "full", "incremental"
    status: str = Field(max_length=20)  # "in_progress", "completed", "failed"
    products_synced: int = Field(default=0)
    error_message: str | None = Field(default=None, max_length=1000)


class CacheSyncLog(CacheSyncLogBase, table=True):
    """Cache synchronization log table"""

    __tablename__ = "cache_sync_log"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    started_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    completed_at: datetime | None = Field(default=None)


class CacheSyncLogCreate(CacheSyncLogBase):
    """Model for creating sync log entries"""

    pass


class CacheSyncLogUpdate(SQLModel):
    """Model for updating sync log entries"""

    status: str | None = None
    products_synced: int | None = None
    error_message: str | None = None
    completed_at: datetime | None = None


class CacheSyncLogPublic(CacheSyncLogBase):
    """Public model for sync logs"""

    id: uuid.UUID
    started_at: datetime
    completed_at: datetime | None

# Analytics Models for WB Sales-Funnel Data

class WBProductAnalyticsBase(SQLModel):
    """Base model for WB product sales funnel analytics data"""
    
    token_id: uuid.UUID = Field(foreign_key="wb_token.id", description="WB Token ID")
    nm_id: int = Field(description="WB article number (nomenclature ID)", index=True)
    date: str = Field(description="Analytics date in YYYY-MM-DD format", index=True)

    # Product basic information (from API response)
    title: str | None = Field(default=None, description="Product card name")
    vendor_code: str | None = Field(default=None, description="Seller's article")
    brand_name: str | None = Field(default=None, description="Brand name")
    subject_id: int | None = Field(default=None, description="Subject ID")
    subject_name: str | None = Field(default=None, description="Subject name")
    tags: str | None = Field(default=None, sa_column=Column(JSON), description="Product tags as JSON array")
    
    # Product ratings
    product_rating: float | None = Field(default=None, description="Product rating (productRating)")
    feedback_rating: float | None = Field(default=None, description="Feedback rating (feedbackRating)")
    
    # Stock information
    stock_wb: int = Field(default=0, description="Stock at WB warehouses (stocks.wb)")
    stock_mp: int = Field(default=0, description="Stock at seller warehouses (stocks.mp)")
    stock_balance_sum: int = Field(default=0, description="Total stock balance (stocks.balanceSum)")
    
    # Main WB Sales-Funnel API metrics
    open_count: int = Field(default=0, description="Product page views (openCount)")
    cart_count: int = Field(default=0, description="Added to cart quantity (cartCount)")
    order_count: int = Field(default=0, description="Ordered products quantity (orderCount)")
    order_sum: int = Field(default=0, description="Ordered amount (orderSum)")
    buyout_count: int = Field(default=0, description="Purchased products quantity (buyoutCount)")
    buyout_sum: int = Field(default=0, description="Purchase amount (buyoutSum)")
    cancel_count: int = Field(default=0, description="Cancelled products quantity (cancelCount)")
    cancel_sum: int = Field(default=0, description="Cancelled amount (cancelSum)")
    avg_price: int = Field(default=0, description="Average price (avgPrice)")
    avg_orders_count_per_day: float = Field(default=0.0, description="Average orders per day (avgOrdersCountPerDay)")
    share_order_percent: float = Field(default=0.0, description="Share in revenue % (shareOrderPercent)")
    add_to_wishlist: int = Field(default=0, description="Adds to favorites (addToWishlist)")
    localization_percent: int = Field(default=0, description="Local orders within same region % (localizationPercent)")
    
    # WB Club metrics
    wb_club_order_count: int = Field(default=0, description="WB Club orders (wbClub.orderCount)")
    wb_club_order_sum: int = Field(default=0, description="WB Club order amount (wbClub.orderSum)")
    wb_club_buyout_count: int = Field(default=0, description="WB Club buyouts (wbClub.buyoutCount)")
    wb_club_buyout_sum: int = Field(default=0, description="WB Club buyout amount (wbClub.buyoutSum)")
    wb_club_cancel_count: int = Field(default=0, description="WB Club cancellations (wbClub.cancelCount)")
    wb_club_cancel_sum: int = Field(default=0, description="WB Club cancel amount (wbClub.cancelSum)")
    wb_club_avg_price: int = Field(default=0, description="WB Club average price (wbClub.avgPrice)")
    
    # Conversion rate metrics
    add_to_cart_percent: int = Field(default=0, description="Add to cart conversion rate % (conversions.addToCartPercent)")
    cart_to_order_percent: int = Field(default=0, description="Cart to order conversion rate % (conversions.cartToOrderPercent)")
    buyout_percent: int = Field(default=0, description="Buyout conversion rate % (conversions.buyoutPercent)")

class WBProductAnalytics(WBProductAnalyticsBase, table=True):
    """WB Product Analytics table"""
    
    __tablename__ = "wb_product_analytics"
    
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    
    # Unique constraint to prevent duplicate records
    __table_args__ = (
        {"sqlite_autoincrement": True},
    )


class WBProductAnalyticsCreate(WBProductAnalyticsBase):
    """Model for creating new analytics records"""
    pass


class WBProductAnalyticsUpdate(SQLModel):
    """Model for updating analytics records"""

    # Product info fields
    title: str | None = None
    vendor_code: str | None = None
    brand_name: str | None = None
    subject_id: int | None = None
    subject_name: str | None = None
    tags: str | None = None
    product_rating: float | None = None
    feedback_rating: float | None = None
    stock_wb: int | None = None
    stock_mp: int | None = None
    stock_balance_sum: int | None = None
    
    open_count: int | None = None
    cart_count: int | None = None
    order_count: int | None = None
    order_sum: int | None = None
    buyout_count: int | None = None
    buyout_sum: int | None = None
    cancel_count: int | None = None
    cancel_sum: int | None = None
    avg_price: int | None = None
    avg_orders_count_per_day: float | None = None
    share_order_percent: float | None = None
    add_to_wishlist: int | None = None
    localization_percent: int | None = None
    wb_club_order_count: int | None = None
    wb_club_order_sum: int | None = None
    wb_club_buyout_count: int | None = None
    wb_club_buyout_sum: int | None = None
    wb_club_cancel_count: int | None = None
    wb_club_cancel_sum: int | None = None
    wb_club_avg_price: int | None = None
    add_to_cart_percent: int | None = None
    cart_to_order_percent: int | None = None
    buyout_percent: int | None = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class WBProductAnalyticsPublic(WBProductAnalyticsBase):
    """Public model for analytics data"""
    
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# Analytics Collection Log Models

class WBAnalyticsCollectionLogBase(SQLModel):
    """Base model for analytics collection logs"""
    
    token_id: uuid.UUID = Field(foreign_key="wb_token.id", description="WB Token ID")
    nm_id: int = Field(description="Product ID for single-product collection")
    collection_type: str = Field(description="Type: 'single_product', 'manual', 'startup'")
    start_date: str = Field(description="Collection start date YYYY-MM-DD")
    end_date: str = Field(description="Collection end date YYYY-MM-DD")
    status: str = Field(description="Status: 'running', 'completed', 'failed'")
    
    # Collection statistics
    days_requested: int = Field(default=0, description="Total days requested")
    days_collected: int = Field(default=0, description="Days successfully collected")
    api_calls_made: int = Field(default=0, description="Number of API calls made")
    error_message: str | None = Field(default=None, description="Error message if failed")


class WBAnalyticsCollectionLog(WBAnalyticsCollectionLogBase, table=True):
    """Analytics collection log table"""
    
    __tablename__ = "wb_analytics_collection_log"
    
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    started_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    completed_at: datetime | None = Field(default=None)


class WBAnalyticsCollectionLogCreate(WBAnalyticsCollectionLogBase):
    """Model for creating collection log records"""
    pass


class WBAnalyticsCollectionLogPublic(WBAnalyticsCollectionLogBase):
    """Public model for collection logs"""
    
    id: uuid.UUID
    started_at: datetime
    completed_at: datetime | None