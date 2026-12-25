export default {
  // 'clickable' is the Text Mode widget's "highlight": a click on a word selects it, which
  // fills the Dictionary and Word List widgets; upstream starts in 'browser', where a click
  // does nothing. The browser keeps the reader's last choice (config.js persists it).
  textMode: 'clickable',
  sidebarLeftOpened: true,
  sidebarRightOpened: true,
  versions: null,
  leftText: null,
  rightText: null,
  lowerText: null,
  leftPassage: null,
  rightPassage: null,
  lowerPassage: null,
  leftPassageText: null,
  rightPassageText: null,
  lowerPassageText: null,
  highlight: null,
  annotations: new Map(),
  annotationsHash: {},
  annotationChange: 0,
  selectedLemmas: null,
  wordList: [],
  dictionaryQuery: '',
  error: '',
  selectedTokenRange: { start: null, end: null },
  perseusCommentaries: { results: [], currentPage: 1, totalPages: 1 },
  availableDictionaries: null,
};
