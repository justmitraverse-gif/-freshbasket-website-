# FreshBasket full project

Open this whole folder in VS Code. It has the customer website, staff portal, admin portal, data model, API routes, and shared browser files.

## Run it

2. In VS Code choose **File → Open Folder** and select `freshbasket-complete-project`.
3. Choose **Terminal → New Terminal**.
4. Run `python3 run.py` (this does not need npm or Node.js).
5. Open the local pages:
   - Customer: http://localhost:3000/customer.html
   - Branch staff pages:
   - Central Market: http://localhost:3000/staff-central-market.html
   - Lakeside: http://localhost:3000/staff-lakeside.html
   - Station Road: http://localhost:3000/staff-station-road.html
   - Admin: http://localhost:3000/admin.html

## Demo sign-ins

- Admin: `admin@freshbasket.local` / `ChangeMeAdmin123!`
- Central Market staff: `staff@freshbasket.local` / `FreshBasketStaff123!`
- Lakeside staff: `lakeside@freshbasket.local` / `LakesideStaff123!`
- Station Road staff: `stationroad@freshbasket.local` / `StationRoadStaff123!`
- Customers create their own email and password on the customer page.

The admin can edit the full catalogue, upload photos, manage stock at all branches, and see customer account and sign-in counts. Staff can edit product names and prices, update Central Market stock, and remove products from Central Market. Customer orders require sign-in and are saved for staff/admin dashboards.

The first launch creates `data/store.json` automatically and imports the original 105-item catalogue. If data exists already, it adds missing catalogue items while keeping saved edits. Python 3 is required; no extra packages are needed. It stores demo users, products, photo data, and orders. This is a local project preview, not ready to publish as a public service; change the demo passwords and use a production authentication setup before deployment.

## Change staff emails and passwords

Stop the site with Control+C, then run `python3 reset_staff_logins.py` in the VS Code terminal. It asks for each branch email and password (password typing is hidden), updates the saved login hashes, and keeps products and orders. Then restart with `python3 run.py`.
