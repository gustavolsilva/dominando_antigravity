from django.contrib import admin

from .models import CategorizationRule, Category, Transaction


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'kind', 'color')
    list_filter = ('kind',)
    search_fields = ('name',)


@admin.register(CategorizationRule)
class CategorizationRuleAdmin(admin.ModelAdmin):
    list_display = ('keyword', 'category', 'priority')
    list_filter = ('category__kind',)
    search_fields = ('keyword', 'category__name')


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('date', 'description', 'kind', 'amount', 'category', 'source')
    list_filter = ('kind', 'source', 'category')
    search_fields = ('description',)
    date_hierarchy = 'date'
