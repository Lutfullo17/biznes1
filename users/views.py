from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib import messages
from django.contrib.auth import get_user_model
User = get_user_model()


def register_view(request):
    if request.method == 'POST':
        username = request.POST.get("username")
        password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")
        if not username or not password:
            messages.error(request, "Barcha maydonlarni to‘ldiring")
            return redirect('register')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username band")
            return redirect('register')

        if password != confirm_password:
            messages.error(request, 'Parollar mos emas')
            return redirect('register')
        if len(password) < 6:
            messages.error(request, "Parol kamida 6 ta belgidan iborat bo‘lsin")
            return redirect('register')

        user = User.objects.create_user(
            username=username,
            password=password
        )
        login(request, user)
        return redirect("dashboard")

    return render(request, 'users/register.html')



def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)

        if user:
            login(request, user)
            return redirect("dashboard")
        else:
            messages.error(request, "Login yoki parol noto‘g‘ri")

    return render(request, "users/login.html")
