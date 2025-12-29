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
async def get_product_analytics(
    *,
    nm_id: int,
    session: Session = Depends(get_db),
    current_user: Any = Depends(get_current_active_superuser),
    token_id: UUID = Query(..., description="WB Token ID"),
    days: int = Query(default=7, ge=1, le=7, description="Number of days (max 7)"),
    auto_collect: bool = Query(default=True, description="Automatically collect missing data"),
) -> dict[str, Any]:
    """
    Get analytics data for a product with optional auto-collection.

    Fetches daily analytics data for the last N days (max 7).
    If auto_collect=true (default), automatically fetches missing data from WB API.
    If auto_collect=false, only returns cached data from database.

    Args:
        nm_id: Product nomenclature ID
        token_id: WB Token ID
        days: Number of days to fetch (1-7, default 7)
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
            collection_result = await AnalyticsService.collect_product_analytics(
                session=session,
                token_id=token_id,
                nm_id=nm_id,
                wb_token=decrypted_token,
                days=days,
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
            days=days,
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
                    # Main metrics
                    "open_count": record.open_count,
                    "cart_count": record.cart_count,
                    "order_count": record.order_count,
                    "order_sum": record.order_sum,
                    "buyout_count": record.buyout_count,
                    "buyout_sum": record.buyout_sum,
                    "add_to_wishlist": record.add_to_wishlist,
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