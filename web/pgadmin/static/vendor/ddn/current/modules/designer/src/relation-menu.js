import { relationPresentation, pathValue } from '../../presentation/src/native.js';
import { t } from '../../viewer/src/i18n.js';
import './messages-parts-en.js';
/** Presentation switches affect only the selected occurrence in this view. */
export function relationMenuItems(entry, viewProperties, editable, change) {
    const state = relationPresentation(entry, viewProperties);
    const disabled = !state.allowed || !editable;
    const reason = !state.allowed ? t('relationMenu.reason.internal')
        : !editable ? t('relationMenu.reason.readonly') : '';
    const legendHidden = pathValue(viewProperties, 'legend.placement') === 'none' || pathValue(viewProperties, 'chrome.legend') === 'off';
    const item = (name, caption, checked, path, value, help) => [caption, () => change(path, value), { name, checked, disabled, title: reason || help }];
    return [
        item(t('relationMenu.labelVisible.name'), t('relationMenu.labelVisible', { state: t(state.visible ? 'relationMenu.visible' : 'relationMenu.invisible') }), state.visible, 'label.visible', !state.visible, t('relationMenu.labelVisible.help')),
        item(t('relationMenu.number.name'), t('relationMenu.format', { format: t(state.mode === 'numbers' ? 'relationMenu.number' : state.mode === 'tokens' ? 'relationMenu.token' : 'relationMenu.text') }), state.mode === 'numbers', 'label.mode', state.mode === 'numbers' ? 'text' : 'numbers', t('relationMenu.number.help')),
        item(t('relationMenu.legend.name'), t('relationMenu.legend', { state: t(state.inLegend ? 'relationMenu.included' : 'relationMenu.excluded') }), state.inLegend, 'legend.include', !state.inLegend, t(legendHidden ? 'relationMenu.legend.helpHidden' : 'relationMenu.legend.help')),
    ];
}
//# sourceMappingURL=relation-menu.js.map