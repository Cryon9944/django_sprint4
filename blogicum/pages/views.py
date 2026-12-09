from django.shortcuts import render
from django.views.generic import TemplateView


class AboutView(TemplateView):
    """Статичная страница «О проекте»."""

    template_name = 'pages/about.html'


class RulesView(TemplateView):
    """Статичная страница «Наши правила»."""

    template_name = 'pages/rules.html'


def page_not_found(request, exception):
    """Обработчик ошибки 404: отдаёт страницу pages/404.html."""
    return render(request, 'pages/404.html', status=404)


def csrf_failure(request, reason=''):
    """Обработчик ошибки проверки CSRF-токена: страница pages/403csrf.html."""
    return render(request, 'pages/403csrf.html', status=403)


def server_error(request):
    """Обработчик ошибки 500: отдаёт страницу pages/500.html."""
    return render(request, 'pages/500.html', status=500)
