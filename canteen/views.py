"""Страницы студента и оформление учебного заказа."""
import json
import uuid
from datetime import datetime, timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST, require_http_methods

from .offers import offers_for
from .models import Canteen, Dish, Order, OrderItem, StudentProfile, TAKEAWAY_FEE


class LoginForm(AuthenticationForm):
    username = forms.EmailField(label="Электронная почта")

    def clean_username(self):
        return self.cleaned_data["username"].lower()


class ProfileForm(forms.Form):
    name = forms.CharField(label="Имя", max_length=70)
    study_group = forms.CharField(label="Группа", max_length=28, help_text="Например, БПИ2503")

    def clean_study_group(self):
        group = self.cleaned_data["study_group"].upper()
        if len(group) > 28:
            raise forms.ValidationError("Укажите группу длиной до 28 символов.")
        return group

    def create_profile(self, user):
        StudentProfile.objects.get_or_create(user=user, defaults={
            "name": self.cleaned_data["name"], "study_group": self.cleaned_data["study_group"],
        })


class RegisterForm(UserCreationForm, ProfileForm):
    username = forms.EmailField(label="Электронная почта", max_length=150)

    class Meta:
        model = User
        fields = ("username", "name", "study_group")

    def clean_username(self):
        email = self.cleaned_data["username"].lower()
        if User.objects.filter(username=email).exists():
            raise forms.ValidationError("Этот адрес уже зарегистрирован.")
        return email

    def save(self, commit=True):
        self.instance.email = self.cleaned_data["username"]
        return super().save(commit=commit)


@require_http_methods(["GET", "POST"])
def register(request):
    form = RegisterForm(request.POST if request.method == "POST" else None)
    destination = request.POST.get("next") or request.GET.get("next", "")
    if form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
                form.create_profile(user)
        except IntegrityError:
            form.add_error("username", "Этот адрес уже зарегистрирован.")
        else:
            login(request, user)
            if url_has_allowed_host_and_scheme(destination, {request.get_host()}):
                return redirect(destination)
            return redirect("/")
    return render(request, "register.html", {"form": form, "next": destination})


@login_required
@require_http_methods(["GET", "POST"])
def profile(request):
    """Аккаунты, созданные до появления профилей, заполняют данные один раз."""
    canteen = request.GET.get("canteen", "")
    back = "/#order"
    if canteen.isascii() and canteen.isdecimal() and len(canteen) <= 9:
        back = f"/?canteen={canteen}#order"
    if hasattr(request.user, "student_profile"):
        return redirect(back)
    form = ProfileForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        form.create_profile(request.user)
        return redirect(back)
    return render(request, "profile.html", {"form": form, "back": back})


def pickup_datetime(data):
    now = timezone.localtime()
    value = data.get("slot", "")
    try:
        if "day" in data:
            local = datetime.strptime(f"{data['day']} {value}", "%Y-%m-%d %H:%M")
            pickup = timezone.make_aware(local)
        else:
            # Корзина, открытая до обновления, отправляет дату и время одним полем.
            pickup = timezone.localtime(datetime.fromisoformat(value))
    except (ValueError, OverflowError):
        raise ValueError("Укажите день и время получения в формате ЧЧ:ММ.") from None
    if pickup <= now:
        raise ValueError("Это время уже прошло. Укажите будущее время по Москве.")
    if pickup.date() > now.date() + timedelta(days=1) or pickup.second or pickup.microsecond:
        raise ValueError("Выберите сегодня или завтра и укажите часы и минуты.")
    return pickup


def menu(request):
    canteens = Canteen.objects.order_by("building", "pk")
    selected = canteens.first()
    choice = request.GET.get("canteen")
    if choice and choice.isascii() and choice.isdecimal() and len(choice) < 10:
        selected = get_object_or_404(canteens, pk=int(choice))
    dishes = Dish.objects.filter(canteen=selected, archived=False).select_related("category").order_by("category_id", "pk")
    today = timezone.localdate()
    return render(request, "menu.html", {
        "canteens": canteens, "selected": selected, "dishes": dishes,
        "offers": offers_for(dishes), "fee": TAKEAWAY_FEE,
        "today": today, "tomorrow": today + timedelta(days=1),
        "checkout_token": str(uuid.uuid4()),
    })


