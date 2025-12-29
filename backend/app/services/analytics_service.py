"""
Analytics data collection service using WB Sales-Funnel History API
Fetches up to 7 days of daily analytics data
"""
import uuid
import asyncio
from datetime import datetime, timedelta
from typing import Any
from sqlmodel import Session, select
from app.clients.wb_client import WBAPIClient
from app.models import WBProductAnalytics, WBProductAnalyticsCreate


class AnalyticsService:
    """Service for collecting and managing WB product analytics data"""
    
    @staticmethod
    async def collect_product_analytics(
        session: Session,
        token_id: uuid.UUID,
        nm_id: int,
        wb_token: str,
        days: int = 7,
    ) -> dict[str, Any]:
        """
        Collect analytics data for a product using history endpoint.
        
        Fetches daily data for the specified number of days (max 7).
        Only collects missing data - skips dates that already exist in DB.
        
        Args:
            session: Database session
            token_id: WB Token ID
            nm_id: Product nomenclature ID
            wb_token: WB API token string
            days: Number of days to fetch (default 7, max 7)
            
        Returns:
            dict with collection results:
            {
                "success": bool,
                "days_collected": int,
                "days_skipped": int,
                "error": str | None
            }
        """
        try:
            # Validate days parameter
            if days < 1 or days > 7:
                return {
                    "success": False,
                    "days_collected": 0,
                    "days_skipped": 0,
                    "error": "Days must be between 1 and 7",
                }
            
            # Calculate date range (last N days)
            end_date = datetime.now().date()
            start_date = end_date - timedelta(days=days - 1)
            
            # Check which dates are missing
            missing_dates = AnalyticsService._detect_missing_dates(
                session, token_id, nm_id, 
                start_date.strftime("%Y-%m-%d"),
                end_date.strftime("%Y-%m-%d")
            )
            
            if not missing_dates:
                # All data already exists
                return {
                    "success": True,
                    "days_collected": 0,
                    "days_skipped": days,
                    "error": None,
                }
            
            # Fetch data from WB API
            wb_client = WBAPIClient(wb_token)
            result = await wb_client.get_sales_funnel_history(
                nm_ids=[nm_id],
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
            )
            
            if not result["success"]:
                return {
                    "success": False,
                    "days_collected": 0,
                    "days_skipped": 0,
                    "error": result.get("error", "Unknown error"),
                }
            
            # Parse and store data - only store when API returns actual data
            days_collected = 0
            api_data = result.get("data", [])
            
            if api_data and len(api_data) > 0:
                # API returns array of products with history
                product_data = api_data[0]  # We only requested one product
                history = product_data.get("history", [])
                
                if history and len(history) > 0:
                    # Store actual data from API
                    for day_data in history:
                        date_str = day_data.get("date")  # Field name is "date" not "dt"
                        if not date_str or date_str not in missing_dates:
                            continue
                        
                        # Map API data to model
                        analytics_record = AnalyticsService._map_history_to_model(
                            token_id=token_id,
                            nm_id=nm_id,
                            date=date_str,
                            product_info=product_data.get("product", {}),
                            day_data=day_data,
                        )
                        
                        # Store in database
                        session.add(WBProductAnalytics(**analytics_record.model_dump()))
                        days_collected += 1
                # If history is empty, don't store anything - could be network error
                # Next time we'll try to fetch again
            # If api_data is empty, don't store anything - could be network error
            
            session.commit()
            
            return {
                "success": True,
                "days_collected": days_collected,
                "days_skipped": days - len(missing_dates),
                "error": None,
            }
            
        except Exception as e:
            import traceback
            error_details = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
            session.rollback()
            return {
                "success": False,
                "days_collected": 0,
                "days_skipped": 0,
                "error": error_details,
            }
    
    @staticmethod
    def _detect_missing_dates(
        session: Session,
        token_id: uuid.UUID,
        nm_id: int,
        start_date: str,
        end_date: str,
    ) -> list[str]:
        """
        Detect missing dates in the specified date range.
        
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
                WBProductAnalytics.date >= start_date,
                WBProductAnalytics.date <= end_date,
            )
        )
        existing_dates = {row[0] for row in result.all()}
        
        # Find missing dates
        missing_dates = [date for date in all_dates if date not in existing_dates]
        
        return missing_dates
    
    @staticmethod
    def _map_history_to_model(
        token_id: uuid.UUID,
        nm_id: int,
        date: str,
        product_info: dict[str, Any],
        day_data: dict[str, Any],
    ) -> WBProductAnalyticsCreate:
        """
        Map WB API history response to database model.
        
        History API returns different field names than products API:
        - openCount (not openCardCount)
        - cartCount (not addToCartCount)
        - orderCount, orderSum (not ordersCount, ordersSumRub)
        - buyoutCount, buyoutSum (not buyoutsCount, buyoutsSumRub)
        - addToCartConversion, cartToOrderConversion, buyoutPercent
        - addToWishlistCount (not addToWishlist)
        
        Args:
            token_id: WB Token ID
            nm_id: Product ID
            date: Date string (from day_data["date"])
            product_info: Product information from API
            day_data: Daily statistics from API
            
        Returns:
            WBProductAnalyticsCreate model instance
        """
        # Convert tags to JSON string
        tags_list = product_info.get("tags", [])
        tags_json = str(tags_list) if tags_list else None
        
        # History API doesn't include stocks, ratings, or WB Club data
        # Only basic product info and daily metrics
        
        return WBProductAnalyticsCreate(
            token_id=token_id,
            nm_id=nm_id,
            date=date,
            # Product basic information
            title=product_info.get("title"),
            vendor_code=product_info.get("vendorCode"),
            brand_name=product_info.get("brandName"),
            subject_id=product_info.get("subjectId"),
            subject_name=product_info.get("subjectName"),
            tags=tags_json,
            # Main metrics from daily data
            open_count=day_data.get("openCount", 0),
            cart_count=day_data.get("cartCount", 0),
            order_count=day_data.get("orderCount", 0),
            order_sum=day_data.get("orderSum", 0),
            buyout_count=day_data.get("buyoutCount", 0),
            buyout_sum=day_data.get("buyoutSum", 0),
            add_to_wishlist=day_data.get("addToWishlistCount", 0),
            # Conversion metrics
            add_to_cart_percent=day_data.get("addToCartConversion", 0),
            cart_to_order_percent=day_data.get("cartToOrderConversion", 0),
            buyout_percent=day_data.get("buyoutPercent", 0),
        )
    
    @staticmethod
    def get_product_analytics(
        session: Session,
        token_id: uuid.UUID,
        nm_id: int,
        days: int = 7,
    ) -> list[WBProductAnalytics]:
        """
        Retrieve ALL analytics data for a product from database.
        
        Note: The 'days' parameter is only used for auto-collection (to determine
        which recent days to fetch from WB API). This method returns ALL historical
        data for the product from the database, not limited by days.
        
        Args:
            session: Database session
            token_id: WB Token ID
            nm_id: Product ID
            days: Not used for retrieval, kept for API compatibility
            
        Returns:
            List of ALL analytics records ordered by date (oldest to newest)
        """
        result = session.execute(
            select(WBProductAnalytics)
            .where(
                WBProductAnalytics.token_id == token_id,
                WBProductAnalytics.nm_id == nm_id,
            )
            .order_by(WBProductAnalytics.date)
        )
        
        return list(result.scalars().all())
