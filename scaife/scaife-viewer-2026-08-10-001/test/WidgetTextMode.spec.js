/* global describe, expect, it */
import { shallowMount, createLocalVue } from '@vue/test-utils';
import Vuex from 'vuex';

import WidgetTextMode from '../static/src/js/reader/widgets/WidgetTextMode.vue';
import readerState from '../static/src/js/vuex/reader/state';
import mutations from '../static/src/js/vuex/reader/mutations';
import constants from '../static/src/js/constants';

const localVue = createLocalVue();
localVue.use(Vuex);

function makeStore() {
  return new Vuex.Store({
    modules: {
      reader: {
        namespaced: true,
        state: { ...readerState },
        mutations,
        actions: { [constants.READER_SET_SELECTED_TOKEN]: () => Promise.resolve() },
      },
    },
  });
}

const stubs = { 'base-widget': { template: '<div><slot name="body"/></div>' } };

describe('WidgetTextMode', () => {
  it('starts in highlight mode, where a click on a word selects it and fills the dictionary', () => {
    expect(readerState.textMode).toBe('clickable');
    const wrapper = shallowMount(WidgetTextMode, { localVue, store: makeStore(), stubs });
    const active = wrapper.findAll('.mode a.active');
    expect(active.length).toBe(1);
    expect(active.at(0).text()).toBe('highlight');
    expect(wrapper.find('.help').text()).toContain('click and shift-click');
  });

  it('normal mode is still one click away', async () => {
    const store = makeStore();
    const wrapper = shallowMount(WidgetTextMode, { localVue, store, stubs });
    wrapper.findAll('.mode a').at(0).trigger('click');
    await new Promise(resolve => setTimeout(resolve, 0)); // the commit follows the dispatched promise
    expect(store.state.reader.textMode).toBe('browser');
  });
});
