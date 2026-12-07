from typing import Optional

from finance.models import CategorizationRule, Category, Transaction


def suggest_category(description: str, kind: str, rules=None) -> Optional[Category]:
    """Retorna a primeira categoria cuja palavra-chave casa com a descrição e o tipo."""
    if not description:
        return None
    desc_lower = description.lower()
    if rules is None:
        rules = CategorizationRule.objects.select_related('category').filter(
            category__kind=kind
        )
    for rule in rules:
        if rule.category.kind == kind and rule.keyword.strip().lower() in desc_lower:
            return rule.category
    return None


def apply_rules_to_uncategorized() -> int:
    """Aplica as regras atuais a todos os lançamentos sem categoria e retorna a quantidade atualizada."""
    rules = list(CategorizationRule.objects.select_related('category').all())
    if not rules:
        return 0

    uncategorized = Transaction.objects.filter(category__isnull=True)
    updated_count = 0
    to_update = []
    for tx in uncategorized:
        matched = suggest_category(tx.description, tx.kind, rules=rules)
        if matched is not None:
            tx.category = matched
            to_update.append(tx)

    if to_update:
        Transaction.objects.bulk_update(to_update, ['category'])
        updated_count = len(to_update)
    return updated_count

