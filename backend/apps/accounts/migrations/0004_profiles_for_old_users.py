from django.db import migrations

from apps.core.slugs import free_slug


def make_profiles(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Profile = apps.get_model("accounts", "Profile")
    for user in User.objects.filter(profile=None).order_by("pk"):
        Profile.objects.create(
            user=user, slug=free_slug(Profile, user.username), display_name=user.username, created_by=user
        )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_profile")]

    operations = [migrations.RunPython(make_profiles, migrations.RunPython.noop)]
