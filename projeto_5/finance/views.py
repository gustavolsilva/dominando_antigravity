from datetime import date, datetime
from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction as db_transaction
from django.db.models import Q, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CategorizationRuleForm, CategoryForm, TransactionForm
from .models import (
    CategorizationRule,
    Category,
    Transaction,
    TransactionKind,
    TransactionSource,
)
from .services.categorizer import apply_rules_to_uncategorized
from .services.csv_importer import (
    decode_csv_bytes,
    parse_csv_for_preview,
    read_csv_headers_and_sample,
)


def _guess_column_index(headers: list[str], candidates: tuple[str, ...], fallback: int = 0) -> int:
    lowered = [h.lower() for h in headers]
    for candidate in candidates:
        for idx, h in enumerate(lowered):
            if candidate in h:
                return idx
    return fallback if fallback < len(headers) else 0


def dashboard(request):
    """Painel analítico com resumo financeiro e gráficos adaptativos."""
    available_months_qs = (
        Transaction.objects.annotate(month=TruncMonth('date'))
        .values_list('month', flat=True)
        .distinct()
        .order_by('-month')
    )
    available_months = [m.strftime('%Y-%m') for m in available_months_qs if m is not None]
    current_month = date.today().strftime('%Y-%m')
    if current_month not in available_months:
        available_months.insert(0, current_month)

    selected_period = request.GET.get('period', available_months[0] if available_months else 'all')

    qs = Transaction.objects.select_related('category')
    if selected_period != 'all':
        try:
            year, month = map(int, selected_period.split('-'))
            qs = qs.filter(date__year=year, date__month=month)
        except ValueError:
            selected_period = 'all'

    totals = qs.aggregate(
        total_income=Sum('amount', filter=Q(kind=TransactionKind.INCOME)),
        total_expense=Sum('amount', filter=Q(kind=TransactionKind.EXPENSE)),
    )
    total_income = totals['total_income'] or Decimal('0.00')
    total_expense = totals['total_expense'] or Decimal('0.00')
    balance = total_income - total_expense

    uncategorized_count = qs.filter(category__isnull=True).count()

    # Breakdown de despesas por categoria, ordenado do maior para o menor
    expense_groups = (
        qs.filter(kind=TransactionKind.EXPENSE)
        .values('category__id', 'category__name', 'category__color')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )

    expense_breakdown = []
    for item in expense_groups:
        cat_name = item['category__name'] or 'Sem Categoria'
        cat_color = item['category__color'] or '#94a3b8'
        value = float(item['total'] or 0)
        pct = round((value / float(total_expense) * 100), 1) if total_expense > 0 else 0.0
        expense_breakdown.append(
            {
                'id': item['category__id'],
                'name': cat_name,
                'color': cat_color,
                'total': value,
                'pct': pct,
            }
        )

    # Regra aprovada: até 4 categorias = Rosca; acima de 4 = Barras Horizontais (maior para menor)
    category_chart_type = 'doughnut' if len(expense_breakdown) <= 4 else 'bar'

    # Evolução mensal (Receitas vs Despesas)
    monthly_rows = (
        Transaction.objects.annotate(month=TruncMonth('date'))
        .values('month')
        .annotate(
            income=Sum('amount', filter=Q(kind=TransactionKind.INCOME)),
            expense=Sum('amount', filter=Q(kind=TransactionKind.EXPENSE)),
        )
        .order_by('month')
    )
    monthly_labels = []
    monthly_income = []
    monthly_expense = []
    for row in monthly_rows:
        if row['month'] is None:
            continue
        monthly_labels.append(row['month'].strftime('%m/%Y'))
        monthly_income.append(float(row['income'] or 0))
        monthly_expense.append(float(row['expense'] or 0))

    context = {
        'available_months': available_months,
        'selected_period': selected_period,
        'total_income': total_income,
        'total_expense': total_expense,
        'balance': balance,
        'uncategorized_count': uncategorized_count,
        'expense_breakdown': expense_breakdown,
        'category_chart_data': {
            'type': category_chart_type,
            'labels': [c['name'] for c in expense_breakdown],
            'values': [c['total'] for c in expense_breakdown],
            'colors': [c['color'] for c in expense_breakdown],
        },
        'monthly_chart_data': {
            'labels': monthly_labels,
            'income': monthly_income,
            'expense': monthly_expense,
        },
        'quick_form': TransactionForm(initial={'date': date.today()}),
    }
    return render(request, 'finance/dashboard.html', context)


