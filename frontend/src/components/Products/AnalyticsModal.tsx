import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { AnalyticsService } from "@/client";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { TrendingUp } from "lucide-react";

interface AnalyticsModalProps {
  isOpen: boolean;
  onClose: () => void;
  product: any;
  tokenId: string;
}

interface AnalyticsData {
  date: string;
  open_count: number;
  cart_count: number;
  order_count: number;
  order_sum: number;
  buyout_count: number;
  buyout_sum: number;
  add_to_wishlist: number;
  add_to_cart_percent: number;
  cart_to_order_percent: number;
  buyout_percent: number;
}

export function AnalyticsModal({
  isOpen,
  onClose,
  product,
  tokenId,
}: AnalyticsModalProps) {
  const { t } = useTranslation();
  const [loading, setLoading] = useState(false);
  const [analyticsData, setAnalyticsData] = useState<AnalyticsData[]>([]);

  const loadAnalytics = async () => {
    setLoading(true);
    try {
      // Always request 7 days for auto-collection, but backend returns ALL historical data
      const response = await AnalyticsService.getProductAnalytics({
        nmId: product.nmID,
        tokenId: tokenId,
        days: 7, // Used for auto-collection only
        autoCollect: true,
      });

      // Response structure: { success, data: [...], total_records, collection_info }
      // Backend returns ALL historical data, not just last 7 days
      if (response.data && Array.isArray(response.data)) {
        setAnalyticsData(response.data);
      }
    } catch (error) {
      console.error("Failed to load analytics:", error);
    } finally {
      setLoading(false);
    }
  };

  // Auto-load data when modal opens
  useEffect(() => {
    if (isOpen) {
      loadAnalytics();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 overflow-y-auto h-full w-full z-50 flex items-center justify-center p-4">
      <div className="relative w-full max-w-7xl max-h-[95vh] bg-white rounded-xl shadow-2xl overflow-hidden">
        {/* Modal Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200 bg-gradient-to-r from-blue-50 to-indigo-50">
          <div className="flex items-center gap-3">
            <TrendingUp className="h-6 w-6 text-blue-600" />
            <div>
              <h3 className="text-2xl font-bold text-gray-900">
                {t("analytics.title")}
              </h3>
              <p className="text-sm text-gray-600 mt-1">
                {product.title || product.object}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-white hover:bg-opacity-50 rounded-full transition-colors"
          >
            <svg
              className="w-6 h-6 text-gray-600"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M6 18L18 6M6 6l12 12"
              />
            </svg>
          </button>
        </div>

        {/* Modal Content */}
        <div className="p-6 overflow-y-auto max-h-[calc(95vh-100px)]">
          {/* Loading Indicator */}
          {loading && (
            <div className="flex items-center justify-center py-12">
              <div className="flex items-center gap-3">
                <svg
                  className="animate-spin h-8 w-8 text-blue-600"
                  viewBox="0 0 24 24"
                >
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                    fill="none"
                  />
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                  />
                </svg>
                <span className="text-lg text-gray-600">
                  {t("analytics.loading")}
                </span>
              </div>
            </div>
          )}

          {/* Charts Section */}
          {!loading && (
            <div className="space-y-8">
              {/* Chart 1: Conversion Funnel */}
              <div className="bg-gradient-to-br from-gray-50 to-blue-50 rounded-xl p-6 shadow-sm border border-gray-200">
                <h3 className="text-xl font-bold text-gray-800 mb-4 flex items-center gap-2">
                  <div className="w-1 h-6 bg-gradient-to-b from-blue-500 to-indigo-500 rounded"></div>
                  转化漏斗
                </h3>
                <ResponsiveContainer width="100%" height={350}>
                  <LineChart
                    data={analyticsData.length > 0 ? analyticsData : []}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e0e0e0" />
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "#666", fontSize: 12 }}
                      stroke="#999"
                    />
                    <YAxis
                      tick={{ fill: "#666", fontSize: 12 }}
                      stroke="#999"
                      allowDecimals={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "rgba(255, 255, 255, 0.95)",
                        border: "1px solid #ddd",
                        borderRadius: "8px",
                        boxShadow: "0 2px 8px rgba(0,0,0,0.1)",
                      }}
                    />
                    <Legend
                      wrapperStyle={{ paddingTop: "20px" }}
                      iconType="line"
                    />
                    <Line
                      type="monotone"
                      dataKey="open_count"
                      stroke="#3b82f6"
                      strokeWidth={2}
                      dot={{ fill: "#3b82f6", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="点击量"
                    />
                    <Line
                      type="monotone"
                      dataKey="add_to_wishlist"
                      stroke="#f59e0b"
                      strokeWidth={2}
                      dot={{ fill: "#f59e0b", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="收藏量"
                    />
                    <Line
                      type="monotone"
                      dataKey="cart_count"
                      stroke="#10b981"
                      strokeWidth={2}
                      dot={{ fill: "#10b981", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="加购量"
                    />
                    <Line
                      type="monotone"
                      dataKey="order_count"
                      stroke="#ef4444"
                      strokeWidth={2}
                      dot={{ fill: "#ef4444", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="下单量"
                    />
                    <Line
                      type="monotone"
                      dataKey="buyout_count"
                      stroke="#8b5cf6"
                      strokeWidth={2}
                      dot={{ fill: "#8b5cf6", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="成交量"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              {/* Chart 2: Conversion Rates */}
              <div className="bg-gradient-to-br from-gray-50 to-green-50 rounded-xl p-6 shadow-sm border border-gray-200">
                <h3 className="text-xl font-bold text-gray-800 mb-4 flex items-center gap-2">
                  <div className="w-1 h-6 bg-gradient-to-b from-green-500 to-emerald-500 rounded"></div>
                  转化率
                </h3>
                <ResponsiveContainer width="100%" height={350}>
                  <LineChart
                    data={(analyticsData.length > 0 ? analyticsData : []).map(
                      (item) => ({
                        ...item,
                        addToWishlistRate:
                          item.open_count > 0
                            ? (
                                (item.add_to_wishlist / item.open_count) *
                                100
                              ).toFixed(2)
                            : 0,
                      })
                    )}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e0e0e0" />
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "#666", fontSize: 12 }}
                      stroke="#999"
                    />
                    <YAxis
                      label={{
                        value: "%",
                        position: "insideLeft",
                        style: { fill: "#666" },
                      }}
                      tick={{ fill: "#666", fontSize: 12 }}
                      stroke="#999"
                    />
                    <Tooltip
                      formatter={(value: any) => `${value}%`}
                      contentStyle={{
                        backgroundColor: "rgba(255, 255, 255, 0.95)",
                        border: "1px solid #ddd",
                        borderRadius: "8px",
                        boxShadow: "0 2px 8px rgba(0,0,0,0.1)",
                      }}
                    />
                    <Legend
                      wrapperStyle={{ paddingTop: "20px" }}
                      iconType="line"
                    />
                    <Line
                      type="monotone"
                      dataKey="add_to_cart_percent"
                      stroke="#3b82f6"
                      strokeWidth={2}
                      dot={{ fill: "#3b82f6", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="加购转化率"
                    />
                    <Line
                      type="monotone"
                      dataKey="cart_to_order_percent"
                      stroke="#10b981"
                      strokeWidth={2}
                      dot={{ fill: "#10b981", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="下单转化率"
                    />
                    <Line
                      type="monotone"
                      dataKey="addToWishlistRate"
                      stroke="#f59e0b"
                      strokeWidth={2}
                      dot={{ fill: "#f59e0b", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="收藏率"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              {/* Chart 3: Price Analysis */}
              <div className="bg-gradient-to-br from-gray-50 to-purple-50 rounded-xl p-6 shadow-sm border border-gray-200">
                <h3 className="text-xl font-bold text-gray-800 mb-4 flex items-center gap-2">
                  <div className="w-1 h-6 bg-gradient-to-b from-purple-500 to-pink-500 rounded"></div>
                  价格分析
                </h3>
                <ResponsiveContainer width="100%" height={350}>
                  <LineChart
                    data={(analyticsData.length > 0 ? analyticsData : []).map(
                      (item) => ({
                        ...item,
                        avgOrderPrice:
                          item.order_count > 0
                            ? Math.round(item.order_sum / item.order_count)
                            : 0,
                        avgBuyoutPrice:
                          item.buyout_count > 0
                            ? Math.round(item.buyout_sum / item.buyout_count)
                            : 0,
                      })
                    )}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e0e0e0" />
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "#666", fontSize: 12 }}
                      stroke="#999"
                    />
                    <YAxis
                      label={{
                        value: "₽",
                        position: "insideLeft",
                        style: { fill: "#666" },
                      }}
                      tick={{ fill: "#666", fontSize: 12 }}
                      stroke="#999"
                      allowDecimals={false}
                    />
                    <Tooltip
                      formatter={(value: any) => `${value} ₽`}
                      contentStyle={{
                        backgroundColor: "rgba(255, 255, 255, 0.95)",
                        border: "1px solid #ddd",
                        borderRadius: "8px",
                        boxShadow: "0 2px 8px rgba(0,0,0,0.1)",
                      }}
                    />
                    <Legend
                      wrapperStyle={{ paddingTop: "20px" }}
                      iconType="line"
                    />
                    <Line
                      type="monotone"
                      dataKey="avgOrderPrice"
                      stroke="#8b5cf6"
                      strokeWidth={2}
                      dot={{ fill: "#8b5cf6", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="平均订单价格"
                    />
                    <Line
                      type="monotone"
                      dataKey="avgBuyoutPrice"
                      stroke="#ec4899"
                      strokeWidth={2}
                      dot={{ fill: "#ec4899", r: 4 }}
                      activeDot={{ r: 6 }}
                      name="平均成交价格"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
