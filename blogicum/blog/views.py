from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView

from .forms import CommentForm, PostForm, RegistrationForm, UserEditForm
from .models import Category, Comment, Post

User = get_user_model()

POSTS_PER_PAGE = 10

POST_RELATED_FIELDS = ('category', 'location', 'author')


def get_published_posts():
    """Возвращает публикации, доступные всем посетителям."""
    return (
        Post.objects.filter(
            is_published=True,
            pub_date__lte=timezone.now(),
            category__is_published=True,
        )
        .select_related(*POST_RELATED_FIELDS)
        .annotate(comment_count=Count('comments'))
    )


def paginate(request, queryset):
    """Разбивает queryset на страницы по POSTS_PER_PAGE публикаций."""
    paginator = Paginator(queryset, POSTS_PER_PAGE)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    """Главная страница с лентой последних публикаций."""
    page_obj = paginate(request, get_published_posts().order_by('-pub_date'))
    return render(request, 'blog/index.html', {'page_obj': page_obj})


def post_detail(request, post_id):
    """Страница отдельной публикации вместе с комментариями."""
    post = get_object_or_404(
        Post.objects.select_related(*POST_RELATED_FIELDS).annotate(
            comment_count=Count('comments'),
        ),
        pk=post_id,
    )
    is_hidden = (
        not post.is_published
        or post.pub_date > timezone.now()
        or post.category is None
        or not post.category.is_published
    )
    if is_hidden and request.user != post.author:
        raise Http404('Публикация не найдена')
    comments = post.comments.select_related('author').order_by('created_at')
    context = {
        'post': post,
        'comments': comments,
        'form': CommentForm(),
    }
    return render(request, 'blog/detail.html', context)


def category_posts(request, category_slug):
    """Страница категории с её опубликованными публикациями."""
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    page_obj = paginate(
        request,
        get_published_posts().filter(category=category).order_by('-pub_date'),
    )
    context = {
        'category': category,
        'page_obj': page_obj,
    }
    return render(request, 'blog/category.html', context)


def profile(request, username):
    """Страница пользователя с его публикациями."""
    author = get_object_or_404(User, username=username)
    posts = (
        Post.objects.filter(author=author)
        .select_related(*POST_RELATED_FIELDS)
        .annotate(comment_count=Count('comments'))
        .order_by('-pub_date')
    )
    if request.user != author:
        posts = posts.filter(
            is_published=True,
            pub_date__lte=timezone.now(),
        ).filter(
            Q(category__is_published=True) | Q(category__isnull=True),
        )
    context = {
        'profile': author,
        'page_obj': paginate(request, posts),
    }
    return render(request, 'blog/profile.html', context)


@login_required
def create_post(request):
    """Страница создания новой публикации."""
    form = PostForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    """Страница редактирования публикации, доступная её автору."""
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post.id)
    form = PostForm(
        request.POST or None,
        request.FILES or None,
        instance=post,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post.id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    """Страница подтверждения удаления публикации."""
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post.id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')
    return render(
        request,
        'blog/create.html',
        {'form': PostForm(instance=post)},
    )


@login_required
def add_comment(request, post_id):
    """Обрабатывает отправку формы нового комментария."""
    post = get_object_or_404(Post, pk=post_id)
    form = CommentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    return redirect('blog:post_detail', post_id=post.id)


@login_required
def edit_comment(request, post_id, comment_id):
    """Страница редактирования комментария, доступная его автору."""
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )
    if comment.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    form = CommentForm(request.POST or None, instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    context = {
        'form': form,
        'comment': comment,
    }
    return render(request, 'blog/comment.html', context)


@login_required
def delete_comment(request, post_id, comment_id):
    """Страница подтверждения удаления комментария."""
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )
    if comment.author != request.user:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})


@login_required
def edit_profile(request):
    """Страница редактирования профиля текущего пользователя."""
    form = UserEditForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


class RegistrationView(CreateView):
    """Страница регистрации нового пользователя."""

    form_class = RegistrationForm
    template_name = 'registration/registration_form.html'
    success_url = reverse_lazy('login')
