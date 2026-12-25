// The project shell reads the shared key table when it mounts (G-2). Specs that mount the shell without an API of
// their own use this: it serves the real keybindings.json and answers every other request with an empty body.
// Use:  jest.mock('../../../pgadmin/static/js/api_instance', () => require('./keybindingsApiMock'));
const table = require('../../../pgadmin/cdeadmin/ui_descriptors/keybindings.json');

module.exports = jest.fn(() => ({
  get: jest.fn((url) => Promise.resolve({data: String(url).includes('/ui/keybindings') ? {success: 1, data: table} : {success: 1, data: {}}})),
  post: jest.fn(() => Promise.resolve({data: {}})),
  put: jest.fn(() => Promise.resolve({data: {}})),
  delete: jest.fn(() => Promise.resolve({data: {}})),
}));
