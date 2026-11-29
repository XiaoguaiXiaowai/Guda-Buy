"""优惠券 HTTP 适配层：商城端领券、我的券与结算试算；管理端见 `api_admin.py`。"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import BusinessError
from apps.coupons import selectors, services
from apps.coupons.serializers import (
    AvailableCouponSerializer,
    MyCouponsSerializer,
    OrderCouponTrialSerializer,
    UserCouponSerializer,
)
from apps.orders.models import Order


def _order_lines(order) -> list[dict]:
    return [
        services.make_line(item.sku.product, item.unit_price, item.quantity)
        for item in order.items.select_related("sku__product__category")
    ]


# ---------------------------------------------------------------------------
# 前台
# ---------------------------------------------------------------------------
class AvailableCouponListView(APIView):
    @extend_schema(
        summary="可领取优惠券",
        description="返回进行中且在有效期内的券，附带本人已领数量与是否可领。",
        responses={200: AvailableCouponSerializer(many=True)},
    )
    def get(self, request):
        return Response(selectors.available_coupons(request.user))


class CouponClaimView(APIView):
    @extend_schema(
        summary="领取优惠券",
        description="校验活动状态、有效期、每人限领与总量余量；同一用户重复领取返回 422。",
        request=None,
        responses={201: UserCouponSerializer},
    )
    def post(self, request, public_id: str):
        user_coupon = services.claim_coupon(request.user, public_id)
        return Response(selectors.user_coupon_payload(user_coupon), status=status.HTTP_201_CREATED)


class MyCouponsView(APIView):
    @extend_schema(
        summary="我的优惠券",
        description="按未使用/已使用/已过期分组返回，含使用门槛、有效期与适用范围。",
        responses={200: MyCouponsSerializer},
    )
    def get(self, request):
        return Response(selectors.my_coupons(request.user))


class OrderCouponTrialView(APIView):
    @extend_schema(
        summary="订单可用券试算",
        description="按订单商品试算每张未使用券的适用性、抵扣金额与不可用原因。",
        responses={200: OrderCouponTrialSerializer},
    )
    def get(self, request, order_no: str):
        order = Order.objects.filter(order_no=order_no, user=request.user).first()
        if order is None:
            raise BusinessError("ORDER_NOT_FOUND", "订单不存在", http_status=404)
        result = services.evaluate_coupons_for_user(
            request.user, lines=_order_lines(order), items_amount=order.items_amount
        )
        return Response(
            {
                "order_no": order.order_no,
                "items_amount": f"{order.items_amount:.2f}",
                "coupons": [
                    selectors.evaluation_payload(evaluation) for evaluation in result["evaluations"]
                ],
                "coupon": selectors.order_coupon_payload(order),
            }
        )
