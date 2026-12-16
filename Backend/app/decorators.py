
from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def roles_required(*allowed_roles):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped_view(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)

            if current_user.role is None:
                abort(403)

            user_role = current_user.role.role_name

            if user_role not in allowed_roles:
                abort(403)

            return view_function(*args, **kwargs)

        return login_required(wrapped_view)

    return decorator