def cart_quantities(raw):
    try:
        items = json.loads(raw)
        if not isinstance(items, dict) or not 1 <= len(items) <= 100:
            raise ValueError
        quantities = {}
        for key, qty in items.items():
            if not key.isascii() or not key.isdecimal() or len(key) > 9 or str(int(key)) != key:
                raise ValueError
            if type(qty) is not int or not 1 <= qty <= 99:
                raise ValueError
            quantities[int(key)] = qty
        return quantities
    except (ValueError, TypeError, RecursionError):
        raise ValueError("Выберите от 1 до 99 порций каждого блюда.") from None


@transaction.atomic
def place_order(user, data, canteen, token):
    previous = Order.objects.filter(user=user, token=token).first()
    if previous:
        return previous
    quantities = cart_quantities(data.get("cart"))
    slot = pickup_datetime(data)
    comment = data.get("comment", "").strip()
    if len(comment) > 300:
        raise ValueError("Сократите комментарий до 300 символов.")
    dishes = list(Dish.objects.filter(canteen=canteen, pk__in=quantities, archived=False))
    if len(dishes) != len(quantities):
        raise ValueError("Меню изменилось. Проверьте состав корзины.")
    # В заказе остаётся копия данных аккаунта на момент покупки.
    profile = getattr(user, "student_profile", None)
    if not profile:
        raise ValueError("Перед оформлением укажите имя и группу в профиле.")
    recipient = str(profile)
    method = data.get("method", "")
    if method not in ("", "card", "sbp"):
        raise ValueError("Проверьте способ учебной оплаты.")
    discounts = {}
    for offer in offers_for(dishes):
        count = min(quantities[int(key)] for key in offer["ids"])
        discounts[offer["main"]] = count * offer["discount"]
    takeaway = data.get("takeaway") == "on"
    order = Order.objects.create(recipient=recipient, method=method, user=user, canteen=canteen, token=token, slot=slot,
                                 takeaway=takeaway, packaging=TAKEAWAY_FEE if takeaway else 0, comment=comment)
    for dish in dishes:
        count = quantities[dish.pk]
        if dish.stopped or dish.stock < count:
            raise ValueError(f"«{dish.name}» сейчас недоступно в таком количестве.")
        Dish.objects.filter(pk=dish.pk).update(stock=F("stock") - count)
        OrderItem.objects.create(order=order, dish=dish, name=dish.name, price=dish.price, quantity=count,
                                 discount=discounts.get(dish.pk, 0))
    if "expected" in data and str(order.total) != data["expected"]:
        raise ValueError("Стоимость заказа изменилась. Проверьте новую сумму и подтвердите заказ ещё раз.")
    return order


@login_required
@require_POST
def checkout(request):
    point = request.POST.get("canteen", "")
    if not point.isascii() or not point.isdecimal() or len(point) > 9:
        messages.error(request, "Выберите столовую для заказа.")
        return redirect("/")
    canteen = get_object_or_404(Canteen, pk=point)
    try:
        token = uuid.UUID(request.POST.get("token", ""))
    except ValueError:
        messages.error(request, "Обновите страницу перед оформлением.")
        return redirect(f"/?canteen={canteen.pk}#order")
    try:
        order = place_order(request.user, request.POST, canteen, token)
    except ValueError as error:
        messages.error(request, str(error))
        return redirect(f"/?canteen={canteen.pk}#order")
    request.session["completed_token"] = str(token)
    request.session["completed_id"] = order.pk
    messages.success(request, f"Заказ №{order.pk} принят. Учебная оплата подтверждена.")
    return redirect(reverse("orders"))


@login_required
def orders(request):
    history = Order.objects.filter(user=request.user).select_related("canteen").prefetch_related("items").order_by("-pk")
    return render(request, "orders.html", {"orders": history, "completed_id": request.session.pop("completed_id", None), "completed_token": request.session.pop("completed_token", "")})


@login_required
@require_POST
@transaction.atomic
def cancel(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    if order.status != "paid":
        messages.error(request, "Отменить заказ можно только до начала приготовления.")
    else:
        for item in order.items.filter(refunded=False):
            Dish.objects.filter(pk=item.dish_id).update(stock=F("stock") + item.quantity)
            item.refunded = True
            item.save(update_fields=["refunded"])
        order.status = "refunded"
        order.save(update_fields=["status"])
        messages.success(request, "Заказ отменён. Оформлен учебный возврат.")
    return redirect("orders")
