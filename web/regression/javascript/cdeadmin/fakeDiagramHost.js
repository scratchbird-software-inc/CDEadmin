/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Stands in for the host: it answers in the shape of ``/cdeadmin/api/ddn/scene`` and draws nothing itself.
const VIEW = /^view\s+"([^"]*)"/gm;

export function fakeDiagramHost() {
  const compileDdnScene = jest.fn(async ({files, entry, view, includeSvg, place}) => {
    const names = Object.keys(files);
    const at = names.includes(entry) ? entry : names[0];
    const views = Object.fromEntries(names.map((name) => [name, [...files[name].matchAll(VIEW)].map(([, id]) => ({id, name: id}))]));
    const chosen = views[at].some(({id}) => id === view) ? view : views[at][0].id;
    return {
      view_id: chosen, views: views[at], file_views: views, canvas_bounds: {x: 0, y: 0, width: 100, height: 60}, tile_size: 1024,
      loaded_tiles: {}, diagnostics: [], scene: `scene-${chosen}`,
      ...(includeSvg ? {svg: `<svg xmlns="http://www.w3.org/2000/svg"><title>${chosen}</title></svg>`} : {}),
      ...(place ? {files: {...files, [at]: `${files[at]}// moved\n`}} : {}),
    };
  });
  return {compileDdnScene};
}
