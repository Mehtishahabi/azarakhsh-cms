import getpass
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = (
        "Create the initial Super Administrator. Password is read interactively, or from the "
        "ADMIN_PASSWORD environment variable for automated deployments. No default password exists."
    )

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--email", required=True)
        parser.add_argument("--noinput", action="store_true", help="Read password from ADMIN_PASSWORD")

    def handle(self, *args, username, email, noinput, **options):
        User = get_user_model()
        if User.objects.filter(username=username).exists():
            raise CommandError("User already exists.")
        if noinput:
            password = os.environ.get("ADMIN_PASSWORD", "")
            if not password:
                raise CommandError("ADMIN_PASSWORD is not set.")
        else:
            password = getpass.getpass("Password: ")
            if password != getpass.getpass("Password (again): "):
                raise CommandError("Passwords do not match.")
        user = User(username=username, email=email, is_staff=True, is_superuser=True)
        try:
            validate_password(password, user)
        except ValidationError as e:
            raise CommandError(" ".join(e.messages))
        user.set_password(password)
        user.save()
        group = Group.objects.filter(name="Super Administrator").first()
        if group:
            user.groups.add(group)
        self.stdout.write(self.style.SUCCESS(f"Super Administrator '{username}' created."))