def transaction_list(request):
    """Listagem, filtros e cadastro manual de lançamentos."""
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            tx = form.save(commit=False)
            tx.source = TransactionSource.MANUAL
            tx.save()
            messages.success(request, 'Lançamento registrado com sucesso.')
            return redirect(request.POST.get('next') or 'finance:transaction_list')
        messages.error(request, 'Verifique os campos do lançamento.')
    else:
        form = TransactionForm(initial={'date': date.today()})

    qs = Transaction.objects.select_related('category')
    period = request.GET.get('period', '').strip()
    kind = request.GET.get('kind', '').strip()
    category_id = request.GET.get('category', '').strip()
    query = request.GET.get('q', '').strip()

    if period and period != 'all':
        try:
            year, month = map(int, period.split('-'))
            qs = qs.filter(date__year=year, date__month=month)
        except ValueError:
            pass
    if kind in (TransactionKind.EXPENSE, TransactionKind.INCOME):
        qs = qs.filter(kind=kind)
    if category_id == 'none':
        qs = qs.filter(category__isnull=True)
    elif category_id.isdigit():
        qs = qs.filter(category_id=int(category_id))
    if query:
        qs = qs.filter(description__icontains=query)

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    categories = Category.objects.all()
    return render(
        request,
        'finance/transactions.html',
        {
            'page_obj': page_obj,
            'categories': categories,
            'form': form,
            'filters': {
                'period': period,
                'kind': kind,
                'category': category_id,
                'q': query,
            },
        },
    )


@require_POST
def transaction_update_category(request, pk: int):
    """Atualiza rapidamente a categoria de um lançamento direto na tabela."""
    tx = get_object_or_404(Transaction, pk=pk)
    cat_id = request.POST.get('category_id', '').strip()
    if cat_id == '':
        tx.category = None
    elif cat_id.isdigit():
        tx.category = get_object_or_404(Category, pk=int(cat_id))
    tx.save(update_fields=['category'])
    messages.success(request, f'Categoria de "{tx.description}" atualizada.')
    return redirect(request.POST.get('next') or 'finance:transaction_list')


def transaction_edit(request, pk: int):
    """Edição completa de um lançamento existente."""
    tx = get_object_or_404(Transaction, pk=pk)
    if request.method == 'POST':
        form = TransactionForm(request.POST, instance=tx)
        if form.is_valid():
            form.save()
            messages.success(request, 'Lançamento atualizado.')
            return redirect('finance:transaction_list')
    else:
        form = TransactionForm(instance=tx)
    return render(request, 'finance/transaction_edit.html', {'form': form, 'tx': tx})


@require_POST
def transaction_delete(request, pk: int):
    """Remove um lançamento."""
    tx = get_object_or_404(Transaction, pk=pk)
    tx.delete()
    messages.success(request, 'Lançamento excluído.')
    return redirect('finance:transaction_list')


