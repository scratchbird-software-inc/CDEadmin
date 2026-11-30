#!/usr/bin/env python3
"""Linux compression controls, persistence and actual native reconnection.

Windows/macOS teams repeat with platform native libraries and browsers.
Negotiated compression is asserted separately by the native matrix, not
inferred from a successful browser Save or Services authentication.
"""

import argparse
import hashlib
import json
from pathlib import Path

from selenium.webdriver.common.keys import Keys
from tools.cdeadmin_firebird_password_gate import run
from tools.cdeadmin_firebird_password_ui_gate import browser_case
from tools.cdeadmin_firebird_ui_form_gate import screenshot_form_pages
from tools.cdeadmin_ui_evidence import (
    fill_fields, invoke_context_action, visible_named_control,
)
from tools.cdeadmin_gate_config import config_transaction  # noqa: E402


def profile_checks(context):
    driver, wait = context.driver, context.wait
    selector = '[data-form-id="cdeadmin.firebird-native.server.edit.v1"]'
    observations = []

    def form(browser):
        return next((element for element in browser.find_elements(
            'css selector', selector) if element.is_displayed()), None)

    for policy, compression in (('Required', True), ('Required', False),
                                ('Disabled', True), ('Required', True)):
        item = context.load_tree()
        invoke_context_action(wait, driver, item, [
            'Endpoint registration', 'Edit endpoint properties...'],
            handle_endpoint_prompt=False)
        wait.until(form)
        checkbox = visible_named_control(form(driver),
                                         'Enable wire compression')
        description = driver.execute_script(
            'return (arguments[0].getAttribute("aria-describedby") || "")'
            '.split(/\\s+/).map(id => document.getElementById(id)?.textContent'
            ' || "").join(" ")', checkbox)
        assert ('Client preference for native network compression' in
                description)
        fill_fields(wait, [f'Wire encryption policy={policy}',
                           'Enable wire compression=' +
                           str(compression).lower()], control_root=form)
        save = visible_named_control(form(driver), 'Save endpoint profile')
        driver.execute_script(
            'arguments[0].scrollIntoView({block:"center"}); '
            'arguments[0].focus()', save)
        assert driver.execute_script(
            'return document.activeElement === arguments[0]', save)
        save.send_keys(Keys.ENTER)

        def persisted(_):
            with config_transaction(context.database) as database:
                values = json.loads(database.execute(
                    'SELECT configuration FROM cde_endpoint_route WHERE id=?',
                    (context.route_id,)).fetchone()[0])
            return (values.get('wire_crypt') == policy and
                    values.get('wire_compression') is compression)

        wait.until(persisted)
        pages = screenshot_form_pages(
            driver, context.evidence / f'compression-{len(observations) + 1}',
            selector=selector)
        response = context.prompt(context.users[0][1])
        assert response['status'] == 200
        assert response['body']['data']['connected_as'] == context.users[0][0]
        assert context.request('connect', 'DELETE')['status'] == 200
        observations.append({'policy': policy, 'compression': compression,
                             'status': response['status'], 'pages': pages})
    return {'compression_profiles': observations, 'keyboard_save': True,
            'accessible_compression_help': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-config-db', type=Path, required=True)
    parser.add_argument('--desktop-user', required=True)
    parser.add_argument('--evidence-root', type=Path, required=True)
    parser.add_argument('--theme', default='high-contrast')
    parser.add_argument('--font-scale', type=int, default=100)
    options = parser.parse_args()
    original = hashlib.sha256(
        options.source_config_db.read_bytes()).hexdigest()
    result = run(options.evidence_root, lambda *args: browser_case(
        options, *args, profile_check=profile_checks), ['Srp256'])
    result['source_config_unchanged'] = original == hashlib.sha256(
        options.source_config_db.read_bytes()).hexdigest()
    result['complete'] &= result['source_config_unchanged']
    (options.evidence_root / 'summary.json').write_text(
        json.dumps(result, indent=2) + '\n')
    raise SystemExit(0 if result['complete'] else 1)
