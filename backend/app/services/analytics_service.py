"""
Analytics data collection service for WB Sales-Funnel API
Handles single-product analytics collection with 365-day gap detection
"""
import uuid
from datetime import datetime, timedelta
from typing import Any
from sqlmodel import Session, select
from app.clients.wb_client import WBAPIClient
from app.models import (
    WBProductAnalytics,
    WBProductAnalyticsCreate,
    WBAnalyticsCollectionLog,
)

class AnalyticsService:
    """Service for collecting and managing WB product analytics data"""
    
    @staticmethod
    def collect_product_analytics(
        session: Session,
        token_id: uuid.UUID,
        nm_id: int,
        wb_token: str,
        start_date: str,
        end_date: str,
    ) -> dict[str, Any]:
        """
        Collect analytics data for a single product with gap detection.

        This method:
        1. Detects missing data in the specified date range
        2. Fetches missing data from WB API
        3. Stores data in database
        4. Logs collection process

        Args:
            session: Database session
            token_id: WB Token ID
            nm_id: Product nomenclature ID
            wb_token: WB API token string
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format

        Returns:
            dict with collection results:
            {
                "success": bool,
                "days_collected": int,
                "days_skipped": int,
                "error": str | None
            }
        """
        # Parse and validate dates
        from datetime import datetime
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError:
            return {
                "success": False,
                "days_collected": 0,
                "days_skipped": 0,
                "error": "Invalid date format. Use YYYY-MM-DD",
            }
        
        if start > end:
            return {
                "success": False,
                "days_collected": 0,
                "days_skipped": 0,
                "error": "Start date must be before or equal to end date",
            }
        
        # Calculate days in range
        days = (end - start).days + 1
        if days > 365:
            return {
                "success": False,
                "days_collected": 0,
                "days_skipped": 0,
                "error": "Date range cannot exceed 365 days",
            }
        
        # Create collection log
        log = WBAnalyticsCollectionLog(
            token_id=token_id,
            nm_id=nm_id,
            collection_type="single_product",
            start_date=start_date,
            end_date=end_date,
            status="running",
            days_requested=days,
            days_collected=0,
            api_calls_made=0,
        )
        session.add(log)
        session.commit()
        session.refresh(log)
        
        try:
            # Detect missing dates in specified date range
            missing_dates = AnalyticsService._detect_missing_dates(
                session, token_id, nm_id, start_date=start_date, end_date=end_date
            )
            if not missing_dates:
                # All data already exists
                log.status = "completed"
                log.completed_at = datetime.utcnow()
                session.commit()
                return {
                    "success": True,
                    "days_collected": 0,
                    "days_skipped": days,
                    "error": None,
                }

            # Fetch and store missing data day by day
            # Note: WB API returns aggregated data for date ranges, not daily breakdown
            # So we need to request each day individually to get daily data points for charts
            wb_client = WBAPIClient(wb_token)
            days_collected = 0
            api_calls = 0

            import logging
            import time
            import asyncio
            logger = logging.getLogger(__name__)
            
            logger.info(f"Collecting {len(missing_dates)} missing dates (day-by-day for daily data points)")
            
            # Process each missing date individually
            for idx, date in enumerate(missing_dates, 1):
                # Retry logic for rate limiting
                max_retries = 3
                retry_count = 0
                result = None
                
                while retry_count < max_retries:
                    result = asyncio.run(wb_client.get_sales_funnel_analytics(
                        nm_ids=[nm_id],
                        start_date=date,
                        end_date=date,
                    ))
                    api_calls += 1
                    
                    # Check for rate limit error
                    if not result["success"] and result.get("error"):
                        error_msg = str(result.get("error")).lower()
                        if "rate limit" in error_msg or "too many requests" in error_msg or "429" in error_msg:
                            retry_count += 1
                            if retry_count < max_retries:
                                logger.warning(f"Rate limit hit for {date}, waiting 60 seconds... (retry {retry_count}/{max_retries})")
                                time.sleep(60)
                            else:
                                logger.error(f"Max retries reached for {date}, skipping...")
                                break
                        else:
                            logger.error(f"API error for {date}: {result.get('error')}")
                            break
                    else:
                        break
                
                # Log progress every 10 dates
                if idx % 10 == 0:
                    logger.info(f"Progress: {idx}/{len(missing_dates)} dates processed, {days_collected} days collected")
                
                if result and result["success"] and result["data"] and isinstance(result["data"], dict):
                    # Parse and store data
                    # WB API returns {"data": {"products": [...]}}
                    data_list = result["data"].get("products", [])
                    if data_list:
                        for item in data_list:
                            # Map WB API response to database model
                            analytics_data = AnalyticsService._map_api_to_model(
                                token_id=token_id,
                                nm_id=nm_id,
                                date=date,
                                api_data=item,
                            )

                            # Check if record already exists
                            existing = session.execute(
                                select(WBProductAnalytics).where(
                                    WBProductAnalytics.token_id == token_id,
                                    WBProductAnalytics.nm_id == nm_id,
                                    WBProductAnalytics.date == date,
                                )
                            )
                            if not existing.scalar_one_or_none():
                                session.add(WBProductAnalytics(**analytics_data.model_dump()))
                                days_collected += 1
                    else:
                        # No data for this date, store default values
                        default_data = WBProductAnalyticsCreate(
                            token_id=token_id,
                            nm_id=nm_id,
                            date=date,
                        )
                        session.add(WBProductAnalytics(**default_data.model_dump()))
                        days_collected += 1
            
            # Update log
            log.status = "completed"
            log.days_collected = days_collected
            log.api_calls_made = api_calls
            log.completed_at = datetime.utcnow()
            session.commit()
            
            return {
                "success": True,
                "days_collected": days_collected,
                "days_skipped": days - len(missing_dates),
                "error": None,
            }
            
        except Exception as e:
            # Log error
            log.status = "failed"
            log.error_message = str(e)
            log.completed_at = datetime.utcnow()
            session.commit()
            return {
                "success": False,
                "days_collected": 0,
                "days_skipped": 0,
                "error": str(e),
            }

    @staticmethod
    def _group_dates_into_ranges(dates: list[str]) -> list[tuple[str, str]]:
        """
        Group a list of dates into continuous date ranges.
        
        Args:
            dates: List of dates in YYYY-MM-DD format (must be sorted)
        
        Returns:
            List of tuples (start_date, end_date) representing continuous ranges
        """
        if not dates:
            return []
        
        # Sort dates to ensure they're in order
        sorted_dates = sorted(dates)
        ranges = []
        range_start = sorted_dates[0]
        range_end = sorted_dates[0]
        
        for i in range(1, len(sorted_dates)):
            current_date = datetime.strptime(sorted_dates[i], "%Y-%m-%d").date()
            prev_date = datetime.strptime(sorted_dates[i-1], "%Y-%m-%d").date()
            
            # Check if current date is consecutive to previous date
            if (current_date - prev_date).days == 1:
                # Extend current range
                range_end = sorted_dates[i]
            else:
                # Start new range
                ranges.append((range_start, range_end))
                range_start = sorted_dates[i]
                range_end = sorted_dates[i]
        
        # Add the last range
        ranges.append((range_start, range_end))
        
        return ranges
    
    @staticmethod
    def _detect_missing_dates(
        session: Session,
        token_id: uuid.UUID,
        nm_id: int,
        start_date: str,
        end_date: str,
    ) -> list[str]:
        """
        Detect missing dates in the specified date range for a product.

        Args:
            session: Database session
            token_id: WB Token ID
            nm_id: Product ID
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format

        Returns:
            List of missing dates in YYYY-MM-DD format
        """
        # Parse dates
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
        days = (end - start).days + 1
        
        # Generate list of all dates in range
        all_dates = [
            (start + timedelta(days=i)).strftime("%Y-%m-%d")
            for i in range(days)
        ]

        # Get existing dates from database
        result = session.execute(
            select(WBProductAnalytics.date).where(
                WBProductAnalytics.token_id == token_id,
                WBProductAnalytics.nm_id == nm_id,
            )
        )
        existing_dates = {row[0] for row in result.all()}

        # Find missing dates
        missing_dates = [date for date in all_dates if date not in existing_dates]

        return missing_dates

    @staticmethod
    def _map_api_to_model(
        token_id: uuid.UUID,
        nm_id: int,
        date: str,
        api_data: dict[str, Any],
    ) -> WBProductAnalyticsCreate:
        """
        Map WB API response data to database model.

        Handles nested structures like product, wbClub, conversions, and stocks.
        Uses default value 0 or None for missing fields.

        Args:
            token_id: WB Token ID
            nm_id: Product ID
            date: Date string
            api_data: WB API response data

        Returns:
            WBProductAnalyticsCreate model instance
        """
        # Extract main structures
        product = api_data.get("product", {})
        selected = api_data.get("selected", {})
        wb_club = selected.get("wbClub", {})
        conversions = selected.get("conversions", {})
        stocks = product.get("stocks", {})

        # Convert tags array to JSON string
        tags_list = product.get("tags", [])
        tags_json = str(tags_list) if tags_list else None

        return WBProductAnalyticsCreate(
            token_id=token_id,
            nm_id=nm_id,
            date=date,
            # Product basic information
            title=product.get("title"),
            vendor_code=product.get("vendorCode"),
            brand_name=product.get("brandName"),
            subject_id=product.get("subjectId"),
            subject_name=product.get("subjectName"),
            tags=tags_json,
            # Product ratings
            product_rating=product.get("productRating"),
            feedback_rating=product.get("feedbackRating"),
            # Stock information
            stock_wb=stocks.get("wb", 0),
            stock_mp=stocks.get("mp", 0),
            stock_balance_sum=stocks.get("balanceSum", 0),
            # Main metrics
            open_count=selected.get("openCount", 0),
            cart_count=selected.get("cartCount", 0),
            order_count=selected.get("orderCount", 0),
            order_sum=selected.get("orderSum", 0),
            buyout_count=selected.get("buyoutCount", 0),
            buyout_sum=selected.get("buyoutSum", 0),
            cancel_count=selected.get("cancelCount", 0),
            cancel_sum=selected.get("cancelSum", 0),
            avg_price=selected.get("avgPrice", 0),
            avg_orders_count_per_day=selected.get("avgOrdersCountPerDay", 0.0),
            share_order_percent=selected.get("shareOrderPercent", 0.0),
            add_to_wishlist=selected.get("addToWishlist", 0),
            localization_percent=selected.get("localizationPercent", 0),
            # WB Club metrics
            wb_club_order_count=wb_club.get("orderCount", 0),
            wb_club_order_sum=wb_club.get("orderSum", 0),
            wb_club_buyout_count=wb_club.get("buyoutCount", 0),
            wb_club_buyout_sum=wb_club.get("buyoutSum", 0),
            wb_club_cancel_count=wb_club.get("cancelCount", 0),
            wb_club_cancel_sum=wb_club.get("cancelSum", 0),
            wb_club_avg_price=wb_club.get("avgPrice", 0),
            # Conversion metrics
            add_to_cart_percent=conversions.get("addToCartPercent", 0),
            cart_to_order_percent=conversions.get("cartToOrderPercent", 0),
            buyout_percent=conversions.get("buyoutPercent", 0),
        )

    @staticmethod
    def get_product_analytics(
        session: Session,
        token_id: uuid.UUID,
        nm_id: int,
        start_date: str,
        end_date: str,
    ) -> list[WBProductAnalytics]:
        """
        Retrieve analytics data for a product from database.

        Args:
            session: Database session
            token_id: WB Token ID
            nm_id: Product ID
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format

        Returns:
            List of analytics records ordered by date
        """
        result = session.execute(
            select(WBProductAnalytics)
            .where(
                WBProductAnalytics.token_id == token_id,
                WBProductAnalytics.nm_id == nm_id,
                WBProductAnalytics.date >= start_date,
                WBProductAnalytics.date <= end_date,
            )
            .order_by(WBProductAnalytics.date)
        )

        return list(result.scalars().all())