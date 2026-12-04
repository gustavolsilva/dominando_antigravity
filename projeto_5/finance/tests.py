from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import (
    CategorizationRule,
    Category,
    Transaction,
    TransactionKind,
    TransactionSource,
)
from .services.categorizer import apply_rules_to_uncategorized, suggest_category
from .services.csv_importer import (
    decode_csv_bytes,
    parse_amount_value,
    parse_csv_for_preview,
    parse_date_value,
)


class CategorizerServiceTests(TestCase):
    def setUp(self):
        self.cat_transport = Category.objects.create(
            name='Transporte', kind=TransactionKind.EXPENSE, color='#0ea5e9'
        )
        self.cat_food = Category.objects.create(
            name='Alimentação', kind=TransactionKind.EXPENSE, color='#f97316'
        )
        self.cat_salary = Category.objects.create(
            name='Salário', kind=TransactionKind.INCOME, color='#16a34a'
        )

    def test_suggest_category_respects_priority_and_kind(self):
        CategorizationRule.objects.create(
            keyword='uber', category=self.cat_transport, priority=5
        )
        CategorizationRule.objects.create(
            keyword='uber eats', category=self.cat_food, priority=1
        )

        self.assertEqual(
            suggest_category('UBER EATS *Pedido 123', TransactionKind.EXPENSE),
            self.cat_food,
        )
        self.assertEqual(
            suggest_category('Uber Viagem Centro', TransactionKind.EXPENSE),
            self.cat_transport,
        )
        self.assertIsNone(suggest_category('Uber Viagem', TransactionKind.INCOME))

    def test_apply_rules_to_uncategorized(self):
        CategorizationRule.objects.create(keyword='ifood', category=self.cat_food, priority=1)
        tx1 = Transaction.objects.create(
            date=date(2026, 12, 1),
            description='iFood Restaurante',
            amount=Decimal('45.90'),
            kind=TransactionKind.EXPENSE,
        )
        tx2 = Transaction.objects.create(
            date=date(2026, 12, 1),
            description='Padaria Pão Bom',
            amount=Decimal('12.00'),
            kind=TransactionKind.EXPENSE,
        )

        updated = apply_rules_to_uncategorized()
        self.assertEqual(updated, 1)
        tx1.refresh_from_db()
        tx2.refresh_from_db()
        self.assertEqual(tx1.category, self.cat_food)
        self.assertIsNone(tx2.category)


class CsvImporterServiceTests(TestCase):
    def test_parse_amount_and_date_formats(self):
        self.assertEqual(parse_amount_value('R$ 1.234,56'), Decimal('1234.56'))
        self.assertEqual(parse_amount_value('-89,90'), Decimal('-89.90'))
        self.assertEqual(parse_amount_value('1234.56'), Decimal('1234.56'))
        self.assertEqual(parse_date_value('04/12/2026'), date(2026, 12, 4))
        self.assertEqual(parse_date_value('2026-12-04'), date(2026, 12, 4))

    def test_decode_latin1_fallback(self):
        raw = 'Data;Descrição;Valor\n04/12/2026;Café;-10,50'.encode('latin-1')
        decoded = decode_csv_bytes(raw)
        self.assertIn('Descrição', decoded)
        self.assertIn('Café', decoded)

    def test_preview_detects_duplicates_and_suggests_categories(self):
        cat_food = Category.objects.create(name='Alimentação', kind=TransactionKind.EXPENSE)
        CategorizationRule.objects.create(keyword='mercado', category=cat_food, priority=1)

        existing_hash = Transaction.compute_dedup_hash(
            date(2026, 12, 1), 'Mercado Central', Decimal('150.00'), TransactionKind.EXPENSE
        )
        Transaction.objects.create(
            date=date(2026, 12, 1),
            description='Mercado Central',
            amount=Decimal('150.00'),
            kind=TransactionKind.EXPENSE,
            source=TransactionSource.CSV,
            dedup_hash=existing_hash,
        )

        csv_text = (
            'Data;Descrição;Valor\n'
            '01/12/2026;Mercado Central;-150,00\n'
            '02/12/2026;Salário Empresa;5000,00\n'
        )
        rows, errors = parse_csv_for_preview(
            text=csv_text,
            delimiter=';',
            date_col=0,
            desc_col=1,
            amount_col=2,
            amount_mode='signed',
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0].is_duplicate)
        self.assertEqual(rows[0].suggested_category_id, cat_food.id)
        self.assertFalse(rows[1].is_duplicate)
        self.assertEqual(rows[1].kind, TransactionKind.INCOME)


class FinanceViewsTests(TestCase):
    def test_dashboard_adaptive_chart_type(self):
        # Até 4 categorias -> doughnut
        for i in range(4):
            cat = Category.objects.create(name=f'Cat {i}', kind=TransactionKind.EXPENSE)
            Transaction.objects.create(
                date=date(2026, 12, 1),
                description=f'Gasto {i}',
                amount=Decimal('100.00') * (i + 1),
                kind=TransactionKind.EXPENSE,
                category=cat,
            )

        resp = self.client.get(reverse('finance:dashboard'), {'period': '2026-12'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['category_chart_data']['type'], 'doughnut')

        # 5ª categoria -> barras horizontais ordenadas do maior para o menor
        cat5 = Category.objects.create(name='Cat 4', kind=TransactionKind.EXPENSE)
        Transaction.objects.create(
            date=date(2026, 12, 2),
            description='Gasto 4',
            amount=Decimal('50.00'),
            kind=TransactionKind.EXPENSE,
            category=cat5,
        )
        resp2 = self.client.get(reverse('finance:dashboard'), {'period': '2026-12'})
        self.assertEqual(resp2.status_code, 200)
        chart_data = resp2.context['category_chart_data']
        self.assertEqual(chart_data['type'], 'bar')
        self.assertEqual(chart_data['values'], sorted(chart_data['values'], reverse=True))

    def test_manual_transaction_and_csv_import_flow(self):
        cat = Category.objects.create(name='Lazer', kind=TransactionKind.EXPENSE)
        # Cadastro manual
        resp = self.client.post(
            reverse('finance:transaction_list'),
            {
                'date': '2026-12-03',
                'description': 'Cinema',
                'amount': '55.00',
                'kind': TransactionKind.EXPENSE,
                'category': cat.id,
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Transaction.objects.count(), 1)

        # Upload CSV
        csv_file = SimpleUploadedFile(
            'extrato.csv',
            b'Data,Descricao,Valor\n04/12/2026,Padaria,-22.50\n',
            content_type='text/csv',
        )
        resp_up = self.client.post(
            reverse('finance:csv_import'),
            {'action': 'upload', 'delimiter': ',', 'csv_file': csv_file},
        )
        self.assertEqual(resp_up.status_code, 200)
        self.assertEqual(resp_up.context['step'], 'map')

        # Preview CSV
        resp_prev = self.client.post(
            reverse('finance:csv_import'),
            {
                'action': 'preview',
                'date_col': 0,
                'desc_col': 1,
                'amount_col': 2,
                'amount_mode': 'signed',
            },
        )
        self.assertEqual(resp_prev.status_code, 200)
        self.assertEqual(resp_prev.context['step'], 'preview')
        self.assertEqual(resp_prev.context['new_count'], 1)

        # Confirm CSV
        resp_conf = self.client.post(
            reverse('finance:csv_import'),
            {'action': 'confirm', 'include_0': 'on', 'category_0': str(cat.id)},
        )
        self.assertEqual(resp_conf.status_code, 302)
        self.assertEqual(Transaction.objects.count(), 2)
