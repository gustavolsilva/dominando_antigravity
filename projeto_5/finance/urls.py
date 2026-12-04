from django.urls import path

from . import views

app_name = 'finance'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('transactions/', views.transaction_list, name='transaction_list'),
    path(
        'transactions/<int:pk>/category/',
        views.transaction_update_category,
        name='transaction_update_category',
    ),
    path('transactions/<int:pk>/edit/', views.transaction_edit, name='transaction_edit'),
    path('transactions/<int:pk>/delete/', views.transaction_delete, name='transaction_delete'),
    path('import/', views.csv_import, name='csv_import'),
    path('categories/', views.categories_and_rules, name='categories_and_rules'),
]

