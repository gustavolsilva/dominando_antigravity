import hashlib
from decimal import Decimal

from django.db import models


class TransactionKind(models.TextChoices):
    EXPENSE = 'expense', 'Despesa'
    INCOME = 'income', 'Receita'


class TransactionSource(models.TextChoices):
    MANUAL = 'manual', 'Manual'
    CSV = 'csv', 'CSV'


class Category(models.Model):
    """Categoria de despesa ou receita para agrupamento e análise."""

    name = models.CharField('Nome', max_length=80)
    kind = models.CharField(
        'Tipo',
        max_length=10,
        choices=TransactionKind.choices,
        default=TransactionKind.EXPENSE,
    )
    color = models.CharField('Cor', max_length=7, default='#3b82f6')

    class Meta:
        verbose_name = 'Categoria'
        verbose_name_plural = 'Categorias'
        ordering = ['kind', 'name']
        unique_together = ('name', 'kind')

    def __str__(self) -> str:
        return f'{self.name} ({self.get_kind_display()})'


class CategorizationRule(models.Model):
    """Regra simples por palavra-chave para auto-categorização de lançamentos."""

    keyword = models.CharField('Palavra-chave', max_length=120)
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='rules',
        verbose_name='Categoria',
    )
    priority = models.PositiveIntegerField(
        'Prioridade',
        default=10,
        help_text='Menor número tem maior prioridade.',
    )

    class Meta:
        verbose_name = 'Regra de Categorização'
        verbose_name_plural = 'Regras de Categorização'
        ordering = ['priority', 'id']

    def __str__(self) -> str:
        return f'"{self.keyword}" → {self.category.name}'


class Transaction(models.Model):
    """Lançamento financeiro (despesa ou receita)."""

    date = models.DateField('Data', db_index=True)
    description = models.CharField('Descrição', max_length=255)
    amount = models.DecimalField('Valor', max_digits=12, decimal_places=2)
    kind = models.CharField(
        'Tipo',
        max_length=10,
        choices=TransactionKind.choices,
        default=TransactionKind.EXPENSE,
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transactions',
        verbose_name='Categoria',
    )
    source = models.CharField(
        'Origem',
        max_length=10,
        choices=TransactionSource.choices,
        default=TransactionSource.MANUAL,
    )
    dedup_hash = models.CharField(
        'Hash de Deduplicação',
        max_length=64,
        unique=True,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField('Criado em', auto_now_add=True)

    class Meta:
        verbose_name = 'Lançamento'
        verbose_name_plural = 'Lançamentos'
        ordering = ['-date', '-id']

    def __str__(self) -> str:
        return f'{self.date} | {self.description} | R$ {self.amount}'

    @staticmethod
    def compute_dedup_hash(
        tx_date,
        description: str,
        amount: Decimal,
        kind: str,
    ) -> str:
        """Gera hash determinístico para identificar lançamentos duplicados na importação CSV."""
        normalized_desc = ' '.join(description.strip().lower().split())
        payload = f'{tx_date.isoformat()}|{normalized_desc}|{Decimal(amount):.2f}|{kind}'
        return hashlib.sha256(payload.encode('utf-8')).hexdigest()
