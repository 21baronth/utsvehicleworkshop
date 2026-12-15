const paths={
 cube:'M12 2 22 7.5v10L12 23 2 17.5v-10Z M2 7.5 12 13l10-5.5 M12 13v10',
 undo:'M9 5 3 11l6 6 M3 11h11q6 0 6 7',redo:'M15 5 21 11l-6 6 M21 11H10q-6 0-6 7',
 folder:'M3 6v-2h6l3 3h9v3M2 20V6m0 14h17l3-10H5z',
 file:'M5 2h9l5 5v15H5z M14 2v6h5 M9 13h6 M9 17h4',
 save:'M3 3h14l4 4v14H3z M8 3v6h8V3 M7 21v-8h10v8',
 download:'M12 3v12m-5-5 5 5 5-5 M3 15v6h18v-6',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 5 2l-2 2v1 M12 17h.1',
 truck:'M2 16V8h9l2-4h5l3 5 1 1v6h-2M6 16h10 M4 14a2.5 2.5 0 1 0 .1 0 M18 14a2.5 2.5 0 1 0 .1 0 M12 9h8',
 chevron:'m6 9 6 6 6-6',plus:'M12 4v16M4 12h16',
 search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0 M16 16l5 5',
 tools:'M3 6h5m4 0h9M3 18h9m4 0h5 M3 12h12m4 0h2 M8 4h4v4H8z M15 10h4v4h-4z M12 16h4v4h-4z',
 fit:'M3 9V3h6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6',
 focus:'M19 12a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M12 1v5 M12 18v5 M1 12h5 M18 12h5 M12 12h.1',
 layers:'m2 8 10-5 10 5-10 5z M2 12l10 5 10-5 M2 16l10 5 10-5',
 copy:'M8 8h13v13H8z M16 5V3H3v13h2',
 trash:'M3 6h18M9 6V3h6v3 M5 6l1 15h12l1-15 M10 10v7 M14 10v7',
 lock:'M5 10h14v11H5z M8 10V7a4 4 0 1 1 8 0v3 M12 14v3',
 unlock:'M5 10h14v11H5z M8 10V7a4 4 0 1 1 8 0',
 shield:'M12 2 3 6v6q1 7 9 10 8-3 9-10V6z M8 12l3 3 5-6',
 close:'M5 5l14 14 M19 5 5 19',
 sphere:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M2 12q10 8 20 0 M12 2q-9 10 0 20 M12 2q9 10 0 20',
 capsule:'M20 12 12 20A6 6 0 0 1 4 12L12 4A6 6 0 0 1 20 12Z M8 8l8 8',
 check:'m4 12 5 5L20 6',arrow:'M4 12h16M14 6l6 6-6 6'
};
export const icon=name=>'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+(paths[name]||paths.cube)+'"/></svg>';
export const decorate=root=>root.querySelectorAll('[data-i]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.i)));
