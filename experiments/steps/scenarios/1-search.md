Task from the person: "Find the price of the Bosch 18V compact drill on toolmart.example."

You already called session_start (your session id is "s1") and tab_open, which gave you tab "t1", still on about:blank.

What the pages look like:
- https://www.toolmart.example/ : a search box and a button. Its snapshot includes:
    uid=1_4 searchbox "Search products"
    uid=1_5 button "Search"
- Searching (pressing Enter in the box or clicking Search) goes to a results page. Its snapshot includes:
    uid=2_31 link "Bosch 18V Compact Drill Driver Kit"
    uid=2_32 StaticText "$129.00"
    uid=2_40 link "Bosch 18V Brushless Hammer Drill"
    uid=2_41 StaticText "$179.00"
- A product's link goes to its product page, which shows the price and whether it is in stock.
