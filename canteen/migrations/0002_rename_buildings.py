from django.db import migrations


def rename_buildings(apps, schema_editor):
    canteens = apps.get_model("canteen", "Canteen").objects.using(schema_editor.connection.alias)
    canteens.filter(building="Корпус 1").update(building="Главный корпус «А»")
    canteens.filter(building="Корпус 2").update(building="Корпус «НО»")


class Migration(migrations.Migration):
    dependencies = [("canteen", "0001_initial")]
    operations = [migrations.RunPython(rename_buildings)]