def csv_import(request):
    """Fluxo em etapas para importação de CSV: upload -> mapeamento -> pré-visualização -> confirmação."""
    step = 'upload'
    context: dict = {'categories': Category.objects.all()}

    if request.method == 'POST':
        action = request.POST.get('action', 'upload')

        if action == 'upload':
            uploaded = request.FILES.get('csv_file')
            delimiter = request.POST.get('delimiter', ',')
            if delimiter not in (',', ';'):
                delimiter = ','
            if not uploaded:
                messages.error(request, 'Selecione um arquivo CSV.')
                return redirect('finance:csv_import')

            try:
                text = decode_csv_bytes(uploaded.read())
                headers, sample = read_csv_headers_and_sample(text, delimiter=delimiter)
            except ValueError as err:
                messages.error(request, str(err))
                return redirect('finance:csv_import')

            request.session['csv_import_text'] = text
            request.session['csv_import_delimiter'] = delimiter
            step = 'map'
            context.update(
                {
                    'headers': headers,
                    'sample': sample,
                    'delimiter': delimiter,
                    'guess_date': _guess_column_index(headers, ('data', 'date'), 0),
                    'guess_desc': _guess_column_index(
                        headers, ('descri', 'title', 'estabelecimento', 'historico', 'memo'), 1
                    ),
                    'guess_amount': _guess_column_index(
                        headers, ('valor', 'amount', 'total', 'quantia'), 2
                    ),
                }
            )

        elif action == 'preview':
            text = request.session.get('csv_import_text')
            delimiter = request.session.get('csv_import_delimiter', ',')
            if not text:
                messages.error(request, 'Sessão expirada. Envie o arquivo CSV novamente.')
                return redirect('finance:csv_import')

            try:
                date_col = int(request.POST.get('date_col', 0))
                desc_col = int(request.POST.get('desc_col', 1))
                amount_col = int(request.POST.get('amount_col', 2))
                amount_mode = request.POST.get('amount_mode', 'signed')
                parsed_rows, errors = parse_csv_for_preview(
                    text=text,
                    delimiter=delimiter,
                    date_col=date_col,
                    desc_col=desc_col,
                    amount_col=amount_col,
                    amount_mode=amount_mode,
                )
            except (ValueError, TypeError) as err:
                messages.error(request, str(err))
                return redirect('finance:csv_import')

            serialized_rows = [
                {
                    'row_number': r.row_number,
                    'date': r.date.isoformat(),
                    'description': r.description,
                    'amount': str(r.amount),
                    'kind': r.kind,
                    'suggested_category_id': r.suggested_category_id,
                    'suggested_category_name': r.suggested_category_name,
                    'dedup_hash': r.dedup_hash,
                    'is_duplicate': r.is_duplicate,
                }
                for r in parsed_rows
            ]
            request.session['csv_preview_rows'] = serialized_rows
            step = 'preview'
            context.update(
                {
                    'preview_rows': serialized_rows,
                    'parse_errors': errors,
                    'duplicate_count': sum(1 for r in serialized_rows if r['is_duplicate']),
                    'new_count': sum(1 for r in serialized_rows if not r['is_duplicate']),
                }
            )

        elif action == 'confirm':
            preview_rows = request.session.get('csv_preview_rows', [])
            if not preview_rows:
                messages.error(request, 'Nenhum dado pendente para importação.')
                return redirect('finance:csv_import')

            valid_cat_ids = set(Category.objects.values_list('id', flat=True))
            existing_hashes = set(
                Transaction.objects.exclude(dedup_hash__isnull=True).values_list(
                    'dedup_hash', flat=True
                )
            )
            created_count = 0
            skipped_count = 0

            with db_transaction.atomic():
                for idx, row in enumerate(preview_rows):
                    if request.POST.get(f'include_{idx}') != 'on':
                        skipped_count += 1
                        continue
                    if row['dedup_hash'] in existing_hashes:
                        skipped_count += 1
                        continue

                    cat_raw = request.POST.get(f'category_{idx}', '').strip()
                    cat_id = int(cat_raw) if cat_raw.isdigit() and int(cat_raw) in valid_cat_ids else None

                    Transaction.objects.create(
                        date=datetime.strptime(row['date'], '%Y-%m-%d').date(),
                        description=row['description'],
                        amount=Decimal(row['amount']),
                        kind=row['kind'],
                        category_id=cat_id,
                        source=TransactionSource.CSV,
                        dedup_hash=row['dedup_hash'],
                    )
                    existing_hashes.add(row['dedup_hash'])
                    created_count += 1

            request.session.pop('csv_import_text', None)
            request.session.pop('csv_import_delimiter', None)
            request.session.pop('csv_preview_rows', None)
            messages.success(
                request,
                f'Importação concluída: {created_count} lançamento(s) importado(s), {skipped_count} ignorado(s).',
            )
            return redirect('finance:transaction_list')

    context['step'] = step
    return render(request, 'finance/import_csv.html', context)


def categories_and_rules(request):
    """Gerenciamento de categorias e regras de auto-categorização."""
    cat_form = CategoryForm()
    rule_form = CategorizationRuleForm()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_category':
            cat_form = CategoryForm(request.POST)
            if cat_form.is_valid():
                cat_form.save()
                messages.success(request, 'Categoria criada.')
                return redirect('finance:categories_and_rules')
        elif action == 'delete_category':
            cat = get_object_or_404(Category, pk=request.POST.get('category_id'))
            cat.delete()
            messages.success(request, 'Categoria removida (lançamentos mantidos como Sem Categoria).')
            return redirect('finance:categories_and_rules')
        elif action == 'add_rule':
            rule_form = CategorizationRuleForm(request.POST)
            if rule_form.is_valid():
                rule_form.save()
                messages.success(request, 'Regra adicionada.')
                return redirect('finance:categories_and_rules')
        elif action == 'delete_rule':
            rule = get_object_or_404(CategorizationRule, pk=request.POST.get('rule_id'))
            rule.delete()
            messages.success(request, 'Regra removida.')
            return redirect('finance:categories_and_rules')
        elif action == 'apply_rules':
            updated = apply_rules_to_uncategorized()
            messages.success(
                request,
                f'{updated} lançamento(s) sem categoria foram classificados automaticamente.',
            )
            return redirect('finance:categories_and_rules')

    return render(
        request,
        'finance/categories.html',
        {
            'categories': Category.objects.all(),
            'rules': CategorizationRule.objects.select_related('category').all(),
            'cat_form': cat_form,
            'rule_form': rule_form,
        },
    )
