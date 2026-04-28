from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages


def _current_role(request):
    if not request.user.is_authenticated:
        return None
    return request.session.get('current_role') or ('admin' if request.user.is_admin else 'seller')


def admin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not request.user.is_admin:
            messages.error(request, "Bu sahifa faqat admin uchun.")
            return redirect('dashboard')
        if _current_role(request) != 'admin':
            request.session['next_after_admin'] = request.get_full_path()
            return redirect('switch_to_admin')
        return view_func(request, *args, **kwargs)
    return _wrapped


def seller_or_admin(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return _wrapped
