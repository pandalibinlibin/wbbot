"""
Analytics API endpoints for WB product analytics data
"""
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app.api.deps import get_current_active_superuser, get_db
from app.core.security import decrypt_token
from app.models import WBToken
from app.services.analytics_service import AnalyticsService

router = APIRouter()


@router.get("/product/{nm_id}")
def get_product_analytics(
    *,
    nm_id: int,
    session: Session = Depends(get_db),
    current_user: Any = Depends(get_current_active_superuser),
    token_id: UUID = Query(..., description="WB Token ID"),
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    auto_collect: bool = Query(default=True, description="Automatically collect missing data"),
) -> dict[str, Any]:
    """
    Get analytics data for a product with optional auto-collection.

    If auto_collect=true (default), automatically fetches missing data from WB API.
    If auto_collect=false, only returns cached data from database.

    Args:
        nm_id: Product nomenclature ID
        token_id: WB Token ID
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        auto_collect: Automatically collect missing data (default true)
        session: Database session
        current_user: Current authenticated user

    Returns:
        Analytics data with collection info and metrics
    """
    try:
        # Verify token exists
        result = session.execute(
            select(WBToken).where(WBToken.id == token_id)
        )
        wb_token = result.scalar_one_or_none()

        if not wb_token:
            raise HTTPException(
                status_code=404,
                detail="WB Token not found",
            )

        # Auto-collect missing data if enabled
        collection_info = None
        if auto_collect:
            decrypted_token = decrypt_token(wb_token.token_encrypted)
            collection_result = AnalyticsService.collect_product_analytics(
                session=session,
                token_id=token_id,
                nm_id=nm_id,
                wb_token=decrypted_token,
                start_date=start_date,
                end_date=end_date,
            )
            
            if not collection_result["success"]:
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to collect analytics: {collection_result['error']}",
                )
            
            collection_info = {
                "days_collected": collection_result["days_collected"],
                "days_skipped": collection_result["days_skipped"],
            }

        # Get analytics data from database
        analytics_data = AnalyticsService.get_product_analytics(
            session=session,
            token_id=token_id,
            nm_id=nm_id,
            start_date=start_date,
            end_date=end_date,
        )

        response = {
            "success": True,
            "data": [
                {
                    "date": record.date,
                    "nm_id": record.nm_id,
                    # Product info
                    "title": record.title,
                    "vendor_code": record.vendor_code,
                    "brand_name": record.brand_name,
                    "subject_name": record.subject_name,
                    "product_rating": record.product_rating,
                    "feedback_rating": record.feedback_rating,
                    # Stock info
                    "stock_wb": record.stock_wb,
                    "stock_mp": record.stock_mp,
                    "stock_balance_sum": record.stock_balance_sum,
                    # Main metrics
                    "open_count": record.open_count,
                    "cart_count": record.cart_count,
                    "order_count": record.order_count,
                    "order_sum": record.order_sum,
                    "buyout_count": record.buyout_count,
                    "buyout_sum": record.buyout_sum,
                    "cancel_count": record.cancel_count,
                    "cancel_sum": record.cancel_sum,
                    "avg_price": record.avg_price,
                    "avg_orders_count_per_day": record.avg_orders_count_per_day,
                    "share_order_percent": record.share_order_percent,
                    "add_to_wishlist": record.add_to_wishlist,
                    "localization_percent": record.localization_percent,
                    # WB Club metrics
                    "wb_club_order_count": record.wb_club_order_count,
                    "wb_club_order_sum": record.wb_club_order_sum,
                    "wb_club_buyout_count": record.wb_club_buyout_count,
                    "wb_club_buyout_sum": record.wb_club_buyout_sum,
                    "wb_club_cancel_count": record.wb_club_cancel_count,
                    "wb_club_cancel_sum": record.wb_club_cancel_sum,
                    "wb_club_avg_price": record.wb_club_avg_price,
                    # Conversion metrics
                    "add_to_cart_percent": record.add_to_cart_percent,
                    "cart_to_order_percent": record.cart_to_order_percent,
                    "buyout_percent": record.buyout_percent,
                }
                for record in analytics_data
            ],
            "total_records": len(analytics_data),
        }
        
        # Add collection info if auto-collect was performed
        if collection_info:
            response["collection_info"] = collection_info
        
        return response

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )