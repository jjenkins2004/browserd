Task from the person: "In my billing portal at billing.example, what was the total on my November invoice?"

You already called session_start (your session id is "s1") and tab_open, which gave you tab "t1", now showing https://billing.example/invoices. Its snapshot includes:
    uid=1_20 row "INV-1042 · Dec 1 · Paid"
    uid=1_21 link "View invoice INV-1042"
    uid=1_24 row "INV-1031 · Nov 1 · Paid"
    uid=1_25 link "View invoice INV-1031"

What happens next:
- A "View invoice" link opens the invoice in a new tab (the link has target=_blank). The invoice page lists its line items, then its total.
