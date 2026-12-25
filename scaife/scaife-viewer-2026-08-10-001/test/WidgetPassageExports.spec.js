/* global describe, expect, it */
import { shallowMount, createLocalVue } from '@vue/test-utils';
import Vuex from 'vuex';

import WidgetPassageExports from '../static/src/js/reader/widgets/WidgetPassageExports.vue';

const localVue = createLocalVue();
localVue.use(Vuex);

const GRC = 'urn:cts:greekLit:tlg0554.tlg001.perseus-grc1';
const ENG = 'urn:cts:greekLit:tlg0554.tlg001.kit-eng1-high';

function mountWith(reader) {
  const store = new Vuex.Store({
    state: { reader },
    getters: { 'reader/passage': () => ({ urn: `${GRC}:1.1.1` }) },
  });
  return shallowMount(WidgetPassageExports, {
    localVue,
    mocks: { $store: store, $router: { options: { base: '/' } } },
    stubs: ['base-widget'],
  });
}

describe('WidgetPassageExports.vue PDF links', () => {
  it('offers the whole work alone and with each translation when one text is open', () => {
    const wrapper = mountWith({
      leftPassage: { urn: `${GRC}:1.1.1` },
      rightPassage: null,
      leftText: { urn: GRC, metadata: { label: 'Greek (Hercher)' } },
      rightText: null,
      versions: [
        { urn: GRC, label: 'Greek (Hercher)', kind: 'edition' },
        { urn: ENG, label: 'kit high', kind: 'translation' },
      ],
    });
    const links = wrapper.vm.pdfLinks;
    expect(links.map(l => l.url)).toEqual([
      `/library/pdf/${GRC}/`,
      `/library/pdf/${GRC}/with/${ENG}/`,
    ]);
    expect(links[1].label).toBe('with kit high');
    expect(links[1].sheets).toBe(`/library/pdf/${GRC}/with/${ENG}/?output=sheets`);
  });

  it('offers only the open pair when a right-hand text is shown', () => {
    const wrapper = mountWith({
      leftPassage: { urn: `${GRC}:1.1.1` },
      rightPassage: { urn: `${ENG}:1.1.1` },
      leftText: { urn: GRC, metadata: { label: 'Greek (Hercher)' } },
      rightText: { urn: ENG, metadata: { label: 'kit high' } },
      versions: [{ urn: GRC, label: 'x', kind: 'edition' }, { urn: ENG, label: 'y', kind: 'translation' }],
    });
    const links = wrapper.vm.pdfLinks;
    expect(links).toHaveLength(1);
    expect(links[0].url).toBe(`/library/pdf/${GRC}/with/${ENG}/`);
    expect(links[0].label).toBe('Greek (Hercher) with kit high');
  });

  it('offers nothing before the left text is known', () => {
    const wrapper = mountWith({ leftPassage: null, rightPassage: null, leftText: null, rightText: null, versions: null });
    expect(wrapper.vm.pdfLinks).toEqual([]);
  });
});
