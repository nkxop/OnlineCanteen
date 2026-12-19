"""Сквозные сценарии через реальные маршруты и отдельную тестовую базу."""
import json
from datetime import timedelta

from django.utils import timezone

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase

from .models import Canteen, Dish, Order, StudentProfile


class CanteenFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.student = User.objects.get(username="student@demo.test")
        cls.cook = User.objects.get(username="kitchen@demo.test")
        cls.manager = User.objects.get(username="manager@demo.test")

    def setUp(self):
        self.client.force_login(self.student)
        self.point = Canteen.objects.get(name="Столовая №1")
        self.soup = Dish.objects.get(canteen=self.point, name="Борщ со сметаной")
        self.drink = Dish.objects.get(canteen=self.point, name="Компот из сухофруктов")
        menu = self.client.get("/", {"canteen": self.point.pk})
        self.assertEqual(menu.status_code, 200)
        self.data = {"canteen": self.point.pk, "token": menu.context["checkout_token"],
                     "day": menu.context["tomorrow"].isoformat(), "slot": "13:07", "takeaway": "on",
                     "cart": json.dumps({self.soup.pk: 1, self.drink.pk: 1})}

    def buy(self):
        self.assertRedirects(self.client.post("/checkout/", self.data), "/orders/")
        return Order.objects.get()

    def test_price_duplicate_submission_and_pickup(self):
        order = self.buy()
        self.buy()
        self.assertEqual(order.total, 205)
        self.assertEqual(timezone.localtime(order.slot).strftime("%H:%M"), "13:07")
        self.assertContains(self.client.get("/orders/"), "13:07")
        self.assertContains(self.client.get("/orders/"), "Никола, БПИ2503")
        self.soup.refresh_from_db()
        self.assertEqual(self.soup.stock, 29)
        Dish.objects.filter(pk=self.soup.pk).update(price=180)
        self.assertEqual(order.total, 205)
        self.client.force_login(self.cook)
        queue = self.client.get("/kitchen/")
        self.assertContains(queue, f"№{order.pk}")
        self.assertContains(queue, "13:07")
        self.assertContains(queue, "Никола, БПИ2503")
        for current, target in [("paid", "cooking"), ("cooking", "ready"), ("ready", "done")]:
            for _ in range(2):
                self.client.post(f"/kitchen/orders/{order.pk}/advance/", {"current": current})
            order.refresh_from_db()
            self.assertEqual(order.status, target)
            if current == "paid":
                student_client = Client()
                student_client.force_login(self.student)
                student_client.post(f"/orders/{order.pk}/cancel/")
                order.refresh_from_db()
                self.assertEqual(order.status, "cooking")

    def test_rollback_if_drink_unavailable(self):
        for changes in ({"stock": 0}, {"stock": 30, "stopped": True}):
            Dish.objects.filter(pk=self.drink.pk).update(**changes)
            self.client.post("/checkout/", self.data)
            self.assertFalse(Order.objects.exists())
            self.soup.refresh_from_db()
            self.assertEqual(self.soup.stock, 30)

    def test_bad_inputs_and_cross_canteen(self):
        other = Dish.objects.exclude(canteen=self.point).first()
        today = timezone.localdate()
        for field, value in [("day", (today - timedelta(days=1)).isoformat()),
                             ("day", (today + timedelta(days=2)).isoformat()),
                             ("slot", "25:00"), ("slot", ""), ("cart", json.dumps({other.pk: 1})), ("cart", "[]"),
                             ("cart", json.dumps({self.soup.pk: -1})), ("slot", "2000-01-01")]:
            self.client.post("/checkout/", {**self.data, field: value})
            self.assertFalse(Order.objects.exists())

    def test_partial_refund_then_cancel(self):
        order = self.buy()
        self.client.force_login(self.manager)
        item = order.items.get(dish=self.drink)
        for _ in range(2):
            self.client.post(f"/kitchen/items/{item.pk}/refund/")
        self.assertEqual(order.total, 155)
        self.client.force_login(self.student)
        for _ in range(2):
            self.client.post(f"/orders/{order.pk}/cancel/")
        order.refresh_from_db()
        self.assertEqual((order.status, order.total), ("refunded", 0))
        self.soup.refresh_from_db()
        self.drink.refresh_from_db()
        self.assertEqual((self.soup.stock, self.drink.stock), (30, 30))

    def test_scope(self):
        order = self.buy()
        self.assertEqual(self.client.get("/kitchen/").status_code, 403)
        other = User.objects.create_user("other@demo.test")
        self.client.force_login(other)
        self.assertEqual(self.client.post(f"/orders/{order.pk}/cancel/").status_code, 404)
        self.assertFalse(self.client.get("/orders/").context["orders"].exists())
        self.client.force_login(self.cook)
        dish = Dish.objects.exclude(canteen=self.point).first()
        self.assertEqual(self.client.post(f"/kitchen/dishes/{dish.pk}/stop/", {"stopped": "yes"}).status_code, 404)

    def test_registration_and_login(self):
        self.client.logout()
        password = "CanteenStudent23!"
        data = {"username": "New@demo.test", "password1": password, "password2": password}
        response = self.client.post("/register/", {**data, "name": "  Анна  ", "study_group": " бпи2502 "})
        self.assertRedirects(response, "/")
        self.assertFalse(User.objects.get(username="new@demo.test").is_staff)
        self.client.post("/logout/")
        self.assertRedirects(self.client.post("/login/", {"username": "NEW@demo.test", "password": password}), "/")
        self.assertContains(self.client.get("/"), "Анна, БПИ2502")
        self.assertEqual(self.buy().recipient, "Анна, БПИ2502")
        self.assertNotContains(self.client.get("/orders/"), "Никола")

    def test_registration_requires_name_and_group(self):
        self.client.logout()
        password = "CanteenStudent23!"
        data = {"username": "empty@demo.test", "password1": password, "password2": password}
        for name, group in [(" ", "БПИ2503"), ("Анна", ""), ("А" * 71, "БПИ2503"), ("Анна", "Б" * 29)]:
            response = self.client.post("/register/", {**data, "name": name, "study_group": group})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(User.objects.filter(username=data["username"]).exists())

    def test_existing_account_completes_profile_once(self):
        self.client.logout()
        self.assertRedirects(self.client.get("/profile/"), "/login/?next=/profile/")
        user = User.objects.create_user("existing@demo.test")
        self.client.force_login(user)
        menu = self.client.get("/")
        self.assertContains(menu, "Заполнить профиль")
        self.assertNotContains(menu, 'id="pay"')
        self.client.post("/checkout/", {**self.data, "recipient": "Чужое имя"})
        self.assertFalse(Order.objects.exists())
        url = f"/profile/?canteen={self.point.pk}"
        response = self.client.post(url, {"name": "Алиса", "study_group": "бпи2501"})
        self.assertRedirects(response, f"/?canteen={self.point.pk}#order")
        self.client.post(url, {"name": "Другое имя", "study_group": "БПИ2502"})
        self.assertEqual(str(StudentProfile.objects.get(user=user)), "Алиса, БПИ2501")
        self.assertNotContains(self.client.get("/"), 'name="recipient"')
        self.assertEqual(self.buy().recipient, "Алиса, БПИ2501")

    def test_combo_discount_refund_and_payment(self):
        main = Dish.objects.get(canteen=self.point, name="Котлета пожарская с пюре")
        self.data.update(cart=json.dumps({self.soup.pk: 2, main.pk: 2, self.drink.pk: 2}),
                         method="card", recipient="Иван", expected="655")
        order = self.buy()
        self.assertEqual((order.total, order.method, order.recipient), (655, "card", "Никола, БПИ2503"))
        self.assertContains(self.client.get("/orders/"), "Никола, БПИ2503")
        item = order.items.get(dish=main)
        self.assertEqual(item.discount, 120)
        self.client.force_login(self.manager)
        self.client.post(f"/kitchen/items/{item.pk}/refund/")
        self.assertEqual(order.total, 395)
        main.refresh_from_db()
        self.assertEqual(main.stock, 30)

    def test_price_change_requires_confirmation(self):
        self.data.update(expected="205", method="sbp")
        Dish.objects.filter(pk=self.drink.pk).update(price=80)
        self.client.post("/checkout/", self.data)
        self.assertFalse(Order.objects.exists())
        self.soup.refresh_from_db()
        self.assertEqual(self.soup.stock, 30)
