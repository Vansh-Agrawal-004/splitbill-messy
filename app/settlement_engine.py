from decimal import Decimal


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        amount = int(Decimal(str(expense["amount"])) * 100)
        participants = expense["participants"] or list(members)
        whole_rupees, fractional_paise = divmod(amount, 100)
        base_rupees, leftover_rupees = divmod(whole_rupees, len(participants))
        base_paise, leftover_paise = divmod(fractional_paise, len(participants))

        balances[expense["payer"]] += amount
        for index, person in enumerate(participants):
            share = base_rupees * 100 + base_paise
            if index < leftover_rupees:
                share += 100
            if index < leftover_paise:
                share += 1
            balances[person] -= share
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [(-amount, name) for name, amount in balances.items() if amount < 0]
    creditors = [(amount, name) for name, amount in balances.items() if amount > 0]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        rendered = f"{paid // 100}.{paid % 100:02d}"
        transfers.append({"from": debtor, "to": creditor, "amount": rendered})
        owed -= paid
        due -= paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed <= 0:
            i += 1
        if due <= 0:
            j += 1
    return transfers
