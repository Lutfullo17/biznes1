from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib import messages

User = get_user_model()


def register_view(request):
    if request.method == 'POST':
        username = request.POST.get("username")
        password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")
        if not username or not password:
            messages.error(request, "Barcha maydonlarni to'ldiring.")
            return redirect('register')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username band.")
            return redirect('register')

        if password != confirm_password:
            messages.error(request, 'Parollar mos emas.')
            return redirect('register')
        if len(password) < 6:
            messages.error(request, "Parol kamida 6 ta belgidan iborat bo'lsin.")
            return redirect('register')

        user = User.objects.create_user(username=username, password=password)
        user.is_admin = False
        user.save(update_fields=['is_admin'])
        login(request, user)
        request.session['current_role'] = 'seller'
        return redirect("dashboard")

    return render(request, 'users/register.html')


def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)

        if user:
            login(request, user)
            request.session['current_role'] = 'admin' if user.is_admin else 'seller'
            return redirect("dashboard")
        else:
            messages.error(request, "Login yoki parol noto'g'ri.")

    return render(request, "users/login.html")


@login_required
def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def switch_to_seller(request):
    request.session['current_role'] = 'seller'
    messages.success(request, "Sotuvchi paneliga o'tdingiz.")
    return redirect('dashboard')


@login_required
def switch_to_admin(request):
    if not request.user.is_admin:
        messages.error(request, "Sizda admin huquqi yo'q.")
        return redirect('dashboard')

    if request.method == 'POST':
        password = request.POST.get('password', '')
        user = authenticate(username=request.user.username, password=password)
        if user is None:
            messages.error(request, "Parol noto'g'ri.")
            return render(request, 'users/switch_admin.html')
        request.session['current_role'] = 'admin'
        messages.success(request, "Admin paneliga o'tdingiz.")
        nxt = request.session.pop('next_after_admin', None)
        return redirect(nxt or 'dashboard')

    return render(request, 'users/switch_admin.html')
