/** English templates for diagnostics shown on screen, keyed `diagnostic.<code>`. Each equals the English message the code reports. */
import { registerCatalogue } from '../../viewer/src/i18n.js';
export const diagnosticMessages = {
    'diagnostic.SBN-REFERENCE': 'Target does not resolve',
    'diagnostic.SBN-SURFACE-SIZE': 'Fixed view surfaces require both width and height; dynamic surfaces use null for both.',
    'diagnostic.SBN-WORKAREA-METHOD': 'View profile is not admitted by the active workarea method',
    'diagnostic.SBN-WORKAREA-PROFILE': 'View profile is excluded by workarea allowed_profiles',
};
registerCatalogue('en', diagnosticMessages);
//# sourceMappingURL=messages-diagnostics-en.js.map