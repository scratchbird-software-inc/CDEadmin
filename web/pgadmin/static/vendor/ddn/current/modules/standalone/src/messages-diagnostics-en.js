/** English templates for diagnostics shown on screen, keyed `diagnostic.<code>`. Each equals the English message the code reports. */
import { registerCatalogue } from '../../viewer/src/i18n.js';
export const diagnosticMessages = {
    'diagnostic.DDN-REFERENCE': 'Target does not resolve',
    'diagnostic.DDN-SURFACE-SIZE': 'Fixed view surfaces require both width and height; dynamic surfaces use null for both.',
    'diagnostic.DDN-WORKAREA-METHOD': 'View profile is not admitted by the active workarea method',
    'diagnostic.DDN-WORKAREA-PROFILE': 'View profile is excluded by workarea allowed_profiles',
};
registerCatalogue('en', diagnosticMessages);
//# sourceMappingURL=messages-diagnostics-en.js.map