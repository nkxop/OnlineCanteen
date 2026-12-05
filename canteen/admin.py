"""Управление справочниками и сотрудниками в штатном интерфейсе Django."""

from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from .models import Canteen, Category, Dish, Order, OrderItem, PickupSlot, StaffProfile


User = get_user_model()
admin.site.site_header = "МТУСИ · Управление столовой"
admin.site.site_title = "Онлайн-столовая"
admin.site.index_title = "Управление"


def manager_canteen(user):
    return getattr(getattr(user, "workplace", None), "canteen_id", None)


class LocalAdmin(admin.ModelAdmin):
    """Заведующий видит и редактирует только записи своей точки."""

    def can_manage(self, request, obj=None):
        if request.user.is_superuser:
            return True
        point = manager_canteen(request.user)
        return bool(request.user.is_staff and point and (obj is None or obj.canteen_id == point))

    def has_module_permission(self, request):
        return self.can_manage(request)

    def has_view_permission(self, request, obj=None):
        return self.can_manage(request, obj)

    def has_change_permission(self, request, obj=None):
        return self.can_manage(request, obj)

    def has_add_permission(self, request):
        return self.can_manage(request)

    def has_delete_permission(self, request, obj=None):
        return self.can_manage(request, obj)

    def get_queryset(self, request):
        records = super().get_queryset(request)
        if request.user.is_superuser:
            return records
        return records.filter(canteen_id=manager_canteen(request.user))

    def get_readonly_fields(self, request, obj=None):
        # Перенос существующей записи может разорвать связь блюда с его категорией.
        return ("canteen",) if obj else ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            point = manager_canteen(request.user)
            if db_field.name == "canteen":
                kwargs["queryset"] = Canteen.objects.filter(pk=point)
            if db_field.name == "category":
                kwargs["queryset"] = Category.objects.filter(canteen_id=point)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Canteen)
class CanteenAdmin(admin.ModelAdmin):
    list_display = ("name", "building")


@admin.register(Category)
class CategoryAdmin(LocalAdmin):
    list_display = ("name", "canteen")


class DishForm(forms.ModelForm):
    class Meta:
        model = Dish
        fields = "__all__"

    def clean(self):
        values = super().clean()
        point = values.get("canteen") or getattr(self.instance, "canteen", None)
        category = values.get("category")
        if point and category and category.canteen_id != point.pk:
            self.add_error("category", "Выберите категорию этой столовой.")
        return values


@admin.register(Dish)
class DishAdmin(LocalAdmin):
    form = DishForm
    list_display = ("name", "canteen", "category", "price", "stock", "stopped", "archived")
    search_fields = ("name",)

    def save_model(self, request, obj, form, change):
        if change:
            # Сохраняем изменённые поля: параллельный заказ мог уменьшить остаток.
            fields = [name for name in form.changed_data if name in form.fields]
            if fields:
                obj.save(update_fields=fields)
        else:
            super().save_model(request, obj, form, change)


@admin.register(PickupSlot)
class PickupSlotAdmin(LocalAdmin):
    list_display = ("start", "canteen", "enabled")


class EmployeeForm(forms.ModelForm):
    active = forms.BooleanField(label="Разрешить вход", required=False, initial=True)

    class Meta:
        model = StaffProfile
        fields = ("canteen",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["active"] = self.instance.user.is_active


class NewEmployeeForm(EmployeeForm):
    email = forms.EmailField(label="Почта для входа", max_length=150)
    password = forms.CharField(label="Пароль сотрудника", widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(username__iexact=email).exists() or User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Эта почта уже занята.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        email = self.cleaned_data.get("email", "")
        validate_password(password, User(username=email, email=email))
        return password


@admin.register(StaffProfile)
class EmployeeAdmin(LocalAdmin):
    form = EmployeeForm
    list_display = ("user", "canteen", "account_active")

    @admin.display(boolean=True, description="Вход разрешён")
    def account_active(self, obj):
        return obj.user.is_active

    def get_queryset(self, request):
        records = super().get_queryset(request).select_related("user")
        if request.user.is_superuser:
            return records
        return records.filter(user__is_staff=False, user__is_superuser=False)

    def get_fields(self, request, obj=None):
        return ("user", "canteen", "active") if obj else ("email", "password", "canteen", "active")

    def get_readonly_fields(self, request, obj=None):
        return ("user", "canteen") if obj else ()

    def get_form(self, request, obj=None, **kwargs):
        kwargs["form"] = EmployeeForm if obj else NewEmployeeForm
        return super().get_form(request, obj, **kwargs)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        active = form.cleaned_data["active"]
        if change:
            obj.user.is_active = active
            obj.user.save(update_fields=["is_active"])
        else:
            email = form.cleaned_data["email"]
            obj.user = User.objects.create_user(
                username=email, email=email, password=form.cleaned_data["password"], is_active=active
            )
        super().save_model(request, obj, form, change)


class ReceiptLine(admin.TabularInline):
    model = OrderItem
    fields = ("name", "price", "quantity", "refunded")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser or (
            request.user.is_staff and obj and obj.canteen_id == manager_canteen(request.user)
        )

    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(LocalAdmin):
    list_display = ("id", "canteen", "slot", "status", "amount")
    fields = ("user", "canteen", "slot", "status", "takeaway", "comment", "created_at", "amount")
    inlines = (ReceiptLine,)
    ordering = ("-created_at",)

    @admin.display(description="Сумма, ₽")
    def amount(self, obj):
        return obj.total

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("canteen").prefetch_related("items")

    def get_readonly_fields(self, request, obj=None):
        return self.fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
