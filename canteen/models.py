from django.conf import settings
from django.db import models

TAKEAWAY_FEE = 15


class Canteen(models.Model):
    name = models.CharField("Название", max_length=80)
    building = models.CharField("Корпус", max_length=80)

    class Meta:
        verbose_name = "столовая"
        verbose_name_plural = "столовые"

    def __str__(self):
        return self.name


class Category(models.Model):
    canteen = models.ForeignKey(Canteen, on_delete=models.CASCADE, verbose_name="Столовая")
    name = models.CharField("Название", max_length=80)

    class Meta:
        verbose_name = "категория"
        verbose_name_plural = "категории"
        unique_together = ("canteen", "name")

    def __str__(self):
        return self.name


class Dish(models.Model):
    canteen = models.ForeignKey(Canteen, on_delete=models.CASCADE, verbose_name="Столовая")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name="Категория")
    name = models.CharField("Название", max_length=100)
    description = models.CharField("Описание", max_length=250)
    price = models.PositiveIntegerField("Цена, ₽")
    stock = models.PositiveIntegerField("Остаток, порций")
    stopped = models.BooleanField("В стоп-листе", default=False)
    archived = models.BooleanField("Снято с меню", default=False)

    class Meta:
        verbose_name = "блюдо"
        verbose_name_plural = "блюда"

    def __str__(self):
        return self.name


class PickupSlot(models.Model):
    canteen = models.ForeignKey(Canteen, on_delete=models.CASCADE, verbose_name="Столовая")
    start = models.TimeField("Начало интервала")
    enabled = models.BooleanField("Доступен", default=True)

    class Meta:
        verbose_name = "интервал выдачи"
        verbose_name_plural = "интервалы выдачи"
        unique_together = ("canteen", "start")

    def __str__(self):
        return f"{self.canteen} · {self.start:%H:%M}"


class StudentProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="student_profile", on_delete=models.CASCADE)
    name = models.CharField("Имя", max_length=70)
    study_group = models.CharField("Группа", max_length=28)

    class Meta:
        verbose_name = "профиль студента"
        verbose_name_plural = "профили студентов"

    def __str__(self):
        return f"{self.name}, {self.study_group}"


class StaffProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="workplace", on_delete=models.CASCADE)
    canteen = models.ForeignKey(Canteen, on_delete=models.PROTECT, verbose_name="Столовая")

    class Meta:
        verbose_name = "сотрудник"
        verbose_name_plural = "сотрудники"

    def __str__(self):
        return self.user.username


class Order(models.Model):
    STATES = [
        ("paid", "Оплачен"), ("cooking", "Готовится"), ("ready", "Готов к выдаче"),
        ("done", "Выдан"), ("refunded", "Возврат"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    canteen = models.ForeignKey(Canteen, on_delete=models.PROTECT)
    recipient = models.CharField("Имя и группа", max_length=100, blank=True)
    method = models.CharField("Учебная оплата", max_length=4, choices=[("sbp", "СБП"), ("card", "Карта")], blank=True)
    token = models.UUIDField("Ключ оформления")
    status = models.CharField("Статус", max_length=12, choices=STATES, default="paid")
    slot = models.DateTimeField("Время выдачи")
    takeaway = models.BooleanField("С собой", default=False)
    packaging = models.PositiveIntegerField("Упаковка, ₽", default=0)
    comment = models.CharField("Комментарий", max_length=300, blank=True)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "заказ"
        verbose_name_plural = "заказы"
        unique_together = ("user", "token")

    @property
    def total(self):
        if self.status == "refunded":
            return 0
        return self.packaging + sum(i.price * i.quantity - i.discount for i in self.items.all() if not i.refunded)

    def __str__(self):
        return f"Заказ №{self.pk}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    dish = models.ForeignKey(Dish, on_delete=models.PROTECT)
    name = models.CharField("Блюдо при покупке", max_length=100)
    price = models.PositiveIntegerField("Цена при покупке, ₽")
    quantity = models.PositiveIntegerField("Порций")
    discount = models.PositiveIntegerField("Скидка за все порции, ₽", default=0)
    refunded = models.BooleanField("Возвращено", default=False)

    class Meta:
        verbose_name = "позиция заказа"
        verbose_name_plural = "позиции заказа"
