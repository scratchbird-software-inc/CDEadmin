// Reading notation files written before the notation was renamed (2026-12-31).
// The same conversion as web/pgadmin/cdeadmin/workspace/sbn_format.py, which
// explains it; both are tested against fixtures/notation_rename.json.
const ENDINGS = {'.ddn': '.sbnd', '.ddna': '.sbna', '.ddnn': '.sbnn'};
const VERSIONS = {'ddn-next-1': 'sbnd_v1.00', 'ddna-next-1': 'sbna_v1.00', 'ddnn-next-1': 'sbnn_v1.00'};
const QUALIFIED = /("(?:[^"\\\r\n]|\\.)*")|([^"]+)/g;

export const SBN_VERSION = 'sbnd_v1.00';

export const upgradeFileName = name => typeof name === 'string'
  ? name.replace(/\.ddn[an]?$/, ending => ENDINGS[ending]) : name;

function qualified(line) {
  const parts = [...line.matchAll(QUALIFIED)];
  if (parts.map(part => part[0]).join('') !== line) return line;
  return parts.map((part, index) => part[1] && parts[index + 1]?.[0].startsWith('::')
    ? `"${upgradeFileName(part[0].slice(1, -1))}"` : part[0]).join('');
}

export function upgradeSource(text) {
  if (typeof text !== 'string' || !text.includes('ddn')) return text;
  return text
    .replace(/^(version[ \t]+"?)(ddn[an]?-next-1)(?="?[ \t]*\r?$)/gm, (_, head, version) => head + VERSIONS[version])
    .replace(/^([ \t]*(?:view|workarea)[ \t]+(?:"(?:[^"\\\r\n]|\\.)*"|[^\s"]+)[ \t]+as[ \t]+"?)ddn(@1)?(?=["\s]|$)/gm,
      (_, head, version) => `${head}sbn${version || ''}`)
    .replace(/^([ \t]*profile[ \t]+"?)ddn@1(?="?[ \t]*\r?$)/gm, '$1sbn@1')
    .replace(/^([ \t]*(?:diagram|include|animation|notes)[ \t]+"(?:[^"\\\r\n]|\\.)*?)(\.ddn[an]?)(?="[ \t]*\r?$)/gm,
      (_, head, ending) => head + ENDINGS[ending])
    .replace(/^[ \t]*(?:use|connect|endpoint|bind|relation|view|to|from)\b.*$/gm, qualified);
}

export function upgradeFiles(files) {
  if (!files || typeof files !== 'object' || Array.isArray(files)) return files;
  const result = {};
  for (const [name, text] of Object.entries(files)) {
    const renamed = upgradeFileName(name);
    if (Object.hasOwn(result, renamed) || (renamed !== name && Object.hasOwn(files, renamed))) {
      throw new Error(`The files ${name} and ${renamed} would have the same name`);
    }
    result[renamed] = upgradeSource(text);
  }
  return result;
}

export function upgradeSnapshot(snapshot) {
  if (!snapshot || typeof snapshot !== 'object' || !snapshot.files) return snapshot;
  return {...snapshot, files: upgradeFiles(snapshot.files),
    ...('entry' in snapshot ? {entry: upgradeFileName(snapshot.entry)} : {})};
}
