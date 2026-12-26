from django.db import migrations


def clear_demo_home_seo_title(apps, schema_editor):
    Page = apps.get_model("cms", "Page")
    Page.objects.using(schema_editor.connection.alias).filter(
        kind="home", seo_title="Nutella® enjoy every bit"
    ).update(seo_title="")


class Migration(migrations.Migration):
    dependencies = [("cms", "0005_hero_optional")]

    operations = [migrations.RunPython(clear_demo_home_seo_title, migrations.RunPython.noop)]
