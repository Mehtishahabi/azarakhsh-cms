"""Publishing workflow transitions with permission checks and audit logging."""
from django.core.exceptions import PermissionDenied, ValidationError

from apps.accounts.permissions import can
from apps.audit.models import AuditLog, log
from apps.core.models import Status

# action -> (allowed source statuses, target status, required module action, audit action, label)
TRANSITIONS = {
    "submit": ({Status.DRAFT, Status.ARCHIVED}, Status.PENDING, "edit", AuditLog.Action.STATUS, "ارسال برای بررسی"),
    "approve": ({Status.PENDING}, Status.APPROVED, "approve", AuditLog.Action.STATUS, "تأیید"),
    "reject": ({Status.PENDING, Status.APPROVED}, Status.DRAFT, "approve", AuditLog.Action.STATUS, "بازگشت به پیش‌نویس"),
    "publish": ({Status.DRAFT, Status.PENDING, Status.APPROVED, Status.ARCHIVED, Status.PUBLISHED}, Status.PUBLISHED, "publish", AuditLog.Action.PUBLISH, "انتشار"),
    "unpublish": ({Status.PUBLISHED}, Status.DRAFT, "unpublish", AuditLog.Action.UNPUBLISH, "لغو انتشار"),
    "archive": ({Status.DRAFT, Status.PENDING, Status.APPROVED, Status.PUBLISHED}, Status.ARCHIVED, "unpublish", AuditLog.Action.STATUS, "بایگانی"),
}


def allowed_transitions(user, module, obj, extra_actions):
    out = []
    for key, (sources, _target, action, _a, label) in TRANSITIONS.items():
        if action not in ("edit",) and action not in extra_actions:
            continue
        if obj.status in sources and can(user, module, action):
            if key == "publish" and obj.status == Status.PUBLISHED and not getattr(obj, "has_unpublished_changes", False):
                continue
            out.append((key, label))
    return out


def apply_transition(request, module, obj, key, extra_actions):
    if key not in TRANSITIONS:
        raise ValidationError("عملیات نامعتبر است.")
    sources, target, action, audit_action, label = TRANSITIONS[key]
    if action != "edit" and action not in extra_actions:
        raise PermissionDenied
    if not can(request.user, module, action):
        raise PermissionDenied
    if obj.status not in sources:
        raise ValidationError("این تغییر وضعیت از وضعیت فعلی مجاز نیست.")
    before = obj.status
    if key == "publish":
        if hasattr(obj, "publish"):
            obj.publish(request.user)
        else:
            obj.mark_published()
            obj.updated_by = request.user
            obj.save()
    elif key == "unpublish" and hasattr(obj, "unpublish"):
        obj.unpublish(request.user)
    else:
        obj.status = target
        obj.updated_by = request.user
        obj.save()
    log(request, audit_action, obj, {"status": {"from": before, "to": obj.status}})
    return label


def can_edit_object(user, module, obj, extra_actions):
    """Users without publish rights may not alter live content of non-snapshot models."""
    if not can(user, module, "edit"):
        return False
    if getattr(obj, "status", None) == Status.PUBLISHED and "publish" in extra_actions and not hasattr(obj, "published_sections"):
        return can(user, module, "publish")
    return True
