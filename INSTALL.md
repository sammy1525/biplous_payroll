# Installation

The commands below install only this app into the selected bench and site.

```bash
cd /home/administrator/frappe-bench-v16

bench get-app https://github.com/sammy1525/biplous_payroll.git
bench --site erp16-new.local install-app biplous_payroll
bench --site erp16-new.local migrate
bench build --app biplous_payroll
bench --site erp16-new.local clear-cache
```

Confirm:

```bash
bench --site erp16-new.local list-apps
```

Then open **Biplous Payroll Settings**, select the company, map leave types and
click **Setup Components and Structure**.

## Updating later

The Git remote created by Bench is normally named `upstream`:

```bash
cd /home/administrator/frappe-bench-v16

find apps/biplous_payroll \
  -type d -name __pycache__ \
  -prune -exec rm -r {} +

git -C apps/biplous_payroll fetch upstream
git -C apps/biplous_payroll pull --ff-only upstream main

bench --site erp16-new.local migrate
bench build --app biplous_payroll
bench --site erp16-new.local clear-cache
```

If `git status --short` shows real source changes, preserve or commit them
before updating. Do not use a hard reset unless those exact changes are meant
to be discarded.

## Updating from the current ZIP

Do not uninstall the existing `biplous_payroll` app. Back up the site, replace
only the app source folder, and migrate:

```bash
cd /home/administrator/frappe-bench-v16
bench --site erp16-new.local backup --with-files

cd apps
mv biplous_payroll biplous_payroll_v0.1.4_backup
unzip /home/administrator/biplous_payroll_v0.1.6.zip

cd /home/administrator/frappe-bench-v16
bench --site erp16-new.local migrate
bench build --app biplous_payroll
bench --site erp16-new.local clear-cache
bench restart
```
