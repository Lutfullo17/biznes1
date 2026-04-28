def role_context(request):
    if not request.user.is_authenticated:
        return {'current_role': None, 'is_admin_user': False}
    is_admin_user = request.user.is_admin
    current_role = request.session.get('current_role') or ('admin' if is_admin_user else 'seller')
    return {
        'current_role': current_role,
        'is_admin_user': is_admin_user,
    }
