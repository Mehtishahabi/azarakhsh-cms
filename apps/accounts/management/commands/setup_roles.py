from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import Role
from apps.accounts.permissions import ROLE_DEFINITIONS, permission_codenames_for


def sync_roles(stdout=None):
    created = 0
    for key, (title, description, spec) in ROLE_DEFINITIONS.items():
        group, _ = Group.objects.get_or_create(name=title)
        role, was_created = Role.objects.get_or_create(group=group, defaults={"title": title, "description": description, "is_system": True})
        created += was_created
        if was_created:
            # Only seed permissions for new roles; never overwrite admin customizations.
            perms = []
            for full in permission_codenames_for(spec):
                app_label, codename = full.split(".")
                perm = Permission.objects.filter(content_type__app_label=app_label, codename=codename).first()
                if perm:
                    perms.append(perm)
                elif stdout:
                    stdout.write(f"  missing permission {full}")
            group.permissions.set(perms)
    return created


class Command(BaseCommand):
    help = "Create default roles (idempotent: existing roles are left untouched)."

    @transaction.atomic
    def handle(self, *args, **options):
        created = sync_roles(self.stdout)
        self.stdout.write(self.style.SUCCESS(f"Roles ready ({created} created)."))
