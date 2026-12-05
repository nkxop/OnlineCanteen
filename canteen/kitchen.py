"""Очередь выдачи, стоп-лист и учебные возвраты."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .models import Dish, Order, OrderItem, StaffProfile


NEXT_STATUS = {"paid": "cooking", "cooking": "ready", "ready": "done"}


def kitchen_scope(user, queryset, field="canteen_id"):
    """Ограничение применяется и к спискам, и к отдельным действиям."""
    if user.is_superuser:
        return queryset
    try:
        canteen_id = user.workplace.canteen_id
    except StaffProfile.DoesNotExist:
        raise PermissionDenied
    return queryset.filter(**{field: canteen_id})


@login_required
@require_GET
def kitchen(request):
    orders = kitchen_scope(request.user, Order.objects.all()).select_related(
        "canteen"
    ).prefetch_related("items")
    dishes = kitchen_scope(request.user, Dish.objects.filter(archived=False))
    return render(request, "kitchen.html", {
        "queue": orders.filter(status__in=NEXT_STATUS).order_by("slot", "id"),
        "recent": orders.filter(status__in=["done", "refunded"]).order_by("-slot", "-id")[:20],
        "dishes": dishes.select_related("canteen").order_by("canteen_id", "category_id", "name"),
    })


@login_required
@require_POST
@transaction.atomic
def advance(request, pk):
    order = get_object_or_404(kitchen_scope(request.user, Order.objects.all()), pk=pk)
    # Два повара могут одновременно нажать одну и ту же кнопку.
    if order.status not in NEXT_STATUS or request.POST.get("current") != order.status:
        messages.info(request, "Статус заказа уже изменился. Проверьте очередь.")
    else:
        order.status = NEXT_STATUS[order.status]
        order.save(update_fields=["status"])
        messages.success(request, f"Заказ №{pk} · {order.get_status_display()}")
    return redirect("/kitchen/")


@login_required
@require_POST
def stop(request, pk):
    dish = get_object_or_404(kitchen_scope(request.user, Dish.objects.all()), pk=pk, archived=False)
    action = request.POST.get("stopped")
    if action in {"yes", "no"}:
        dish.stopped = action == "yes"
        dish.save(update_fields=["stopped"])
        messages.success(request, f"{dish.name} · стоп-лист обновлён.")
    return redirect("/kitchen/#availability")


@login_required
@require_POST
@transaction.atomic
def refund_item(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied
    items = kitchen_scope(request.user, OrderItem.objects.select_related("order"), "order__canteen_id")
    item = get_object_or_404(items, pk=pk)
    order = item.order
    if item.refunded or order.status not in NEXT_STATUS:
        messages.info(request, "Возврат недоступен. Проверьте текущее состояние заказа.")
        return redirect("/kitchen/")
    item.refunded = True
    item.save(update_fields=["refunded"])
    Dish.objects.filter(pk=item.dish_id).update(stock=F("stock") + item.quantity)
    if not order.items.filter(refunded=False).exists():
        order.status = "refunded"
        order.save(update_fields=["status"])
    messages.success(request, f"Заказ №{order.pk} · учебный возврат за «{item.name}» оформлен.")
    return redirect("/kitchen/")
