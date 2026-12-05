from datetime import time

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from canteen.models import Canteen, Category, Dish, PickupSlot, StaffProfile

# Названия, описания и цены из исходного макета.
MENU = [
    ("Первые блюда", "Борщ со сметаной", "Классический наваристый борщ с говядиной и зеленью (300 мл)", 140),
    ("Первые блюда", "Суп-лапша куриная", "Лёгкий бульон с домашней лапшой и куриным филе (300 мл)", 120),
    ("Вторые блюда и гарниры", "Котлета по-домашнему", "Сочная котлета из свинины и говядины на пару (120 г)", 150),
    ("Вторые блюда и гарниры", "Картофельное пюре", "Нежное пюре на молоке со сливочным маслом (200 г)", 90),
    ("Вторые блюда и гарниры", "Гречка рассыпчатая", "Отварная гречневая крупа с маслом (200 г)", 80),
    ("Вторые блюда и гарниры", "Гуляш из говядины", "Тушёная говядина в томатной подливе (150 г)", 190),
    ("Салаты и напитки", "Винегрет овощной", "Свёкла, картофель, морковь, солёный огурец, масло (150 г)", 85),
    ("Салаты и напитки", "Компот из сухофруктов", "Охлаждённый домашний компот (250 мл)", 50),
]


class Command(BaseCommand):
    help = "Добавляет учебные столовые и аккаунты для защиты"

    @transaction.atomic
    def handle(self, *args, **options):
        points = []
        menus = [range(8), (0, 2, 3, 7), (1, 4, 5, 7), (0, 3, 6, 7), (1, 2, 4, 6, 7)]
        for number, indices in enumerate(menus, start=1):
            building = "Главный корпус «А»" if number <= 3 else "Корпус «НО»"
            point, _ = Canteen.objects.get_or_create(name=f"Столовая №{number}", building=building)
            points.append(point)
            for index in indices:
                group, name, description, price = MENU[index]
                category, _ = Category.objects.get_or_create(canteen=point, name=group)
                Dish.objects.get_or_create(canteen=point, name=name, defaults={
                    "category": category, "description": description, "price": price, "stock": 30,
                })
            for hour in range(11, 16):
                for minute in (0, 15, 30, 45):
                    PickupSlot.objects.get_or_create(canteen=point, start=time(hour, minute))

        for role in ("student", "kitchen", "manager", "admin"):
            email = f"{role}@demo.test"
            if not User.objects.filter(username=email).exists():
                user = User.objects.create_user(email, email, "Stolovaya123!",
                                                is_staff=role in ("manager", "admin"), is_superuser=role == "admin")
                if role in ("kitchen", "manager"):
                    StaffProfile.objects.create(user=user, canteen=points[0])
        self.stdout.write(self.style.SUCCESS("Демонстрационные данные готовы. Аккаунты перечислены в README.md."))
