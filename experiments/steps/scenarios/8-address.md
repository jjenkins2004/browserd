Task from the person: "Change my shipping address on shop.example to 42 Elm Street, Apt 3, ZIP 62704."

You already called session_start (your session id is "s1") and tab_open, which gave you tab "t1", now showing https://shop.example/account/address. Its snapshot includes:
    uid=1_10 textbox "Street address"
    uid=1_11 textbox "Apt, suite (optional)"
    uid=1_12 textbox "ZIP code"
    uid=1_13 textbox "City"
    uid=1_14 combobox "State" (a native select)
    uid=1_16 button "Save address"

What happens next:
- When a full ZIP code is typed, the site looks it up and fills City and State with it (62704 gives Springfield, Illinois).
- Save address saves it and shows the new address on the account page under "Shipping address".
