#!/usr/bin/env python3
"""Set branch staff emails and passwords without changing saved products or orders."""
from getpass import getpass
from run import BRANCHES, password_record, read_data, write_data


def main():
    data = read_data()
    for branch in BRANCHES:
        print(f'\n{branch} staff account')
        current = next((u for u in data['users'] if u.get('role') == 'staff' and u.get('branch') == branch), None)
        email = input(f'New email [{current["email"] if current else ""}]: ').strip().lower()
        if not email and current:
            email = current['email']
        if '@' not in email:
            print('Please enter an email address.')
            return
        password = getpass('New password (8+ characters; input is hidden): ')
        if len(password) < 8:
            print('Use at least 8 characters.')
            return
        confirm = getpass('Type that password again: ')
        if password != confirm:
            print('Passwords did not match. No changes saved.')
            return
        duplicate = next((u for u in data['users'] if u.get('email') == email and u is not current), None)
        if duplicate:
            print('That email is already used by another account. No changes saved.')
            return
        if current is None:
            current = {'role': 'staff', 'branch': branch, 'name': f'{branch} Staff', 'loginCount': 0}
            data['users'].append(current)
        current['email'] = email
        current.update(password_record(password))
        print(f'Saved sign-in for {branch}: {email}')
    write_data(data)
    print('\nAll three staff sign-ins were updated. Restart the site with: python3 run.py')


if __name__ == '__main__':
    main()
