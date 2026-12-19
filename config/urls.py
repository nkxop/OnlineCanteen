from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from canteen import kitchen, views

urlpatterns = [
    path("", views.menu, name="menu"),
    path("login/", LoginView.as_view(template_name="login.html", authentication_form=views.LoginForm), name="login"),
    path("register/", views.register, name="register"),
    path("profile/", views.profile, name="profile"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("checkout/", views.checkout, name="checkout"),
    path("orders/", views.orders, name="orders"),
    path("orders/<int:pk>/cancel/", views.cancel, name="cancel"),
    path("kitchen/", kitchen.kitchen, name="kitchen"),
    path("kitchen/orders/<int:pk>/advance/", kitchen.advance, name="advance"),
    path("kitchen/dishes/<int:pk>/stop/", kitchen.stop, name="stop"),
    path("kitchen/items/<int:pk>/refund/", kitchen.refund_item, name="refund_item"),
    path("admin/", admin.site.urls),
]
