from rest_framework.permissions import SAFE_METHODS, BasePermission


class RolePermission(BasePermission):
    """Checks the user's role on every request.

    Each view lists who may read and who may write, for example:
        read_roles = ("admin", "teacher")
        write_roles = ("admin",)
    A view that lists nobody lets nobody in.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if getattr(request.user, "must_change_password", False):
            self.message = "Choose your own password first."
            return False
        name = "read_roles" if request.method in SAFE_METHODS else "write_roles"
        return request.user.role in getattr(view, name, ())
