import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import List, Optional

from finance.models import CategorizationRule, Transaction, TransactionKind
from finance.services.categorizer import suggest_category

DATE_FORMATS = ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%d/%m/%y', '%Y/%m/%d')


@dataclass
class ParsedCsvRow:
    row_number: int
    date: date
    description: str
    amount: Decimal
    kind: str
    suggested_category_id: Optional[int]
    suggested_category_name: str
    dedup_hash: str
    is_duplicate: bool


def decode_csv_bytes(raw_bytes: bytes) -> str:
    """Decodifica bytes de CSV tentando UTF-8 (com BOM) e fallback para Latin-1/CP1252."""
    for encoding in ('utf-8-sig', 'utf-8', 'cp1252', 'latin-1'):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError('Não foi possível decodificar o arquivo CSV (tente salvar em UTF-8).')


def read_csv_headers_and_sample(text: str, delimiter: str = ','):
    """Lê cabeçalhos e primeiras linhas para auxiliar o mapeamento de colunas."""
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        raise ValueError('O arquivo CSV está vazio.')
    headers = [h.strip() for h in rows[0]]
    sample = rows[1:4]
    return headers, sample


def parse_date_value(raw: str) -> date:
    """Converte string de data nos formatos mais comuns (BR e ISO)."""
    cleaned = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValueError(f'Data inválida: "{raw}"')


def parse_amount_value(raw: str) -> Decimal:
    """Converte string monetária em formato BR (1.234,56) ou US (1234.56) para Decimal."""
    cleaned = raw.strip().replace('R$', '').replace(' ', '')
    if not cleaned:
        raise ValueError('Valor vazio.')

    # Trata formato brasileiro quando há vírgula decimal
    if ',' in cleaned and '.' in cleaned:
        if cleaned.rfind(',') > cleaned.rfind('.'):
            cleaned = cleaned.replace('.', '').replace(',', '.')
        else:
            cleaned = cleaned.replace(',', '')
    elif ',' in cleaned:
        cleaned = cleaned.replace(',', '.')

    cleaned = re.sub(r'[^\d.\-+]', '', cleaned)
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f'Valor inválido: "{raw}"') from exc


def parse_csv_for_preview(
    text: str,
    delimiter: str,
    date_col: int,
    desc_col: int,
    amount_col: int,
    amount_mode: str = 'signed',
) -> tuple[List[ParsedCsvRow], List[str]]:
    """
    Processa o CSV para pré-visualização:
    - amount_mode='signed': negativo = despesa, positivo = receita
    - amount_mode='all_expense': todos os valores tratados como despesa (valor absoluto)
    - amount_mode='all_income': todos os valores tratados como receita (valor absoluto)
    """
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if len(rows) < 2:
        raise ValueError('O CSV precisa ter cabeçalho e pelo menos uma linha de dados.')

    rules = list(CategorizationRule.objects.select_related('category').all())
    existing_hashes = set(
        Transaction.objects.exclude(dedup_hash__isnull=True).values_list('dedup_hash', flat=True)
    )

    parsed_rows: List[ParsedCsvRow] = []
    errors: List[str] = []
    seen_in_file: set[str] = set()

    max_col = max(date_col, desc_col, amount_col)
    for idx, row in enumerate(rows[1:], start=2):
        if len(row) <= max_col:
            errors.append(f'Linha {idx}: número insuficiente de colunas.')
            continue

        try:
            tx_date = parse_date_value(row[date_col])
            description = ' '.join(row[desc_col].strip().split())
            if not description:
                raise ValueError('Descrição vazia.')
            raw_amount = parse_amount_value(row[amount_col])
            if raw_amount == 0:
                raise ValueError('Valor igual a zero.')

            if amount_mode == 'all_expense':
                kind = TransactionKind.EXPENSE
                amount = abs(raw_amount)
            elif amount_mode == 'all_income':
                kind = TransactionKind.INCOME
                amount = abs(raw_amount)
            else:
                kind = TransactionKind.INCOME if raw_amount > 0 else TransactionKind.EXPENSE
                amount = abs(raw_amount)

            dedup_hash = Transaction.compute_dedup_hash(tx_date, description, amount, kind)
            is_duplicate = dedup_hash in existing_hashes or dedup_hash in seen_in_file
            seen_in_file.add(dedup_hash)

            suggested = suggest_category(description, kind, rules=rules)
            parsed_rows.append(
                ParsedCsvRow(
                    row_number=idx,
                    date=tx_date,
                    description=description,
                    amount=amount,
                    kind=kind,
                    suggested_category_id=suggested.id if suggested else None,
                    suggested_category_name=suggested.name if suggested else 'Sem Categoria',
                    dedup_hash=dedup_hash,
                    is_duplicate=is_duplicate,
                )
            )
        except ValueError as err:
            errors.append(f'Linha {idx}: {err}')

    return parsed_rows, errors

