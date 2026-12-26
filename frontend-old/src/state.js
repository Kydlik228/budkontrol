import { today } from './lib/format.js';

const uiState = {
  postingMode: 'pending',
  receiptSeq: 0,
  projectCatalog: [],
  projects: [],
  requests: [],
  directory: [],
  members: [],
  currentUser: null,
  training: false,
  numberOrder: '',
  role: 'foreman',
  view: 'dashboard',
  projectFilter: '',
  statusFilter: '',
  personFilter: '',
  engineerFilter: '',
  query: '',
  toastTimer: undefined,
  paymentDate: today(),
  paymentDrafts: {},
  staff: [],
  requestLayout: 'cards',
  editing: null,
  token: sessionStorage.getItem('bkSession'),
  last: '',
  busy: false,
  seq: 0
};

export { uiState };
