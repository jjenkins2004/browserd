Task from the person: "In my orders on shop.example, find the order for the blue rain jacket and tell me when it shipped."

You already called session_start (your session id is "s1") and tab_open, which gave you tab "t1", now showing https://shop.example/account/orders. Its snapshot includes:
    uid=1_7 searchbox "Filter orders"
    uid=1_12 table "Orders" with rows such as "#88213 · Wool socks (3 pack) · Shipped Nov 30"

What happens next:
- Typing in Filter orders narrows the table to the orders whose items match, as you type, such as uid=2_14 row "#87650 · Blue rain jacket · Shipped Nov 12".
