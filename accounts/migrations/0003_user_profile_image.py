import accounts.models
import accounts.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_user_interested_skills"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="profile_image",
            field=models.ImageField(
                blank=True,
                upload_to=accounts.models.profile_image_upload_path,
                validators=[accounts.validators.validate_profile_image],
            ),
        ),
    ]